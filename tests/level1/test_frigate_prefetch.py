"""
Tests for resources/siadc09d/frigate_prefetch.py — Story 14-4 (ADR-17 Amendment 4).

Verifies the Frigate REST alarm-media prefetch module: forced-capture create first, the
any-label search and its exclusion/ranking rules, the incremental callback sequence, and
that any HTTP/network failure degrades cleanly rather than raising — no synchronous PHP
code ever awaits this, but the daemon's own tracked task must never crash from it either.

Story 14-2's `prefetch_person_event()`/`_query_latest_person_event()` are superseded by
`prefetch_alarm_media()`/`_query_candidate_events()` and removed along with their tests;
`_check_clip_ready()` is unchanged and kept. `_poll_clip_ready()` is removed: the new
orchestrator interleaves the clip check with the any-label search itself (a person event
can still appear after a non-person one is chosen), so a separate blocking poll no longer
fits.

Reference: _bmad-output/implementation-artifacts/14-4-best-effort-alarm-media-forced-capture.md
Reference: ADR-17, Amendment 4, _bmad-output/planning-artifacts/architecture.md
"""
import time
import sys
import urllib.error
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "resources" / "siadc09d"))

import frigate_prefetch  # noqa: E402
from frigate_prefetch import PrefetchResult  # noqa: E402

_CREATED_AT = 1790200010.0


class _ResultCollector:
    """Awaitable on_result callback that records every PrefetchResult it receives."""

    def __init__(self) -> None:
        self.calls: list[PrefetchResult] = []

    async def __call__(self, result: PrefetchResult) -> None:
        self.calls.append(result)


@pytest.mark.asyncio
async def test_trip_creates_one_event_and_sends_one_result_without_any_query() -> None:
    """
    Ticket 18.16, matrix "Trip": one create, no event query, one result.

    Expected result:
    - exactly one create call, exactly one on_result call, found with the event id
    - no GET at all (no event query, no polling)
    """
    on_result = _ResultCollector()
    with patch.object(
        frigate_prefetch, "_create_manual_event", return_value=("evt-1", 200, _CREATED_AT)
    ) as mock_create, patch.object(frigate_prefetch, "_get_json") as mock_get:
        result = await frigate_prefetch.prefetch_alarm_media(
            "http://192.168.100.18:5000", "vigi_sud-est", on_result
        )
    # Assert: one create call
    assert mock_create.call_count == 1
    # Assert: no event query
    assert mock_get.call_count == 0
    # Assert: one result, with the id and the creation epoch
    assert on_result.calls == [PrefetchResult(found=True, event_id="evt-1", created_at=_CREATED_AT)]
    assert result == on_result.calls[0]


@pytest.mark.asyncio
async def test_create_refused_sends_found_false_and_warns(caplog: pytest.LogCaptureFixture) -> None:
    """
    Matrix "Create refused".

    Expected result:
    - one result with found=False and no event id; one WARNING
    """
    on_result = _ResultCollector()
    with patch.object(frigate_prefetch, "_create_manual_event", return_value=(None, 401, None)):
        with caplog.at_level("WARNING"):
            await frigate_prefetch.prefetch_alarm_media("http://x:5000", "cam", on_result)
    # Assert: not found, nothing to queue
    assert on_result.calls == [PrefetchResult(found=False, event_id=None)]
    # Assert: warning logged
    assert "manual event create failed" in caplog.text


@pytest.mark.asyncio
async def test_create_url_and_body_match_frigate_contract() -> None:
    """
    POST /api/events/{camera}/alarm/create with duration=20, include_recording=true.

    Expected result:
    - the exact URL and JSON body sent to _post_json
    """
    captured: list[tuple[str, dict]] = []

    def _fake_post(url: str, body: dict, timeout: float) -> tuple[int, dict]:
        captured.append((url, body))
        return 200, {"success": True, "event_id": "evt-manual-1"}

    with patch.object(frigate_prefetch, "_post_json", side_effect=_fake_post):
        event_id, status, _created_at = frigate_prefetch._create_manual_event(
            "http://192.168.100.18:5000", "vigi_sud-est", 5.0
        )
    assert event_id == "evt-manual-1"
    assert status == 200
    url, body = captured[0]
    # Assert: contract of the create call
    assert url == "http://192.168.100.18:5000/api/events/vigi_sud-est/alarm/create"
    assert body == {"duration": 20, "include_recording": True}


