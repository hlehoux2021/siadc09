"""The SIA account number never appears in the daemon log lines (DEBUG included).

Rule under test (user decision, 2026-12-15): a log is often pasted in a forum or sent to
support, so every daemon log line shows a fixed mask instead of the account. IPC payloads
(debug UI) keep the real value.
"""
import logging
from unittest.mock import AsyncMock, patch

import pytest

from resources.siadc09d.daemon import SIADaemon, SM1State
from resources.siadc09d.log_mask import (
    ACCOUNT_MASK,
    INVALID_HEX_TEXT,
    mask_frame_bytes,
    mask_frame_hex,
    mask_frame_text,
)
from tests.conftest import make_daemon_preset

ACCOUNT = "20881"
FRAME = b'\n5F040022"SIA-DCS"0001L0#20881[#20881|0000]\r'


@pytest.fixture
def daemon(caplog):
    """SIADaemon with no network side effects; logs captured at DEBUG."""
    caplog.set_level(logging.DEBUG)
    with patch('sys.argv', ['test']):
        d = SIADaemon(preset=make_daemon_preset())
    d._send_callback = AsyncMock()
    d._account = ACCOUNT
    d._sm1_state = SM1State.HEALTHY
    return d


def test_mask_frame_bytes_replaces_both_account_occurrences():
    """Scenario: a frame carries the account twice (#acct[ and [#acct|).

    Expected result:
    - no occurrence of the account remains
    - both occurrences are replaced by the mask
    """
    masked = mask_frame_bytes(FRAME)

    # Expected: the account is gone
    assert ACCOUNT.encode() not in masked
    # Expected: two masked occurrences
    assert masked.count(b"#" + ACCOUNT_MASK.encode()) == 2


def test_mask_frame_text_keeps_the_rest_of_the_frame():
    """Scenario: a frame is decoded for a log line.

    Expected result:
    - token, sequence and checksum stay readable, only the account is masked
    """
    text = mask_frame_text(FRAME)

    # Expected: no account
    assert ACCOUNT not in text
    # Expected: the rest of the frame is intact
    assert '"SIA-DCS"0001L0#*******[#*******|0000]' in text


def test_mask_frame_text_alphanumeric_account():
    """Scenario: the account contains letters.

    Expected result:
    - it is masked like a numeric one
    """
    # Expected: letters masked too
    assert "AB12" not in mask_frame_text(b'"ACK"0001L0#AB12[]')


def test_mask_frame_hex_masks_the_account():
    """Scenario: a raw frame is logged as a hex dump.

    Expected result:
    - the account no longer appears in the hex, masked bytes are present
    """
    masked = mask_frame_hex(FRAME.hex())

    # Expected: ASCII hex of the account is gone
    assert ACCOUNT.encode().hex() not in masked
    # Expected: two masks in the decoded bytes
    assert bytes.fromhex(masked).count(b"*******") == 2


def test_mask_frame_hex_empty_and_invalid():
    """Scenario: empty or non-hex input.

    Expected result:
    - empty stays empty, invalid input gives the placeholder (never an exception)
    """
    # Expected: empty is passed through
    assert mask_frame_hex("") == ""
    # Expected: invalid hex gives the placeholder
    assert mask_frame_hex("zz") == INVALID_HEX_TEXT


def test_frame_without_account_is_unchanged():
    """Scenario: a frame with no '#account[' block.

    Expected result:
    - bytes are returned unchanged
    """
    frame = b'"NULL"0001L0[]'

    # Expected: unchanged
    assert mask_frame_bytes(frame) == frame


def test_jeedomdaemon_payload_line_does_not_contain_the_account(daemon, caplog):
    """Scenario: the library logs the payload it sends to Jeedom (message_trace).

    Expected result:
    - the account and its hex form are masked in the log line
    - the payload itself is not modified (the debug UI keeps the real account)
    """
    payload = {
        'type': 'message_trace',
        'dialog': {'account': ACCOUNT, 'request_hex': FRAME.hex(), 'response_hex': ''},
    }

    logging.getLogger("jeedomdaemon.aio_connector").debug('Try sending to jeedom: %s', payload)

    # Expected: no clear or hex account in the log
    assert ACCOUNT not in caplog.text and ACCOUNT.encode().hex() not in caplog.text
    # Expected: mask shown, other fields kept
    assert "'account': '*******'" in caplog.text and "message_trace" in caplog.text
    # Expected: the payload object is untouched
    assert payload['dialog']['account'] == ACCOUNT and payload['dialog']['request_hex'] == FRAME.hex()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "event, ctx",
    [
        ("ack", {"seq": 1, "elapsed_ms": 50.0, "crc_format": "hex", "raw_hex": None, "prev_strike": 0}),
        ("timeout", {"seq": 1, "elapsed_ms": 1000.0, "strike": 1,
                     "prev_state": SM1State.HEALTHY, "t3_just_fired": False}),
        ("nak_timestamp", {"seq": 1, "elapsed_ms": 50.0, "strike": 1,
                           "raw_hex": b'"NAK"0001L0#20881[]'.hex(), "csr_time": None}),
        ("nak_bad", {"seq": 1, "elapsed_ms": 50.0, "strike": 1,
                     "raw_hex": b'"NAK"0001L0#20881[]'.hex(), "csr_time": None}),
        ("duh", {"seq": 1, "elapsed_ms": 50.0, "strike": 1,
                 "raw_hex": b'"DUH"0001L0#20881[]'.hex(), "csr_time": None}),
    ],
)
async def test_supervision_log_lines_do_not_contain_the_account(daemon, caplog, event, ctx):
    """Scenario: each supervision event is logged (DEBUG detail line included).

    Expected result:
    - no log record contains the account, in clear or in hex
    - the DEBUG line shows the mask
    """
    await daemon._log_sm1_supervision(event, ctx)

    text = caplog.text
    # Expected: neither clear nor hex account in any record
    assert ACCOUNT not in text and ACCOUNT.encode().hex() not in text
    # Expected: the mask is shown instead
    assert f"account={ACCOUNT_MASK}" in text
