"""The SIP-video sessions (aiortc, and PyAV) use local RTP and RTCP sockets."""

from __future__ import annotations

import asyncio
import logging
import struct
import tempfile
import threading
from fractions import Fraction
from pathlib import Path
from typing import TYPE_CHECKING, Self, cast
from unittest.mock import AsyncMock

import pytest
from aiortc.rtp import RTCP_PSFB_FIR, RTCP_PSFB_PLI, RtcpPacket, RtcpPsfbPacket

from aiohikvision.media.webcodecs import DecoderConfig, VideoChunk
from aiohikvision.sip.video import AiortcVideoCall, _VideoRtcpProtocol, _VideoRtpProtocol
from aiohikvision.sip.video_pyav import (
    PyAvVideoCall,
    _free_udp_pair,
    _RelayProtocol,
    _report_pyav_start,
    _settle_ready,
)

if TYPE_CHECKING:
    from types import TracebackType


class _RtcpCollector(asyncio.DatagramProtocol):
    def __init__(self) -> None:
        self.packets: list[object] = []
        self.arrived = asyncio.Event()

    def datagram_received(self, data: bytes, addr: tuple[str, int]) -> None:  # noqa: ARG002
        self.packets.extend(RtcpPacket.parse(data))
        self.arrived.set()


class _RtpSender(asyncio.DatagramProtocol):
    def __init__(self) -> None:
        self.transport: asyncio.DatagramTransport | None = None

    def connection_made(self, transport: asyncio.BaseTransport) -> None:
        assert isinstance(transport, asyncio.DatagramTransport)
        self.transport = transport

    def send(self, address: tuple[str, int], data: bytes) -> None:
        transport = self.transport
        assert isinstance(transport, asyncio.DatagramTransport)
        transport.sendto(data, address)


class _DatagramCapture(asyncio.DatagramTransport):
    def __init__(self) -> None:
        self.sent: list[tuple[bytes, tuple[str, int]]] = []

    def sendto(self, data: bytes | bytearray | memoryview[int], addr: object = None) -> None:
        assert isinstance(addr, tuple)
        self.sent.append((bytes(data), cast("tuple[str, int]", addr)))


class _BusyPortSocket:
    def __init__(self) -> None:
        self.port = 0

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_args: object) -> None:
        return None

    def bind(self, address: tuple[str, int]) -> None:
        if address[1] == 0:
            self.port = 40_000
            return
        error = OSError("port unavailable")
        raise error

    def getsockname(self) -> tuple[str, int]:
        return "127.0.0.1", self.port


class _MaxPortSocket(_BusyPortSocket):
    def bind(self, _address: tuple[str, int]) -> None:
        self.port = 0xFFFF


class _FakePacket:
    def __init__(
        self,
        data: bytes,
        *,
        pts: int | None = None,
        dts: int | None = None,
        time_base: Fraction | None = None,
        size: int | None = None,
    ) -> None:
        self.data = data
        self.pts = pts
        self.dts = dts
        self.time_base = time_base
        self.size = len(data) if size is None else size

    def __bytes__(self) -> bytes:
        return self.data


class _FakeStreams:
    def __init__(self, has_video: bool) -> None:
        self.video = [object()] if has_video else []


class _FakeContainer:
    def __init__(
        self,
        packets: list[_FakePacket],
        *,
        has_video: bool = True,
        demux_error: BaseException | None = None,
        demux_started: threading.Event | None = None,
        demux_release: threading.Event | None = None,
    ) -> None:
        self.streams = _FakeStreams(has_video)
        self.packets = packets
        self.demux_error = demux_error
        self.demux_started = demux_started
        self.demux_release = demux_release

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        _exc_type: type[BaseException] | None,
        _exc: BaseException | None,
        _traceback: TracebackType | None,
    ) -> None:
        return None

    def demux(self, *_streams: object) -> list[_FakePacket]:
        if self.demux_started is not None:
            self.demux_started.set()
        if self.demux_release is not None:
            self.demux_release.wait()
        if self.demux_error is not None:
            raise self.demux_error
        return self.packets


