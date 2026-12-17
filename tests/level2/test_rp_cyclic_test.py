"""Story 17.3: RP cyclic test loop, frame, ACK handling and failure reporting.

Test level: Level 2 (async, mocked transport, no Jeedom required)
Reference: SIA DC-09-2021 § 5.5.1.5 (seq), § 5.6.1.2 (NAK re-send); ADR-08 / ADR-22
"""
import asyncio
import dataclasses
import re
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from resources.siadc09d.daemon import RP_RETRY_DELAY_S, SUPERVISION_NAK_RESENDS, SIADaemon, SM1State, SM2State
from resources.siadc09d.error_handler import ErrorCode
from resources.siadc09d.sia_protocol import parse_frame_header
from resources.siadc09d.sia_transport import SIATransportError
from tests.conftest import make_daemon_preset

_ACK = {"status": "ack", "raw_nak": None}
_RP_BODY = r'"SIA-DCS"(\d{4})L0#001234\[#001234\|Nri0/RP0000\]_\d\d:\d\d:\d\d,\d\d-\d\d-\d{4}'


def _make_daemon(**replace: object) -> SIADaemon:
    """Daemon with RP enabled and a mocked transport that ACKs."""
    preset = dataclasses.replace(make_daemon_preset(), rp_enabled=True, rp_interval_s=60.0, **replace)
    with patch("sys.argv", ["test"]):
        daemon = SIADaemon(preset=preset)
    daemon._notify = MagicMock()
    daemon._log_sm1_supervision = AsyncMock()
    daemon._log_sm2_event = AsyncMock()
    daemon._account = "001234"
    daemon._receiver_prefix = ""
    daemon._account_prefix = "L0"
    daemon.send_to_jeedom = AsyncMock()
    transport = MagicMock()
    transport.start = AsyncMock()
    transport.close = AsyncMock()
    transport.send_frame = AsyncMock(return_value=dict(_ACK))
    daemon._sia_transport = transport
    return daemon


def _sent(daemon: SIADaemon, n: int = -1) -> bytes:
    return daemon._sia_transport.send_frame.await_args_list[n].args[0]


@pytest.mark.asyncio
async def test_rp_clear_frame_golden_and_seq_from_tracker() -> None:
    """
    RP clear frame matches the golden template and draws its seq from the shared tracker.

    Expected result:
    - body is "SIA-DCS"<seq>L0#001234[#001234|Nri0/RP0000]_ts (area 0, zone 0000)
    - seq 0001 is consumed: the next event gets 0002
    """
    daemon = _make_daemon()
    await daemon._send_rp()
    body = _sent(daemon)[9:-1].decode()
    # Assert: golden RP body
    assert re.fullmatch(_RP_BODY, body)
    # Assert: seq 0001 consumed from the shared tracker
    assert re.match(_RP_BODY, body).group(1) == "0001"
    assert parse_frame_header(daemon._sia_builder.encode_message("001234", "BA"))[1] == "0002"


@pytest.mark.asyncio
async def test_rp_encrypted_frame_header() -> None:
    """
    With encryption on the RP leaves as *SIA-DCS.

    Expected result:
    - header ("*SIA-DCS", "0001")
    """
    daemon = _make_daemon(encryption_enabled=True)
    daemon._encryption_key = bytes.fromhex("0123456789ABCDEF0123456789ABCDEF")
    await daemon._send_rp()
    # Assert: encrypted SIA-DCS header, tracker seq
    assert parse_frame_header(_sent(daemon)) == ("*SIA-DCS", "0001")