@pytest.mark.asyncio
async def test_on_result_exception_is_swallowed() -> None:
    """
    Expected result:
    - a raising callback is logged and swallowed; the result is still returned
    """
    async def _boom(result: PrefetchResult) -> None:
        raise RuntimeError("simulated callback failure")

    with patch.object(frigate_prefetch, "_create_manual_event", return_value=("evt-1", 200, _CREATED_AT)):
        result = await frigate_prefetch.prefetch_alarm_media("http://x:5000", "cam", _boom)
    # Assert: the run went through
    assert result.found is True


@pytest.mark.asyncio
async def test_http_outage_resolves_cleanly_never_raises() -> None:
    """
    Expected result:
    - Frigate unreachable: a clean found=False result, no exception
    """
    def _raise(*_args: object, **_kwargs: object) -> None:
        raise urllib.error.URLError("connection refused")

    with patch("urllib.request.urlopen", side_effect=_raise):
        result = await frigate_prefetch.prefetch_alarm_media("http://x:5000", "cam", _ResultCollector())
    # Assert: miss
    assert result.found is False


def test_removed_search_and_rank_code_is_gone() -> None:
    """
    Expected result:
    - the module no longer holds the event search, the ranking, the polling or the clip upgrade
    """
    for name in ("RANK_PERSON", "RANK_NONE", "PREFETCH_MAX_WAIT_S", "_query_candidate_events",
                 "_best_candidate", "_check_clip_ready", "_maybe_upgrade_clip", "EVENTS_QUERY_LIMIT"):
        # Assert: attribute removed
        assert not hasattr(frigate_prefetch, name), name


def _row(start_time: float) -> dict:
    return {"camera": "cam", "start_time": start_time}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "precapture_s, expect_warning", [(10.0, False), (10.9, False), (5.0, True), (0.0, True)]
)
async def test_precapture_warning(
    precapture_s: float, expect_warning: bool, caplog: pytest.LogCaptureFixture
) -> None:
    """
    Matrix "Pre-capture 5 s": WARNING when start_time is not 10 s (±1 s) before creation.

    Expected result:
    - warning naming the pre-capture setting only outside the tolerance
    - the series always starts at the real start_time
    """
    start = _CREATED_AT - precapture_s
    requested: list[float] = []

    async def _frame(host: str, camera: str, ts: float) -> bytes:
        requested.append(ts)
        return b"jpg"

    with patch.object(frigate_prefetch, "_get_json", return_value=_row(start)), patch.object(
        frigate_prefetch, "fetch_recording_frame", side_effect=_frame
    ), caplog.at_level("WARNING"):
        series = await frigate_prefetch.fetch_event_frames("h:5000", "evt-1", _CREATED_AT)
    # Assert: warning only when out of tolerance, naming the setting
    assert ("pre-capture" in caplog.text) is expect_warning
    # Assert: series from the real start_time, 30 frames
    assert series is not None and series.start_time == start
    assert requested[0] == start and len(series.frames) == frigate_prefetch.SERIES_COUNT



@pytest.mark.asyncio
async def test_no_creation_epoch_means_no_precapture_warning(caplog: pytest.LogCaptureFixture) -> None:
    """
    Expected result:
    - without a creation epoch, no pre-capture warning (nothing to compare with)
    """
    async def _frame(host: str, camera: str, ts: float) -> bytes:
        return b"jpg"

    with patch.object(frigate_prefetch, "_get_json", return_value=_row(1.0)), patch.object(
        frigate_prefetch, "fetch_recording_frame", side_effect=_frame
    ), caplog.at_level("WARNING"):
        await frigate_prefetch.fetch_event_frames("h:5000", "evt-1")
    # Assert: silent
    assert "pre-capture" not in caplog.text


def test_module_source_never_deletes_ends_or_retains_events() -> None:
    """
    AC10 (never delete, per Herve's explicit decision): the only mutating Frigate call in
    this module is the manual-event create. No DELETE, no /end, no /retain, no PUT.

    Expected result:
    - the module source contains no DELETE method, no "/end" or "/retain" endpoint
      fragment, and exactly one POST call site (the create helper)
    """
    source = Path(frigate_prefetch.__file__).read_text(encoding="utf-8")
    assert 'method="DELETE"' not in source
    assert 'method="PUT"' not in source
    # Endpoint-literal checks (not prose like "ends"/"retains" in comments/docstrings):
    assert '/end"' not in source
    assert '/end}"' not in source
    # Endpoint-literal check for retention mutation, e.g. a hypothetical "/retain" call —
    # excludes this test's own docstring/module-docstring prose ("retains") by requiring
    # the slash.
    assert "/retain" not in source
    assert source.count('method="POST"') == 1


