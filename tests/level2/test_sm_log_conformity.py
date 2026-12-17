"""Conformity of SM1/SM2 user-facing log texts (logging-design.md, rule R1).

INFO/WARNING/ERROR lines are French and say "télésurveillance", never "centrale".
"""

import json
import logging
import re
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from resources.siadc09d.daemon import EventItem, SIADaemon, SM1State, SM2LogCtx, SM2State
from resources.siadc09d.messages import (
    SM2_CONFIRMED,
    SM2_EVENT_RECEIVED,
    SM2_FAILED,
    SM2_IDLE,
    SM2_RETRY,
)
from resources.siadc09d.sia_protocol import SIAProtocolError, SIATransportError
from tests.conftest import make_daemon_preset

# English words that must not appear in a user-facing line.
ENGLISH_MARKERS = re.compile(
    r"\b(failed|error|received|sending|sent|timeout|timed out|connection|refused|building|"
    r"successful|dropped|the|with|after|attempt|no usable)\b",
    re.IGNORECASE,
)
# French texts legitimately containing a word from the list above ("erreur réseau").
ALLOWED = ("erreur réseau",)


@pytest.fixture
def daemon(caplog):
    """SIADaemon with no network side effects; logs captured at DEBUG."""
    caplog.set_level(logging.DEBUG)
    with patch('sys.argv', ['test']):
        d = SIADaemon(preset=make_daemon_preset())
    d._send_callback = AsyncMock()
    d._account = '001234'
    return d


def _user_lines(caplog) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.levelno >= logging.INFO]


def _check(lines: list[str]) -> None:
    assert lines, "no user-facing line emitted"
    for line in lines:
        # Expected: terminology rule
        assert "centrale" not in line.lower(), line
        # Expected: no English marker (allowed French phrases removed first)
        text = line
        for ok in ALLOWED:
            text = text.replace(ok, "")
        assert not ENGLISH_MARKERS.search(text), line


@pytest.mark.asyncio
async def test_sm1_user_lines_are_french(daemon, caplog):
    """Scenario: every SM1 event key and timeout/NAK/DUH variant is emitted once.

    Expected result:
    - no "centrale" and no English marker in any INFO/WARNING/ERROR line
    """
    daemon._log_sm1_event("state_change", old="Connexion OK", new="Hors Réseau")
    for event, fields in {
        "starting": {}, "connected": {}, "recovered": {"prev_strike": 2}, "rp_confirmed": {},
        "supervision_disabled": {}, "nak_resend": {"attempt": 1, "max": 2},
        "nak_ts_too_far": {"nak_ts": "x"}, "nak_ts_missing": {},
        "encode_error": {"error": "x"}, "rp_encode_error": {"error": "x"},
        "tcp_drop": {"prev_state": "Connexion OK"},
        "tcp_probe_timeout": {"attempt": 1, "max": 3, "seconds": 5},
        "tcp_probe_fail": {"attempt": 1, "max": 3, "error": "x"},
        "tcp_reconnected": {}, "no_network": {"n": 3},
        "key_rejected": {"reason": "x"}, "key_invalid": {},
    }.items():
        daemon._log_sm1_event(event, **fields)
    for strike, t3, cause in [(1, False, None), (2, False, "transport_error"), (3, True, None),
                              (3, False, None), (1, False, "rp_transport_error")]:
        await daemon._log_sm1_supervision("timeout", {
            "seq": 1, "elapsed_ms": 1.0, "strike": strike,
            "prev_state": SM1State.INITIALIZING, "t3_just_fired": t3,
            **({"cause": cause} if cause else {}),
        })
    nak = {"seq": 1, "elapsed_ms": 1.0, "strike": 1, "raw_hex": "", "csr_time": None, "t3_just_fired": False}
    for event in ("nak_timestamp", "nak_bad", "duh"):
        await daemon._log_sm1_supervision(event, nak)

    _check(_user_lines(caplog))


@pytest.mark.asyncio
async def test_sm2_user_lines_are_french(daemon, caplog):
    """Scenario: every SM2 transition is emitted once.

    Expected result:
    - no "centrale" and no English marker in any INFO/WARNING/ERROR line
    """
    ctx = SM2LogCtx(zone="Salon", sia_code="BA", attempt=2, elapsed=0.1, state_change=True)
    for transition in ("event_received", "confirmed", "failed_timeout", "nak_retry", "failed_nak",
                       "failed_duh", "failed_no_network", "failed_config", "failed_max_retries"):
        await daemon._log_sm2_event(transition, ctx)
    await daemon._log_sm2_event("idle")
    await daemon._log_sm2_event("media_refused", detail="x")
    await daemon._log_sm2_event("encode_error", detail="x")

    _check(_user_lines(caplog))


# ===== SM2/RP log lines: sequence, counts, levels =====

def _lines(caplog, level: str) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.levelname == level]


def _ring_levels(d: SIADaemon) -> list[str]:
    # The ring buffer is newest first: reverse to chronological order.
    return [e["level"] for e in reversed(json.loads(d._ring_buffer.to_json()))]


def _sm2_ready(d: SIADaemon) -> SIADaemon:
    d._notify = MagicMock()
    d._update_info_commands = AsyncMock()
    d._receiver_prefix = ''
    d._account_prefix = 'L0'
    d._sm1_state = SM1State.HEALTHY
    return d