def rtp_datagram(
    sequence: int,
    payload: bytes,
    *,
    payload_type: int = 96,
    timestamp: int = 0,
    ssrc: int = 7,
    marker: bool = False,
) -> bytes:
    """Build an RTP/H.264 datagram for protocol tests."""
    second = payload_type | (0x80 if marker else 0)
    return struct.pack("!BBHII", 0x80, second, sequence, timestamp, ssrc) + payload


async def test_aiortc_video_session_emits_chunks_and_pli() -> None:
    """A loopback IDR picture is delivered, then viewer feedback reaches the peer."""
    loop = asyncio.get_running_loop()
    collector = _RtcpCollector()
    rtcp_transport, _ = await loop.create_datagram_endpoint(lambda: collector, local_addr=("127.0.0.1", 0))
    sender_transport, sender = await loop.create_datagram_endpoint(_RtpSender, local_addr=("127.0.0.1", 0))
    items: list[DecoderConfig | VideoChunk] = []
    items_arrived = asyncio.Event()

    def received(item: DecoderConfig | VideoChunk) -> None:
        items.append(item)
        items_arrived.set()

    video = AiortcVideoCall(
        "127.0.0.1",
        ("127.0.0.1", 5004),
        ("127.0.0.1", int(rtcp_transport.get_extra_info("sockname")[1])),
        {"127.0.0.1"},
        96,
        received,
    )
    try:
        await video.start()
        for sequence, payload in enumerate((b"\x67\x42\x80\x1f", b"\x68\xce\x06\xe2", b"\x65\x00"), 1):
            data = struct.pack("!BBHII", 0x80, 96 | (0x80 if sequence == 3 else 0), sequence, 0, 7)
            sender.send(("127.0.0.1", video.local_rtp_port), data + payload)
        await asyncio.wait_for(items_arrived.wait(), 30)
        assert len(items) >= 2

        assert items[0] == DecoderConfig("avc1.42801f")
        chunk = items[1]
        assert isinstance(chunk, VideoChunk)
        assert chunk.keyframe
        video.request_keyframe()
        await asyncio.wait_for(collector.arrived.wait(), 30)
        assert len(collector.packets) == 1
        feedback = collector.packets[0]
        assert isinstance(feedback, RtcpPsfbPacket)
        assert feedback.fmt == RTCP_PSFB_PLI
        assert feedback.media_ssrc == 7

        collector.arrived.clear()
        await asyncio.wait_for(collector.arrived.wait(), 30)
        assert len(collector.packets) == 2
        fir = collector.packets[1]
        assert isinstance(fir, RtcpPsfbPacket)
        assert fir.fmt == RTCP_PSFB_FIR
        assert fir.media_ssrc == 0
    finally:
        await video.close()
        sender_transport.close()
        rtcp_transport.close()
    video.request_keyframe()
    video._send_fir()


async def test_aiortc_video_session_filters_foreign_sources() -> None:
    """The remote RTP callback ignores hosts not named by the SDP offer."""
    items: list[DecoderConfig | VideoChunk] = []
    video = AiortcVideoCall(
        "127.0.0.1",
        ("192.0.2.10", 5004),
        ("192.0.2.10", 5005),
        {"192.0.2.10"},
        96,
        items.append,
    )
    await video.start()
    try:
        protocol = _VideoRtpProtocol(video.sources, video._receiver)
        protocol.datagram_received(b"not RTP", ("192.0.2.99", 5004))
        assert items == []
        for sequence, payload in enumerate((b"\x67\x42\x80\x1f", b"\x68\xce\x06\xe2", b"\x65\x00"), 1):
            protocol.datagram_received(
                rtp_datagram(sequence, payload, marker=sequence == 3), ("192.0.2.10", 5004)
            )
        assert len(items) == 2
    finally:
        await video.close()
    assert video.local_rtp_port == 0
    assert video.local_rtcp_port == 0


