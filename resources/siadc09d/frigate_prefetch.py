"""Frigate REST event-prefetch module — Story 14-2/14-3 (ADR-17 Amendment 3), extended by
Story 14-4 (ADR-17 Amendment 4), simplified by ticket 18.16 (manual `alarm` event as the
single media source: one create call, no event query, no ranking).

Creates one forced manual "alarm" event at the trip itself via Frigate's REST API (never
awaiting Frigate's detection pipeline). Never awaited by any PHP code, never blocks the
daemon's event loop (blocking urllib calls are offloaded via asyncio.to_thread()). Never
deletes, ends, or sets retention on any Frigate event (Herve's explicit decision, Amendment 4).

Reference: _bmad-output/planning-artifacts/architecture.md ADR-17, Amendment 3 and Amendment 4
Reference: scripts/frigate_latency_probe.py (validated POST/poll shapes, promoted here)
Reference: _bmad-output/implementation-artifacts/14-4-best-effort-alarm-media-forced-capture.md
"""

from __future__ import annotations

import asyncio
import http.client
import json
import logging
import os
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Final, TypeVar

_logger = logging.getLogger(__name__)

# Per-HTTP-request timeout.
PREFETCH_HTTP_TIMEOUT_S: Final[float] = 5.0
# Extra slack added to the outer asyncio.wait_for() bound around the per-request timeout,
# defending against a blocking call that doesn't honor its own timeout promptly.
PREFETCH_WAIT_FOR_SLACK_S: Final[float] = 1.0

# Story 14-4 (ADR-17 Amendment 4): forced-capture manual event, created at the trip itself
# (FR1). Frigate 0.17.2 validates only the camera on create — the label is free text and
# must NOT be added to objects.track, where it would be dropped as unknown to the model's
# labelmap (frigate/config/config.py verify_objects_track).
MANUAL_EVENT_LABEL: Final[str] = "alarm"
MANUAL_EVENT_DURATION_S: Final[int] = 20
# Upper bound on a downloaded snapshot (ticket 18.2): a JPEG far above this is not a snapshot.
SNAPSHOT_MAX_BYTES: Final[int] = 10 * 1024 * 1024

# Clip upload (ticket 18.5). Every limit follows the event row; these are the bounds.
# Margin after the event's end_time for Frigate to finish writing the clip.
CLIP_END_MARGIN_S: Final[float] = 3.0
# Longest wait for a clip (end of event, and retries while Frigate answers an error).
CLIP_MAX_WAIT_S: Final[float] = 60.0
CLIP_POLL_INTERVAL_S: Final[float] = 2.0
# Download deadline = this base + the clip duration.
CLIP_DOWNLOAD_BASE_S: Final[float] = 30.0
CLIP_MAX_BYTES: Final[int] = 200 * 1024 * 1024
CLIP_CHUNK_BYTES: Final[int] = 64 * 1024


_T = TypeVar("_T")


@dataclass
class PrefetchResult:
    """Outcome of the manual `alarm` event creation of a trip (ticket 18.16).

    `created_at` is the local epoch when the create response arrived (None when not found)."""

    found: bool
    event_id: str | None
    created_at: float | None = None


def _get_json(url: str, timeout: float) -> object | None:
    """GET url, return the decoded JSON body, or None on any HTTP/network error.

    Never raises — a Frigate outage during prefetch must never propagate past this function.

    Args:
        url: Full request URL, including query string.
        timeout: Per-request timeout in seconds.

    Returns:
        The decoded JSON body, or None on any error/malformed response.
    """
    req = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read())
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError):
        return None


def _get_bytes(url: str, timeout: float) -> bytes | None:
    """GET url, return the raw body, or None on any HTTP/network error or empty/oversized body.

    Never raises (epic 18, ticket 18.2: snapshot download).

    Args:
        url: Full request URL.
        timeout: Per-request timeout in seconds.

    Returns:
        The body, or None on any error.
    """
    req = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read(SNAPSHOT_MAX_BYTES + 1)
    except (urllib.error.URLError, OSError, http.client.HTTPException, ValueError):
        # OSError covers a connection reset or timeout while reading the body.
        return None
    if not body or len(body) > SNAPSHOT_MAX_BYTES:
        return None
    return body


