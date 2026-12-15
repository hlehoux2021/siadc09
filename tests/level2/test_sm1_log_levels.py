"""SM1 log messages: French texts, one line per transition, correct levels.

Rules under test (user-validated, 2026-12-15):
- one INFO line per SM1 transition (dedicated message when it exists, else generic)
- first ACK -> SM1_CONNECTED; ACK after strikes -> SM1_RECOVERED (no generic line)
- strike 3: ERROR once (T3 just fired), then WARNING "toujours absente"
- a retried transport error is a WARNING (no ERROR line); an impossible send is an ERROR
- the frequent supervision ACK stays at DEBUG; an RP ACK counts as a request (INFO)
- the ring buffer level equals the logger level
"""

import json
import logging
from unittest.mock import AsyncMock, patch

import pytest

from resources.siadc09d.daemon import SIADaemon, SM1State
from resources.siadc09d.messages import SM1_CONNECTED, SM1_LOST, SM1_STILL_ABSENT
from resources.siadc09d.sia_protocol import SIAProtocolError, SIATransportError
from tests.conftest import make_daemon_preset


@pytest.fixture
def daemon(caplog):
    """SIADaemon with no network side effects; logs captured at DEBUG."""
    caplog.set_level(logging.DEBUG)
    with patch('sys.argv', ['test']):
        d = SIADaemon(preset=make_daemon_preset())
    d._send_callback = AsyncMock()
    d._account = '001234'
    d._sm1_state = SM1State.INITIALIZING
    return d


def _lines(caplog, level: str) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.levelname == level]


def _ring_levels(daemon: SIADaemon) -> list[str]:
    # The ring buffer is newest first: reverse to chronological order.
    return [entry["level"] for entry in reversed(json.loads(daemon._ring_buffer.to_json()))]


def _timeout_ctx(strike: int, t3: bool, prev=SM1State.HEALTHY, cause=None) -> dict:
    ctx = {"seq": 1, "elapsed_ms": 1000.0, "strike": strike, "prev_state": prev, "t3_just_fired": t3}
    if cause:
        ctx["cause"] = cause
    return ctx


def test_state_change_without_dedicated_message_logs_french_labels(daemon, caplog):
    """Scenario: SM1 moves INITIALIZING -> HEALTHY with no dedicated message.

    Expected result:
    - one INFO line with the French state labels, no enum names
    """
    daemon._set_sm1_state(SM1State.HEALTHY)

    info = _lines(caplog, "INFO")
    # Expected: exactly one generic line with French labels
    assert len(info) == 1
    assert "Connexion OK" in info[0] and "HEALTHY" not in info[0]


def test_same_state_is_not_logged(daemon, caplog):
    """Scenario: SM1 is set to the state it is already in.

    Expected result:
    - no INFO line
    """
    daemon._set_sm1_state(SM1State.INITIALIZING)

    # Expected: nothing logged for a no-op transition
    assert _lines(caplog, "INFO") == []


@pytest.mark.asyncio
async def test_first_ack_logs_connected_only(daemon, caplog):
    """Scenario: first ACK, INITIALIZING -> HEALTHY.

    Expected result:
    - exactly one INFO line: SM1_CONNECTED (no generic line)
    """
    await daemon._refresh_sm1_on_ack()

    # Expected: single dedicated line
    assert _lines(caplog, "INFO") == [SM1_CONNECTED]


@pytest.mark.asyncio
async def test_recovery_logs_single_info_line(daemon, caplog):
    """Scenario: ACK received while one timeout strike is pending.

    Expected result:
    - exactly one INFO line "rétablie" with the strike count (no generic line)
    """
    daemon._sm1_state = SM1State.DEGRADED
    daemon._strike_counter = 2

    await daemon._refresh_sm1_on_ack()

    info = _lines(caplog, "INFO")
    # Expected: one line only, naming the strike count
    assert len(info) == 1 and "rétablie" in info[0] and "2" in info[0]


@pytest.mark.asyncio
async def test_ack_without_prior_strike_logs_nothing(daemon, caplog):
    """Scenario: routine ACK while already healthy.

    Expected result:
    - no INFO line at all
    """
    daemon._sm1_state = SM1State.HEALTHY

    await daemon._refresh_sm1_on_ack()

    # Expected: silent at INFO
    assert _lines(caplog, "INFO") == []


@pytest.mark.asyncio
@pytest.mark.parametrize("strike, level", [(1, "WARNING"), (2, "WARNING"), (3, "ERROR")])
async def test_timeout_level_and_ring_buffer_follow_strike(daemon, caplog, strike, level):
    """Scenario: supervision timeout at strike 1, 2 and 3 (T3 fires at 3).

    Expected result:
    - WARNING for strikes 1-2, ERROR for strike 3, never INFO
    - the ring buffer entry has the same level
    """
    await daemon._log_sm1_supervision("timeout", _timeout_ctx(strike, strike == 3))

    # Expected: one line at the matching level, none at INFO
    assert len(_lines(caplog, level)) == 1
    assert _lines(caplog, "INFO") == []
    # Expected: ring buffer level equals logger level
    assert _ring_levels(daemon) == [level.lower()]


