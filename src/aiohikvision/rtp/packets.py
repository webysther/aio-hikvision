"""RTP packets as they arrive (RFC 3550): the header a receiver reads, and the payload.

Two implementations read them, chosen with :class:`RtpParser` (a strategy: a value an
application can offer as an option): the standard library by default, as the door's sound of a
call needs the fixed header only, or aiortc's parser, which ``[video]`` installs for the video of
a call and which brings PyAV and FFmpeg with it on import. Both give the same
:class:`RtpPacket`, and both read a datagram that is no RTP, or is cut short, as nothing.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from aiohikvision._extras import installed, require

if TYPE_CHECKING:
    from collections.abc import Callable

HEADER_BYTES: Final = 12
"""The fixed header: version, flags, payload type, sequence, timestamp, SSRC (RFC 3550 §5.1)."""
VERSION: Final = 2
"""The version of RTP (RFC 3550 §5.1), in the two high bits of the first byte."""
_VERSION_SHIFT: Final = 6
_PADDING: Final = 0x20
"""P: the payload ends with padding, its last byte the count of it, itself included."""
_EXTENSION: Final = 0x10
"""X: a header extension follows the contributing sources (RFC 3550 §5.3.1)."""
_CSRC_COUNT: Final = 0x0F
"""CC: how many contributing sources follow the fixed header, 4 bytes each."""
_WORD_BYTES: Final = 4
"""RTP counts the contributing sources and the extension's length in 32-bit words."""
_MARKER: Final = 0x80
_PAYLOAD_TYPE: Final = 0x7F
VIDEO_CLOCK_RATE: Final = 90_000
"""The RTP clock of video (RFC 6184 for H.264, RFC 7798 for H.265): 90 kHz."""


class RtpParser(StrEnum):
    """The implementation that reads the RTP packets of a call's sound.

    Its values are plain strings, so an application can store the choice (an option of its
    configuration) and give it back with ``RtpParser(value)``.
    """

    STDLIB = "stdlib"
    """The standard library: nothing to install beyond ``[rtp]`` (the default)."""
    AIORTC = "aiortc"
    """aiortc's parser: it needs ``[video]``, and imports PyAV with it."""

    @property
    def extra(self) -> str:
        """The extra that installs what this implementation needs."""
        return "video" if self is RtpParser.AIORTC else "rtp"

    @property
    def installed(self) -> bool:
        """Whether what this implementation needs is installed (found, not imported)."""
        return installed(self.extra)

    def load(self) -> ParseRtp:
        """Return the reader of RTP datagrams of this implementation.

        Raises :class:`~aiohikvision.errors.MissingExtra` when it is not installed: choosing it
        fails at once, not at the first packet of a call.
        """
        if self is RtpParser.STDLIB:
            return RtpPacket.parse
        require("video")
        # Imported here: aiortc imports PyAV, which the standard library's parser does without
        from aiortc.rtp import RtpPacket as AiortcRtpPacket  # noqa: PLC0415

        def parse_with_aiortc(data: bytes) -> RtpPacket | None:
            """Read a datagram with aiortc, as :meth:`RtpPacket.parse` reads it."""
            try:
                packet = AiortcRtpPacket.parse(data)
            except (ValueError, struct.error):
                return None
            return RtpPacket(
                packet.payload_type,
                packet.sequence_number,
                packet.timestamp,
                packet.ssrc,
                bool(packet.marker),
                packet.payload,
            )

        return parse_with_aiortc


@dataclass(frozen=True, slots=True)
class RtpPacket:
    """An RTP packet: what a receiver needs to put its payload in order."""

    payload_type: int
    """What the payload is, from 0 to 127: 0 is G.711 µ-law, 8 A-law, 96 and above as the SDP maps them."""
    sequence: int
    """The sequence number, from 0 to 65535: one more each packet, wrapping round."""
    timestamp: int
    """When the payload's first sample was taken, in units of the payload's clock (8000 a second
    for G.711, 90000 for video), from a random start and wrapping round at 2**32."""
    ssrc: int
    """The synchronization source: the number that tells one stream of the sender from another."""
    marker: bool
    """The marker bit: the first packet after a silence for sound, the last of a picture for video."""
    payload: bytes
    """What the packet carries, without its header, extension and padding."""

    @classmethod
    def parse(cls, data: bytes) -> RtpPacket | None:
        """Read a datagram; None when it is no RTP packet of version 2, or is cut short.

        The contributing sources, the header extension and the padding are skipped.
        """
        if len(data) < HEADER_BYTES or data[0] >> _VERSION_SHIFT != VERSION:
            return None
        first, second, sequence, timestamp, ssrc = struct.unpack_from("!BBHII", data)
        start = HEADER_BYTES + _WORD_BYTES * (first & _CSRC_COUNT)
        if first & _EXTENSION:
            if len(data) < start + _WORD_BYTES:
                return None
            (words,) = struct.unpack_from("!H", data, start + 2)
            start += _WORD_BYTES + _WORD_BYTES * words
        if len(data) < start:
            return None
        end = len(data)
        if first & _PADDING:
            padding = data[-1]
            if not padding or padding > end - start:
                return None
            end -= padding
        return cls(second & _PAYLOAD_TYPE, sequence, timestamp, ssrc, bool(second & _MARKER), data[start:end])


type ParseRtp = Callable[[bytes], RtpPacket | None]
"""Read a datagram as an RTP packet; None when it is no RTP packet of version 2, or is cut short."""
