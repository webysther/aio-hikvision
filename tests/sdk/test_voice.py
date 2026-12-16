"""Talking through port 8000, on a double of a device that answers as Hikvision's SDK accepts."""

from __future__ import annotations

import asyncio
import logging
import struct
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import aiohttp
import pytest

from aiohikvision.isapi.wire.link import UPLOAD_BACKLOG, Endpoint
from aiohikvision.sdk import voice
from aiohikvision.sdk.frames import Command, Status
from aiohikvision.sdk.link import SdkLink
from aiohikvision.sdk.voice import VoiceTalk, read_voice_channel
from aiohikvision.sdk.voice_frames import SOUND_SIZE, VoiceCommand
from aiohikvision.services.intercom.talk import TalkChannel, TalkEnd, TalkError
from tests.fakes import FakeIsapiDevice, FakeSdkDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable

CHANNEL = TalkChannel("1", "G.711ulaw")
FRAME = bytes(range(SOUND_SIZE))
PACKET = b"\x00\x00\x00\x01" + FRAME
"""The frame as NET_DVR_VoiceComSendData sends it."""
HEARD = b"\xd5" * SOUND_SIZE


async def until(condition: Callable[[], object], timeout: float = 30.0) -> None:  # noqa: ASYNC109
    """Wait for what another task does."""
    async with asyncio.timeout(timeout):
        while not condition():  # noqa: ASYNC110  # told by no event
            await asyncio.sleep(0.005)


