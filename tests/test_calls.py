"""CallServer against the fake door station, on loopback: ring, answer, talk, hang up."""

from __future__ import annotations

import asyncio
import socket
import struct
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, Mock

import pytest
from aiosipua import SipMessage, SipRequest, SipUAS
from aiosipua.sdp import SdpMessage, parse_sdp
from aiosipua.sdp_negotiate import negotiate_sdp as _real_negotiate_sdp

from aiohikvision import (
    AudioSender,
    Call,
    CallError,
    CallServer,
    CallState,
    DecoderConfig,
    EndReason,
    MissingExtra,
    Registrar,
    RtpParser,
    Transport,
    VideoAnswer,
    VideoChunk,
    VideoSource,
)
from aiohikvision.behaviours import PacketTime
from aiohikvision.sip.calls import (
    _answer,
    _first_g711,
    _first_h264,
    _rtcp_address,
)
from aiohikvision.sip.profiles import SipPeerProfile
from aiohikvision.sip.video import AiortcVideoCall
from aiohikvision.sip.video_pyav import PyAvVideoCall
from tests.fakes import FULL_OFFER, FakeDoorStation
from tests.fakes.door import G711_OFFER, FakeCall

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable


HOST = "127.0.0.1"
FRAME = bytes([0x55]) * 160


async def until(condition: Callable[[], object], timeout: float = 2.0) -> None:  # noqa: ASYNC109
    """Wait for a condition to hold."""
    async with asyncio.timeout(timeout):
        while not condition():  # noqa: ASYNC110 (polls state that no event announces)
            await asyncio.sleep(0.01)


class Server:
    """A call server on loopback, with what it reported."""

    def __init__(
        self,
        *,
        video: VideoAnswer = VideoAnswer.NONE,
        video_source: VideoSource = VideoSource.AIORTC,
    ) -> None:
        """Build it; start() opens it."""
        self.changes: list[tuple[str, CallState, EndReason | None]] = []
        self.video_items: list[DecoderConfig | VideoChunk] = []
        self.registrar = Registrar()
        self.transport = Transport(local_addr=(HOST, 0), allowed_hosts={HOST})
        self.calls = CallServer(
            self.transport,
            advertise=HOST,
            rtp_host=HOST,
            on_change=self._changed,
            on_video=lambda _call, item: self.video_items.append(item),
            video=video,
            video_source=video_source,
            registrar=self.registrar,
            profiles={HOST: SipPeerProfile(PacketTime.MS_40)},  # a DS-KD8003
        )

    def _changed(self, call: Call) -> None:
        self.changes.append((call.id, call.state, call.end_reason))

    @property
    def address(self) -> tuple[str, int]:
        """Where the doors send."""
        udp = self.transport._udp_transport
        assert udp is not None
        return HOST, int(udp.get_extra_info("sockname")[1])

    def call(self) -> Call:
        """Return the door's current call."""
        call = self.calls.current(HOST)
        assert call is not None
        return call


@pytest.fixture
async def server() -> AsyncIterator[Server]:
    """Give a started call server."""
    server = Server()
    await server.calls.start()
    yield server
    await server.calls.stop()


@pytest.fixture
async def door(server: Server) -> AsyncIterator[FakeDoorStation]:
    """Give a fake door station pointed at the server."""
    door = FakeDoorStation(HOST)
    await door.start(server.address)
    yield door
    await door.stop()


async def test_ring_answer_talk_hang_up(server: Server, door: FakeDoorStation) -> None:
    """The whole call: 180, an answer that only sends, 40 ms packets, and our BYE."""
    fake = door.call("REDACTED")
    await until(lambda: server.calls.current(HOST) is not None)
    call = server.call()
    assert call.state is CallState.RINGING
    assert call.callee == "REDACTED"
    assert call.caller == "100"
    await asyncio.wait_for(fake.ringing.wait(), 2)

    await server.calls.answer(call.id)
    await fake.answered()
    answer = fake.answer
    assert answer is not None
    assert answer.audio is not None
    assert "sendonly" in answer.audio.attributes
    assert answer.audio.attributes.get("ptime") == ["40"]
    assert [c.payload_type for c in answer.audio.codecs if c.encoding_name.upper() == "PCMU"] == [0]
    assert answer.video is None or answer.video.port == 0
    assert server.calls.calls[call.id].state is CallState.ANSWERED

    for _ in range(6):
        call.push(FRAME)
        await asyncio.sleep(0.02)
    await until(lambda: len(fake.rtp) >= 3)
    assert {len(p) for p in fake.rtp} == {12 + 320}
    assert {struct.unpack("!B", p[1:2])[0] & 0x7F for p in fake.rtp} == {0}

    ended = await server.calls.hangup(call.id)
    await asyncio.wait_for(fake.ended.wait(), 2)
    assert ended.state is CallState.ENDED
    assert call.end_reason is EndReason.HUNG_UP
    assert call.microphone is None
    assert [state for _, state, _ in server.changes] == [
        CallState.RINGING,
        CallState.ANSWERED,
        CallState.ENDED,
    ]