# ── _post_json ────────────────────────────────────────────────────────────────


def test_post_json_success_returns_status_and_body() -> None:
    """
    Expected result:
    - (200, decoded body) on a normal successful response
    """
    class _FakeResp:
        status = 200

        def read(self) -> bytes:
            return b'{"success": true, "event_id": "evt-1"}'

        def __enter__(self) -> "_FakeResp":
            return self

        def __exit__(self, *args: object) -> None:
            return None

    with patch("urllib.request.urlopen", return_value=_FakeResp()):
        status, body = frigate_prefetch._post_json("http://x/create", {"duration": 20}, 5.0)
    assert status == 200
    assert body == {"success": True, "event_id": "evt-1"}


def test_post_json_http_error_returns_status_code_and_decoded_error_body() -> None:
    """
    AC1/R1: a 401/403 refusal (no admin role) must surface its status code so the caller
    can log a precise warning, not just "unreachable".

    Expected result:
    - (401, decoded error body) when Frigate returns an HTTPError
    """
    import io

    def _raise(*_args: object, **_kwargs: object) -> None:
        raise urllib.error.HTTPError(
            "http://x/create", 401, "Unauthorized", {}, io.BytesIO(b'{"detail": "not authorized"}')
        )

    with patch("urllib.request.urlopen", side_effect=_raise):
        status, body = frigate_prefetch._post_json("http://x/create", {"duration": 20}, 5.0)
    assert status == 401
    assert body == {"detail": "not authorized"}


def test_post_json_network_error_returns_none_none() -> None:
    """
    Expected result:
    - (None, None) on a connection failure — never raises
    """
    def _raise(*_args: object, **_kwargs: object) -> None:
        raise urllib.error.URLError("connection refused")

    with patch("urllib.request.urlopen", side_effect=_raise):
        status, body = frigate_prefetch._post_json("http://x/create", {"duration": 20}, 5.0)
    assert status is None
    assert body is None


def test_post_json_success_status_with_malformed_body_preserves_status() -> None:
    """
    Code review (2026-09-27): a genuinely successful response (status known) with a body
    that doesn't parse as JSON must not be conflated with a total network failure — the
    status must survive so the caller's warning log stays precise (AC9).

    Expected result:
    - (200, None) — the real status, not (None, None)
    """
    class _FakeResp:
        status = 200

        def read(self) -> bytes:
            return b"not json at all"

        def __enter__(self) -> "_FakeResp":
            return self

        def __exit__(self, *args: object) -> None:
            return None

    with patch("urllib.request.urlopen", return_value=_FakeResp()):
        status, body = frigate_prefetch._post_json("http://x/create", {"duration": 20}, 5.0)
    assert status == 200
    assert body is None


# ── _create_manual_event ──────────────────────────────────────────────────────


def test_create_manual_event_returns_none_when_success_false() -> None:
    """
    Expected result:
    - (None, status) when Frigate responds with success: false
    """
    with patch.object(
        frigate_prefetch, "_post_json", return_value=(404, {"success": False, "message": "not a valid camera"})
    ):
        event_id, status, created_at = frigate_prefetch._create_manual_event("http://x", "bad_camera", 5.0)
    assert event_id is None
    assert status == 404
    assert created_at is None


def test_create_manual_event_success_returns_local_creation_epoch() -> None:
    """
    Expected result:
    - (event_id, status, epoch): the epoch is the local clock at the response, not parsed
      from the event id
    """
    with patch.object(frigate_prefetch, "_post_json", return_value=(200, {"success": True, "event_id": "1.0-abc"})):
        before = time.time()
        event_id, status, created_at = frigate_prefetch._create_manual_event("http://x", "cam", 5.0)
    assert event_id == "1.0-abc"
    assert status == 200
    # Assert: epoch taken from the clock, far from the "1.0" prefix of the id
    assert created_at is not None and created_at >= before


def test_create_manual_event_returns_none_on_malformed_or_missing_response() -> None:
    """
    Expected result:
    - (None, status) for a non-dict body, or a dict missing/empty event_id — never raises
    """
    for status, body in ((None, None), (200, {"success": True}), (200, {"success": True, "event_id": ""})):
        with patch.object(frigate_prefetch, "_post_json", return_value=(status, body)):
            event_id, returned_status, created_at = frigate_prefetch._create_manual_event("http://x", "cam", 5.0)
        assert event_id is None
        assert returned_status == status
