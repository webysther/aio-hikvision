"""H.264 out of RTP (RFC 6184): the NAL units of each picture, put back together.

A camera sends each picture (an access unit) as RTP packets of one timestamp, the last one
marked. A packet carries one NAL unit, several small ones (STAP-A), or a piece of a big one
(FU-A), as packetization mode 1 does; Hikvision devices use these three. A lost packet spoils
its picture and every one that refers to it, so after a loss nothing is handed on until the
next key picture (IDR), which refers to none.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from aiohikvision.rtp.packets import RtpPacket

NON_IDR: Final = 1
"""A slice of a picture that refers to earlier ones."""
IDR: Final = 5
"""A slice of a key picture: a decoder can start there."""
SEI: Final = 6
SPS: Final = 7
"""The sequence parameter set: profile, level and size of the pictures."""
PPS: Final = 8
"""The picture parameter set."""
ACCESS_UNIT_DELIMITER: Final = 9
STAP_A: Final = 24
"""Several NAL units in one packet, each after its 16-bit size (RFC 6184 5.7.1)."""
FU_A: Final = 28
"""A piece of a NAL unit too big for one packet (RFC 6184 5.8)."""

MAX_UNIT_BYTES: Final = 4 * 1024 * 1024
"""The most a picture may weigh: a 4K key picture is well under it; more is a broken stream."""

_TYPE_MASK: Final = 0x1F
_NRI_MASK: Final = 0x60
_FU_START: Final = 0x80
_FU_END: Final = 0x40
_SEQUENCE_MASK: Final = 0xFFFF


def nal_type(nal: bytes) -> int:
    """Return the type of a NAL unit (the low five bits of its first byte)."""
    return nal[0] & _TYPE_MASK


@dataclass(frozen=True, slots=True)
class AccessUnit:
    """A picture: its NAL units, in order, and its RTP timestamp (90 kHz)."""

    timestamp: int
    nals: tuple[bytes, ...]

    @property
    def keyframe(self) -> bool:
        """Whether a decoder can start at this picture: it has a slice of a key picture."""
        return any(nal_type(nal) == IDR for nal in self.nals)

    @property
    def size(self) -> int:
        """Return the bytes of its NAL units."""
        return sum(len(nal) for nal in self.nals)

    def parameter_sets(self) -> tuple[bytes | None, bytes | None]:
        """Return the SPS and the PPS the picture carries, None for one it does not."""
        sps = next((nal for nal in self.nals if nal_type(nal) == SPS), None)
        pps = next((nal for nal in self.nals if nal_type(nal) == PPS), None)
        return sps, pps

    def avcc(self) -> bytes:
        """Return its NAL units, each after its 32-bit size: what a decoder given an avcC reads.

        The parameter sets and the delimiters are left out: they go in the decoder's
        configuration (``media.webcodecs.DecoderConfig``).
        """
        return b"".join(
            struct.pack("!I", len(nal)) + nal
            for nal in self.nals
            if nal_type(nal) not in {SPS, PPS, ACCESS_UNIT_DELIMITER}
        )


class H264Depacketizer:
    """Puts the pictures of an H.264 RTP stream back together, from its packets in order.

    Feed it each packet with :meth:`push`; it returns a picture when one is complete. A picture
    ends at its marked packet, or when a packet of the next timestamp comes first.
    """

    def __init__(self, *, max_unit_bytes: int = MAX_UNIT_BYTES) -> None:
        """Start waiting for a key picture."""
        self.max_unit_bytes = max_unit_bytes
        self.lost = 0
        """Pictures given up: spoiled by a lost packet, or past waiting for the next key picture."""
        self._nals: list[bytes] = []
        self._size = 0
        self._fragment: bytearray | None = None
        self._timestamp: int | None = None
        self._sequence: int | None = None
        self._spoiled = False
        self._waiting_key = True

    def push(self, packet: RtpPacket) -> AccessUnit | None:
        """Take the next packet; return the picture it completes, if any."""
        if self._timestamp is not None and packet.timestamp != self._timestamp:
            # The marked packet of the last picture was lost: it ends here, spoiled
            self._spoiled = True
            self._finish()
        if self._sequence is not None and packet.sequence != (self._sequence + 1) & _SEQUENCE_MASK:
            self._spoiled = True
        self._sequence = packet.sequence
        self._timestamp = packet.timestamp
        self._take(packet.payload)
        return self._finish() if packet.marker else None

    def _take(self, payload: bytes) -> None:
        if not payload:
            return
        kind = payload[0] & _TYPE_MASK
        if kind == STAP_A:
            self._take_aggregate(payload[1:])
        elif kind == FU_A:
            self._take_fragment(payload)
        elif 1 <= kind <= 23:  # noqa: PLR2004  # one NAL unit (RFC 6184 5.6)
            self._add(payload)
        else:
            # STAP-B, MTAP, FU-B: not of packetization mode 1
            self._spoiled = True

    def _take_aggregate(self, data: bytes) -> None:
        at = 0
        while at + 2 <= len(data):
            (size,) = struct.unpack_from("!H", data, at)
            at += 2
            if size == 0 or at + size > len(data):
                self._spoiled = True
                return
            self._add(data[at : at + size])
            at += size

    def _take_fragment(self, payload: bytes) -> None:
        if len(payload) < 2:  # noqa: PLR2004  # the indicator and the header
            self._spoiled = True
            return
        indicator, header = payload[0], payload[1]
        if header & _FU_START:
            # The first piece: the NAL header is rebuilt from the indicator and the FU header
            self._fragment = bytearray([(indicator & (0x80 | _NRI_MASK)) | (header & _TYPE_MASK)])
        elif self._fragment is None:
            # A piece whose start was lost
            self._spoiled = True
            return
        self._fragment += payload[2:]
        if len(self._fragment) > self.max_unit_bytes:
            self._fragment = None
            self._spoiled = True
            return
        if header & _FU_END:
            self._add(bytes(self._fragment))
            self._fragment = None

    def _add(self, nal: bytes) -> None:
        self._size += len(nal)
        if self._size > self.max_unit_bytes:
            self._spoiled = True
            return
        self._nals.append(nal)

    def _finish(self) -> AccessUnit | None:
        unit = AccessUnit(self._timestamp or 0, tuple(self._nals))
        spoiled = self._spoiled or self._fragment is not None or not unit.nals
        self._nals, self._size, self._fragment, self._timestamp = [], 0, None, None
        self._spoiled = False
        if spoiled:
            self.lost += 1
            self._waiting_key = True
            return None
        if self._waiting_key and not unit.keyframe:
            self.lost += 1
            return None
        self._waiting_key = False
        return unit
