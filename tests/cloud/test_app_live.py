"""Live video through the cloud of the Hik-Connect app, from a double of its servers."""

from __future__ import annotations

import asyncio
import base64
import logging
from contextlib import aclosing
from typing import TYPE_CHECKING

import pytest

from aiohikvision import CloudAccount, Unreachable, Unsupported, VerificationCodeNeeded
from aiohikvision.cloud.app import live
from aiohikvision.cloud.app.live import Clock, read_media
from aiohikvision.media.webcodecs import DecoderConfig, VideoChunk
from tests.cloud.test_app_video import (
    CODE,
    IDR_ENCRYPTED,
    SPS_ENCRYPTED,
    packets,
    pictures,
)
from tests.fakes import FakeStreamServer
from tests.fakes.app_cloud import SERIAL
from tests.fakes.app_servers import START, encryption_extension, frame, next_package, public_key, rtp

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, AsyncIterator

    from aiohikvision.cloud.app.device import AppDevice
    from tests.fakes import FakeAppCloud

type Parts = list[DecoderConfig | VideoChunk]

LIST = "/v3/userdevices/v1/devices/pagelist"
SMALL = 1000


@pytest.fixture(autouse=True)
def _no_wait(monkeypatch: pytest.MonkeyPatch) -> None:
    """Try again at once."""
    monkeypatch.setattr(live, "RETRY_AFTER", 0.0)


@pytest.fixture
async def stream() -> AsyncIterator[FakeStreamServer]:
    """Yield the servers of the video, with four pictures."""
    sent = [packet for n, data in enumerate(pictures()) for packet in packets(data, 3600 * n, size=SMALL)]
    async with FakeStreamServer(sent) as server:
        yield server


@pytest.fixture
async def device(app_cloud: FakeAppCloud, account: CloudAccount, stream: FakeStreamServer) -> AppDevice:
    """Return the door station, whose video is there, encrypted on its way."""
    app_cloud.servers = {
        "VTM": {SERIAL: {"domain": "127.0.0.1", "port": stream.port}},
        "TTS": {SERIAL: {"publicKey": {"key": base64.b64encode(public_key()).decode(), "version": 2}}},
    }
    (found,) = await account.devices()
    return account.at(found)


async def play(parts: AsyncGenerator[DecoderConfig | VideoChunk], count: int) -> Parts:
    """Read some parts of a stream."""
    async with asyncio.timeout(10), aclosing(parts) as reading:
        read: Parts = []
        async for part in reading:
            read.append(part)
            if len(read) == count:
                break
    return read


def check(read: Parts) -> None:
    """Check the first pictures against what was sent."""
    assert isinstance(read[0], DecoderConfig)
    assert read[0].codec.startswith("avc1.")
    chunks = [part for part in read if isinstance(part, VideoChunk)]
    assert [chunk.data for chunk in chunks] == pictures()[: len(chunks)]
    assert [chunk.timestamp_us for chunk in chunks] == [0, 40_000, 80_000][: len(chunks)]
    assert chunks[0].keyframe


# ---------------------------------------------------------------------- play


@pytest.mark.parametrize("chunked", [True, False])
async def test_an_encrypted_stream(device: AppDevice, stream: FakeStreamServer, chunked: bool) -> None:
    """The first server sends to the second, which brings the key of the media."""
    stream.chunked = chunked
    check(await play(device.live(), 4))
    assert stream.encrypted == [True, True]
    address = bytes(stream.asked[0][1])
    assert address == stream.asked[1][1]
    assert address.startswith(
        f"ysproto://127.0.0.1:{stream.port}/live?dev={SERIAL}&chn=1&stream=1&cln=55".encode()
    )
    assert b"ssn=stream-token-0&biz=1&vip=0&timestamp=" in address
    assert address.endswith(b"&ecdh=1")
    await asyncio.sleep(0.05)
    assert stream.codes[-1] == 0x130  # the server is told to stop