@pytest.mark.asyncio
async def test_rp_ack_refreshes_sm1_without_touching_event_state() -> None:
    """
    An RP ACK refreshes SM1 and pushes supervision_state; event state is untouched.

    Expected result:
    - SM1 HEALTHY, strike counter 0, supervision_state pushed
    - SM2 state, event_label, sia code/zone unchanged; _sia_seq unchanged
    """
    daemon = _make_daemon()
    daemon._strike_counter = 2
    daemon._set_sm1_state(SM1State.DEGRADED)
    daemon._sm2_state = SM2State.CONFIRMED
    daemon._event_sia_code = "BA"
    daemon._event_zone = "Salon"
    seq_before = daemon._sia_seq
    await daemon._send_rp()
    # Assert: SM1 refreshed
    assert daemon._sm1_state == SM1State.HEALTHY
    assert daemon._strike_counter == 0
    pushes = [c.args[0] for c in daemon.send_to_jeedom.await_args_list]
    # Assert: supervision_state pushed, without event keys
    assert any("supervision_state" in p and "event_state" not in p for p in pushes)
    # Assert: user-facing event state untouched
    assert (daemon._sm2_state, daemon._event_sia_code, daemon._event_zone) == (SM2State.CONFIRMED, "BA", "Salon")
    assert daemon._sia_seq == seq_before


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("result", "expected"),
    [
        ({"status": "ack", "raw_nak": None}, "Test cyclique : Confirmé par la centrale"),
        ({"status": "timeout", "raw_nak": None}, "Test cyclique : Sans réponse de la centrale"),
    ],
)
async def test_rp_result_is_pushed_as_event_label(result: dict, expected: str) -> None:
    """
    The RP outcome appears in event_label while event_state stays untouched.

    Expected result:
    - the push carries event_label "Test cyclique : {état}"
    - no event_state key; SM2 state unchanged
    - a later full refresh keeps the RP label
    """
    daemon = _make_daemon()
    daemon._sia_transport.send_frame = AsyncMock(return_value=result)
    await daemon._send_rp()
    pushes = [c.args[0] for c in daemon.send_to_jeedom.await_args_list]
    # Assert: event_label pushed with the RP wording, no event_state
    assert any(p.get("event_label") == expected and "event_state" not in p for p in pushes)
    # Assert: SM2 untouched
    assert daemon._sm2_state == SM2State.IDLE
    daemon.send_to_jeedom.reset_mock()
    await daemon._update_info_commands()
    # Assert: full refresh keeps the RP label (event_state still excluded while SM2 is IDLE)
    full = daemon.send_to_jeedom.await_args_list[-1].args[0]
    assert full["event_label"] == expected and "event_state" not in full


@pytest.mark.asyncio
async def test_supervision_ack_does_not_repush_event_commands() -> None:
    """
    A supervision frame refreshes SM1 only; the SM2 event commands are not re-pushed.

    checkAndUpdateCmd() refreshes the collectDate even for an unchanged value, so
    re-pushing event_label would make the SM2 time follow every supervision frame.

    Expected result:
    - the push carries supervision_state and supervision_label
    - no event_state / event_label key, although SM2 is CONFIRMED and an RP label is set
    """
    daemon = _make_daemon()
    daemon._sm2_state = SM2State.CONFIRMED
    daemon._rp_event_label = "Test cyclique : Confirmé par la centrale"
    await daemon._send_supervision()
    pushes = [c.args[0] for c in daemon.send_to_jeedom.await_args_list]
    # Assert: SM1 pushed
    assert any("supervision_state" in p for p in pushes)
    # Assert: no event key re-pushed
    assert not any("event_state" in p or "event_label" in p for p in pushes)


@pytest.mark.asyncio
async def test_rp_does_not_overwrite_alarm_in_progress() -> None:
    """
    An RP result never replaces the label of an alarm still PENDING.

    Expected result:
    - RP while SM2 is PENDING leaves _rp_event_label unset
    - once the alarm is done, the next RP records its label
    """
    daemon = _make_daemon()
    daemon._sm2_state = SM2State.PENDING
    await daemon._send_rp()
    # Assert: no RP label while an alarm is in progress
    assert daemon._rp_event_label is None
    daemon._sm2_state = SM2State.CONFIRMED
    await daemon._send_rp()
    # Assert: RP label recorded once the alarm is done
    assert daemon._rp_event_label == "Test cyclique : Confirmé par la centrale"