async def fetch_event_snapshot(frigate_host: str, event_id: str) -> bytes | None:
    """Download an event's snapshot from the Frigate API (best effort, never raises).

    Args:
        frigate_host: Frigate "host:port", e.g. "192.168.100.18:5000".
        event_id: Frigate event id.

    Returns:
        The JPEG bytes, or None when Frigate is unreachable or the event has no snapshot.
    """
    url = (
        f"http://{frigate_host}/api/events/"
        f"{urllib.parse.quote(event_id, safe='')}/snapshot.jpg"
    )
    return await _run_with_deadline_timeout(_get_bytes, url, PREFETCH_HTTP_TIMEOUT_S,
                                            timeout=PREFETCH_HTTP_TIMEOUT_S)


# Photo series (ticket 18.15): frames cut from the event's recordings at the alarm, from the
# event's start_time. Fixed by design, never an equipment setting.
SERIES_FPS: Final[int] = 1
SERIES_DURATION_S: Final[int] = 30
SERIES_COUNT: Final[int] = SERIES_FPS * SERIES_DURATION_S
# A frame refused by Frigate is asked again once, this much later, then skipped.
SERIES_RETRY_OFFSET_S: Final[float] = 0.2
# The series stops (recording ended) after this many consecutive frames that failed twice.
SERIES_MAX_CONSECUTIVE_FAILURES: Final[int] = 3
# The event is expected to start this long (± tolerance) before its creation (Frigate record
# pre-capture of the camera).
PRECAPTURE_EXPECTED_S: Final[float] = 10.0
PRECAPTURE_TOLERANCE_S: Final[float] = 1.0


@dataclass(frozen=True)
class EventInfo:
    """What the recordings fetch needs from a Frigate event row.

    Attributes:
        camera: Frigate-native camera name.
        start_time: Event start (epoch seconds).
    """

    camera: str
    start_time: float


@dataclass(frozen=True)
class EventSeries:
    """The frames of an event's recordings.

    Attributes:
        start_time: Event start (epoch seconds); names the remote files.
        frames: JPEG frames in time order (may be empty, never held on disk).
    """

    start_time: float
    frames: list[bytes]


async def fetch_event_info(frigate_host: str, event_id: str) -> EventInfo | None:
    """Read the camera and start time of an event (`GET /api/events/<id>`), best effort.

    Args:
        frigate_host: Frigate "host:port".
        event_id: Frigate event id.

    Returns:
        The camera and start time, or None when Frigate is unreachable or the row lacks them.
        Never raises.
    """
    row = await _run_with_deadline_timeout(
        _get_json, f"http://{frigate_host}/api/events/{urllib.parse.quote(event_id, safe='')}",
        PREFETCH_HTTP_TIMEOUT_S, timeout=PREFETCH_HTTP_TIMEOUT_S,
    )
    if not isinstance(row, dict):
        return None
    camera = row.get("camera")
    start_time = _as_epoch(row.get("start_time"))
    if not isinstance(camera, str) or not camera or start_time is None:
        return None
    return EventInfo(camera=camera, start_time=start_time)


async def fetch_recording_frame(frigate_host: str, camera: str, ts: float) -> bytes | None:
    """Download one frame of the camera's recordings at `ts`, best effort.

    Args:
        frigate_host: Frigate "host:port".
        camera: Frigate-native camera name.
        ts: Epoch seconds of the frame.

    Returns:
        The JPEG bytes, or None on any refusal or network error. Never raises.
    """
    url = (
        f"http://{frigate_host}/api/{urllib.parse.quote(camera, safe='')}"
        f"/recordings/{ts:.3f}/snapshot.jpg"
    )
    return await _run_with_deadline_timeout(_get_bytes, url, PREFETCH_HTTP_TIMEOUT_S,
                                            timeout=PREFETCH_HTTP_TIMEOUT_S)