@pytest.mark.asyncio
async def test_alarm_received_then_confirmed_no_trace_for_received(daemon, caplog):
    """Scenario: BA alarm sent through _send_with_retry and ACKed.

    Expected result:
    - INFO SM2_EVENT_RECEIVED then INFO SM2_CONFIRMED, in that order
    - message_trace only for "confirmed", none for "event_received"
    """
    _sm2_ready(daemon)
    daemon._send_raw = AsyncMock(return_value={'status': 'ack', 'raw_response': b'ACK', 'raw_nak': None})

    await daemon._send_with_retry(EventItem(sia_code='BA', zone='Salon', timestamp='12:00:00,04-22-2026'))

    # Expected: received then confirmed, one line each
    assert _lines(caplog, "INFO") == [
        SM2_EVENT_RECEIVED.format(type='BA', zone='Salon'),
        SM2_CONFIRMED.format(type='BA', zone='Salon'),
    ]
    traces = [c.args[0]["dialog"]["transition"] for c in daemon._send_callback.call_args_list
              if c.args[0].get("type") == "message_trace"]
    # Expected: no message_trace for event_received (no frame sent yet)
    assert traces == ["confirmed"]


@pytest.mark.asyncio
async def test_failed_shows_real_attempts_and_retry_shows_configured_max(daemon, caplog):
    """Scenario: every attempt times out with max_retries=1 (default is 3).

    Expected result:
    - WARNING retry line "tentative 1/1" (configured max, not the default)
    - one ERROR SM2_FAILED with the real attempt count (2)
    """
    _sm2_ready(daemon)
    daemon._send_raw = AsyncMock(return_value={'status': 'timeout', 'raw_response': None, 'raw_nak': None})

    with patch('asyncio.sleep', new_callable=AsyncMock):
        await daemon._send_with_retry(
            EventItem(sia_code='BA', zone='Salon', timestamp='12:00:00,04-22-2026'), max_retries=1
        )

    # Expected: retry line shows the configured max
    assert _lines(caplog, "WARNING") == [SM2_RETRY.format(attempt=1, max=1)]
    # Expected: failure line shows the attempts really made
    assert _lines(caplog, "ERROR") == [SM2_FAILED.format(type='BA', max=2, zone='Salon')]


@pytest.mark.asyncio
async def test_sm2_idle_logged_at_start(daemon, caplog):
    """Scenario: the SM2 idle transition at daemon start.

    Expected result:
    - one INFO SM2_IDLE, ring buffer level info
    """
    await daemon._log_sm2_event("idle")

    # Expected: single INFO line
    assert _lines(caplog, "INFO") == [SM2_IDLE]
    # Expected: ring buffer level equals logger level
    assert _ring_levels(daemon) == ["info"]


@pytest.mark.asyncio
async def test_frame_not_built_logs_exactly_one_error(daemon, caplog):
    """Scenario: the alarm frame cannot be encoded (SIAProtocolError).

    Expected result:
    - exactly one ERROR line (encode error), no second "après N tentatives" line
    - nothing sent, SM2 FAILED, notification still sent
    """
    _sm2_ready(daemon)
    daemon._send_raw = AsyncMock()
    daemon._sia_builder.encode_message = MagicMock(side_effect=SIAProtocolError("bad"))

    state = await daemon._send_with_retry(EventItem(sia_code='BA', zone='Salon', timestamp=''))

    error = _lines(caplog, "ERROR")
    # Expected: one ERROR carrying the cause
    assert len(error) == 1 and "Trame d'alarme non construite" in error[0] and "bad" in error[0]
    # Expected: nothing sent, state failed, notified
    daemon._send_raw.assert_not_called()
    assert state == SM2State.FAILED
    daemon._notify.assert_called_once()


@pytest.mark.asyncio
async def test_rp_transport_error_is_one_network_warning(daemon, caplog):
    """Scenario: the RP send raises a transport error at strike 1.

    Expected result:
    - one WARNING strike line with the network wording, no ERROR
    """
    daemon._send_raw = AsyncMock(side_effect=SIATransportError("boom"))

    await daemon._send_rp()

    warnings = _lines(caplog, "WARNING")
    # Expected: one strike line with the network cause
    assert len(warnings) == 1 and "réseau" in warnings[0]
    # Expected: no ERROR for a retried transport error
    assert _lines(caplog, "ERROR") == []
    # Expected: the retry delay is the RP one, not "the next cycle"
    assert "nouvel essai dans 60 s" in warnings[0] and "prochain cycle" not in warnings[0]


@pytest.mark.asyncio
async def test_rp_silent_timeout_is_one_rp_warning(daemon, caplog):
    """Scenario: the CSR never answers an RP (status timeout, no transport error).

    Expected result:
    - one WARNING naming the cyclic test (not the supervision) and the 60 s retry
    """
    daemon._send_raw = AsyncMock(return_value={"status": "timeout", "raw_nak": None})

    await daemon._send_rp()

    warnings = _lines(caplog, "WARNING")
    # Expected: one RP strike line with the retry delay
    assert len(warnings) == 1
    assert "Échec du test cyclique (RP), essai 1/3" in warnings[0]
    assert "pas de réponse de la télésurveillance" in warnings[0]
    assert "nouvel essai dans 60 s" in warnings[0]
