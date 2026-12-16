"""The two-way audio session: the raw upload, the session of the firmware, the endings."""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING

import aiohttp
import pytest

from aiohikvision.behaviours import Behaviours, TalkChannelState, TalkPath
from aiohikvision.isapi.wire.faults import BadCredentials, Unreachable
from aiohikvision.isapi.wire.link import UPLOAD_BACKLOG, Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.services.intercom import Intercom, talk
from aiohikvision.services.intercom.talk import PLAY_FRAME, TalkChannel, TalkEnd, TalkError, TwoWayAudio
from tests.fakes import FakeIsapiDevice, FakeTalkDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

NS = 'xmlns="http://www.hikvision.com/ver20/XMLSchema"'
CHANNEL = TalkChannel("1", "G.711ulaw")
FRAME = bytes(range(160))


@pytest.fixture
async def device() -> AsyncIterator[FakeTalkDevice]:
    talker = FakeTalkDevice()
    yield talker
    await talker.close()


@pytest.fixture
async def link(device: FakeTalkDevice) -> AsyncIterator[IsapiLink]:
    host, port = await device.start()
    async with aiohttp.ClientSession() as session:
        yield IsapiLink(session, Endpoint(host, port), device.username, device.password)


async def started(link: IsapiLink, ends: list[TalkEnd]) -> TwoWayAudio:
    talk = TwoWayAudio(link, CHANNEL, ends.append)
    await talk.open()
    return talk


async def test_the_sound_reaches_the_device(device, link) -> None:
    ends: list[TalkEnd] = []
    session = await started(link, ends)
    for _ in range(3):
        session.send(FRAME)
    await asyncio.sleep(0.05)
    await session.close(TalkEnd.STOPPED)
    await asyncio.wait_for(device.uploads_closed.wait(), 30)

    assert bytes(device.audio) == FRAME * 3
    assert session.sent == len(FRAME) * 3
    assert ends == [TalkEnd.STOPPED]
    # A previous talk may still hold the channel: closed first, and again at the end.
    path = CHANNEL.path
    signed = [r for r in device.requests if r[1].startswith(path)]
    assert signed[0] == ("PUT", f"{path}/close")
    assert ("PUT", f"{path}/open") in signed
    assert ("PUT", f"{path}/audioData") in signed
    assert signed[-1] == ("PUT", f"{path}/close")
    # Ending twice ends once, and nothing is sent after the end.
    await session.close(TalkEnd.STOPPED)
    assert ends == [TalkEnd.STOPPED]
    session.send(FRAME)
    assert session.sent == len(FRAME) * 3


async def test_recorded_sound_plays_at_the_speakers_pace(device, link) -> None:
    session = await started(link, [])
    sound = bytes(range(256)) * 4 + b"\x7f" * 40  # 133 ms: six full frames and a short one
    loop = asyncio.get_running_loop()
    began = loop.time()
    await session.play(sound)
    # The last frame leaves 120 ms after the first: no faster than the speaker plays them
    assert loop.time() - began >= 0.11
    assert session.sent == len(sound)
    assert session.dropped == 0
    await session.close(TalkEnd.STOPPED)
    await asyncio.wait_for(device.uploads_closed.wait(), 30)
    assert bytes(device.audio) == sound


async def test_playing_stops_when_the_talk_ends(device, link) -> None:
    ends: list[TalkEnd] = []
    session = await started(link, ends)
    playing = asyncio.create_task(session.play(b"\xff" * PLAY_FRAME * 50))  # a second of sound
    await asyncio.sleep(0.05)
    await session.close(TalkEnd.REPLACED)
    await asyncio.wait_for(playing, 30)
    assert 0 < session.sent < PLAY_FRAME * 50
    assert ends == [TalkEnd.REPLACED]


async def test_the_session_of_the_firmware_is_named(device, link) -> None:
    device.open_reply = f"<TwoWayAudioSession {NS}><sessionId>7</sessionId></TwoWayAudioSession>"
    session = await started(link, [])
    assert ("PUT", f"{CHANNEL.path}/audioData?sessionId=7") in device.requests
    await session.close(TalkEnd.STOPPED)


async def test_an_expired_nonce_is_renewed_for_the_upload(device, link) -> None:
    device.refuse_upload = 1
    session = await started(link, [])
    uploads = [r for r in device.requests if r[1].endswith("/audioData")]
    assert len(uploads) == 2
    await session.close(TalkEnd.STOPPED)


async def test_the_device_ending_the_talk(device, link) -> None:
    device.hang_up_after = len(FRAME)
    ends: list[TalkEnd] = []
    session = await started(link, ends)
    session.send(FRAME)
    await asyncio.wait_for(device.uploads_closed.wait(), 30)
    async with asyncio.timeout(30):
        while not ends:  # noqa: ASYNC110 (the end is told by a callback)
            await asyncio.sleep(0.02)
    assert ends == [TalkEnd.DEVICE]
    assert device.requests[-1] == ("PUT", f"{CHANNEL.path}/close")