def _warn_if_precapture_off(event_id: str, start_time: float, created_at: float | None) -> None:
    """WARNING when the event starts other than 10 s (±1 s) before its creation (18.16).

    The series assumes the camera's Frigate record pre-capture is 10 s; any other value
    shifts the frames, so the message names the setting to fix.
    """
    if created_at is None:
        return
    precapture = created_at - start_time
    if abs(precapture - PRECAPTURE_EXPECTED_S) > PRECAPTURE_TOLERANCE_S:
        _logger.warning(
            f"photo series: event {event_id!r} starts {precapture:.1f}s before its creation, "
            f"not {PRECAPTURE_EXPECTED_S:.0f}s — set the Frigate record pre-capture of the "
            f"camera to {PRECAPTURE_EXPECTED_S:.0f}s instead of {precapture:.0f}s"
        )


async def fetch_event_frames(
    frigate_host: str, event_id: str, created_at: float | None = None
) -> EventSeries | None:
    """Cut the photo series of an event from its recordings (30 frames, 1 per second).

    Frame n is taken at `start_time + n` s. A refused frame is asked again once at
    +`SERIES_RETRY_OFFSET_S`, then skipped (one DEBUG line per refusal). The series stops after
    `SERIES_MAX_CONSECUTIVE_FAILURES` consecutive frames that failed twice. Nothing is
    written to disk.

    Args:
        frigate_host: Frigate "host:port".
        event_id: Frigate event id.
        created_at: Creation epoch from the create response, when known (pre-capture check).

    Returns:
        The frames obtained (possibly none), or None when the event row cannot be read.
        Never raises.
    """
    info = await fetch_event_info(frigate_host, event_id)
    if info is None:
        return None
    _warn_if_precapture_off(event_id, info.start_time, created_at)
    frames: list[bytes] = []
    failures_in_a_row = 0
    for n in range(SERIES_COUNT):
        ts = info.start_time + n / SERIES_FPS
        frame = await fetch_recording_frame(frigate_host, info.camera, ts)
        if frame is None:
            _logger.debug(f"photo series: frame {n} refused at ts={ts:.3f}, retry at +"
                          f"{SERIES_RETRY_OFFSET_S}s")
            frame = await fetch_recording_frame(
                frigate_host, info.camera, ts + SERIES_RETRY_OFFSET_S
            )
        if frame is None:
            _logger.debug(f"photo series: frame {n} skipped (refused twice, ts={ts:.3f})")
            failures_in_a_row += 1
            if failures_in_a_row >= SERIES_MAX_CONSECUTIVE_FAILURES:
                _logger.debug(f"photo series: stopped at frame {n}, recording seems to end")
                break
            continue
        failures_in_a_row = 0
        frames.append(frame)
    return EventSeries(start_time=info.start_time, frames=frames)


class ClipFetchError(Exception):
    """The clip could not be obtained; the message is shown to the user (French, no secret)."""


@dataclass(frozen=True)
class ClipFile:
    """A downloaded clip in a temporary file the caller must delete with `remove_clip_file()`.

    Attributes:
        path: Temporary file holding the mp4.
        size: Bytes written.
        duration_s: Clip duration from the event row (`end_time - start_time`), 0 when unknown.
    """

    path: str
    size: int
    duration_s: float


def remove_clip_file(path: str) -> None:
    """Delete a temporary clip file; a file already gone is fine."""
    try:
        os.unlink(path)
    except FileNotFoundError:
        pass
    except OSError as e:
        _logger.warning(f"clip temporary file {path} could not be deleted: {e!r}")


