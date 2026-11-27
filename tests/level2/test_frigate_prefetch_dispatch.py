"""Story 14-2/14-4/18.16 (ADR-17 Amendment 3/4, Option D) — daemon-side prefetchEvent dispatch.

Tests cover:
- on_message("prefetchEvent", ...) spawns a tracked background task and returns
  before the Frigate REST call resolves (fire-and-forget, never awaited)
- the tracked task's on_result callback pushes one _send_callback() with the exact
  "prefetch_result" shape: int 0/1 for "found", the zone echoed back (ticket 18.16)
- missing required params (including the zone) are rejected without spawning a
  task or sending anything
- an unknown alarm command (the pre-existing branch) is unaffected by the new branch

Test level: Level 2 (async, no Jeedom required)
Framework: pytest-asyncio
Reference: _bmad-output/implementation-artifacts/14-4-best-effort-alarm-media-forced-capture.md
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from resources.siadc09d.daemon import SIADaemon, SM1State, SM2State
from resources.siadc09d.frigate_prefetch import PrefetchResult
from tests.conftest import make_daemon_preset


@pytest.fixture
def mock_daemon():
    """Create a SIADaemon instance with mocked transport/callback plumbing."""
    with patch("sys.argv", ["test"]):
        daemon = SIADaemon(preset=make_daemon_preset())

    daemon._logger = MagicMock()
    daemon._preset = MagicMock(
        crc_format="SIA",
        supervision_interval_s=10,
        encryption_enabled=False,
        max_retries=3,
    )
    daemon._account = "001234"
    daemon._receiver_prefix = None
    daemon._account_prefix = "L0"
    daemon._sia_seq = 0
    daemon._notify = MagicMock()
    daemon._update_info_commands = AsyncMock()
    daemon._encryption_key = b""
    daemon._transport = "UDP"
    daemon._sm1_state = SM1State.HEALTHY
    daemon._sm2_state = SM2State.IDLE
    daemon._strike_counter = 0
    daemon._sm1_t3_fired = False
    daemon._last_supervision_ack = None
    daemon._send_callback = AsyncMock()

    return daemon


_BASE_PARAMS = {
    "camera_eqlogic_id": 42,
    "camera_name": "vigi_sud-est",
    "frigate_host": "192.168.100.18:5000",
    "zone": "Salon",
}


class TestPrefetchEventDispatch:
    """on_message("prefetchEvent", ...) — Task 4.2/4.3, extended by Story 14-4 Task 3.2."""

    @pytest.mark.asyncio
    async def test_spawns_tracked_task_and_returns_before_network_resolves(self, mock_daemon) -> None:
        """
        on_message() must never await the Frigate REST call itself — it hands off to a
        tracked background task and returns immediately.

        Expected result:
        - on_message() completes while the mocked network call is still pending
        - the spawned task is present in daemon._tasks while pending
        """
        release_gate = asyncio.Event()

        async def _slow_prefetch(base_url, camera, on_result, **_kwargs) -> PrefetchResult:
            await release_gate.wait()
            return PrefetchResult(found=True, event_id="evt-1")

        with patch("resources.siadc09d.daemon.prefetch_alarm_media", side_effect=_slow_prefetch):
            await mock_daemon.on_message("prefetchEvent", dict(_BASE_PARAMS))
            # Assert: on_message returned even though the network call is still blocked
            assert len(mock_daemon._tasks) == 1
            release_gate.set()
            await asyncio.gather(*mock_daemon._tasks)

        # Assert: the task completed and removed itself from _tasks (existing _track_task contract)
        assert len(mock_daemon._tasks) == 0

    @pytest.mark.asyncio
    async def test_single_callback_echoes_zone_without_run_id_or_rank(self, mock_daemon) -> None:
        """
        Ticket 18.16: the one `prefetch_result` carries the zone and the event id; found is
        an int (a Python bool would be dropped by _send_callback()); no run_id, rank or
        clip_found.

        Expected result:
        - _send_callback awaited once with the exact payload
        - the creation epoch is kept for the pre-capture WARNING of the series
        """
        async def _fake_prefetch(base_url, camera, on_result, **_kwargs) -> PrefetchResult:
            result = PrefetchResult(found=True, event_id="1790193165.5-0e6wzj", created_at=1790193175.5)
            await on_result(result)
            return result

        with patch("resources.siadc09d.daemon.prefetch_alarm_media", side_effect=_fake_prefetch):
            await mock_daemon.on_message("prefetchEvent", dict(_BASE_PARAMS))
            await asyncio.gather(*mock_daemon._tasks)

        # Assert: exact payload
        mock_daemon._send_callback.assert_awaited_once_with({
            "type": "prefetch_result",
            "camera_eqlogic_id": 42,
            "zone": "Salon",
            "found": 1,
            "event_id": "1790193165.5-0e6wzj",
        })
        # Assert: found is a real int
        assert type(mock_daemon._send_callback.await_args.args[0]["found"]) is int
        # Assert: creation epoch remembered by event id
        assert mock_daemon._event_created_at == {"1790193165.5-0e6wzj": 1790193175.5}

    @pytest.mark.asyncio
    async def test_refused_create_sends_found_zero(self, mock_daemon) -> None:
        """
        Expected result:
        - found=0 and empty event_id, zone echoed; no creation epoch stored
        """
        async def _fake_prefetch(base_url, camera, on_result, **_kwargs) -> PrefetchResult:
            miss = PrefetchResult(found=False, event_id=None)
            await on_result(miss)
            return miss

        with patch("resources.siadc09d.daemon.prefetch_alarm_media", side_effect=_fake_prefetch):
            await mock_daemon.on_message("prefetchEvent", dict(_BASE_PARAMS))
            await asyncio.gather(*mock_daemon._tasks)

        # Assert: miss payload
        mock_daemon._send_callback.assert_awaited_once_with({
            "type": "prefetch_result", "camera_eqlogic_id": 42, "zone": "Salon",
            "found": 0, "event_id": "",
        })
        assert mock_daemon._event_created_at == {}

    @pytest.mark.asyncio
    async def test_missing_zone_never_spawns_task_or_sends_callback(self, mock_daemon) -> None:
        """
        Expected result:
        - a prefetchEvent without zone is rejected: no task, no callback
        """
        params = dict(_BASE_PARAMS)
        del params["zone"]
        with patch("resources.siadc09d.daemon.prefetch_alarm_media") as mock_prefetch:
            await mock_daemon.on_message("prefetchEvent", params)
            # Assert: nothing spawned
            assert len(mock_daemon._tasks) == 0
            mock_prefetch.assert_not_called()
        mock_daemon._send_callback.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_missing_camera_params_never_spawns_task_or_sends_callback(self, mock_daemon) -> None:
        """
        A malformed prefetchEvent message (missing camera identity) must be rejected
        immediately — no task spawned, no network call, no callback push.

        Expected result:
        - no task added to daemon._tasks
        - _send_callback never called
        """
        with patch("resources.siadc09d.daemon.prefetch_alarm_media") as mock_prefetch:
            await mock_daemon.on_message(
                "prefetchEvent", {"camera_eqlogic_id": 42, "zone": "Salon"}
            )
            # Assert: nothing was spawned for an incomplete payload
            assert len(mock_daemon._tasks) == 0
            mock_prefetch.assert_not_called()
        mock_daemon._send_callback.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_unknown_command_still_warns_and_is_unaffected(self, mock_daemon) -> None:
        """
        The pre-existing "unknown alarm command" branch must still work for any command
        that isn't prefetchEvent/burglarAlarm/fireAlarm/panicAlarm — the new branch must
        not have swallowed or short-circuited it.

        Expected result:
        - a warning is logged, no task spawned, no callback sent
        """
        await mock_daemon.on_message("totallyUnknownCommand", {})
        # Assert: existing unknown-command warning path still fires
        mock_daemon._logger.warning.assert_called_once()
        assert len(mock_daemon._tasks) == 0
        mock_daemon._send_callback.assert_not_awaited()
