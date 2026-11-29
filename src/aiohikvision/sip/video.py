"""Video received during a SIP call over plain RTP and RTCP."""

from __future__ import annotations

import asyncio
import logging
import secrets
import socket
import struct
import tempfile
import threading
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING, Final, Protocol

import av
from aiortc.jitterbuffer import JitterFrame
from aiortc.rtp import RTCP_PSFB_FIR, RTCP_PSFB_PLI, RtcpPacket, RtcpPsfbPacket
from aiortc.rtp import RtpPacket as AiortcRtpPacket

from aiohikvision.media.webcodecs import VideoChunk
from aiohikvision.rtp.video import VIDEO_CLOCK_RATE, H264RtpReceiver, VideoFrameAssembler, VideoItem

if TYPE_CHECKING:
    from collections.abc import Callable, Collection

_LOGGER = logging.getLogger(__name__)
KEYFRAME_FIR_DELAY: Final = 0.5
"""Wait briefly for a PLI response before falling back to FIR."""
PYAV_READ_TIMEOUT: Final = 10.0
"""Bound the FFmpeg read so its daemon thread can stop after a quiet call."""
MAX_UDP_PORT: Final = 0xFFFF


class VideoAnswer(StrEnum):
    """Whether a SIP call answer receives the door's video."""

    NONE = "none"
    RECEIVE = "receive"


class VideoSource(StrEnum):
    """The implementation that receives video from a SIP call."""

    AIORTC = "aiortc"
    PYAV = "pyav"


class VideoCallSession(Protocol):
    """The media lifecycle shared by the call's selectable video sources."""

    @property
    def local_rtp_port(self) -> int:
        """The port to advertise for incoming RTP."""

    @property
    def local_rtcp_port(self) -> int:
        """The port to advertise for RTCP feedback."""

    async def start(self) -> None:
        """Open the media source before accepting the SIP call."""

    async def close(self) -> None:
        """Stop the source and release its sockets."""

    def request_keyframe(self) -> None:
        """Request a new IDR picture from the peer."""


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


class _RelayProtocol(asyncio.DatagramProtocol):
    """Forward valid peer RTP or RTCP datagrams to a local FFmpeg SDP input."""

    def __init__(
        self,
        sources: Collection[str],
        target: tuple[str, int],
        *,
        payload_type: int | None = None,
        on_ssrc: Callable[[int], None] | None = None,
    ) -> None:
        """Accept only known peer hosts and, for RTP, the negotiated payload type."""
        self._sources = frozenset(sources)
        self._target = target
        self._payload_type = payload_type
        self._on_ssrc = on_ssrc
        self._transport: asyncio.DatagramTransport | None = None

    def connection_made(self, transport: asyncio.BaseTransport) -> None:
        """Keep the relay socket that sends packets to FFmpeg."""
        if isinstance(transport, asyncio.DatagramTransport):
            self._transport = transport

    def datagram_received(self, data: bytes, addr: tuple[str, int]) -> None:
        """Filter the source and forward the datagram to the local SDP listener."""
        if addr[0] not in self._sources:
            return
        if self._payload_type is not None:
            try:
                packet = AiortcRtpPacket.parse(data)
            except ValueError:
                return
            if packet.payload_type != self._payload_type:
                return
            if self._on_ssrc is not None:
                self._on_ssrc(packet.ssrc)
        if self._transport is not None:
            self._transport.sendto(data, self._target)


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
        if isinstance(item, VideoChunk) and item.keyframe:
            self._cancel_fir()
        self.on_video(item)

    def _send_pli(self) -> None:
        if self._closed or self._rtcp_transport is None or self._receiver.ssrc is None:
            return
        packet = RtcpPsfbPacket(
            fmt=RTCP_PSFB_PLI,
            ssrc=self._sender_ssrc,
            media_ssrc=self._receiver.ssrc,
        )
        self._rtcp_transport.sendto(bytes(packet), self.remote_rtcp)
        self._cancel_fir()
        self._fir_handle = asyncio.get_running_loop().call_later(KEYFRAME_FIR_DELAY, self._send_fir)

    def _send_fir(self) -> None:
        self._fir_handle = None
        if self._closed or self._rtcp_transport is None or self._receiver.ssrc is None:
            return
        fci = struct.pack("!IB3x", self._receiver.ssrc, self._fir_sequence)
        packet = RtcpPsfbPacket(
            fmt=RTCP_PSFB_FIR,
            ssrc=self._sender_ssrc,
            media_ssrc=0,
            fci=fci,
        )
        self._rtcp_transport.sendto(bytes(packet), self.remote_rtcp)
        self._fir_sequence = (self._fir_sequence + 1) & 0xFF

    def _cancel_fir(self) -> None:
        if self._fir_handle is not None:
            self._fir_handle.cancel()
            self._fir_handle = None


