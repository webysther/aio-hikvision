"""Two-way audio through the cloud of the Hik-Connect app, with a double of its server."""

from __future__ import annotations

import asyncio
import re
import struct
from typing import TYPE_CHECKING

import pytest

from aiohikvision import CloudAccount, Unreachable, Unsupported
from aiohikvision.cloud.app import talk as talk_module
from aiohikvision.cloud.app.talk import CloudTalk, Server, open_talk, read_codec, read_next_server
from aiohikvision.models.talk import TalkCodec
from tests.fakes import FakeTalkServer
from tests.fakes.app_cloud import SERIAL

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from aiohikvision.cloud.app.device import AppDevice
    from tests.fakes import FakeAppCloud

SOUND = b"\xd5" * 160


def message(kind: int, command: int, result: int = 0, body: bytes = b"") -> bytes:
    """Make a message of the server."""
    return struct.pack(">4I", kind, command, result, len(body)) + body


async def listen(talk: CloudTalk) -> tuple[list[bytes], bool]:
    """Return what is heard, and whether the talk ended with a failure."""
    heard = []
    try:
        async for sound in talk.received():
            heard.append(sound)  # noqa: PERF401  # kept when it fails
    except Unreachable:
        return heard, True
    return heard, False


@pytest.fixture
async def server() -> AsyncIterator[FakeTalkServer]:
    """Yield the server of the two-way audio."""
    async with FakeTalkServer() as fake:
        yield fake


@pytest.fixture
async def device(app_cloud: FakeAppCloud, account: CloudAccount, server: FakeTalkServer) -> AppDevice:
    """Return the door station, which talks there."""
    app_cloud.servers = {"ttsInfos": {SERIAL: {"domain": "localhost", "port": server.port}}}
    (found,) = await account.devices()
    return account.at(found)


async def test_a_talk(device: AppDevice, server: FakeTalkServer) -> None:
    """The sound goes both ways in the codec the device says, and the server is told when it ends."""
    async with asyncio.timeout(30), await device.talk(2) as talk:
        assert talk.codec is TalkCodec.G711_ALAW
        await talk.send(SOUND)
        async for heard in talk.received():  # noqa: B007  # the first one is enough
            break
        assert heard == SOUND
        for wrong in (b"", bytes(talk_module.MAX_SENT + 1)):
            with pytest.raises(ValueError, match="bytes of sound"):
                await talk.send(wrong)
    await talk.close()  # once more does nothing
    with pytest.raises(Unreachable, match="is over"):
        await talk.send(SOUND)
    await asyncio.sleep(0.02)
    (started,) = server.started
    address = f"tts://127.0.0.1:{server.port}/talk?dev={SERIAL}&chann=2&encodetype=1"
    assert started.startswith(f'{{\r\n"url":"{address}&authssn=stream-token-0&cln=55&talktype=0&tls=0",\r\n')
    assert [stopped.startswith(address) for stopped in server.stopped] == [True]


async def test_a_talk_sent_to_another_server(device: AppDevice, server: FakeTalkServer) -> None:
    """Once, with the address the answer gives; a second time is a refusal."""
    async with FakeTalkServer() as other:
        server.sends_to = other.port
        async with await device.talk():
            pass
        assert '"url":"tts://127.0.0.1:' in other.started[0]
        assert "/talk://" in other.started[0]
        other.sends_to = other.port
        with pytest.raises(Unreachable, match=r"refused the two-way audio \(2, 1, 6\)"):
            await device.talk()


@pytest.mark.parametrize("answer", [(2, 1, 5), (4, 1, 0), (2, 3, 0)])
async def test_a_talk_refused(
    device: AppDevice, server: FakeTalkServer, answer: tuple[int, int, int]
) -> None:
    """By the server, or the device behind it."""
    server.answer = (*answer, b"")
    with pytest.raises(Unreachable, match="refused"):
        await device.talk()


@pytest.mark.parametrize(
    ("ending", "shown"),
    [
        (message(2, 2), None),
        (message(6, 2), None),
        (message(4, 1, 7), r"ended the talk \(7\)"),
        (message(3, 3, 8), r"ended the talk \(8\)"),
        (struct.pack(">4I", 3, 1, 0, 1 << 30), "bytes in the two-way audio"),
    ],
)
async def test_how_a_talk_ends(
    device: AppDevice, server: FakeTalkServer, ending: bytes, shown: str | None
) -> None:
    """What came before is heard; a failure is raised, again for who reads or sends after it."""
    server.before = message(3, 1, 0, SOUND) + message(3, 1) + message(9, 9, 0, b"?") + ending
    async with asyncio.timeout(30), await device.talk() as talk:
        for expected in ([SOUND], []):
            assert await listen(talk) == (expected, shown is not None)
        assert re.search(shown or "", str(talk._failure))
        with pytest.raises(Unreachable, match=shown or "is over"):
            await talk.send(SOUND)