@dataclass
class FakeVoice:
    """The device's side of a voice."""

    status: int = Status.OK
    says: list[bytes] = field(default_factory=list)
    """The packets it sends once the voice is open."""
    hangs_up: bool = False
    """It closes the voice after them."""
    asked: list[bytes] = field(default_factory=list)
    """The bodies that opened a voice."""
    sound: bytearray = field(default_factory=bytearray)
    """What came after."""
    closed: bool = False
    """The voice is over."""

    async def serve(self, body: bytes, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        """Serve one voice, until the client closes it."""
        self.asked.append(body)
        writer.write(FakeSdkDevice.frame(self.status) + b"".join(self.says))
        while not self.hangs_up and (chunk := await reader.read(4096)):
            self.sound += chunk
        self.closed = True


@pytest.fixture
async def device() -> AsyncIterator[FakeSdkDevice]:
    """Yield the port 8000 of a device."""
    async with FakeSdkDevice(FakeIsapiDevice("door_station")) as fake:
        yield fake


@pytest.fixture
def speaker(device: FakeSdkDevice) -> FakeVoice:
    """Return the voice of the device."""
    fake = FakeVoice()
    device.channels[VoiceCommand.TALK] = fake.serve
    return fake


@pytest.fixture
async def link(device: FakeSdkDevice) -> AsyncIterator[SdkLink]:
    """Yield a link to it."""
    async with aiohttp.ClientSession() as session:
        account = {"username": device.isapi.username, "password": device.isapi.password}
        link = SdkLink(session, Endpoint("127.0.0.1", device.port), **account)
        yield link
        await link.close()


@pytest.fixture
def ends() -> list[TalkEnd]:
    """Return why the voice ended, each time it was told."""
    return []


# ------------------------------------------------------------------- the codec


@pytest.mark.parametrize(
    ("status", "body", "channel"),
    [
        (Status.OK, b"\x01" + bytes(7), TalkChannel("2", "G.711ulaw")),
        (Status.OK, b"\x02" + bytes(7), TalkChannel("2", "G.711alaw")),
        (Status.OK, bytes(8), None),
        (Status.OK, b"", None),
        (0x0D, b"\x01", None),
    ],
)
async def test_the_codec_of_a_channel(
    device: FakeSdkDevice, link: SdkLink, status: int, body: bytes, channel: TalkChannel | None
) -> None:
    """Only G.711 can be talked in; a device that refuses the question is sent G.722 by the SDK."""
    asked: list[bytes] = []

    def answer(question: bytes) -> tuple[int, bytes]:
        asked.append(question)
        return status, body

    device.handlers[VoiceCommand.CODEC] = answer
    assert await read_voice_channel(link, 2) == channel
    assert asked == [bytes.fromhex("0000000101") + bytes(31)]


# ------------------------------------------------------------------- the voice


async def test_a_voice_both_ways(
    device: FakeSdkDevice, speaker: FakeVoice, link: SdkLink, ends: list[TalkEnd]
) -> None:
    """The speaker gets the packets of the SDK; the microphone comes back; closing ends it, once."""
    empty = struct.pack(">II", 8, 0)
    speaker.says = [empty, struct.pack(">II", 8 + len(HEARD), 0) + HEARD]
    heard: list[bytes] = []
    talk = VoiceTalk(link, CHANNEL, ends.append, heard.append)
    await talk.open()
    assert (talk.codec, talk.ended) == ("G.711ulaw", False)
    talk.send(FRAME[:100])
    talk.send(FRAME[100:] + FRAME)
    await until(lambda: len(speaker.sound) == 2 * len(PACKET) and heard)
    assert (bytes(speaker.sound), heard) == (PACKET * 2, [HEARD])
    await talk.close(TalkEnd.STOPPED)
    await until(lambda: speaker.closed)
    await talk.close(TalkEnd.UNLOADED)
    talk.send(FRAME)
    assert (ends, talk.sent, talk.dropped) == ([TalkEnd.STOPPED], 2 * SOUND_SIZE, 0)
    # Nothing else was said to the device: no ISAPI request, no command to stop
    assert speaker.asked == [bytes(4)]
    assert device.commands == [VoiceCommand.TALK]
    assert device.isapi.requests == []


async def test_recorded_sound_is_all_sent_before_the_end(
    speaker: FakeVoice, link: SdkLink, ends: list[TalkEnd]
) -> None:
    """``play`` keeps the pace of the speaker, and closing right after it loses nothing."""
    talk = VoiceTalk(link, CHANNEL, ends.append)
    await talk.open()
    loop = asyncio.get_running_loop()
    began = loop.time()
    await talk.play(FRAME * 5)
    # The last frame leaves 80 ms after the first
    assert loop.time() - began >= 0.07
    await talk.close(TalkEnd.STOPPED)
    await until(lambda: speaker.closed)
    assert bytes(speaker.sound) == PACKET * 5


async def test_the_device_ends_the_voice(speaker: FakeVoice, link: SdkLink, ends: list[TalkEnd]) -> None:
    """Closing the connection is how it says so; its sound goes nowhere without who asks for it."""
    speaker.says = [struct.pack(">II", 8 + len(HEARD), 0) + HEARD]
    speaker.hangs_up = True
    talk = VoiceTalk(link, CHANNEL, ends.append)
    await talk.open()
    await until(lambda: ends)
    assert (ends, talk.ended) == ([TalkEnd.DEVICE], True)


async def test_a_device_gone_silent(
    speaker: FakeVoice, link: SdkLink, ends: list[TalkEnd], monkeypatch: pytest.MonkeyPatch
) -> None:
    """One unplugged closes nothing: hearing nothing from it ends the voice, as for the SDK."""
    assert voice.SILENT_FOR == 30
    monkeypatch.setattr(voice, "SILENT_FOR", 0.05)
    await VoiceTalk(link, CHANNEL, ends.append).open()
    await until(lambda: ends)
    assert ends == [TalkEnd.DEVICE]
    await until(lambda: speaker.closed)


async def test_sound_is_dropped_when_the_device_lags(
    speaker: FakeVoice, link: SdkLink, ends: list[TalkEnd], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A voice that waits for the device would be heard late: what it cannot take is dropped."""
    talk = VoiceTalk(link, CHANNEL, ends.append)
    await talk.open()
    talk.send(FRAME)
    await until(lambda: len(speaker.sound) == len(PACKET))
    monkeypatch.setattr(voice, "UPLOAD_BACKLOG", -1)
    talk.send(FRAME)
    monkeypatch.setattr(voice, "UPLOAD_BACKLOG", UPLOAD_BACKLOG)
    talk.send(FRAME)
    assert (talk.sent, talk.dropped) == (2 * SOUND_SIZE, SOUND_SIZE)
    await talk.close(TalkEnd.REPLACED)
    assert ends == [TalkEnd.REPLACED]


async def test_a_refused_voice(
    speaker: FakeVoice, link: SdkLink, ends: list[TalkEnd], caplog: pytest.LogCaptureFixture
) -> None:
    """A device that is busy, or has no voice, says so in the first answer: the talk fails as over ISAPI."""
    caplog.set_level(logging.DEBUG)
    speaker.status = 0x0D
    talk = VoiceTalk(link, CHANNEL, ends.append)
    with pytest.raises(TalkError, match="talk_failed"):
        await talk.open()
    await until(lambda: speaker.closed)
    assert "does not support it" in caplog.text
    talk.send(FRAME)
    await talk.close(TalkEnd.UNLOADED)
    assert (talk.sent, ends) == (0, [TalkEnd.UNLOADED])


async def test_a_person_s_voice_is_never_logged(
    speaker: FakeVoice, link: SdkLink, ends: list[TalkEnd], caplog: pytest.LogCaptureFixture
) -> None:
    """The log counts the bytes; it never holds them."""
    caplog.set_level(logging.DEBUG)
    speaker.says = [struct.pack(">II", 8 + len(HEARD), 0) + HEARD]
    heard: list[bytes] = []
    talk = VoiceTalk(link, CHANNEL, ends.append, heard.append)
    await talk.open()
    talk.send(b"\x2a" * SOUND_SIZE)
    await until(lambda: heard and speaker.sound)
    await talk.close(TalkEnd.STOPPED)
    assert "160 bytes sent, 0 dropped" in caplog.text
    assert not any(
        said in caplog.text for said in (repr(b"\x2a" * 8)[2:-1], repr(HEARD[:4])[2:-1], "2a2a", "d5d5")
    )


async def test_the_session_goes_on_after_a_voice(
    device: FakeSdkDevice, speaker: FakeVoice, link: SdkLink, ends: list[TalkEnd]
) -> None:
    """A voice has a connection of its own: the link answers requests while it is open, and after."""
    talk = VoiceTalk(link, CHANNEL, ends.append)
    await talk.open()
    await link.call("GET", "/ISAPI/System/deviceInfo")
    await talk.close(TalkEnd.STOPPED)
    await link.call("GET", "/ISAPI/System/deviceInfo")
    assert device.commands == [VoiceCommand.TALK, Command.GET, Command.GET]
    assert speaker.asked == [bytes(4)]