async def test_aiortc_video_start_closes_rtp_if_rtcp_binding_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The RTP socket is closed when the second socket cannot bind."""
    loop = asyncio.get_running_loop()
    transport, _ = await loop.create_datagram_endpoint(asyncio.DatagramProtocol, local_addr=("127.0.0.1", 0))
    video = AiortcVideoCall(
        "127.0.0.1", ("127.0.0.1", 5004), ("127.0.0.1", 5005), {"127.0.0.1"}, 96, lambda _item: None
    )
    monkeypatch.setattr(
        loop,
        "create_datagram_endpoint",
        AsyncMock(side_effect=[(transport, asyncio.DatagramProtocol()), OSError("bind failed")]),
    )
    try:
        with pytest.raises(OSError, match="bind failed"):
            await video.start()
        assert video.local_rtp_port == 0
        assert video.local_rtcp_port == 0
    finally:
        transport.close()
        await video.close()


async def test_video_sessions_can_close_before_start() -> None:
    """Closing unused source instances is harmless and keeps ports at zero."""
    aiortc_video = AiortcVideoCall(
        "127.0.0.1", ("127.0.0.1", 5004), ("127.0.0.1", 5005), {"127.0.0.1"}, 96, lambda _item: None
    )
    pyav_video = PyAvVideoCall(
        "127.0.0.1",
        ("127.0.0.1", 5004),
        ("127.0.0.1", 5005),
        {"127.0.0.1"},
        96,
        "packetization-mode=1",
        lambda _item: None,
    )
    await aiortc_video.close()
    await pyav_video.close()
    assert aiortc_video.local_rtp_port == 0
    assert pyav_video.local_rtp_port == 0


def test_rtcp_protocol_ignores_malformed_packets() -> None:
    """The aiortc RTCP parser accepts feedback and ignores a truncated datagram."""
    protocol = _VideoRtcpProtocol()
    packet = RtcpPsfbPacket(fmt=RTCP_PSFB_PLI, ssrc=1, media_ssrc=7)
    protocol.datagram_received(bytes(packet), ("127.0.0.1", 5005))
    protocol.datagram_received(b"bad", ("127.0.0.1", 5005))


def test_pyav_relays_filter_hosts_and_payloads() -> None:
    """The PyAV relay forwards only the offered host and RTP payload type."""
    capture = _DatagramCapture()
    source_ssrcs: list[int] = []
    target = ("127.0.0.1", 7000)
    relay = _RelayProtocol({"192.0.2.10"}, target, payload_type=96, on_ssrc=source_ssrcs.append)
    relay.connection_made(capture)
    relay.datagram_received(b"bad", ("192.0.2.99", 5004))
    relay.datagram_received(b"bad", ("192.0.2.10", 5004))
    relay.datagram_received(rtp_datagram(1, b"\x65\x00", payload_type=97), ("192.0.2.10", 5004))
    accepted = rtp_datagram(2, b"\x65\x00", ssrc=9)
    relay.datagram_received(accepted, ("192.0.2.10", 5004))
    assert capture.sent == [(accepted, target)]
    assert source_ssrcs == [9]

    no_transport = _RelayProtocol({"192.0.2.10"}, target)
    no_transport.connection_made(cast("asyncio.BaseTransport", object()))
    no_transport.datagram_received(b"RTCP", ("192.0.2.10", 5005))

    rtcp_relay = _RelayProtocol({"192.0.2.10"}, target)
    rtcp_relay.connection_made(capture)
    rtcp_relay.datagram_received(b"RTCP", ("192.0.2.10", 5005))
    assert capture.sent[-1] == (b"RTCP", target)

    no_ssrc_callback = _RelayProtocol({"192.0.2.10"}, target, payload_type=96)
    no_ssrc_callback.connection_made(capture)
    no_ssrc_callback.datagram_received(rtp_datagram(3, b"\x65\x00"), ("192.0.2.10", 5004))


def test_pyav_pair_fails_when_every_rtcp_port_is_busy(monkeypatch: pytest.MonkeyPatch) -> None:
    """Port-pair selection reports exhaustion instead of assuming adjacent ports are free."""
    monkeypatch.setattr(
        "aiohikvision.sip.video_pyav.socket.socket",
        lambda *_args, **_kwargs: _BusyPortSocket(),
    )
    with pytest.raises(OSError, match="No free RTP/RTCP port pair"):
        _free_udp_pair()


def test_pyav_pair_skips_the_last_udp_port(monkeypatch: pytest.MonkeyPatch) -> None:
    """The last UDP port cannot be the even RTP half of a pair."""
    monkeypatch.setattr(
        "aiohikvision.sip.video_pyav.socket.socket",
        lambda *_args, **_kwargs: _MaxPortSocket(),
    )
    with pytest.raises(OSError, match="No free RTP/RTCP port pair"):
        _free_udp_pair()


@pytest.mark.parametrize("failure_at", [1, 2])
async def test_pyav_start_cleans_up_if_a_relay_socket_fails(
    failure_at: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The temporary SDP and any first relay socket are cleaned after bind failures."""
    loop = asyncio.get_running_loop()
    transport, _ = await loop.create_datagram_endpoint(asyncio.DatagramProtocol, local_addr=("127.0.0.1", 0))
    results: list[object] = []
    if failure_at == 1:
        results.append(OSError("first bind failed"))
    else:
        results.extend([(transport, asyncio.DatagramProtocol()), OSError("second bind failed")])
    monkeypatch.setattr(loop, "create_datagram_endpoint", AsyncMock(side_effect=results))
    video = PyAvVideoCall(
        "127.0.0.1",
        ("127.0.0.1", 5004),
        ("127.0.0.1", 5005),
        {"127.0.0.1"},
        96,
        "packetization-mode=1",
        lambda _item: None,
    )
    try:
        with pytest.raises(OSError, match="bind failed"):
            await video.start()
        assert video._temporary is None
        assert video.local_rtp_port == 0
    finally:
        transport.close()
        await video.close()


