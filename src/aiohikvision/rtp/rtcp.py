"""RTCP a receiver sends: that it is there, and that it needs a key picture.

- A receiver report with no report block (RFC 3550, 6.4.2): the receiver is alive.
- Picture Loss Indication, PLI (RFC 4585, 6.3.1): pictures were lost, send a key picture.
- Full Intra Request, FIR (RFC 5104, 4.3.1): send a key picture, e.g. to a new decoder. Each new
  request has the next sequence number; a repeated one keeps its number.

RTCP and RTP may share a socket (RFC 5761): :func:`is_rtcp` tells them apart.
"""

from __future__ import annotations

import struct
from typing import Final

VERSION_BITS: Final = 0x80
"""Version 2, no padding, in the first byte."""
RECEIVER_REPORT: Final = 201
PAYLOAD_SPECIFIC_FEEDBACK: Final = 206
PLI_FORMAT: Final = 1
FIR_FORMAT: Final = 4
_RTCP_TYPES: Final = range(192, 224)
"""The second byte of RTCP packets: payload types 64 to 95 with the marker set (RFC 5761, 4)."""


def receiver_report(ssrc: int) -> bytes:
    """Return a receiver report of ``ssrc`` without report blocks."""
    return struct.pack("!BBHI", VERSION_BITS, RECEIVER_REPORT, 1, ssrc)


def picture_loss(sender_ssrc: int, media_ssrc: int) -> bytes:
    """Return a PLI from ``sender_ssrc`` to the sender of the video ``media_ssrc``."""
    return struct.pack(
        "!BBHII", VERSION_BITS | PLI_FORMAT, PAYLOAD_SPECIFIC_FEEDBACK, 2, sender_ssrc, media_ssrc
    )


def full_intra_request(sender_ssrc: int, media_ssrc: int, sequence: int) -> bytes:
    """Return a FIR from ``sender_ssrc`` to the sender of the video ``media_ssrc``.

    The media source of the common header is 0: the request names it in its entry.
    """
    return struct.pack(
        "!BBHIIIB3x",
        VERSION_BITS | FIR_FORMAT,
        PAYLOAD_SPECIFIC_FEEDBACK,
        4,
        sender_ssrc,
        0,
        media_ssrc,
        sequence & 0xFF,
    )


def is_rtcp(data: bytes) -> bool:
    """Return whether a datagram on a socket shared with RTP is RTCP."""
    return len(data) >= 8 and data[0] >> 6 == 2 and data[1] in _RTCP_TYPES  # noqa: PLR2004  # header, version 2