@pytest.mark.asyncio
async def test_strike_3_repeated_logs_error_once_then_warning(daemon, caplog):
    """Scenario: UDP supervision keeps timing out at strike 3 (cycles 3, 4, 5).

    Expected result:
    - one ERROR SM1_LOST, then WARNING SM1_STILL_ABSENT, ring buffer in step
    """
    await daemon._log_sm1_supervision("timeout", _timeout_ctx(3, True, SM1State.DEGRADED))
    await daemon._log_sm1_supervision("timeout", _timeout_ctx(3, False, SM1State.DEGRADED))
    await daemon._log_sm1_supervision("timeout", _timeout_ctx(3, False, SM1State.DEGRADED))

    # Expected: ERROR exactly once
    assert _lines(caplog, "ERROR") == [SM1_LOST]
    # Expected: later cycles are WARNING
    assert _lines(caplog, "WARNING") == [SM1_STILL_ABSENT, SM1_STILL_ABSENT]
    # Expected: ring buffer levels equal logger levels
    assert _ring_levels(daemon) == ["error", "warning", "warning"]


@pytest.mark.asyncio
async def test_transport_error_is_one_warning_no_error(daemon, caplog):
    """Scenario: supervision send raises a transport error at strike 1.

    Expected result:
    - one WARNING strike line mentioning "erreur réseau", cause in DEBUG, no ERROR
    """
    daemon._send_raw = AsyncMock(side_effect=SIATransportError("boom"))

    await daemon._send_supervision()

    warnings = _lines(caplog, "WARNING")
    # Expected: a single strike line with the network cause
    assert len(warnings) == 1 and "erreur réseau" in warnings[0] and "1/3" in warnings[0]
    # Expected: no ERROR line for a retried failure
    assert _lines(caplog, "ERROR") == []
    # Expected: technical cause kept in DEBUG
    assert any("cause=" in m and "boom" in m for m in _lines(caplog, "DEBUG"))


@pytest.mark.asyncio
async def test_supervision_frame_not_built_is_french_error_nothing_sent(daemon, caplog):
    """Scenario: the supervision frame cannot be built.

    Expected result:
    - one French ERROR "non construite", nothing sent, no retry
    """
    daemon._sia_builder.make_supervision_message = lambda **kw: (_ for _ in ()).throw(SIAProtocolError("bad"))
    daemon._send_raw = AsyncMock()

    await daemon._send_supervision()

    error = _lines(caplog, "ERROR")
    # Expected: French ERROR line carrying the cause
    assert len(error) == 1 and "Trame de supervision non construite" in error[0] and "bad" in error[0]
    # Expected: nothing sent
    daemon._send_raw.assert_not_called()


@pytest.mark.asyncio
async def test_supervision_ack_stays_debug(daemon, caplog):
    """Scenario: routine supervision ACK.

    Expected result:
    - DEBUG only: no INFO, WARNING or ERROR
    """
    ctx = {"seq": 1, "elapsed_ms": 50.0, "crc_format": "hex", "raw_hex": None, "prev_strike": 0}

    await daemon._log_sm1_supervision("ack", ctx)

    # Expected: nothing above DEBUG
    assert [r for r in caplog.records if r.levelno > logging.DEBUG] == []


@pytest.mark.asyncio
@pytest.mark.parametrize("event, level", [("duh", "error"), ("nak_bad", "warning")])
async def test_nak_duh_ring_buffer_level_matches_logger(daemon, caplog, event, level):
    """Scenario: DUH (refused frame) and unparseable NAK.

    Expected result:
    - DUH is ERROR and unparseable NAK is WARNING, in logger and ring buffer
    - texts say "télésurveillance", never "centrale"
    """
    ctx = {"seq": 1, "elapsed_ms": 50.0, "strike": 1, "raw_hex": "00", "csr_time": None}

    await daemon._log_sm1_supervision(event, ctx)

    lines = _lines(caplog, level.upper())
    # Expected: one line at the right level, ring buffer agrees
    assert len(lines) == 1 and _ring_levels(daemon) == [level]
    # Expected: terminology
    assert "télésurveillance" in lines[0] and "centrale" not in lines[0]


def test_tcp_drop_probe_and_reconnect_levels(daemon, caplog):
    """Scenario: TCP drop, failed probe, successful reconnect, abandon.

    Expected result:
    - drop and probe failures WARNING, reconnect INFO, abandon ERROR (French)
    """
    daemon._log_sm1_event("tcp_drop", prev_state="Connexion OK")
    daemon._log_sm1_event("tcp_probe_fail", attempt=1, max=3, error="refused")
    daemon._log_sm1_event("tcp_reconnected")
    daemon._log_sm1_event("no_network", n=3)

    # Expected: levels per the validated table
    assert len(_lines(caplog, "WARNING")) == 2
    assert len(_lines(caplog, "INFO")) == 1
    assert len(_lines(caplog, "ERROR")) == 1
    # Expected: ring buffer levels equal logger levels
    assert _ring_levels(daemon) == ["warning", "warning", "info", "error"]