async def test_pyav_reader_delivers_packet_times_and_skips_empty_packets(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The SDP reader uses PTS, then DTS, retains the last time, and skips empty packets."""
    items: list[DecoderConfig | VideoChunk] = []
    items_arrived = asyncio.Event()

    def received(item: DecoderConfig | VideoChunk) -> None:
        items.append(item)
        items_arrived.set()

    video = PyAvVideoCall(
        "127.0.0.1",
        ("127.0.0.1", 5004),
        ("127.0.0.1", 5005),
        {"127.0.0.1"},
        96,
        "packetization-mode=1",
        received,
    )
    container = _FakeContainer(
        [
            _FakePacket(b"", size=0),
            _FakePacket(
                b"\x00\x00\x00\x01\x67\x42\x80\x1f\x00\x00\x00\x01\x68\xce\x06\xe2\x00\x00\x00\x01\x65\x00",
                pts=90_000,
                time_base=Fraction(1, 90_000),
            ),
            _FakePacket(b"\x00\x00\x00\x01\x41\x00"),
            _FakePacket(
                b"\x00\x00\x00\x01\x41\x01",
                dts=180_000,
                time_base=Fraction(1, 90_000),
            ),
        ]
    )

    def open_container(*_args: object, **_kwargs: object) -> _FakeContainer:
        return container

    monkeypatch.setattr("aiohikvision.sip.video_pyav.av.open", open_container)
    video._temporary = tempfile.TemporaryDirectory()
    loop = asyncio.get_running_loop()
    ready: asyncio.Future[None] = loop.create_future()
    video._read(Path("unused.sdp"), ready, loop)
    await ready
    await asyncio.wait_for(items_arrived.wait(), 30)

    chunks = [item for item in items if isinstance(item, VideoChunk)]
    assert [chunk.timestamp_us for chunk in chunks] == [0, 0, 1_000_000]
    assert video._temporary is None


async def test_pyav_reader_reports_missing_stream_and_open_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An absent video stream and an FFmpeg open error settle startup with their error."""
    loop = asyncio.get_running_loop()
    video = PyAvVideoCall(
        "127.0.0.1",
        ("127.0.0.1", 5004),
        ("127.0.0.1", 5005),
        {"127.0.0.1"},
        96,
        "packetization-mode=1",
        lambda _item: None,
    )
    no_video = _FakeContainer([], has_video=False)
    monkeypatch.setattr("aiohikvision.sip.video_pyav.av.open", lambda *_args, **_kwargs: no_video)
    missing_ready: asyncio.Future[None] = loop.create_future()
    video._temporary = tempfile.TemporaryDirectory()
    video._read(Path("unused.sdp"), missing_ready, loop)
    with pytest.raises(RuntimeError, match=r"No H\.264 stream"):
        await missing_ready
    assert video._temporary is None

    def fail_open(*_args: object, **_kwargs: object) -> _FakeContainer:
        error = OSError("SDP open failed")
        raise error

    monkeypatch.setattr("aiohikvision.sip.video_pyav.av.open", fail_open)
    failed_ready: asyncio.Future[None] = loop.create_future()
    video._read(Path("unused.sdp"), failed_ready, loop)
    with pytest.raises(OSError, match="SDP open failed"):
        await failed_ready


@pytest.mark.parametrize("opens", [True, False], ids=["reading", "failing to open"])
def test_pyav_reader_stops_quietly_once_the_event_loop_has_closed(
    monkeypatch: pytest.MonkeyPatch, opens: bool
) -> None:
    """FFmpeg that wakes after the program stopped its loop ends without an error."""
    loop = asyncio.new_event_loop()
    ready: asyncio.Future[None] = loop.create_future()
    loop.close()
    items: list[object] = []
    video = PyAvVideoCall(
        "127.0.0.1",
        ("127.0.0.1", 5004),
        ("127.0.0.1", 5005),
        {"127.0.0.1"},
        96,
        "packetization-mode=1",
        items.append,
    )
    container = _FakeContainer([_FakePacket(b"\x00\x00\x00\x01\x65\x00")])

    def open_container(*_args: object, **_kwargs: object) -> _FakeContainer:
        if opens:
            return container
        error = OSError("SDP open failed")
        raise error

    monkeypatch.setattr("aiohikvision.sip.video_pyav.av.open", open_container)
    video._read(Path("unused.sdp"), ready, loop)

    assert video._stop.is_set()
    assert not ready.done()
    assert items == []


async def test_pyav_reader_stops_before_forwarding_when_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A closed reader stops at the next packet without delivering it."""
    loop = asyncio.get_running_loop()
    container = _FakeContainer([_FakePacket(b"\x00\x00\x00\x01\x65\x00")])
    monkeypatch.setattr("aiohikvision.sip.video_pyav.av.open", lambda *_args, **_kwargs: container)
    items: list[DecoderConfig | VideoChunk] = []
    video = PyAvVideoCall(
        "127.0.0.1",
        ("127.0.0.1", 5004),
        ("127.0.0.1", 5005),
        {"127.0.0.1"},
        96,
        "packetization-mode=1",
        items.append,
    )
    video._stop.set()
    ready: asyncio.Future[None] = loop.create_future()
    video._read(Path("unused.sdp"), ready, loop)
    await ready
    assert items == []


async def test_pyav_fir_and_startup_future_helpers(caplog: pytest.LogCaptureFixture) -> None:
    """PyAV sends FIR feedback and settles/logs startup futures exactly once."""
    loop = asyncio.get_running_loop()
    caplog.set_level(logging.WARNING, logger="aiohikvision.sip.video_pyav")
    capture = _DatagramCapture()
    video = PyAvVideoCall(
        "127.0.0.1",
        ("127.0.0.1", 5004),
        ("127.0.0.1", 5005),
        {"127.0.0.1"},
        96,
        "packetization-mode=1",
        lambda _item: None,
    )
    video._rtcp_transport = capture
    video._remote_ssrc = 7
    video._send_fir()
    feedback = RtcpPacket.parse(capture.sent[0][0])[0]
    assert isinstance(feedback, RtcpPsfbPacket)
    assert feedback.fmt == RTCP_PSFB_FIR
    assert video._fir_sequence == 1
    no_peer = PyAvVideoCall(
        "127.0.0.1",
        ("127.0.0.1", 5004),
        ("127.0.0.1", 5005),
        {"127.0.0.1"},
        96,
        "packetization-mode=1",
        lambda _item: None,
    )
    no_peer._send_fir()
    await no_peer.close()

    ready: asyncio.Future[None] = loop.create_future()
    _settle_ready(ready, None)
    _settle_ready(ready, RuntimeError("already complete"))
    assert ready.result() is None

    failed: asyncio.Future[None] = loop.create_future()
    _settle_ready(failed, RuntimeError("open failed"))
    _report_pyav_start(failed)
    assert "Could not start SIP video demuxer" in caplog.text

    cancelled: asyncio.Future[None] = loop.create_future()
    cancelled.cancel()
    _report_pyav_start(cancelled)
    video._rtcp_transport = None
    await video.close()


async def test_pyav_reader_logs_an_error_after_startup(caplog: pytest.LogCaptureFixture) -> None:
    """A demux error after startup is logged without changing the completed future."""
    loop = asyncio.get_running_loop()
    caplog.set_level(logging.DEBUG, logger="aiohikvision.sip.video_pyav")
    started = threading.Event()
    release = threading.Event()
    container = _FakeContainer(
        [], demux_error=RuntimeError("demux stopped"), demux_started=started, demux_release=release
    )
    video = PyAvVideoCall(
        "127.0.0.1",
        ("127.0.0.1", 5004),
        ("127.0.0.1", 5005),
        {"127.0.0.1"},
        96,
        "packetization-mode=1",
        lambda _item: None,
    )
    monkeypatch = pytest.MonkeyPatch()

    def open_container(*_args: object, **_kwargs: object) -> _FakeContainer:
        return container

    monkeypatch.setattr("aiohikvision.sip.video_pyav.av.open", open_container)
    ready: asyncio.Future[None] = loop.create_future()
    reader = threading.Thread(target=video._read, args=(Path("unused.sdp"), ready, loop))
    reader.start()
    try:
        await asyncio.wait_for(ready, 30)
        await asyncio.to_thread(started.wait, 30)
        assert started.is_set()
        release.set()
        await asyncio.to_thread(reader.join, 30)
        assert not reader.is_alive()
        assert "SIP video demuxer stopped" in caplog.text
    finally:
        release.set()
        monkeypatch.undo()


async def test_pyav_video_session_demuxes_the_same_h264_access_unit() -> None:
    """The PyAV strategy relays RTP to FFmpeg's SDP demuxer and emits WebCodecs items."""
    loop = asyncio.get_running_loop()
    sender_transport, sender = await loop.create_datagram_endpoint(_RtpSender, local_addr=("127.0.0.1", 0))
    items: list[DecoderConfig | VideoChunk] = []
    items_arrived = asyncio.Event()

    def received(item: DecoderConfig | VideoChunk) -> None:
        items.append(item)
        items_arrived.set()

    video = PyAvVideoCall(
        "127.0.0.1",
        ("127.0.0.1", 5004),
        ("127.0.0.1", 5005),
        {"127.0.0.1"},
        96,
        "profile-level-id=42801F;packetization-mode=1",
        received,
    )
    try:
        await video.start()
        sequence = 0
        timestamp = 0
        async with asyncio.timeout(30):
            while not any(isinstance(item, VideoChunk) for item in items):
                items_arrived.clear()
                for payload in (b"\x67\x42\x80\x1f", b"\x68\xce\x06\xe2", b"\x65\x00"):
                    sequence += 1
                    data = struct.pack(
                        "!BBHII",
                        0x80,
                        96 | (0x80 if payload[0] == 0x65 else 0),
                        sequence,
                        timestamp,
                        7,
                    )
                    sender.send(("127.0.0.1", video.local_rtp_port), data + payload)
                timestamp += 3000
                try:
                    await asyncio.wait_for(items_arrived.wait(), 0.05)
                except TimeoutError:
                    continue
        assert items[0] == DecoderConfig("avc1.42801f")
        picture = next(item for item in items if isinstance(item, VideoChunk))
        assert picture.keyframe
    finally:
        await video.close()
        sender_transport.close()
    assert video.local_rtp_port == 0
    assert video.local_rtcp_port == 0