async def test_a_stream_in_clear(device: AppDevice, stream: FakeStreamServer) -> None:
    """The way left when the encrypted one fails, with a token of its own."""
    stream.takes_encrypted = False
    check(await play(device.live(main=False), 4))
    assert stream.encrypted == [True, False, False]
    assert b"stream=2" in bytes(stream.asked[0][1])
    assert b"ssn=stream-token-1" in bytes(stream.asked[0][1])
    assert b"ecdh" not in bytes(stream.asked[0][1])


async def test_the_server_another_request_names(
    app_cloud: FakeAppCloud, device: AppDevice, stream: FakeStreamServer
) -> None:
    """A device whose list names none, nor a key."""
    app_cloud.servers = {}
    app_cloud.stream_server = {"domain": "127.0.0.1", "port": str(stream.port)}
    check(await play(device.live(), 2))
    assert stream.encrypted == [False, False]
    app_cloud.stream_server = None
    with pytest.raises(Unsupported, match="no live video"):
        await play(device.live(), 1)


async def test_a_stream_that_is_cut(device: AppDevice, stream: FakeStreamServer) -> None:
    """It connects again, and the time goes on."""
    stream.then = "cut"
    read = await play(device.live(), 8)
    chunks = [part for part in read if isinstance(part, VideoChunk)]
    assert len(chunks) == 7  # its configuration is said once
    times = [chunk.timestamp_us for chunk in chunks]
    assert times == sorted(set(times))
    assert chunks[3].keyframe


async def test_what_is_no_media(device: AppDevice, stream: FakeStreamServer) -> None:
    """Other messages, and packages that cannot be read, are passed over."""
    stream.noise = [
        frame(b"", 0, 0x200),
        frame(next_package(bytes(32), 5, b"of another session"), 0x0B, 0),
        frame(rtp(b"", 1) + b"\x24\x02", 0x0C, 0),
        frame(rtp(b"\x41 a picture nobody can start at", 1), 0x01, 0),
    ]
    check(await play(device.live(), 4))


def test_media_without_an_envelope() -> None:
    """A frame with a message is none."""
    assert read_media(None, 0x0B, b"x") is None
    assert read_media(None, 0x01, b"x") == b"x"


# ------------------------------------------------------------------ failures


@pytest.mark.parametrize(
    ("change", "shown"),
    [
        ({"first_result": 5404}, "refused the stream (5404)"),
        ({"gives_server": False}, "refused the stream (5302)"),
        ({"second_result": 5402}, "refused it (5402)"),
        ({"packets": [], "then": "end"}, "ended the stream (5500)"),
        ({"packets": [], "then": "cut"}, "bytes read"),
    ],
)
async def test_a_stream_that_never_plays(
    device: AppDevice, stream: FakeStreamServer, change: dict[str, object], shown: str
) -> None:
    """It is tried three times; the last reason is said."""
    for name, value in change.items():
        setattr(stream, name, value)
    with pytest.raises(Unreachable) as caught:
        await play(device.live(), 1)
    assert shown in str(caught.value)
    assert "after 3 tries" in str(caught.value)


async def test_no_tokens(app_cloud: FakeAppCloud, device: AppDevice) -> None:
    """Without one there is nothing to ask for."""
    app_cloud.raw["/api/user/token/get"] = (200, {})
    with pytest.raises(Unreachable, match="no token"):
        await play(device.live(), 1)
    app_cloud.raw["/api/user/token/get"] = (200, {"tokenArray": ["stream-token-x"]})
    read = await play(device.live(), 1)  # one token is enough for the encrypted try
    assert isinstance(read[0], DecoderConfig)


