"""The video of a SIP call received with aiortc, over plain RTP and RTCP: ``VideoSource.AIORTC``.

It needs aiortc (the ``[video]`` extra), imported with this module:
:class:`~aiohikvision.sip.calls.CallServer` imports it only when a call's video is received with
it. PyAV's receiver is in ``sip.video_pyav``, without aiortc; the choices of a call's video
(:class:`VideoAnswer`, :class:`VideoSource`) are in ``sip.video_options``, and named here too.
"""

from __future__ import annotations

import asyncio
import secrets
from typing import TYPE_CHECKING

from aiortc.rtp import RtcpPacket

from aiohikvision.media.webcodecs import VideoChunk
from aiohikvision.rtp.feedback import full_intra_request, picture_loss
from aiohikvision.rtp.video import H264RtpReceiver, VideoItem
from aiohikvision.sip.video_options import VideoAnswer, VideoCallSession, VideoSource
from aiohikvision.sip.video_pyav import KEYFRAME_FIR_DELAY, _local_port

if TYPE_CHECKING:
    from collections.abc import Callable, Collection

__all__ = [
    "KEYFRAME_FIR_DELAY",
    "AiortcVideoCall",
    "VideoAnswer",
    "VideoCallSession",
    "VideoSource",
]


class _VideoRtpProtocol(asyncio.DatagramProtocol):
    """Filter incoming RTP by host and pass it to the H.264 receiver."""

    def __init__(self, sources: Collection[str], receiver: H264RtpReceiver) -> None:
        """Accept only the peer addresses from the call offer."""
        self._sources = frozenset(sources)
        self._receiver = receiver

    def datagram_received(self, data: bytes, addr: tuple[str, int]) -> None:
        """Pass an accepted peer packet to the receiver."""
        if addr[0] in self._sources:
            self._receiver.received(data)


class _VideoRtcpProtocol(asyncio.DatagramProtocol):
    """Consume RTCP on the local port while the session sends feedback."""

    def datagram_received(self, data: bytes, addr: tuple[str, int]) -> None:  # noqa: ARG002
        """Parse incoming compound RTCP packets; sender reports need no action here."""
        try:
            RtcpPacket.parse(data)
        except ValueError:
            return


class AiortcVideoCall:
    """Receive H.264 RTP and send PLI/FIR feedback on separate UDP ports."""

    def __init__(
        self,
        local_host: str,
        remote_rtp: tuple[str, int],
        remote_rtcp: tuple[str, int],
        sources: Collection[str],
        payload_type: int,
        on_video: Callable[[VideoItem], None],
    ) -> None:
        """Prepare a call's video sockets and its WebCodecs callback."""
        self.local_host = local_host
        self.remote_rtp = remote_rtp
        self.remote_rtcp = remote_rtcp
        self.sources = frozenset(sources)
        self.payload_type = payload_type
        self.on_video = on_video
        self._sender_ssrc = secrets.randbits(32)
        self._fir_sequence = 0
        self._rtp_transport: asyncio.DatagramTransport | None = None
        self._rtcp_transport: asyncio.DatagramTransport | None = None
        self._fir_handle: asyncio.TimerHandle | None = None
        self._closed = False
        self._receiver = H264RtpReceiver(payload_type, self._item, self._send_pli)

    @property
    def local_rtp_port(self) -> int:
        """The local RTP port advertised in the answer, or zero before start."""
        return _local_port(self._rtp_transport)

    @property
    def local_rtcp_port(self) -> int:
        """The local RTCP port advertised in the answer, or zero before start."""
        return _local_port(self._rtcp_transport)

    async def start(self) -> None:
        """Bind RTP and RTCP sockets before the SIP answer is sent."""
        loop = asyncio.get_running_loop()
        self._rtp_transport, _ = await loop.create_datagram_endpoint(
            lambda: _VideoRtpProtocol(self.sources, self._receiver),
            local_addr=(self.local_host, 0),
        )
        try:
            self._rtcp_transport, _ = await loop.create_datagram_endpoint(
                _VideoRtcpProtocol,
                local_addr=(self.local_host, 0),
            )
        except BaseException:
            self._rtp_transport.close()
            self._rtp_transport = None
            raise

    async def close(self) -> None:
        """Close both sockets and cancel pending FIR feedback."""
        self._closed = True
        self._cancel_fir()
        for transport in (self._rtp_transport, self._rtcp_transport):
            if transport is not None:
                transport.close()
        self._rtp_transport = self._rtcp_transport = None

    def request_keyframe(self) -> None:
        """Ask the peer for an IDR picture, using FIR if PLI has no quick response."""
        self._receiver.request_keyframe()

    def _item(self, item: VideoItem) -> None:
        """Hand a picture on; a key picture makes a pending FIR needless."""
        if isinstance(item, VideoChunk) and item.keyframe:
            self._cancel_fir()
        self.on_video(item)

    def _send_pli(self) -> None:
        """Ask the door for a key picture with a PLI, and with a FIR if none comes in time."""
        if self._closed or self._rtcp_transport is None or self._receiver.ssrc is None:
            return
        self._rtcp_transport.sendto(picture_loss(self._sender_ssrc, self._receiver.ssrc), self.remote_rtcp)
        self._cancel_fir()
        self._fir_handle = asyncio.get_running_loop().call_later(KEYFRAME_FIR_DELAY, self._send_fir)

    def _send_fir(self) -> None:
        """Ask the door for a key picture with a FIR, for a sender that ignored the PLI."""
        self._fir_handle = None
        if self._closed or self._rtcp_transport is None or self._receiver.ssrc is None:
            return
        request = full_intra_request(self._sender_ssrc, self._receiver.ssrc, self._fir_sequence)
        self._rtcp_transport.sendto(request, self.remote_rtcp)
        self._fir_sequence = (self._fir_sequence + 1) & 0xFF

    def _cancel_fir(self) -> None:
        if self._fir_handle is not None:
            self._fir_handle.cancel()
            self._fir_handle = None