class PyAvVideoCall:
    """Receive H.264 RTP through FFmpeg's SDP demuxer and expose WebCodecs items."""

    def __init__(
        self,
        local_host: str,
        remote_rtp: tuple[str, int],
        remote_rtcp: tuple[str, int],
        sources: Collection[str],
        payload_type: int,
        fmtp: str,
        on_video: Callable[[VideoItem], None],
    ) -> None:
        """Prepare filtered local RTP/RTCP relays and the incoming H.264 description."""
        self.local_host = local_host
        self.remote_rtp = remote_rtp
        self.remote_rtcp = remote_rtcp
        self.sources = frozenset(sources)
        self.payload_type = payload_type
        self.fmtp = fmtp
        self.on_video = on_video
        self._sender_ssrc = secrets.randbits(32)
        self._remote_ssrc: int | None = None
        self._fir_sequence = 0
        self._rtp_transport: asyncio.DatagramTransport | None = None
        self._rtcp_transport: asyncio.DatagramTransport | None = None
        self._fir_handle: asyncio.TimerHandle | None = None
        self._closed = False
        self._stop = threading.Event()
        self._temporary: tempfile.TemporaryDirectory[str] | None = None
        self._reader: threading.Thread | None = None
        self._assembler = VideoFrameAssembler()
        self._first_timestamp: int | None = None
        self._last_timestamp = 0
        self._internal_rtcp_port = 0

    @property
    def local_rtp_port(self) -> int:
        """The relay RTP port advertised in the answer, or zero before start."""
        return _local_port(self._rtp_transport)

    @property
    def local_rtcp_port(self) -> int:
        """The relay RTCP port advertised in the answer, or zero before start."""
        return _local_port(self._rtcp_transport)

    async def start(self) -> None:
        """Open the filtered relays and start FFmpeg before the SIP answer is sent."""
        internal_rtp_port, self._internal_rtcp_port = _free_udp_pair()
        self._temporary = tempfile.TemporaryDirectory(prefix="aiohikvision-sip-")
        sdp_path = Path(self._temporary.name) / "video.sdp"
        sdp_path.write_text(self._sdp(internal_rtp_port), encoding="ascii")
        loop = asyncio.get_running_loop()
        try:
            self._rtp_transport, _ = await loop.create_datagram_endpoint(
                lambda: _RelayProtocol(
                    self.sources,
                    ("127.0.0.1", internal_rtp_port),
                    payload_type=self.payload_type,
                    on_ssrc=self._remember_ssrc,
                ),
                local_addr=(self.local_host, 0),
            )
            self._rtcp_transport, _ = await loop.create_datagram_endpoint(
                lambda: _RelayProtocol(self.sources, ("127.0.0.1", self._internal_rtcp_port)),
                local_addr=(self.local_host, 0),
            )
            ready: asyncio.Future[None] = loop.create_future()
            self._reader = threading.Thread(
                target=self._read,
                args=(sdp_path, ready, loop),
                name="aiohikvision SIP video",
                daemon=True,
            )
            self._reader.start()
            ready.add_done_callback(_report_pyav_start)
        except BaseException:
            await self.close()
            raise

    async def close(self) -> None:
        """Stop FFmpeg and close the filtered RTP/RTCP relays."""
        self._closed = True
        self._stop.set()
        self._cancel_fir()
        for transport in (self._rtp_transport, self._rtcp_transport):
            if transport is not None:
                transport.close()
        self._rtp_transport = self._rtcp_transport = None
        if self._reader is None and self._temporary is not None:
            self._temporary.cleanup()
            self._temporary = None

    def request_keyframe(self) -> None:
        """Ask the peer for an IDR picture, using FIR if PLI has no quick response."""
        self._send_pli()

    def _read(self, sdp_path: Path, ready: asyncio.Future[None], loop: asyncio.AbstractEventLoop) -> None:
        """Read FFmpeg packets in a daemon thread; delivery returns to the event loop."""
        try:
            with av.open(
                str(sdp_path),
                format="sdp",
                options={
                    "protocol_whitelist": "file,udp,rtp",
                    "analyzeduration": "0",
                    "probesize": "32",
                },
                timeout=(PYAV_READ_TIMEOUT, PYAV_READ_TIMEOUT),
            ) as container:
                video = next(iter(container.streams.video), None)
                if video is None:
                    error = RuntimeError("No H.264 stream in SIP video SDP")
                    loop.call_soon_threadsafe(_settle_ready, ready, error)
                    return
                loop.call_soon_threadsafe(_settle_ready, ready, None)
                for packet in container.demux(video):
                    if self._stop.is_set():
                        break
                    if packet.size:
                        when = packet.pts if packet.pts is not None else packet.dts
                        if when is not None and packet.time_base is not None:
                            timestamp = int(when * packet.time_base * VIDEO_CLOCK_RATE) & 0xFFFFFFFF
                            self._last_timestamp = timestamp
                        else:
                            timestamp = self._last_timestamp
                        loop.call_soon_threadsafe(self._frame, bytes(packet), timestamp)
        except BaseException as err:  # noqa: BLE001  # reported to the call server without blocking it
            if ready.done():
                _LOGGER.debug("SIP video demuxer stopped: %s", err)
            else:
                loop.call_soon_threadsafe(_settle_ready, ready, err)
        finally:
            if self._temporary is not None:
                self._temporary.cleanup()
                self._temporary = None
            self._reader = None

    def _frame(self, data: bytes, timestamp: int) -> None:
        """Turn an FFmpeg access unit into decoder and picture items."""
        for item in self._assembler.push(JitterFrame(data, timestamp)):
            if isinstance(item, VideoChunk) and item.keyframe:
                self._cancel_fir()
            self.on_video(item)

    def _remember_ssrc(self, ssrc: int) -> None:
        self._remote_ssrc = ssrc

    def _send_pli(self) -> None:
        if self._closed or self._rtcp_transport is None or self._remote_ssrc is None:
            return
        packet = RtcpPsfbPacket(
            fmt=RTCP_PSFB_PLI,
            ssrc=self._sender_ssrc,
            media_ssrc=self._remote_ssrc,
        )
        self._rtcp_transport.sendto(bytes(packet), self.remote_rtcp)
        self._cancel_fir()
        self._fir_handle = asyncio.get_running_loop().call_later(KEYFRAME_FIR_DELAY, self._send_fir)

    def _send_fir(self) -> None:
        self._fir_handle = None
        if self._closed or self._rtcp_transport is None or self._remote_ssrc is None:
            return
        fci = struct.pack("!IB3x", self._remote_ssrc, self._fir_sequence)
        packet = RtcpPsfbPacket(
            fmt=RTCP_PSFB_FIR,
            ssrc=self._sender_ssrc,
            media_ssrc=0,
            fci=fci,
        )
        self._rtcp_transport.sendto(bytes(packet), self.remote_rtcp)
        self._fir_sequence = (self._fir_sequence + 1) & 0xFF

    def _cancel_fir(self) -> None:
        if self._fir_handle is not None:
            self._fir_handle.cancel()
            self._fir_handle = None

    def _sdp(self, rtp_port: int) -> str:
        return (
            "v=0\n"
            "o=- 0 0 IN IP4 127.0.0.1\n"
            "s=Hikvision SIP video\n"
            "c=IN IP4 127.0.0.1\n"
            "t=0 0\n"
            f"m=video {rtp_port} RTP/AVP {self.payload_type}\n"
            f"a=rtpmap:{self.payload_type} H264/90000\n"
            f"a=fmtp:{self.payload_type} {self.fmtp}\n"
            f"a=rtcp:{self._internal_rtcp_port}\n"
            "a=recvonly\n"
        )


