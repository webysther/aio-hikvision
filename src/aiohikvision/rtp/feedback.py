"""RTCP feedback to a video sender (RFC 4585, RFC 5104): ask it for a key picture.

Built with the standard library: the video of a call read with PyAV (``sip.video_pyav``) needs no
aiortc to ask for a key picture.
"""

from __future__ import annotations

import struct
from typing import Final

from aiohikvision.rtp.packets import VERSION

PAYLOAD_SPECIFIC_FEEDBACK: Final = 206
"""The RTCP packet type of payload-specific feedback (PSFB, RFC 4585 §6.1)."""
PICTURE_LOSS: Final = 1
"""PLI: the receiver lost pictures and needs a key picture (RFC 4585 §6.3.1)."""
FULL_INTRA_REQUEST: Final = 4
"""FIR: a key picture, now (RFC 5104 §4.3.1); for a sender that ignores PLI."""
_WORD_BYTES: Final = 4


def _feedback(kind: int, sender_ssrc: int, media_ssrc: int, fci: bytes = b"") -> bytes:
    """Return a payload-specific feedback packet of ``kind`` (RFC 4585 §6.1).

    Its length counts the 32-bit words after the first, as every RTCP length does.
    """
    payload = struct.pack("!II", sender_ssrc, media_ssrc) + fci
    first = VERSION << 6 | kind
    return struct.pack("!BBH", first, PAYLOAD_SPECIFIC_FEEDBACK, len(payload) // _WORD_BYTES) + payload


def picture_loss(sender_ssrc: int, media_ssrc: int) -> bytes:
    """Return a Picture Loss Indication about the source ``media_ssrc``."""
    return _feedback(PICTURE_LOSS, sender_ssrc, media_ssrc)


def full_intra_request(sender_ssrc: int, media_ssrc: int, sequence: int) -> bytes:
    """Return a Full Intra Request for ``media_ssrc``, the ``sequence``-th one (it wraps at 256).

    The source goes in the request's entry: the media source of the header is 0 (RFC 5104).
    """
    entry = struct.pack("!IB3x", media_ssrc, sequence & 0xFF)
    return _feedback(FULL_INTRA_REQUEST, sender_ssrc, 0, entry)