async def test_a_refused_open_fails_and_frees_the_channel(device, link) -> None:
    device.open_status = 403
    device.open_reply = "<ResponseStatus><statusCode>4</statusCode></ResponseStatus>"
    with pytest.raises(TalkError) as caught:
        await started(link, [])
    assert caught.value.reason == "talk_failed"
    assert device.requests[-1] == ("PUT", f"{CHANNEL.path}/close")
    assert not any(r[1].endswith("/audioData") for r in device.requests)


async def test_wrong_credentials_never_reach_the_upload(device) -> None:
    host, port = await device.start()
    async with aiohttp.ClientSession() as session:
        link = IsapiLink(session, Endpoint(host, port), device.username, "wrong")
        with pytest.raises(BadCredentials):
            await link.open_upload(f"{CHANNEL.path}/audioData")


async def test_an_unreachable_device() -> None:
    async with aiohttp.ClientSession() as session:
        link = IsapiLink(session, Endpoint("127.0.0.1", 9), "u", "p", connect_timeout=1)
        link._auth_checked = True  # the upload is what fails here, not the probe
        with pytest.raises(Unreachable):
            await link.open_upload("/ISAPI/System/TwoWayAudio/channels/1/audioData")


async def test_frames_beyond_the_backlog_are_dropped(device, link) -> None:
    session = await started(link, [])
    upload = session._upload
    assert upload is not None
    transport = upload._writer.transport
    real = transport.get_write_buffer_size
    transport.get_write_buffer_size = lambda: UPLOAD_BACKLOG + 1
    session.send(FRAME)
    assert session.dropped == len(FRAME)
    transport.get_write_buffer_size = real
    await session.close(TalkEnd.STOPPED)


def _channels(*channels: tuple[str, str]) -> str:
    """A list of two-way audio channels, each by its id and codec."""
    listed = "".join(
        f"<TwoWayAudioChannel><id>{channel_id}</id><enabled>false</enabled>"
        f"<audioCompressionType>{codec}</audioCompressionType></TwoWayAudioChannel>"
        for channel_id, codec in channels
    )
    return f"<TwoWayAudioChannelList {NS}>{listed}</TwoWayAudioChannelList>"


def test_the_first_g711_channel_is_the_one_to_talk_through() -> None:
    assert talk.parse_channels(parse(_channels(("1", "G.726"), ("2", "G.711alaw")))) == TalkChannel(
        "2", "G.711alaw"
    )
    assert talk.parse_channels(parse(_channels(("1", "G.726"), ("2", "AAC")))) is None
    assert talk.parse_channels(None) is None


@pytest.mark.parametrize(
    ("answer", "said"),
    [((200, _channels(("1", "G.726"))), "[('1', 'G.726')]"), ((404, ""), "no answer")],
)
async def test_a_device_without_a_g711_channel_gets_no_microphone(
    serve: Callable[[FakeIsapiDevice], Awaitable[TestServer]],
    caplog: pytest.LogCaptureFixture,
    answer: tuple[int, str],
    said: str,
) -> None:
    device = FakeIsapiDevice("door_station", overrides={talk.PATH: answer})
    server = await serve(device)
    caplog.set_level(logging.DEBUG, logger=talk.__name__)
    async with aiohttp.ClientSession() as session:
        link = IsapiLink(session, Endpoint("127.0.0.1", server.port), device.username, device.password)
        assert await talk.read(link) is None
    # Why, in the debug log
    assert f"has no G.711 two-way audio channel: {said}" in caplog.text


async def test_a_firmware_that_says_nothing_on_open(device, link) -> None:
    device.open_reply = ""
    session = await started(link, [])
    assert ("PUT", f"{CHANNEL.path}/audioData") in device.requests
    await session.close(TalkEnd.STOPPED)


async def test_a_talk_ended_before_it_opened(device, link) -> None:
    ends: list[TalkEnd] = []
    session = TwoWayAudio(link, CHANNEL, ends.append)
    await session.close(TalkEnd.UNLOADED)
    assert ends == [TalkEnd.UNLOADED]
    assert session.ended
    # The channel is freed all the same; nothing was opened
    assert device.requests[-1] == ("PUT", f"{CHANNEL.path}/close")
    assert not any(r[1].endswith(("/open", "/audioData")) for r in device.requests)


# --- a channel off from the factory ------------------------------------------------------


