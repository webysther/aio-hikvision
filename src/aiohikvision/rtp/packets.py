"""RTP packets as they arrive (RFC 3550): the header a receiver reads, and the payload."""

from __future__ import annotations

from dataclasses import dataclass

from aiortc.rtp import RtpPacket as AiortcRtpPacket

HEADER_BYTES = 12
"""The fixed header: version, flags, payload type, sequence, timestamp, SSRC."""


@dataclass(frozen=True, slots=True)
class RtpPacket:
    """An RTP packet: what a receiver needs to put its payload in order."""

    payload_type: int
    sequence: int
    timestamp: int
    ssrc: int
    marker: bool
    payload: bytes

    @classmethod
    def parse(cls, data: bytes) -> RtpPacket | None:
        """Read a datagram; None when it is no RTP packet of version 2.

        aiortc validates the RTP header, extensions and padding; malformed datagrams are ignored.
        """
        try:
            packet = AiortcRtpPacket.parse(data)
        except ValueError:
            return None
        return cls(
            packet.payload_type,
            packet.sequence_number,
            packet.timestamp,
            packet.ssrc,
            bool(packet.marker),
            packet.payload,
        )