def _as_epoch(value: object) -> float | None:
    """A Frigate event time (epoch seconds) as a float, or None when missing or invalid."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def clip_wait_s(end_time: float | None, now: float) -> float:
    """How long to wait before the clip of an event is complete.

    Args:
        end_time: The event row's `end_time` (epoch seconds), None while it runs or unknown.
        now: Current epoch time.

    Returns:
        Seconds until `end_time` plus `CLIP_END_MARGIN_S`; 0 when the event already ended,
        when `end_time` is missing, or when the wait would exceed `CLIP_MAX_WAIT_S` (the
        daemon then downloads what exists).
    """
    if end_time is None or end_time <= now:
        return 0.0
    wait = end_time - now + CLIP_END_MARGIN_S
    return wait if wait <= CLIP_MAX_WAIT_S else 0.0


_CONTENT_LENGTH: Final[str] = "Content-Length"
_DOWNLOAD_TOO_SLOW: Final[str] = "téléchargement trop long"


def _local_disk_error(err: OSError) -> ClipFetchError:
    """A local write problem is not "Frigate has no clip": name it for the user."""
    return ClipFetchError(f"écriture du clip impossible sur le disque ({err.strerror or err})")


def _open_clip_file(path: str):
    """Open the clip destination for writing; a local failure is a ClipFetchError."""
    try:
        return open(path, "wb")  # pylint: disable=consider-using-with
    except OSError as err:
        raise _local_disk_error(err) from None


def _write_clip_chunk(out, chunk: bytes) -> None:
    """Write one chunk; a local failure (disk full, permission) is a ClipFetchError."""
    try:
        out.write(chunk)
    except OSError as err:
        raise _local_disk_error(err) from None


def _download_clip_to_file(url: str, path: str, deadline: float) -> int:
    """Stream `url` into `path` in chunks, capped at `CLIP_MAX_BYTES` (blocking).

    Args:
        url: Clip URL.
        path: Destination file (overwritten).
        deadline: `time.monotonic()` value after which the download is abandoned.

    Returns:
        Bytes written; 0 when Frigate answers an error, has no clip yet, or the transfer broke.

    Raises:
        ClipFetchError: The body exceeds the cap, or the deadline passed mid-transfer.
    """
    req = urllib.request.Request(url, method="GET")
    total = 0
    try:
        with urllib.request.urlopen(req, timeout=PREFETCH_HTTP_TIMEOUT_S) as resp:
            declared = resp.headers.get(_CONTENT_LENGTH)
            if declared and declared.isdigit() and int(declared) > CLIP_MAX_BYTES:
                raise ClipFetchError(_clip_too_large())
            with _open_clip_file(path) as out:
                while True:
                    if time.monotonic() > deadline:
                        raise ClipFetchError(_DOWNLOAD_TOO_SLOW)
                    chunk = resp.read(CLIP_CHUNK_BYTES)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > CLIP_MAX_BYTES:
                        raise ClipFetchError(_clip_too_large())
                    _write_clip_chunk(out, chunk)
    except (urllib.error.URLError, OSError, http.client.HTTPException, ValueError):
        # HTTP 4xx/5xx, connection reset or timeout: not ready (a truncated body is rejected).
        return 0
    return total


def _clip_too_large() -> str:
    """Wording of the size-cap failure, naming the cap."""
    return f"clip trop volumineux (limite {CLIP_MAX_BYTES // (1024 * 1024)} Mo)"


async def fetch_event_clip(frigate_host: str, event_id: str) -> ClipFile:
    """Wait for the clip of an event to be complete, then download it to a temporary file.

    The wait comes from the event row (`clip_wait_s()`); retries of a clip Frigate does not
    serve yet stop at `CLIP_MAX_WAIT_S` after the call. The download deadline is
    `CLIP_DOWNLOAD_BASE_S` plus the clip duration. The clip is never held in memory.

    Args:
        frigate_host: Frigate "host:port".
        event_id: Frigate event id.

    Returns:
        The downloaded clip; the caller deletes it with `remove_clip_file()`.

    Raises:
        ClipFetchError: Clip not ready in time, too large, or download too slow. No file
            remains in that case.
    """
    quoted = urllib.parse.quote(event_id, safe="")
    row = await _run_with_deadline_timeout(
        _get_json, f"http://{frigate_host}/api/events/{quoted}", PREFETCH_HTTP_TIMEOUT_S,
        timeout=PREFETCH_HTTP_TIMEOUT_S,
    )
    start_time = _as_epoch(row.get("start_time")) if isinstance(row, dict) else None
    end_time = _as_epoch(row.get("end_time")) if isinstance(row, dict) else None
    duration = end_time - start_time if start_time is not None and end_time is not None else 0.0
    duration = max(0.0, duration)
    wait = clip_wait_s(end_time, time.time())
    _logger.debug(f"fetch_event_clip: event={event_id!r} wait={wait:.1f}s duration={duration:.1f}s")
    if wait > 0:
        await asyncio.sleep(wait)
    # Retries of a clip Frigate does not serve yet start counting after the event-end wait.
    give_up_at = time.monotonic() + CLIP_MAX_WAIT_S
    download_s = CLIP_DOWNLOAD_BASE_S + duration
    url = f"http://{frigate_host}/api/events/{quoted}/clip.mp4"
    try:
        fd, path = tempfile.mkstemp(prefix="sia-clip-", suffix=".mp4")
    except OSError as err:
        raise _local_disk_error(err) from None
    os.close(fd)
    keep = False
    try:
        while True:
            deadline = time.monotonic() + download_s
            try:
                size = await asyncio.wait_for(
                    asyncio.to_thread(_download_clip_to_file, url, path, deadline),
                    timeout=download_s + PREFETCH_WAIT_FOR_SLACK_S,
                )
            except (asyncio.TimeoutError, TimeoutError):
                raise ClipFetchError(_DOWNLOAD_TOO_SLOW) from None
            if size > 0:
                keep = True
                return ClipFile(path=path, size=size, duration_s=duration)
            if time.monotonic() >= give_up_at:
                raise ClipFetchError(f"clip non disponible sur Frigate {frigate_host}")
            await asyncio.sleep(CLIP_POLL_INTERVAL_S)
    finally:
        if not keep:
            remove_clip_file(path)


def _post_json(
    url: str, body: dict[str, object], timeout: float
) -> tuple[int | None, object | None]:
    """POST a JSON body to url, return (http_status, decoded_json_body_or_none).

    Never raises. Mirrors `_get_json()`'s never-raise contract, but also surfaces the HTTP
    status — needed to distinguish "Frigate refused (401/403 — no admin role)" from "Frigate
    unreachable" for a single, precise warning log (NFR3, ADR-17 Amendment 4 R1).

    Args:
        url: Full request URL.
        body: JSON-serializable request body.
        timeout: Per-request timeout in seconds.

    Returns:
        (status, decoded_body) on any response, even an HTTP error one (Frigate's error
        responses are themselves JSON). (None, None) on a network error, timeout, or
        malformed body.
    """
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, method="POST", headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = resp.status
            raw = resp.read()
    except urllib.error.HTTPError as e:
        # HTTPError is a URLError subclass — must be caught first to keep e.code.
        try:
            return e.code, json.loads(e.read())
        except (json.JSONDecodeError, ValueError):
            return e.code, None
    except (urllib.error.URLError, TimeoutError):
        return None, None
    # Code review (2026-09-27): decoding is split from the request itself, so a genuinely
    # successful response (status known) with a malformed body is distinguishable from a
    # total network failure — the status is never lost to None just because the body
    # didn't parse (weakened the AC9 "warning with the status when there is one" diagnostic).
    try:
        return status, json.loads(raw)
    except (json.JSONDecodeError, ValueError):
        return status, None


def _create_manual_event(
    base_url: str, camera: str, timeout: float
) -> tuple[str | None, int | None, float | None]:
    """Create the manual `alarm` Frigate event on `camera` (ADR-17 Amendment 4, ticket 18.16).

    `POST /api/events/{camera}/{label}/create` with a fixed 20s duration and recording
    enabled. Requires Frigate's `admin` role — granted automatically on the internal port
    5000 (frigate/api/auth.py), refused (401/403) on the authenticated port without
    credentials. siaDC09 never sends Frigate credentials (memory:
    media-url-template-never-real-secret).

    Args:
        base_url: e.g. "http://192.168.100.18:5000"
        camera: Frigate-native camera name.
        timeout: Per-request timeout in seconds.

    Returns:
        (event_id, http_status, creation_epoch) on success, the epoch being the local clock
        when the create response arrived (never parsed from the event id);
        (None, http_status_or_none, None) on any refusal, error, or malformed response.
        Never raises.
    """
    url = f"{base_url}/api/events/{urllib.parse.quote(camera, safe='')}/{MANUAL_EVENT_LABEL}/create"
    body: dict[str, object] = {"duration": MANUAL_EVENT_DURATION_S, "include_recording": True}
    status, resp = _post_json(url, body, timeout)
    created_at = time.time()
    _logger.debug(
        f"_create_manual_event: POST {url} body={body!r} -> status={status} resp={resp!r}"
    )
    if not isinstance(resp, dict) or not resp.get("success"):
        return None, status, None
    event_id = resp.get("event_id")
    if isinstance(event_id, str) and event_id:
        return event_id, status, created_at
    return None, status, None


async def _run_with_deadline_timeout(
    func: Callable[..., _T], *args: object, timeout: float
) -> _T | None:
    """Run a blocking `func` in a thread, bounded by `timeout` + slack. Never raises: a
    timeout resolves to None, matching each caller's own "no answer" handling.

    Args:
        func: Blocking callable to offload via `asyncio.to_thread()`.
        *args: Positional arguments forwarded to `func`.
        timeout: Per-call timeout in seconds (the `asyncio.wait_for()` bound adds
            `PREFETCH_WAIT_FOR_SLACK_S` on top).

    Returns:
        `func`'s return value, or None if it didn't complete within the bound.
    """
    try:
        return await asyncio.wait_for(
            asyncio.to_thread(func, *args), timeout=timeout + PREFETCH_WAIT_FOR_SLACK_S
        )
    except (asyncio.TimeoutError, TimeoutError):
        return None


async def prefetch_alarm_media(
    base_url: str,
    camera: str,
    on_result: Callable[[PrefetchResult], Awaitable[None]],
    *,
    http_timeout_s: float = PREFETCH_HTTP_TIMEOUT_S,
) -> PrefetchResult:
    """Create the manual `alarm` event of a trip and report it (ticket 18.16).

    One create call, no event query, no polling: the event is the single source of the
    snapshot, the clip and the photo series. Never raises, never deletes, ends, or sets
    retention on any Frigate event.

    Args:
        base_url: e.g. "http://192.168.100.18:5000"
        camera: Frigate-native camera name.
        on_result: Awaited once with the outcome. Any exception it raises is caught and logged.
        http_timeout_s: Timeout of the create request in seconds.

    Returns:
        The outcome (same value as the `on_result` call); `found=False` when the create was
        refused or failed (one WARNING).
    """
    created = await _run_with_deadline_timeout(
        _create_manual_event, base_url, camera, http_timeout_s, timeout=http_timeout_s
    )
    event_id, status, created_at = created if created is not None else (None, None, None)
    if event_id:
        result = PrefetchResult(found=True, event_id=event_id, created_at=created_at)
    else:
        _logger.warning(
            f"prefetch_alarm_media: manual event create failed (status={status!r}) — "
            "no media for this alarm"
        )
        result = PrefetchResult(found=False, event_id=None)
    try:
        await on_result(result)
    except Exception:  # pylint: disable=broad-exception-caught
        _logger.warning("prefetch_alarm_media: on_result callback failed", exc_info=True)
    return result