async def test_a_repeated_invite_rings_the_same_call(server: Server, door: FakeDoorStation) -> None:
    """An INVITE the door sends again (its answer lost on the way) is the same call: 180, not 486."""
    fake = door.call("REDACTED")
    await asyncio.wait_for(fake.ringing.wait(), 2)
    call = server.call()
    fake.ringing.clear()

    door.resend(fake)
    await asyncio.wait_for(fake.ringing.wait(), 2)
    assert server.calls.current(HOST) is call
    assert call.state is CallState.RINGING

    await server.calls.answer(call.id)
    await fake.answered()
    original = call._incoming
    assert original is not None
    original.ringing = Mock()  # type: ignore[method-assign]  # to see that nothing rings again

    # Sent again before our ACK came: still the call we answered, its 200 resent by aiosipua
    server.calls._on_invite(Mock(call_id=call.id, source_addr=(HOST, door.port)))
    assert server.calls._uas._calls[call.id] is original
    original.ringing.assert_not_called()

    await server.calls.hangup(call.id)
    await asyncio.wait_for(fake.ended.wait(), 2)
    assert [state for _, state, _ in server.changes] == [
        CallState.RINGING,
        CallState.ANSWERED,
        CallState.ENDED,
    ]


async def test_the_door_hangs_up(server: Server, door: FakeDoorStation) -> None:
    """The visitor, or the door's talk time, ends the call."""
    fake = door.call("REDACTED")
    await until(lambda: server.calls.current(HOST) is not None)
    call = server.call()
    await server.calls.answer(call.id)
    await fake.answered()
    fake.hangup()
    await until(lambda: call.state is CallState.ENDED)
    assert call.end_reason is EndReason.DOOR_HUNG_UP
    await until(lambda: call.microphone is None)