@pytest.mark.parametrize("enabled", ["false", "true"])
async def test_a_channel_off_from_the_factory_is_switched_on(serve, enabled: str) -> None:
    path = CHANNEL.path
    channel = f"<TwoWayAudioChannel><id>1</id><enabled>{enabled}</enabled></TwoWayAudioChannel>"
    fake = FakeIsapiDevice("door_station", documents={path: channel})
    server = await serve(fake)
    async with aiohttp.ClientSession() as session:
        link = IsapiLink(session, Endpoint("127.0.0.1", server.port), fake.username, fake.password)
        spoken = TwoWayAudio(link, CHANNEL, lambda _: None, switch_on=True)
        await spoken.open()
        await spoken.close(TalkEnd.STOPPED)
    written = [(where, body) for _, where, body in fake.writes if where == path]
    expected = [(path, channel.replace("false", "true"))] if enabled == "false" else []
    assert written == expected


@pytest.mark.parametrize(
    ("behaviours", "talks"),
    [
        (Behaviours(), True),
        (Behaviours(talk_channel=TalkChannelState.SWITCH_ON), True),
        (Behaviours(talk_path=TalkPath.NONE), False),
    ],
)
async def test_the_behaviours_of_the_speaker(serve, behaviours: Behaviours, *, talks: bool) -> None:
    """A model that refuses the channel it lists has no talk outside a call."""
    fake = FakeIsapiDevice("door_station")
    server = await serve(fake)
    async with aiohttp.ClientSession() as session:
        link = IsapiLink(session, Endpoint("127.0.0.1", server.port), fake.username, fake.password)
        door = Intercom(link, behaviours)
        channel = await door._read_talk()
        assert (channel is not None) is talks
        if channel is not None:
            spoken = door._new_talk(channel, lambda _: None)
            assert spoken._switch_on is (behaviours.talk_channel is TalkChannelState.SWITCH_ON)


async def _until(condition: Callable[[], object]) -> None:
    """Wait for what a task of the talk does."""
    async with asyncio.timeout(30):
        while not condition():  # noqa: ASYNC110 (no event announces it)
            await asyncio.sleep(0.01)


async def test_what_the_device_hears_comes_with_the_talk(device, link) -> None:
    """The same session is asked for the sound of the microphone, until the talk ends."""
    device.heard = FRAME * 2
    device.open_reply = f"<TwoWayAudioSession {NS}><sessionId>7</sessionId></TwoWayAudioSession>"
    heard = bytearray()
    session = TwoWayAudio(link, CHANNEL, lambda _: None, on_sound=heard.extend)
    assert not session.hearing
    await session.open()
    await _until(lambda: len(heard) == len(device.heard))
    assert bytes(heard) == FRAME * 2
    assert session.hearing
    assert ("GET", f"{CHANNEL.path}/audioData?sessionId=7") in device.requests
    session.send(FRAME)
    await session.close(TalkEnd.STOPPED)
    await _until(lambda: not session.hearing)
    await asyncio.wait_for(device.uploads_closed.wait(), 30)
    assert bytes(device.audio) == FRAME


async def test_a_device_that_says_nothing_of_what_it_hears_is_talked_to(device, link, caplog) -> None:
    """Refusing the sound of its microphone does not end the talk: the log says why it does not come."""
    heard = bytearray()
    ends: list[TalkEnd] = []
    session = TwoWayAudio(link, CHANNEL, ends.append, on_sound=heard.extend)
    await session.open()
    await _until(lambda: "does not come" in caplog.text)
    assert not session.hearing
    session.send(FRAME)
    await _until(lambda: bytes(device.audio) == FRAME)
    assert ends == []
    await session.close(TalkEnd.STOPPED)
    assert not heard


async def test_a_device_that_stops_hearing_is_talked_to(device, link, caplog) -> None:
    """The device may end the sound of its microphone alone."""
    caplog.set_level(logging.DEBUG, logger=talk.__name__)
    device.heard, device.stops_hearing = FRAME, True
    heard = bytearray()
    session = TwoWayAudio(link, CHANNEL, lambda _: None, on_sound=heard.extend)
    await session.open()
    await _until(lambda: "stopped sending what it hears" in caplog.text)
    assert bytes(heard) == FRAME
    assert not session.hearing
    assert not session.ended
    await session.close(TalkEnd.STOPPED)


async def test_a_camera_of_before_isapi_says_what_it_hears_elsewhere(device, link, monkeypatch) -> None:
    """Its CGI has a name for each way of the sound."""
    device.heard = FRAME
    monkeypatch.setattr(IsapiLink, "cgi", property(lambda _: True))
    heard = bytearray()
    session = TwoWayAudio(link, CHANNEL, lambda _: None, on_sound=heard.extend)
    await session.open()
    await _until(lambda: bytes(heard) == FRAME)
    assert ("GET", talk.CGI_HEAR) in device.requests
    await session.close(TalkEnd.STOPPED)
