"""How a SIP peer wants its calls, from the behaviours of its device."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from aiohikvision.behaviours import PacketTime

if TYPE_CHECKING:
    from aiohikvision.behaviours import Behaviours


@dataclass(frozen=True, slots=True)
class SipPeerProfile:
    """How a SIP peer wants its calls: today, the sound in each RTP packet sent to it."""

    packet: PacketTime = PacketTime.MS_20
    """20 ms (RFC 3551) unless its device plays those slowly, as a DS-KD8003 does."""

    @classmethod
    def of(cls, behaviours: Behaviours) -> SipPeerProfile:
        """Return the profile of a device, from how it behaves (``talk_packet``)."""
        return cls(packet=behaviours.talk_packet)