async def test_a_talk_that_is_cut(device: AppDevice, server: FakeTalkServer) -> None:
    """Whoever listens is told."""
    async with asyncio.timeout(30), await device.talk() as talk:
        server.cut()
        with pytest.raises(Unreachable, match="was cut"):
            async for _ in talk.received():
                pass


async def test_a_talk_cut_while_it_is_sent(device: AppDevice, monkeypatch: pytest.MonkeyPatch) -> None:
    """The one that speaks is told too."""
    async with await device.talk() as talk:

        async def fail() -> None:
            raise ConnectionResetError

        monkeypatch.setattr(talk._writer, "drain", fail)
        with pytest.raises(Unreachable, match="was cut"):
            await talk.send(SOUND)


async def test_a_reader_that_is_late(
    device: AppDevice, server: FakeTalkServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    """What does not fit is dropped."""
    monkeypatch.setattr(talk_module, "UNREAD_PACKETS", 2)
    server.before = message(3, 1, 0, SOUND) * 5 + message(2, 2)
    async with await device.talk() as talk:
        await talk._listening
        assert len([sound async for sound in talk.received()]) == 2


async def test_a_server_that_says_nothing(
    device: AppDevice, server: FakeTalkServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Neither for long, nor when it is not there, nor with too much."""
    server.answer = (2, 1, 0, bytes(talk_module.MAX_RECEIVED + 1))
    with pytest.raises(Unreachable, match="bytes in the two-way audio"):
        await device.talk()
    server.silent = True
    monkeypatch.setattr(talk_module, "ANSWER_WITHIN", 0.05)
    with pytest.raises(Unreachable, match="did not answer"):
        await device.talk()
    with pytest.raises(Unreachable, match="does not answer"):
        await open_talk(Server("127.0.0.1", 1, "tts://"))


async def test_a_device_that_does_not_talk(
    app_cloud: FakeAppCloud, device: AppDevice, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No server, or one whose name is not known."""

    async def unknown(*_args: object, **_options: object) -> None:
        raise OSError("no such name")  # noqa: EM101, TRY003

    monkeypatch.setattr(asyncio.get_running_loop(), "getaddrinfo", unknown)
    with pytest.raises(Unreachable, match="not found"):
        await device.talk()
    app_cloud.servers = {}
    with pytest.raises(Unsupported, match="no two-way audio"):
        await device.talk()


async def test_an_address_of_ipv6(
    account: CloudAccount, device: AppDevice, monkeypatch: pytest.MonkeyPatch
) -> None:
    """It goes in brackets."""

    async def six(*_args: object, **_options: object) -> list[object]:
        return [(None, None, None, None, ("2001:db8::1", 1, 0, 0))]

    monkeypatch.setattr(asyncio.get_running_loop(), "getaddrinfo", six)
    server = await talk_module.read_talk_server(device._route, SERIAL, 0)
    assert server.host == "2001:db8::1"
    assert server.address.startswith("tts://[2001:db8::1]:")
    assert account.refused is None


@pytest.mark.parametrize(
    ("answer", "codec"),
    [
        ("", TalkCodec.G711_ULAW),
        ("audio_code_value=2;", TalkCodec.G711_ALAW),
        ("audio_code_value= 99;x", TalkCodec.RAW),
        ("audio_code_value=77;", TalkCodec.G711_ULAW),
        ("audio_code_value=x;", TalkCodec.G711_ULAW),
        ("audio_code_value=2", TalkCodec.G711_ULAW),
        ("audio_code_type=G722", TalkCodec.G722),
        ("audio_code_type=OPUS_16", TalkCodec.OPUS_16),
        ("audio_code_type=G726_16", TalkCodec.G726),  # the first name found, as the app reads it
        ("audio_code_type=nothing", TalkCodec.G711_ULAW),
    ],
)
def test_the_codec_of_the_device(answer: str, codec: TalkCodec) -> None:
    """By its number or its name."""
    assert read_codec(answer) is codec


@pytest.mark.parametrize("answer", ["", "tts://192.0.2.1:0/talk://x", "tts://192.0.2.1:99999/talk://x"])
def test_a_next_server_that_is_none(answer: str) -> None:
    """It is not followed."""
    with pytest.raises(Unreachable, match="without a host or a port"):
        read_next_server(answer)


async def test_a_talk_closes_though_the_network_is_gone(
    device: AppDevice, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Saying goodbye may fail."""
    talk: CloudTalk = await device.talk()

    async def fail() -> None:
        raise ConnectionResetError

    monkeypatch.setattr(talk._writer, "drain", fail)
    await talk.close()
    assert talk._writer.is_closing()