async def test_a_stream_that_falls_silent(
    device: AppDevice, stream: FakeStreamServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Without pictures it is lost, though the server answers."""
    monkeypatch.setattr(live, "SILENT_FOR", 0.2)
    monkeypatch.setattr(live, "KEEP_ALIVE_EVERY", 0.02)
    stream.packets = []
    with pytest.raises(Unreachable, match="fell silent"):
        await play(device.live(), 1)
    assert stream.codes.count(0x132) > 3  # it was told all along that somebody watches
    stream.answers_keep_alive = False
    with pytest.raises(Unreachable):
        await play(device.live(), 1)


async def test_what_comes_is_another_thing(device: AppDevice, stream: FakeStreamServer) -> None:
    """A server that is none of the cloud's."""
    stream.noise = [b"HTTP/1.1 400 Bad request\r\n"]
    with pytest.raises(Unreachable, match="no frame of the cloud"):
        await play(device.live(), 1)


async def test_pictures_nobody_can_start_at(
    device: AppDevice, stream: FakeStreamServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    """They are waited through for a while."""
    monkeypatch.setattr(live, "MAX_SKIPPED", 2)
    stream.packets = [rtp(b"\x41 no key picture", number) for number in range(5)]
    with pytest.raises(Unreachable, match="can start at"):
        await play(device.live(), 1)


# ----------------------------------------------------------------- encrypted


@pytest.mark.parametrize("code", [CODE, None, "GHIJKL"])
async def test_video_the_device_encrypts(
    account: CloudAccount,
    device: AppDevice,
    stream: FakeStreamServer,
    monkeypatch: pytest.MonkeyPatch,
    code: str | None,
) -> None:
    """The verification code reads it; without it, or with another, the fault says so at once."""
    monkeypatch.setattr(live, "MAX_SKIPPED", 2)
    monkeypatch.setattr(live, "video_codec", lambda _codec, _data: "avc1.test")
    extension = encryption_extension()
    stream.packets = [
        rtp(unit, time, extension=extension) for time in range(6) for unit in (SPS_ENCRYPTED, IDR_ENCRYPTED)
    ]
    monkeypatch.setattr(live, "key_fits", lambda _codec, _data: None)
    reading = account.at(device.device, verification_code=code).live()
    if code != CODE:
        with pytest.raises(VerificationCodeNeeded):
            await play(reading, 1)
        assert len(stream.asked) == 2
        return
    _, chunk = await play(reading, 2)
    assert isinstance(chunk, VideoChunk)
    assert chunk.data.startswith(START + b"\x67\x01\x02")


async def test_a_wrong_code_seen_in_a_key_picture(
    account: CloudAccount, device: AppDevice, stream: FakeStreamServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    """H.265 keeps its headers in clear: the parameter set tells."""
    monkeypatch.setattr(live, "key_fits", lambda _codec, _data: False)
    stream.packets = [rtp(SPS_ENCRYPTED, 1, extension=encryption_extension())]
    stream.packets += [rtp(IDR_ENCRYPTED, time, extension=encryption_extension()) for time in (1, 2)]
    with pytest.raises(VerificationCodeNeeded, match="cannot be read with"):
        await play(account.at(device.device, verification_code=CODE).live(), 1)


async def test_nothing_secret_is_logged(
    device: AppDevice, stream: FakeStreamServer, caplog: pytest.LogCaptureFixture
) -> None:
    """Neither a token nor the serial number of the device."""
    caplog.set_level(logging.DEBUG, "aiohikvision")
    stream.takes_encrypted = False
    stream.first_result = 1
    with pytest.raises(Unreachable) as caught:
        await play(device.live(), 1)
    for secret in ("stream-token", SERIAL):
        assert secret not in caplog.text + str(caught.value)


# --------------------------------------------------------------------- clock


def test_the_clock_never_goes_back() -> None:
    """Other clocks, a jump and a picture without a time go on from the last one."""
    clock = Clock()
    times = [clock.at(time) for time in (1000, 4600, 8200, None, 100, 3700, 3700 + 100 * 90_000, 1)]
    assert times == [number * 40_000 for number in range(8)]