async def test_the_door_hangs_up_while_we_do(
    server: Server, door: FakeDoorStation, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A BYE that comes while our hang-up closes the media: one ended, ours, said once."""
    fake = door.call("REDACTED")
    await until(lambda: server.calls.current(HOST) is not None)
    call = server.call()
    await server.calls.answer(call.id)
    await fake.answered()
    closing = asyncio.Event()
    release = asyncio.Event()
    close = AudioSender.close

    async def slow_close(sender: AudioSender) -> None:
        closing.set()
        await release.wait()
        await close(sender)

    monkeypatch.setattr(AudioSender, "close", slow_close)
    hanging_up = asyncio.create_task(server.calls.hangup(call.id))
    await asyncio.wait_for(closing.wait(), 2)
    assert call.state is CallState.ENDED  # before the media closed
    incoming = call._incoming
    assert incoming is not None
    server.calls._on_bye(incoming, incoming.invite)
    release.set()
    await hanging_up
    assert call.end_reason is EndReason.HUNG_UP
    ended = [change for change in server.changes if change[1] is CallState.ENDED]
    assert ended == [(call.id, CallState.ENDED, EndReason.HUNG_UP)]


async def test_a_door_without_a_profile_gets_40_ms(server: Server, door: FakeDoorStation) -> None:
    """A door the server has no profile of still gets 40 ms packets, as 0.1.x sent every door."""
    server.calls.profiles.clear()
    fake = door.call("REDACTED")
    await until(lambda: server.calls.current(HOST) is not None)
    await server.calls.answer(server.call().id)
    await fake.answered()
    assert fake.answer is not None
    assert fake.answer.audio is not None
    assert fake.answer.audio.attributes.get("ptime") == ["40"]


async def test_the_visitor_gives_up(server: Server, door: FakeDoorStation) -> None:
    """A CANCEL while it rings ends the call; the door gets its 487."""
    fake = door.call("REDACTED")
    await until(lambda: server.calls.current(HOST) is not None)
    call = server.call()
    await asyncio.wait_for(fake.ringing.wait(), 2)
    fake.cancel()
    await until(lambda: call.state is CallState.ENDED)
    assert call.end_reason is EndReason.CANCELLED
    assert fake.answer is None


async def test_reject(server: Server, door: FakeDoorStation) -> None:
    """We refuse: the door gets 486 and shows "busy"."""
    fake = door.call("REDACTED")
    await until(lambda: server.calls.current(HOST) is not None)
    call = await server.calls.reject(server.call().id)
    with pytest.raises(RuntimeError, match="486"):
        await fake.answered()
    assert call.end_reason is EndReason.REJECTED


async def test_one_call_per_door(server: Server, door: FakeDoorStation) -> None:
    """Pressing again during a call gets "busy"; the first call goes on."""
    door.call("REDACTED")
    await until(lambda: server.calls.current(HOST) is not None)
    first = server.call()
    second = door.call("REDACTED")
    with pytest.raises(RuntimeError, match="486"):
        await second.answered()
    assert server.call() is first
    assert first.state is CallState.RINGING


async def test_the_lock_message(server: Server, door: FakeDoorStation) -> None:
    """The out-of-dialog <locknumXML> after the ACK lands on the door's call."""
    fake = door.call("REDACTED")
    await until(lambda: server.calls.current(HOST) is not None)
    call = server.call()
    await server.calls.answer(call.id)
    await fake.answered()
    door.lock_message(2)
    await until(lambda: call.lock_count == 2)


async def test_commands_name_their_call(server: Server, door: FakeDoorStation) -> None:
    """A command for a call that ended, or is in another state, or never was, fails."""
    fake = door.call("REDACTED")
    await until(lambda: server.calls.current(HOST) is not None)
    call = server.call()
    with pytest.raises(CallError, match="answered"):
        await server.calls.hangup(call.id)
    with pytest.raises(CallError, match="ringing"):
        await server.calls.answer("not-a-call")
    await server.calls.answer(call.id)
    await fake.answered()
    with pytest.raises(CallError, match="ringing"):
        await server.calls.answer(call.id)
    await server.calls.hangup(call.id)
    with pytest.raises(CallError):
        await server.calls.hangup(call.id)
    call.push(FRAME)  # after the end: ignored


async def test_the_factory_offer(server: Server) -> None:
    """With every codec enabled, the answer still picks PCMU, never the door's Opus or G.722.1."""
    door = FakeDoorStation(HOST, offer=FULL_OFFER)
    await door.start(server.address)
    try:
        fake = door.call("REDACTED")
        await until(lambda: server.calls.current(HOST) is not None)
        await server.calls.answer(server.call().id)
        await fake.answered()
        assert fake.answer is not None
        assert fake.answer.audio is not None
        assert [
            c.payload_type for c in fake.answer.audio.codecs if c.encoding_name.upper() != "TELEPHONE-EVENT"
        ] == [0]
    finally:
        await door.stop()


async def test_no_g711(server: Server) -> None:
    """A door with only Opus enabled is refused with 488 and a hint."""
    only_opus = FULL_OFFER.replace("RTP/AVP 98 115 0 8 103 104 100 18 101", "RTP/AVP 115 101")
    door = FakeDoorStation(HOST, offer=only_opus)
    await door.start(server.address)
    try:
        fake = door.call("REDACTED")
        await until(lambda: server.calls.current(HOST) is not None)
        call = server.call()
        with pytest.raises(CallError, match=r"G\.711"):
            await server.calls.answer(call.id)
        with pytest.raises(RuntimeError, match="488"):
            await fake.answered()
        assert call.end_reason is EndReason.REJECTED
    finally:
        await door.stop()


async def test_registration_and_keepalive(server: Server, door: FakeDoorStation) -> None:
    """The fake door registers its line and keeps alive, as the real one."""
    door.register()
    door.keepalive()
    await until(lambda: server.registrar.registration(HOST) is not None)
    await until(lambda: server.transport.keepalives == 1)
    registration = server.registrar.registration(HOST)
    assert registration is not None
    assert registration.user == "100"


async def test_stop_ends_the_calls() -> None:
    """Stopping hangs up the answered call and refuses the ringing one."""
    server = Server()
    await server.calls.start()
    door = FakeDoorStation(HOST)
    await door.start(server.address)
    other = FakeDoorStation("127.0.0.2")
    server.transport.allowed_hosts.add("127.0.0.2")
    await other.start(server.address)
    try:
        answered = door.call("REDACTED")
        await until(lambda: server.calls.current(HOST) is not None)
        await server.calls.answer(server.call().id)
        await answered.answered()
        ringing = other.call("REDACTED")
        await until(lambda: server.calls.current("127.0.0.2") is not None)
        await server.calls.stop()
        await asyncio.wait_for(answered.ended.wait(), 2)
        with pytest.raises(RuntimeError, match="480"):
            await ringing.answered()
        assert {call.end_reason for call in server.calls.calls.values()} == {EndReason.STOPPED}
    finally:
        await other.stop()
        await door.stop()


async def test_a_lost_answer(server: Server, door: FakeDoorStation) -> None:
    """A 200 OK the door never acknowledges ends the call, and the microphone with it."""
    fake = door.call("REDACTED")
    await until(lambda: server.calls.current(HOST) is not None)
    call = await server.calls.answer(server.call().id)
    await fake.answered()
    assert call._incoming is not None
    server.calls._on_ack_timeout(call._incoming)
    assert call.end_reason is EndReason.LOST
    await until(lambda: call.microphone is None)


async def test_an_offer_without_audio(server: Server) -> None:
    """There is nothing to answer without an audio line."""
    video_only = FULL_OFFER.split("m=audio")[0] + "m=video" + FULL_OFFER.split("m=video")[1]
    door = FakeDoorStation(HOST, offer=video_only)
    await door.start(server.address)
    try:
        door.call("REDACTED")
        await until(lambda: server.calls.current(HOST) is not None)
        with pytest.raises(CallError, match="no audio"):
            await server.calls.answer(server.call().id)
    finally:
        await door.stop()


async def test_two_answers_at_once(server: Server, door: FakeDoorStation) -> None:
    """Two phones answer together: the first wins, the other is told the call is taken."""
    fake = door.call("REDACTED")
    await until(lambda: server.calls.current(HOST) is not None)
    call = server.call()
    results = await asyncio.gather(
        server.calls.answer(call.id), server.calls.answer(call.id), return_exceptions=True
    )
    assert results[0] is call
    assert isinstance(results[1], CallError)
    await fake.answered()
    assert call.state is CallState.ANSWERED
    assert [state for _, state, _ in server.changes].count(CallState.ANSWERED) == 1


async def test_the_visitor_leaves_during_the_answer(
    server: Server, door: FakeDoorStation, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A CANCEL while the microphone is being readied: no 200 OK, and the microphone closes."""
    fake = door.call("REDACTED")
    await until(lambda: server.calls.current(HOST) is not None)
    call = server.call()
    await asyncio.wait_for(fake.ringing.wait(), 2)
    started = asyncio.Event()
    closed: list[bool] = []
    real_start = AudioSender.start
    real_close = AudioSender.close

    async def slow_start(self: AudioSender) -> None:
        await real_start(self)
        started.set()
        await asyncio.sleep(0.2)

    async def close(self: AudioSender) -> None:
        closed.append(True)
        await real_close(self)

    monkeypatch.setattr(AudioSender, "start", slow_start)
    monkeypatch.setattr(AudioSender, "close", close)
    answering = asyncio.create_task(server.calls.answer(call.id))
    await started.wait()
    fake.cancel()
    with pytest.raises(CallError, match="before it was answered"):
        await answering
    assert call.end_reason is EndReason.CANCELLED
    assert closed == [True]
    assert fake.answer is None


async def test_stop_leaves_the_ended_calls_alone(server: Server, door: FakeDoorStation) -> None:
    """A call refused before is not ended again, nor told again, when the server stops."""
    door.call("REDACTED")
    await until(lambda: server.calls.current(HOST) is not None)
    call = await server.calls.reject(server.call().id)
    told = len(server.changes)
    await server.calls.stop()
    assert call.end_reason is EndReason.REJECTED
    assert len(server.changes) == told
    await server.calls.start()  # the fixture stops it again


async def test_only_the_latest_ended_calls_are_kept(server: Server, monkeypatch: pytest.MonkeyPatch) -> None:
    """A door rings for years: the calls that ended long ago are forgotten."""
    monkeypatch.setattr("aiohikvision.sip.calls.KEPT_ENDED_CALLS", 2)
    for number in range(4):
        call = Call(id=f"call-{number}", door=HOST, callee="REDACTED", caller="100")
        server.calls.calls[call.id] = call
        await server.calls._end(call, EndReason.CANCELLED)
    assert list(server.calls.calls) == ["call-2", "call-3"]


@pytest.mark.parametrize("video_source", list(VideoSource))
async def test_video_is_received_by_the_selected_backend(video_source: VideoSource) -> None:
    """Both video strategies answer H.264 and hand its key picture to the callback."""
    server = Server(video=VideoAnswer.RECEIVE, video_source=video_source)
    await server.calls.start()
    door = FakeDoorStation(HOST)
    await door.start(server.address)
    try:
        fake = door.call("REDACTED")
        await until(lambda: server.calls.current(HOST) is not None)
        call = server.call()
        await server.calls.answer(call.id)
        await fake.answered()

        answer = fake.answer
        assert answer is not None
        assert answer.video is not None
        assert answer.video.port > 0
        assert "recvonly" in answer.video.attributes
        assert call._video is not None
        assert answer.video.attributes["rtcp"] == [f"{call._video.local_rtcp_port} IN IP4 {HOST}"]

        sequence = 0
        timestamp = 0
        # Half a second here; a shared CI runner once took over 3 s to open PyAV's decoder
        async with asyncio.timeout(10):
            while not any(isinstance(item, VideoChunk) for item in server.video_items):
                for payload in (b"\x67\x42\x80\x1f", b"\x68\xce\x06\xe2", b"\x65\x00"):
                    sequence += 1
                    packet = (
                        struct.pack(
                            "!BBHII",
                            0x80,
                            96 | (0x80 if payload[0] == 0x65 else 0),
                            sequence,
                            timestamp,
                            7,
                        )
                        + payload
                    )
                    fake.send_video(packet)
                timestamp += 3000
                await asyncio.sleep(0.01)

        assert isinstance(server.video_items[0], DecoderConfig)
        picture = next(item for item in server.video_items if isinstance(item, VideoChunk))
        assert picture.keyframe
        call.request_keyframe()
        await server.calls.hangup(call.id)
        assert call._video is None
    finally:
        await door.stop()
        await server.calls.stop()


async def test_server_start_with_fixed_port_and_waits_for_media_tasks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A configured SIP port is retained and pending cleanup tasks are joined."""
    server = CallServer(Transport(local_addr=(HOST, 5061)), advertise=HOST)
    monkeypatch.setattr(SipUAS, "start", AsyncMock())
    monkeypatch.setattr(SipUAS, "stop", AsyncMock())
    await server.start()
    assert server._uas.advertised_addr == (HOST, 5061)

    task = asyncio.create_task(asyncio.sleep(0))
    await task
    server._tasks.add(task)
    await server.stop()
    call = Call(id="idle", door=HOST, callee="REDACTED", caller="100")
    call.request_keyframe()
    server._notify(call)
    assert server.current(HOST) is None


async def send_pictures(fake: FakeCall, done: Callable[[], bool]) -> None:
    """Send the door's H.264 (SPS, PPS, a key picture) until ``done``."""
    sequence = timestamp = 0
    async with asyncio.timeout(3):
        while not done():
            for payload in (b"\x67\x42\x80\x1f", b"\x68\xce\x06\xe2", b"\x65\x00"):
                sequence += 1
                marker = 0x80 if payload[0] == 0x65 else 0
                fake.send_video(struct.pack("!BBHII", 0x80, 96 | marker, sequence, timestamp, 7) + payload)
            timestamp += 3000
            await asyncio.sleep(0.01)


@pytest.mark.parametrize("video_source", list(VideoSource))
async def test_the_call_video_is_watched(video_source: VideoSource) -> None:
    """call.watch() reads the call's video as a stream's viewer does, and ends with the call."""
    server = Server(video_source=video_source)
    server.calls._on_video = None  # the viewers are enough
    await server.calls.start()
    door = FakeDoorStation(HOST)
    await door.start(server.address)
    try:
        fake = door.call("REDACTED")
        await until(lambda: server.calls.current(HOST) is not None)
        call = server.call()
        with pytest.raises(CallError, match="no video"):
            call.watch()
        await server.calls.answer(call.id, video=VideoAnswer.RECEIVE)
        await fake.answered()
        assert fake.answer is not None
        assert fake.answer.video is not None
        assert fake.answer.video.port > 0
        assert call.receives_video

        read: list[object] = []
        async with call.watch() as view:
            sending = asyncio.create_task(send_pictures(fake, lambda: len(read) >= 2))
            async for item in view:
                read.append(item)
                if len(read) == 2:
                    break
            await sending
        assert isinstance(read[0], DecoderConfig)
        assert isinstance(read[1], VideoChunk)
        assert read[1].keyframe

        # A viewer that comes later starts from the last key picture
        late = call.watch(max_lag=5)
        async with late:
            assert isinstance(await anext(late), DecoderConfig)
            await server.calls.hangup(call.id)
            replayed = [item async for item in late]
        assert replayed
        assert isinstance(replayed[0], VideoChunk)
        assert replayed[0].keyframe
        assert not call.receives_video
        with pytest.raises(CallError):
            call.watch()
    finally:
        await door.stop()
        await server.calls.stop()


@pytest.mark.parametrize(
    ("default", "asked", "expected"),
    [
        (VideoAnswer.NONE, VideoAnswer.RECEIVE, True),
        (VideoAnswer.RECEIVE, VideoAnswer.NONE, False),
        (VideoAnswer.NONE, None, False),
    ],
)
async def test_the_video_is_asked_for_per_call(
    default: VideoAnswer, asked: VideoAnswer | None, expected: bool
) -> None:
    """A server without video answers one call with it; one with video answers one without."""
    server = Server(video=default)
    await server.calls.start()
    door = FakeDoorStation(HOST)
    await door.start(server.address)
    try:
        fake = door.call("REDACTED")
        await until(lambda: server.calls.current(HOST) is not None)
        call = server.call()
        await server.calls.answer(call.id, video=asked)
        await fake.answered()
        assert fake.answer is not None
        received = fake.answer.video is not None and fake.answer.video.port > 0
        assert (received, call.receives_video) == (expected, expected)
    finally:
        await door.stop()
        await server.calls.stop()


async def test_a_video_that_cannot_start_leaves_the_call_answered(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Without what the video source needs, the call is answered with its sound only."""
    server = Server()
    await server.calls.start()
    door = FakeDoorStation(HOST)
    await door.start(server.address)
    try:
        fake = door.call("REDACTED")
        await until(lambda: server.calls.current(HOST) is not None)
        call = server.call()
        monkeypatch.setattr("importlib.util.find_spec", lambda _name: None)
        await server.calls.answer(call.id, video=VideoAnswer.RECEIVE)
        await fake.answered()
        assert call.state is CallState.ANSWERED
        assert not call.receives_video
        assert fake.answer is not None
        assert fake.answer.video is None or fake.answer.video.port == 0
        assert "answered without its video" in caplog.text
    finally:
        await door.stop()
        await server.calls.stop()


def test_sip_video_format_and_rtcp_address_resolution() -> None:
    """H.264 is accepted only when sendable, and RTCP follows SDP attributes."""
    offer = parse_sdp(G711_OFFER.format(host=HOST, audio=5004, video=5006))
    video = offer.video
    assert video is not None
    remote_rtp = offer.video_rtp_address
    assert remote_rtp is not None
    assert _first_h264(offer) == (96, "profile-level-id=42801F;packetization-mode=1")
    assert _rtcp_address(video, remote_rtp) == (HOST, 5007)

    video.attributes["rtcp-mux"] = []
    assert _rtcp_address(video, remote_rtp) == remote_rtp
    video.attributes.pop("rtcp-mux")
    video.attributes["rtcp"] = ["7001 IN IP4 192.0.2.8"]
    assert _rtcp_address(video, remote_rtp) == ("192.0.2.8", 7001)
    video.attributes["rtcp"] = ["7002"]
    assert _rtcp_address(video, remote_rtp) == (HOST, 7002)
    video.attributes["rtcp"] = ["invalid"]
    assert _rtcp_address(video, remote_rtp) == (HOST, 5007)

    video.attributes.pop("rtcp")
    video.attributes.pop("sendrecv")
    video.attributes["recvonly"] = []
    assert _first_h264(offer) is None
    video.attributes.pop("recvonly")
    video.attributes["sendrecv"] = []
    video.codecs[0].clock_rate = 8000
    assert _first_h264(offer) is None
    offer.media = [media for media in offer.media if media.media != "video"]
    assert _first_h264(offer) is None


def test_audio_answer_rejects_video_when_no_local_rtcp_port_is_given() -> None:
    """A partial local video endpoint does not accidentally accept an m-line."""
    offer = parse_sdp(G711_OFFER.format(host=HOST, audio=5004, video=5006))
    answer = _answer(
        offer,
        HOST,
        6000,
        0,
        PacketTime.MS_40,
        receive=False,
        video_port=6002,
    )
    assert answer.video is None or answer.video.port == 0


def test_sdp_helpers_handle_missing_media_and_unmatched_answers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Audio/video helper guards preserve an audio-only answer for malformed capabilities."""
    offer = parse_sdp(G711_OFFER.format(host=HOST, audio=5004, video=5006))
    audio_only = parse_sdp("v=0\no=- 1 1 IN IP4 127.0.0.1\ns=-\nt=0 0\nm=video 5006 RTP/AVP 96\n")
    assert _first_g711(audio_only) is None

    def no_audio(*_args: object, **_kwargs: object) -> tuple[SdpMessage, int]:
        return SdpMessage(), 0

    monkeypatch.setattr("aiohikvision.sip.calls.negotiate_sdp", no_audio)
    answer = _answer(offer, HOST, 6000, 0, PacketTime.MS_40, receive=False)
    assert answer.audio is None

    def no_video(*_args: object, **_kwargs: object) -> tuple[SdpMessage, int]:
        return SdpMessage(), 96

    monkeypatch.setattr("aiohikvision.sip.calls.negotiate_sdp", _real_negotiate_sdp)
    monkeypatch.setattr("aiohikvision.sip.calls.negotiate_video_sdp", no_video)
    answer = _answer(
        offer,
        HOST,
        6000,
        0,
        PacketTime.MS_40,
        receive=False,
        video_port=6002,
        video_rtcp_port=6003,
    )
    assert answer.video is None or answer.video.port == 0


async def test_reject_and_hangup_work_without_a_sip_request(server: Server) -> None:
    """Stored calls can be ended even if their incoming SIP transaction is gone."""
    ringing = Call(id="ringing-no-request", door=HOST, callee="REDACTED", caller="100")
    answered = Call(
        id="answered-no-request",
        door=HOST,
        callee="REDACTED",
        caller="100",
        state=CallState.ANSWERED,
    )
    server.calls.calls[ringing.id] = ringing
    server.calls.calls[answered.id] = answered
    assert (await server.calls.reject(ringing.id)).end_reason is EndReason.REJECTED
    assert (await server.calls.hangup(answered.id)).end_reason is EndReason.HUNG_UP


def test_video_keyframe_request_is_noop_without_video() -> None:
    """Calls that use RTSP only do not send SIP video feedback."""
    call = Call(id="audio-only", door=HOST, callee="REDACTED", caller="100")
    call.request_keyframe()
    call.state = CallState.ANSWERED
    call.request_keyframe()


@pytest.mark.parametrize(
    ("server_source", "door_source", "receiver"),
    [
        (VideoSource.AIORTC, VideoSource.PYAV, PyAvVideoCall),
        (VideoSource.PYAV, VideoSource.AIORTC, AiortcVideoCall),
        (VideoSource.PYAV, None, PyAvVideoCall),
    ],
)
async def test_a_door_chooses_its_video_source(
    monkeypatch: pytest.MonkeyPatch,
    server_source: VideoSource,
    door_source: VideoSource | None,
    receiver: type,
) -> None:
    """A door's profile chooses what receives its video; without a choice, the server's."""

    def no_ffmpeg(*_args: object, **_kwargs: object) -> None:
        # The fake door sends no video: FFmpeg would wait for it past the test's event loop
        error = OSError("no video in this test")
        raise error

    monkeypatch.setattr("aiohikvision.sip.video_pyav.av.open", no_ffmpeg)
    server = Server(video_source=server_source)
    server.calls.profiles[HOST] = SipPeerProfile(PacketTime.MS_40, video_source=door_source)
    await server.calls.start()
    door = FakeDoorStation(HOST)
    await door.start(server.address)
    try:
        fake = door.call("REDACTED")
        await until(lambda: server.calls.current(HOST) is not None)
        call = server.call()
        await server.calls.answer(call.id, video=VideoAnswer.RECEIVE)
        await fake.answered()
        assert isinstance(call._video, receiver)
        await server.calls.hangup(call.id)
    finally:
        await door.stop()
        await server.calls.stop()


def test_a_door_parser_not_installed_leaves_the_call_to_the_server_s(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """A door's parser that cannot load reads nothing: the server's reads its calls."""
    calls = CallServer(Transport(local_addr=(HOST, 0), allowed_hosts={HOST}), advertise=HOST)
    call = Call(id="call", door=HOST, callee="REDACTED", caller="100")
    own = SipPeerProfile(rtp_parser=RtpParser.AIORTC)
    assert calls._parser_of(call, SipPeerProfile()) is calls._parse_rtp
    monkeypatch.setattr("importlib.util.find_spec", lambda _name: None)
    assert calls._parser_of(call, own) is calls._parse_rtp
    assert "reads its sound with stdlib, not aiortc" in caplog.text
    monkeypatch.undo()
    chosen = calls._parser_of(call, own)
    assert chosen is not calls._parse_rtp
    assert calls._parser_of(call, own) is chosen  # loaded once


async def test_unavailable_video_format_answers_audio_only() -> None:
    """An offer without H.264 still receives the normal G.711 answer."""
    offer = G711_OFFER.replace("H264/90000", "VP8/90000")
    server = Server(video=VideoAnswer.RECEIVE)
    await server.calls.start()
    door = FakeDoorStation(HOST, offer=offer)
    await door.start(server.address)
    try:
        fake = door.call("REDACTED")
        await until(lambda: server.calls.current(HOST) is not None)
        call = server.call()
        await server.calls.answer(call.id)
        await fake.answered()
        assert fake.answer is not None
        assert fake.answer.video is None or fake.answer.video.port == 0
        assert call._video is None
    finally:
        await door.stop()
        await server.calls.stop()


@pytest.mark.parametrize(
    ("video_source", "extra"), [(VideoSource.AIORTC, "video"), (VideoSource.PYAV, "rtsp")]
)
def test_a_video_source_not_installed_refuses_the_server(
    monkeypatch: pytest.MonkeyPatch, video_source: VideoSource, extra: str
) -> None:
    """Receiving every call's video with a source that is not installed fails at once."""
    assert video_source.extra == extra
    assert VideoSource(video_source.value) is video_source  # stored as a string, read back
    monkeypatch.setattr("importlib.util.find_spec", lambda _name: None)
    with pytest.raises(MissingExtra) as raised:
        CallServer(
            Transport(local_addr=(HOST, 0), allowed_hosts={HOST}),
            advertise=HOST,
            video=VideoAnswer.RECEIVE,
            video_source=video_source,
        )
    assert raised.value.extra == extra


async def test_stop_handles_calls_without_incoming_dialogs() -> None:
    """Stopping safely ends calls whose signaling dialog is already unavailable."""
    server = Server()
    await server.calls.start()
    ringing = Call(id="ringing", door=HOST, callee="REDACTED", caller="100")
    answered = Call(
        id="answered",
        door="192.0.2.2",
        callee="REDACTED",
        caller="100",
        state=CallState.ANSWERED,
    )
    server.calls.calls[ringing.id] = ringing
    server.calls.calls[answered.id] = answered
    assert server.calls.current("192.0.2.99") is None
    await server.calls.stop()
    assert ringing.end_reason is EndReason.STOPPED
    assert answered.end_reason is EndReason.STOPPED


async def test_answer_failure_closes_audio_and_started_video(
    server: Server, door: FakeDoorStation, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A failed SDP answer closes media sockets already opened for the call."""
    server.calls.video_answer = VideoAnswer.RECEIVE
    fake = door.call("REDACTED")
    await until(lambda: server.calls.current(HOST) is not None)
    closed: list[bool] = []
    real_close = AiortcVideoCall.close
    error = RuntimeError("SDP answer failed")

    async def close_video(video: AiortcVideoCall) -> None:
        closed.append(True)
        await real_close(video)

    def fail_answer(*_args: object, **_kwargs: object) -> object:
        raise error

    monkeypatch.setattr(AiortcVideoCall, "close", close_video)
    monkeypatch.setattr("aiohikvision.sip.calls._answer", fail_answer)
    with pytest.raises(RuntimeError, match="SDP answer failed"):
        await server.calls.answer(server.call().id)
    assert closed == [True]
    assert server.call().state is CallState.RINGING
    assert fake.answer is None


async def test_cancel_during_video_start_closes_video_and_microphone(
    server: Server, door: FakeDoorStation, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A visitor CANCEL during video startup closes both media sources."""
    server.calls.video_answer = VideoAnswer.RECEIVE
    fake = door.call("REDACTED")
    await until(lambda: server.calls.current(HOST) is not None)
    started = asyncio.Event()
    release_video = asyncio.Event()
    video_closed: list[bool] = []
    audio_closed: list[bool] = []
    real_start = AiortcVideoCall.start
    real_close = AiortcVideoCall.close
    real_audio_close = AudioSender.close

    async def slow_start(video: AiortcVideoCall) -> None:
        await real_start(video)
        started.set()
        await release_video.wait()

    async def close_video(video: AiortcVideoCall) -> None:
        video_closed.append(True)
        await real_close(video)

    async def close_audio(sender: AudioSender) -> None:
        audio_closed.append(True)
        await real_audio_close(sender)

    monkeypatch.setattr(AiortcVideoCall, "start", slow_start)
    monkeypatch.setattr(AiortcVideoCall, "close", close_video)
    monkeypatch.setattr(AudioSender, "close", close_audio)
    call = server.call()
    answering = asyncio.create_task(server.calls.answer(call.id))
    await started.wait()
    fake.cancel()
    await until(lambda: call.state is CallState.ENDED)
    release_video.set()
    with pytest.raises(CallError, match="before it was answered"):
        await answering
    assert video_closed == [True]
    assert audio_closed == [True]


async def test_audio_start_failure_closes_microphone_without_video(
    server: Server, door: FakeDoorStation, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An audio socket failure cleans up even when no video session was created."""
    fake = door.call("REDACTED")
    await until(lambda: server.calls.current(HOST) is not None)
    closed: list[bool] = []
    error = RuntimeError("audio bind failed")

    async def fail_start(_sender: AudioSender) -> None:
        raise error

    async def close(_sender: AudioSender) -> None:
        closed.append(True)

    monkeypatch.setattr(AudioSender, "start", fail_start)
    monkeypatch.setattr(AudioSender, "close", close)
    with pytest.raises(RuntimeError, match="audio bind failed"):
        await server.calls.answer(server.call().id)
    assert closed == [True]
    assert fake.answer is None


async def test_stale_sip_callbacks_and_message_without_lock_are_ignored(
    server: Server, door: FakeDoorStation, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Unknown CANCEL and ended-call BYE/ACK/MESSAGE do not change call state."""
    fake = door.call("REDACTED")
    await until(lambda: server.calls.current(HOST) is not None)
    call = server.call()
    await server.calls.answer(call.id)
    await fake.answered()
    incoming = call._incoming
    assert incoming is not None
    await server.calls.hangup(call.id)
    ended_at = call.ended_at

    def request(method: str, call_id: str, body: str = "") -> SipRequest:
        raw = (
            f"{method} sip:100@{HOST} SIP/2.0\r\n"
            f"Via: SIP/2.0/UDP {HOST}:5060;branch=z9hG4bK1\r\n"
            f"From: <sip:100@{HOST}>;tag=1\r\n"
            f"To: <sip:server@{HOST}>;tag=2\r\n"
            f"Call-ID: {call_id}\r\nCSeq: 2 {method}\r\n"
            f"Content-Length: {len(body)}\r\n\r\n{body}"
        )
        parsed = SipMessage.parse(raw.encode())
        assert isinstance(parsed, SipRequest)
        return parsed

    server.calls._on_cancel(request("CANCEL", "unknown"), (HOST, 5060))
    server.calls._on_bye(incoming, request("BYE", call.id))
    server.calls._on_ack_timeout(incoming)
    monkeypatch.setattr(server.transport, "send_reply", Mock())
    server.calls._on_message(request("MESSAGE", "unknown", "no lock"), (HOST, 5060))
    assert call.state is CallState.ENDED
    assert call.ended_at == ended_at


@pytest.mark.parametrize(
    ("rtp_parser", "door_parser"),
    [(RtpParser.STDLIB, None), (RtpParser.AIORTC, None), (RtpParser.STDLIB, RtpParser.AIORTC)],
)
async def test_the_door_sound_is_handed_on(rtp_parser: RtpParser, door_parser: RtpParser | None) -> None:
    """With on_audio the answer asks for the door's RTP, and its G.711 payloads come in order.

    Whichever implementation reads the RTP: the server's, or the one the door's profile chooses.
    """
    heard: list[tuple[str, bytes]] = []
    transport = Transport(local_addr=(HOST, 0), allowed_hosts={HOST})
    calls = CallServer(
        transport,
        advertise=HOST,
        rtp_host=HOST,
        on_audio=lambda call, payload: heard.append((call.id, payload)),
        rtp_parser=rtp_parser,
        profiles={HOST: SipPeerProfile(rtp_parser=door_parser)},
    )
    assert calls.rtp_parser is rtp_parser
    await calls.start()
    udp = transport._udp_transport
    assert udp is not None
    door = FakeDoorStation(HOST)
    await door.start((HOST, int(udp.get_extra_info("sockname")[1])))
    try:
        fake = door.call("REDACTED")
        await until(lambda: calls.current(HOST) is not None)
        call = calls.current(HOST)
        assert call is not None
        await calls.answer(call.id)
        await fake.answered()
        assert fake.answer is not None
        assert fake.answer.audio is not None
        assert "sendrecv" in fake.answer.audio.attributes
        assert "sendonly" not in fake.answer.audio.attributes

        def packet(sequence: int, payload_type: int = 0) -> bytes:
            return (
                struct.pack("!BBHII", 0x80, payload_type, sequence, sequence * 320, 1)
                + bytes([sequence]) * 320
            )

        fake.send_audio(packet(1), packet(2), packet(3, payload_type=101), packet(2))
        await until(lambda: call.sound is not None and sum(call.sound.stats.dropped.values()) == 2)
        assert heard == [(call.id, bytes([1]) * 320), (call.id, bytes([2]) * 320)]

        if door_parser is not None:
            assert door_parser in calls._parsers
        await calls.hangup(call.id)
        assert call.sound is None
    finally:
        await door.stop()
        await calls.stop()


def test_a_parser_not_installed_refuses_the_server(monkeypatch: pytest.MonkeyPatch) -> None:
    """A call server whose RTP parser is not installed is not built: no call would be heard."""
    monkeypatch.setattr("importlib.util.find_spec", lambda _name: None)
    transport = Transport(local_addr=(HOST, 0), allowed_hosts={HOST})
    with pytest.raises(MissingExtra):
        CallServer(transport, advertise=HOST, rtp_parser=RtpParser.AIORTC)


async def test_the_calls_stay_on_the_ports_given() -> None:
    """A call takes one port of the range, and with none left it cannot be answered, but still rings."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as free:
        free.bind((HOST, 0))
        port = int(free.getsockname()[1])
    transport = Transport(local_addr=(HOST, 0), allowed_hosts={HOST})
    calls = CallServer(transport, advertise=HOST, rtp_host=HOST, rtp_ports=range(port, port + 1))
    await calls.start()
    udp = transport._udp_transport
    assert udp is not None
    door = FakeDoorStation(HOST)
    await door.start((HOST, int(udp.get_extra_info("sockname")[1])))
    try:
        fake = door.call("100")
        await asyncio.wait_for(fake.ringing.wait(), 2)
        taken = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        with taken:
            taken.bind((HOST, port))
            with pytest.raises(CallError, match=f"every RTP port from {port} to {port} is taken"):
                await calls.answer(fake.id)
        assert calls.calls[fake.id].state is CallState.RINGING
        await calls.answer(fake.id)
        await fake.answered()
        assert fake.answer is not None
        assert fake.answer.rtp_address == (HOST, port)
    finally:
        await door.stop()
        await calls.stop()
