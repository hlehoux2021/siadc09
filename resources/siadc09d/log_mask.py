"""Masking of the SIA account number in daemon log lines.

The account (``#20881[...]`` in a frame, ``account=20881`` in a log line) identifies
the customer at the monitoring station. A DEBUG log is often pasted in a forum or sent
to support, so every daemon log line shows ``ACCOUNT_MASK`` instead. The real value
stays in the IPC payloads (the debug UI needs it) and is not touched here.
"""
import logging
import re
from typing import Final

ACCOUNT_MASK: Final[str] = "*******"  # fixed width: no digit, no length leak

# SIA frame: "#<account>[" opens the data block, "[#<account>|" repeats it inside it.
_ACCOUNT_IN_FRAME: Final[re.Pattern[bytes]] = re.compile(rb"#[0-9A-Za-z]+(?=[\[|])")
_MASK_BYTES: Final[bytes] = b"#" + ACCOUNT_MASK.encode("ascii")
FRAME_TEXT_ENCODING: Final[str] = "windows-1252"
INVALID_HEX_TEXT: Final[str] = "(hex invalide)"


def mask_frame_bytes(frame: bytes) -> bytes:
    """Return the frame with every account number replaced by the mask.

    Args:
        frame: Raw SIA frame as sent or received.

    Returns:
        The same bytes, ``#<account>`` replaced by ``#*******``.
    """
    return _ACCOUNT_IN_FRAME.sub(_MASK_BYTES, frame)


def mask_frame_text(frame: bytes) -> str:
    """Decode a frame for a log line, account masked.

    Args:
        frame: Raw SIA frame as sent or received.

    Returns:
        Printable text of the frame, ``#<account>`` replaced by ``#*******``.
    """
    return mask_frame_bytes(frame).decode(FRAME_TEXT_ENCODING, errors="replace")


def mask_frame_hex(raw_hex: str) -> str:
    """Hex dump of a frame for a log line, account masked.

    Args:
        raw_hex: Hex string of a raw frame (empty when nothing was received).

    Returns:
        The masked hex string, or ``INVALID_HEX_TEXT`` when ``raw_hex`` is not hex.
    """
    try:
        frame = bytes.fromhex(raw_hex)
    except ValueError:
        return INVALID_HEX_TEXT
    return mask_frame_bytes(frame).hex()


# The jeedomdaemon library logs every payload sent to Jeedom at DEBUG ("Try sending to jeedom").
# The payloads keep the real account (the debug UI needs it): only the log line is masked.
JEEDOMDAEMON_PAYLOAD_LOGGER: Final[str] = "jeedomdaemon.aio_connector"
_ACCOUNT_IN_PAYLOAD: Final[re.Pattern[str]] = re.compile(
    r"""(['"]account['"]:\s*['"])[^'"]*(['"])"""
)
_HEX_IN_PAYLOAD: Final[re.Pattern[str]] = re.compile(
    r"""(['"](?:request|response)_hex['"]:\s*['"])([0-9a-fA-F]*)(['"])"""
)


def mask_payload_text(text: str) -> str:
    """Mask the account in the text of a logged IPC payload.

    Args:
        text: Text of a payload, e.g. ``{'account': '20881', 'request_hex': '0a...'}``.

    Returns:
        The text with the ``account`` value and the account inside ``request_hex`` /
        ``response_hex`` replaced by the mask.
    """
    text = _ACCOUNT_IN_PAYLOAD.sub(rf"\g<1>{ACCOUNT_MASK}\g<2>", text)
    return _HEX_IN_PAYLOAD.sub(
        lambda m: f"{m.group(1)}{mask_frame_hex(m.group(2))}{m.group(3)}", text
    )


class AccountMaskFilter(logging.Filter):
    """Logging filter that masks the account in the records of the logger it is attached to."""

    def filter(self, record: logging.LogRecord) -> bool:
        """Rewrite the record message with the account masked.

        Args:
            record: Log record about to be emitted.

        Returns:
            Always True: the record is kept, only its text changes.
        """
        record.msg = mask_payload_text(record.getMessage())
        record.args = ()
        return True


def install_payload_log_mask() -> None:
    """Attach ``AccountMaskFilter`` to the jeedomdaemon payload logger (once)."""
    payload_logger = logging.getLogger(JEEDOMDAEMON_PAYLOAD_LOGGER)
    if not any(isinstance(f, AccountMaskFilter) for f in payload_logger.filters):
        payload_logger.addFilter(AccountMaskFilter())
