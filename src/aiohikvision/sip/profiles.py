"""How a SIP peer wants its calls, from the behaviours of its device."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from aiohikvision.behaviours import PacketTime
from aiohikvision.rtp.packets import RtpParser
from aiohikvision.sip.video_options import VideoSource

if TYPE_CHECKING:
    from aiohikvision.behaviours import Behaviours


@dataclass(frozen=True, slots=True)
class SipPeerProfile:
    """How a SIP peer wants its calls.

    The sound in each RTP packet sent to it, and what reads the sound and the video it sends.
    """

    packet: PacketTime = PacketTime.MS_40
    """40 ms unless told otherwise: the peers that call a ``CallServer`` are door stations, and
    the one measured (a DS-KD8003) plays 20 ms packets slowly (DEVICES.md, Door stations: measured)."""
    rtp_parser: RtpParser | None = None
    """What reads the sound of this peer's calls; None: the server's (``CallServer.rtp_parser``).
    One that is not installed leaves its calls to the server's, with a warning."""
    video_source: VideoSource | None = None
    """What receives the video of this peer's calls; None: the server's
    (``CallServer.video_source``). One that is not installed leaves its calls without video."""

    @classmethod
    def of(cls, behaviours: Behaviours) -> SipPeerProfile:
        """Return the profile of a device, from how it behaves (``talk_packet``).

        A door station (``deviceType`` VIS) is 40 ms by a rule of the library; another device
        has the 20 ms of RFC 3551 unless a rule or an override says otherwise.
        """
        return cls(packet=behaviours.talk_packet)