@pytest.mark.asyncio
async def test_rp_timeout_is_one_attempt_and_one_sm1_strike() -> None:
    """
    No ACK: a single attempt and a supervision strike, like a missed supervision frame.

    Expected result:
    - exactly one frame sent and no backoff sleep (the next cycle is the retry)
    - strike counter 1, SM1 DEGRADED, one SUPERVISION_TIMEOUT notification
    - no EVENT_FAILED; SM2 stays IDLE and event_sia_code None
    """
    daemon = _make_daemon()
    daemon._sia_transport.send_frame = AsyncMock(return_value={"status": "timeout", "raw_nak": None})
    with patch("resources.siadc09d.daemon.asyncio.sleep", new=AsyncMock()) as sleep:
        await daemon._send_rp()
    # Assert: one attempt, no backoff
    assert daemon._sia_transport.send_frame.await_count == 1
    sleep.assert_not_called()
    # Assert: one strike, SM1 degraded
    assert daemon._strike_counter == 1
    assert daemon._sm1_state == SM1State.DEGRADED
    # Assert: T1 supervision timeout only, no EVENT_FAILED
    daemon._notify.assert_called_once()
    assert daemon._notify.call_args.args[0] == ErrorCode.SUPERVISION_TIMEOUT
    # Assert: user-facing event state untouched
    assert daemon._sm2_state == SM2State.IDLE
    assert daemon._event_sia_code is None


@pytest.mark.asyncio
@pytest.mark.parametrize("supervision_format", ["none", "sia-dcs"])
async def test_rp_three_missed_cycles_reach_t3_whatever_the_supervision_format(
    supervision_format: str,
) -> None:
    """
    Three missed RP cycles lose the CSR, including when RP is the only periodic frame (D-1b).

    Expected result:
    - strike counter 3 and one SUPERVISION_DISCONNECTED (T3) notification
    - SM1 DEGRADED on UDP (no TCP_RECONNECTING)
    """
    daemon = _make_daemon(supervision_format=supervision_format)
    daemon._sia_transport.send_frame = AsyncMock(return_value={"status": "timeout", "raw_nak": None})
    for _ in range(3):
        await daemon._send_rp()
    # Assert: strike cap reached
    assert daemon._strike_counter == 3
    # Assert: T3 fired exactly once
    codes = [c.args[0] for c in daemon._notify.call_args_list]
    assert codes.count(ErrorCode.SUPERVISION_DISCONNECTED) == 1
    # Assert: UDP stays DEGRADED
    assert daemon._sm1_state == SM1State.DEGRADED


@pytest.mark.asyncio
async def test_rp_tcp_drop_starts_reconnect_without_strike() -> None:
    """
    A TCP drop on an RP goes through the SM1 reconnect logic, not an RP retry.

    Expected result:
    - SM1 TCP_RECONNECTING, tcp_reconnect_loop tracked
    - no strike; a single frame sent
    """
    daemon = _make_daemon(supervision_format="none")
    daemon._sia_transport.send_frame = AsyncMock(return_value={"status": "tcp_drop", "raw_nak": None})
    daemon._tcp_reconnect_loop = AsyncMock()
    await daemon._send_rp()
    await asyncio.gather(*daemon._tasks)
    # Assert: reconnect started via SM1
    assert daemon._sm1_state == SM1State.TCP_RECONNECTING
    daemon._tcp_reconnect_loop.assert_awaited_once()
    # Assert: no strike, no RP retry
    assert daemon._strike_counter == 0
    assert daemon._sia_transport.send_frame.await_count == 1


@pytest.mark.asyncio
async def test_rp_transport_error_counts_as_timeout() -> None:
    """
    A transport exception on an RP is a missed frame, like for supervision.

    Expected result:
    - strike counter 1, one SUPERVISION_TIMEOUT notification
    """
    daemon = _make_daemon()
    daemon._sia_transport.send_frame = AsyncMock(side_effect=SIATransportError("boom"))
    await daemon._send_rp()
    # Assert: one strike
    assert daemon._strike_counter == 1
    # Assert: T1 notification
    assert daemon._notify.call_args.args[0] == ErrorCode.SUPERVISION_TIMEOUT


