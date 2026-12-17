"""RTP packets of a peer, in order, for a listener: the door's sound of a call, or its video.

A door station sends 40 ms PCMU or PCMA packets through the whole call. They come in a
burst of about 200 ms at the start, then a packet every 33 ms (median) and up to 106 ms
late (DEVICES.md, Door stations: measured). RtpReceiver keeps the packets of the peer's addresses and of
the payload type of the call, and drops one that comes again or behind one already handed on.
It has no jitter buffer: the player has one. It is pure: the socket of the call feeds it.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING

from aiohikvision.rtp.packets import RtpPacket

if TYPE_CHECKING:
    from collections.abc import Callable, Collection

    from aiohikvision.rtp.packets import ParseRtp

HALF_SEQUENCE = 0x8000
"""A sequence this far ahead or more is behind instead: the 16-bit counter wraps (RFC 3550)."""


class Dropped(StrEnum):
    """Why a datagram on the socket of a call is not the peer's media."""

    NOT_RTP = "not_rtp"
    """Not an RTP packet of version 2, or one cut short."""
    FOREIGN = "foreign"
    """From an address that is not the peer's."""
    OTHER_PAYLOAD = "other_payload"
    """Another payload type: a key press (telephone-event), comfort noise."""
    LATE = "late"
    """Again, or behind a packet already handed on."""


@dataclass(slots=True)
class ReceiverStats:
    """What the peer sent: the packets handed on, and those dropped, by why."""

    packets: int = 0
    """The packets handed to the listener."""
    dropped: Counter[Dropped] = field(default_factory=Counter)
    """The datagrams dropped, counted by why."""


class RtpReceiver:
    """The RTP packets of one payload type from a peer, in order, handed to a listener."""

    def __init__(
        self,
        sources: Collection[str],
        payload_type: int,
        listener: Callable[[RtpPacket], None],
        *,
        parse: ParseRtp = RtpPacket.parse,
    ) -> None:
        """Hand on the packets of a payload type from the addresses of a peer.

        ``parse`` reads the datagrams: ``RtpParser.load()`` gives the one of an implementation
        (:class:`~aiohikvision.rtp.packets.RtpParser`), the standard library's by default.
        """
        self.payload_type = payload_type
        self._parse = parse
        self.stats = ReceiverStats()
        self._sources = frozenset(sources)
        self._listener = listener
        self._ssrc: int | None = None
        self._sequence = 0

    def received(self, data: bytes, addr: tuple[str, int]) -> None:
        """Take a datagram of the socket of the call."""
        packet = self._parse(data)
        if packet is None:
            self.stats.dropped[Dropped.NOT_RTP] += 1
            return
        if (dropped := self.judge(packet, addr[0])) is not None:
            self.stats.dropped[dropped] += 1
            return
        self._ssrc, self._sequence = packet.ssrc, packet.sequence
        self.stats.packets += 1
        self._listener(packet)

    def judge(self, packet: RtpPacket, host: str) -> Dropped | None:
        """Return why a packet from a host is not the peer's media, or None when it is."""
        if host not in self._sources:
            return Dropped.FOREIGN
        if packet.payload_type != self.payload_type:
            return Dropped.OTHER_PAYLOAD
        if packet.ssrc == self._ssrc:
            ahead = (packet.sequence - self._sequence) & 0xFFFF
            if ahead == 0 or ahead >= HALF_SEQUENCE:
                return Dropped.LATE
        return None