def _free_udp_pair() -> tuple[int, int]:
    """Find an available loopback RTP/RTCP pair for FFmpeg's SDP input."""
    for _ in range(32):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as rtp_socket:
            rtp_socket.bind(("127.0.0.1", 0))
            rtp_port = int(rtp_socket.getsockname()[1])
        if rtp_port == MAX_UDP_PORT:
            continue
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as rtcp_socket:
                rtcp_socket.bind(("127.0.0.1", rtp_port + 1))
        except OSError:
            continue
        return rtp_port, rtp_port + 1
    message = "No free RTP/RTCP port pair"
    raise OSError(message)


def _local_port(transport: asyncio.DatagramTransport | None) -> int:
    """Return a bound UDP port or zero before the socket opens."""
    if transport is None:
        return 0
    return int(transport.get_extra_info("sockname")[1])


def _settle_ready(future: asyncio.Future[None], error: BaseException | None) -> None:
    """Settle the startup future from FFmpeg's thread once."""
    if future.done():
        return
    if error is None:
        future.set_result(None)
    else:
        future.set_exception(error)


def _report_pyav_start(future: asyncio.Future[None]) -> None:
    """Retrieve a background startup failure so asyncio does not leave it unobserved."""
    if future.cancelled():
        return
    error = future.exception()
    if error is not None:
        _LOGGER.warning("Could not start SIP video demuxer: %s", error)