@pytest.mark.asyncio
async def test_rp_failures_notify_at_each_strike_below_the_cap() -> None:
    """
    A missed RP notifies at every strike below the cap, unlike supervision (strike 1 only).

    Expected result:
    - strikes 1 and 2: one SUPERVISION_TIMEOUT each, carrying rp_retry_delay_s
    - strike 3: SUPERVISION_DISCONNECTED (T3) only, no further T1
    """
    daemon = _make_daemon()
    daemon._sia_transport.send_frame = AsyncMock(return_value={"status": "timeout", "raw_nak": None})
    for _ in range(3):
        await daemon._send_rp()
    calls = daemon._notify.call_args_list
    t1 = [c.args for c in calls if c.args[0] == ErrorCode.SUPERVISION_TIMEOUT]
    # Assert: two T1, one per strike below the cap
    assert [ctx.strike_count for _, ctx in t1] == [1, 2]
    # Assert: both carry the RP retry delay
    assert all(ctx.rp_retry_delay_s == RP_RETRY_DELAY_S for _, ctx in t1)
    # Assert: T3 at strike 3
    assert [c.args[0] for c in calls].count(ErrorCode.SUPERVISION_DISCONNECTED) == 1


@pytest.mark.asyncio
async def test_rp_failure_after_a_supervision_failure_still_notifies() -> None:
    """
    Regression (2026-12-17 log): supervision strike 1 then RP strike 2 sent no message_center.

    Expected result:
    - supervision strike 1: T1 without retry delay
    - RP strike 2: a second T1 with the RP retry delay
    """
    daemon = _make_daemon()
    daemon._sia_transport.send_frame = AsyncMock(return_value={"status": "timeout", "raw_nak": None})
    await daemon._handle_supervision_timeout(5000.0, cause="transport_error")
    await daemon._send_rp()
    ctxs = [c.args[1] for c in daemon._notify.call_args_list]
    # Assert: two notifications, strikes 1 and 2
    assert [ctx.strike_count for ctx in ctxs] == [1, 2]
    # Assert: the first one is the supervision wording, the second the RP one
    assert ctxs[0].rp_retry_delay_s is None
    assert ctxs[1].rp_retry_delay_s == RP_RETRY_DELAY_S


@pytest.mark.asyncio
async def test_rp_loop_first_frame_before_sleep_then_period_after_exchange() -> None:
    """
    The first RP is enqueued before any sleep; the sleep starts only after the exchange ends.

    Expected result:
    - one enqueue and no sleep while the exchange is pending
    - after release: one sleep of rp_interval_s, then a second enqueue
    """
    daemon = _make_daemon()
    events: list[str] = []
    first = asyncio.Event()
    second = asyncio.Event()

    async def spy_enqueue() -> None:
        daemon._rp_exchange_done.clear()
        events.append("enqueue")
        (first if events.count("enqueue") == 1 else second).set()

    async def spy_sleep(delay: float) -> None:
        events.append(f"sleep:{delay}")

    daemon._enqueue_rp = spy_enqueue
    with patch("resources.siadc09d.daemon.asyncio.sleep", new=spy_sleep):
        task = asyncio.create_task(daemon._rp_loop())
        await asyncio.wait_for(first.wait(), timeout=2)
        # Assert: first frame enqueued, exchange pending, no sleep yet
        assert events == ["enqueue"]
        daemon._rp_exchange_done.set()
        await asyncio.wait_for(second.wait(), timeout=2)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    # Assert: sleep of the interval only after the release
    assert events == ["enqueue", "sleep:60.0", "enqueue"]


async def _rp_loop_sleep_after(daemon: SIADaemon) -> float:
    """Run _rp_loop through one exchange and return the first sleep delay."""
    delays: list[float] = []
    slept = asyncio.Event()

    async def spy_enqueue() -> None:
        daemon._rp_exchange_done.clear()
        if not delays:
            await daemon._send_rp()
            daemon._rp_exchange_done.set()

    async def spy_sleep(delay: float) -> None:
        delays.append(delay)
        slept.set()
        await asyncio.Event().wait()  # park until cancelled

    daemon._enqueue_rp = spy_enqueue
    with patch("resources.siadc09d.daemon.asyncio.sleep", new=spy_sleep):
        task = asyncio.create_task(daemon._rp_loop())
        await asyncio.wait_for(slept.wait(), timeout=2)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    return delays[0]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("outcome", "expected_delay"),
    [
        ({"status": "timeout", "raw_nak": None}, RP_RETRY_DELAY_S),
        ({"status": "tcp_drop", "raw_nak": None}, RP_RETRY_DELAY_S),
        (SIATransportError("boom"), RP_RETRY_DELAY_S),
        ({"status": "ack", "raw_nak": None}, 7200.0),
        ({"status": "duh", "raw_nak": None, "raw_response": b'\nA8080012"DUH"0001L0#4596[]\r'}, 7200.0),
        ({"status": "nak", "raw_nak": None}, 7200.0),
    ],
    ids=["timeout", "tcp_drop", "transport_error", "ack", "duh", "nak"],
)
async def test_rp_next_delay_depends_on_whether_the_csr_received_it(
    outcome: object, expected_delay: float
) -> None:
    """
    Short retry only when the CSR received nothing (rp_interval_s = 2 h).

    Expected result:
    - timeout, TCP drop and transport error: next RP after RP_RETRY_DELAY_S
    - ACK, DUH and NAK (after its re-sends): next RP after rp_interval_s
    """
    daemon = _make_daemon()
    daemon._preset = dataclasses.replace(daemon._preset, rp_interval_s=7200.0)
    daemon._tcp_reconnect_loop = AsyncMock()
    if isinstance(outcome, Exception):
        daemon._sia_transport.send_frame = AsyncMock(side_effect=outcome)
    else:
        daemon._sia_transport.send_frame = AsyncMock(return_value=outcome)
    # Assert: delay chosen from the outcome
    assert await _rp_loop_sleep_after(daemon) == expected_delay


@pytest.mark.asyncio
async def test_rp_connect_timeout_then_short_retry_then_normal_period() -> None:
    """
    The 2026-12-17 07:33 case with rp_interval_s = 2 h, through the real _rp_loop.

    Expected result:
    - connect timeout: one strike, next RP after RP_RETRY_DELAY_S (not 7200 s)
    - the retry is ACKed: strike counter 0, next RP after rp_interval_s
    """
    daemon = _make_daemon()
    daemon._preset = dataclasses.replace(daemon._preset, rp_interval_s=7200.0)
    daemon._sia_transport.send_frame = AsyncMock(
        side_effect=[SIATransportError("TCP connect timeout (5.0s)"), dict(_ACK)]
    )
    delays: list[float] = []
    strikes: list[int] = []
    done = asyncio.Event()

    async def run_exchange() -> None:
        await daemon._send_rp()
        daemon._rp_exchange_done.set()

    async def spy_enqueue() -> None:
        daemon._rp_exchange_done.clear()
        await run_exchange()

    async def spy_sleep(delay: float) -> None:
        delays.append(delay)
        strikes.append(daemon._strike_counter)
        if len(delays) == 2:
            done.set()
            await asyncio.Event().wait()  # park until cancelled

    daemon._enqueue_rp = spy_enqueue
    with patch("resources.siadc09d.daemon.asyncio.sleep", new=spy_sleep):
        task = asyncio.create_task(daemon._rp_loop())
        await asyncio.wait_for(done.wait(), timeout=2)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    # Assert: short delay after the miss, normal period after the ACK
    assert delays == [RP_RETRY_DELAY_S, 7200.0]
    # Assert: one strike after the miss, none after the ACK
    assert strikes == [1, 0]


@pytest.mark.asyncio
async def test_rp_retry_waits_in_queue_while_tcp_reconnecting_then_is_sent() -> None:
    """
    A retry RP queued during TCP_RECONNECTING is held by the consumer gate, then sent.

    Expected result:
    - _send_rp not called while SM1 is TCP_RECONNECTING
    - called once as soon as SM1 leaves TCP_RECONNECTING
    """
    daemon = _make_daemon()
    daemon._set_sm1_state(SM1State.TCP_RECONNECTING)
    sent = asyncio.Event()

    async def fake_send_rp() -> None:
        sent.set()

    daemon._send_rp = fake_send_rp
    await daemon._enqueue_rp()
    consumer = asyncio.create_task(daemon._queue_consumer())
    try:
        # Assert: held while the reconnect is in progress
        with pytest.raises(asyncio.TimeoutError):
            await asyncio.wait_for(sent.wait(), timeout=0.05)
        daemon._set_sm1_state(SM1State.INITIALIZING)
        # Assert: sent once the reconnect succeeded
        await asyncio.wait_for(sent.wait(), timeout=2)
    finally:
        consumer.cancel()
        await asyncio.gather(consumer, return_exceptions=True)


@pytest.mark.asyncio
async def test_rp_retry_flag_cleared_by_a_later_ack() -> None:
    """
    A timeout then an ACK: the short delay applies once, then the normal period returns.

    Expected result:
    - flag set after the timeout, cleared after the ACK
    """
    daemon = _make_daemon()
    daemon._sia_transport.send_frame = AsyncMock(return_value={"status": "timeout", "raw_nak": None})
    await daemon._send_rp()
    # Assert: retry pending after the miss
    assert daemon._rp_retry_pending is True
    daemon._sia_transport.send_frame = AsyncMock(return_value=dict(_ACK))
    await daemon._send_rp()
    # Assert: back to the normal period after the ACK
    assert daemon._rp_retry_pending is False


@pytest.mark.asyncio
async def test_rp_bad_key_does_not_schedule_a_short_retry() -> None:
    """
    An encryption-key error sends nothing and keeps the normal period.

    Expected result:
    - flag stays False after a previous miss
    """
    daemon = _make_daemon()
    daemon._rp_retry_pending = True
    daemon._encryption_config_error = MagicMock(return_value=True)
    daemon._enter_encryption_config_error = AsyncMock()
    await daemon._send_rp()
    # Assert: flag reset, nothing sent
    assert daemon._rp_retry_pending is False
    assert daemon._sia_transport.send_frame.await_count == 0


@pytest.mark.asyncio
async def test_rp_no_network_drop_releases_wait() -> None:
    """
    NO_NETWORK: the consumer drops the RP and still releases the loop's wait.

    Expected result:
    - no frame sent, _rp_exchange_done set, queue drained
    """
    daemon = _make_daemon()
    daemon._set_sm1_state(SM1State.NO_NETWORK)
    consumer = asyncio.create_task(daemon._queue_consumer())
    await daemon._enqueue_rp()
    await asyncio.wait_for(daemon._queue.join(), timeout=2)
    consumer.cancel()
    await asyncio.gather(consumer, return_exceptions=True)
    # Assert: dropped, wait released
    assert daemon._sia_transport.send_frame.await_count == 0
    assert daemon._rp_exchange_done.is_set()


@pytest.mark.asyncio
async def test_rp_off_starts_no_task() -> None:
    """
    rp_enabled False: no RP task and no RP frame.

    Expected result:
    - task names == {"queue_consumer", "supervision_loop"}
    """
    daemon = _make_daemon()
    daemon._preset = dataclasses.replace(daemon._preset, rp_enabled=False)
    with patch("resources.siadc09d.daemon.SIAUDPTransport") as mock_cls:
        mock_t = MagicMock()
        mock_t.start = AsyncMock()
        mock_t.close = AsyncMock()
        mock_t.send_frame = AsyncMock(return_value=dict(_ACK))
        mock_cls.return_value = mock_t
        await daemon.on_start()
    # Assert: no rp_loop
    assert {t.get_name() for t in daemon._tasks} == {"queue_consumer", "supervision_loop"}
    await daemon.on_stop()


@pytest.mark.asyncio
async def test_rp_bad_key_notifies_once_across_cycles() -> None:
    """
    Encryption on with an invalid key: two RP cycles give a single EVENT_FAILED.

    Expected result:
    - nothing is sent
    - exactly one EVENT_FAILED notification (last_error encryption_key)
    """
    daemon = _make_daemon(encryption_enabled=True)
    daemon._encryption_key = b""
    await daemon._send_rp()
    await daemon._send_rp()
    # Assert: nothing sent
    assert daemon._sia_transport.send_frame.await_count == 0
    # Assert: one notification only
    failed = [c for c in daemon._notify.call_args_list if c.args[0] == ErrorCode.EVENT_FAILED]
    assert len(failed) == 1
    assert failed[0].args[1].last_error == "encryption_key"


_NAK = {"status": "nak", "raw_nak": b""}


@pytest.mark.asyncio
async def test_rp_nak_then_ack_resends_with_same_wire_seq() -> None:
    """
    A NAK is answered by an immediate re-send on the same wire seq, then an ACK ends the cycle.

    Expected result (§ 5.6.1.2, § 5.5.1.5):
    - two frames sent, no sleep, same wire seq
    - no notification; SM1 refreshed by the ACK
    """
    daemon = _make_daemon()
    daemon._sia_transport.send_frame = AsyncMock(side_effect=[dict(_NAK), dict(_ACK)])
    daemon._refresh_sm1_on_ack = AsyncMock()
    with patch("resources.siadc09d.daemon.asyncio.sleep", new=AsyncMock()) as sleep:
        await daemon._send_rp()
    # Assert: NAK re-send, no backoff
    assert daemon._sia_transport.send_frame.await_count == 2
    sleep.assert_not_called()
    # Assert: same wire seq on both frames
    seqs = {parse_frame_header(c.args[0])[1] for c in daemon._sia_transport.send_frame.await_args_list}
    assert len(seqs) == 1
    # Assert: nothing reported, SM1 refreshed
    daemon._notify.assert_not_called()
    daemon._refresh_sm1_on_ack.assert_awaited_once()


@pytest.mark.asyncio
async def test_rp_nak_every_attempt_is_one_sm1_strike() -> None:
    """
    NAK on every re-send: one supervision strike, like a NAKed supervision frame.

    Expected result:
    - 1 + SUPERVISION_NAK_RESENDS frames sent (same re-send budget as supervision)
    - strike counter 1, SM1 DEGRADED
    - unparseable NAK -> one BAD_CSR_RESPONSE notification, no EVENT_FAILED
    """
    daemon = _make_daemon()
    daemon._sia_transport.send_frame = AsyncMock(return_value=dict(_NAK))
    await daemon._send_rp()
    # Assert: supervision re-send budget
    assert daemon._sia_transport.send_frame.await_count == SUPERVISION_NAK_RESENDS + 1
    # Assert: one strike
    assert daemon._strike_counter == 1
    assert daemon._sm1_state == SM1State.DEGRADED
    # Assert: a single BAD_CSR_RESPONSE
    daemon._notify.assert_called_once()
    assert daemon._notify.call_args.args[0] == ErrorCode.BAD_CSR_RESPONSE


@pytest.mark.asyncio
async def test_rp_ack_after_missed_cycles_resets_strikes() -> None:
    """
    An RP ACK after missed cycles restores SM1, as a supervision ACK would.

    Expected result:
    - two missed cycles -> strike 2; the next ACK -> strike 0, SM1 HEALTHY
    """
    daemon = _make_daemon()
    daemon._sia_transport.send_frame = AsyncMock(return_value={"status": "timeout", "raw_nak": None})
    await daemon._send_rp()
    await daemon._send_rp()
    # Assert: two strikes accumulated
    assert daemon._strike_counter == 2
    daemon._sia_transport.send_frame = AsyncMock(return_value=dict(_ACK))
    await daemon._send_rp()
    # Assert: recovered
    assert daemon._strike_counter == 0
    assert daemon._sm1_state == SM1State.HEALTHY


_DUH = {"status": "duh", "raw_nak": None, "raw_response": b'\nA8080012"DUH"0001L0#4596[]\r'}


@pytest.mark.asyncio
async def test_rp_duh_is_single_send_one_strike_refused_label() -> None:
    """
    A DUH to the RP (§ 5.5.3.3 / § 5.6.1.3) is never re-sent and costs one strike.

    Expected result:
    - exactly one frame sent
    - strike 1, T2 BAD_CSR_RESPONSE fired, log event 'duh'
    - event_label "Test cyclique : Refusé par la centrale"
    """
    daemon = _make_daemon()
    daemon._sia_transport.send_frame = AsyncMock(return_value=dict(_DUH))
    await daemon._send_rp()
    pushes = [c.args[0] for c in daemon.send_to_jeedom.await_args_list]
    # Assert: no re-send
    assert daemon._sia_transport.send_frame.await_count == 1
    # Assert: one strike
    assert daemon._strike_counter == 1
    # Assert: T2 notification
    assert [c.args[0] for c in daemon._notify.call_args_list] == [ErrorCode.BAD_CSR_RESPONSE]
    # Assert: dedicated log type, not "NAK non décodable"
    assert daemon._log_sm1_supervision.call_args.args[0] == "duh"
    # Assert: RP label says refused
    assert any(p.get("event_label") == "Test cyclique : Refusé par la centrale" for p in pushes)
