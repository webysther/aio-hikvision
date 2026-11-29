"""Live video: one RTSP session per stream for its viewers, each at its own pace."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest

from aiohikvision import (
    AudioChunk,
    DecoderConfig,
    LiveHub,
    RtspError,
    SessionBudget,
    SessionsExhausted,
    UnsupportedCodec,
    VideoChunk,
)
from aiohikvision.rtsp.live import Admission, LiveItem, LiveView
from tests.fakes.rtsp import IDR, PPS, SPS, sdp
from tests.rtsp.conftest import until

if TYPE_CHECKING:
    from tests.fakes.rtsp import FakeRtspServer

CONFIG = DecoderConfig.of(SPS, PPS)
KEY = len(IDR).to_bytes(4) + IDR


async def read(view: LiveView, count: int) -> list[LiveItem]:
    """Read some items of a viewer."""
    async with asyncio.timeout(2):
        return [await anext(view) for _ in range(count)]


def kinds(items: list[LiveItem]) -> list[str]:
    """Name each item: config, key, delta, sound."""
    names = []
    for item in items:
        if isinstance(item, DecoderConfig):
            names.append("config")
        elif isinstance(item, VideoChunk):
            names.append("key" if item.keyframe else "delta")
        else:
            names.append("sound")
    return names


async def test_viewers_share_a_session(camera: FakeRtspServer) -> None:
    """Two viewers of a stream: one session; each gets the configuration, then the pictures."""
    hub = LiveHub()
    async with hub.view(camera.url()) as first, hub.view(camera.url()) as second:
        assert first.stream == camera.url(account=False)
        assert hub.streams == (first.stream,)
        await until(lambda: camera.playing)
        await camera.picture(key=True)
        await camera.picture()
        for view in (first, second):
            config, key, delta = await read(view, 3)
            assert config == CONFIG
            assert isinstance(key, VideoChunk)
            assert (key.keyframe, key.timestamp_us, key.data) == (True, 0, KEY)
            assert isinstance(delta, VideoChunk)
            assert (delta.keyframe, delta.timestamp_us) == (False, 33_333)
    assert len(camera.players) == 1
    await hub.close()


async def test_a_new_viewer_starts_at_once(camera: FakeRtspServer) -> None:
    """A viewer that comes later gets the pictures from the last key picture, not a wait for the next."""
    hub = LiveHub()
    async with hub.view(camera.url()) as first:
        await until(lambda: camera.playing)
        await camera.picture(key=True)
        await camera.picture()
        await read(first, 3)
        async with hub.view(camera.url()) as late:
            assert kinds(await read(late, 3)) == ["config", "key", "delta"]
    await hub.close()


async def test_a_slow_viewer_starts_again_at_a_key_picture(camera: FakeRtspServer) -> None:
    """Past ``max_lag`` unread pictures, what it holds is dropped until the next key picture."""
    hub = LiveHub(max_lag=2)
    async with hub.view(camera.url()) as view:
        await until(lambda: camera.playing)
        await camera.picture(key=True)
        for _ in range(3):
            await camera.picture()
        await until(lambda: view.skipped == 1)
        await camera.picture()  # still waiting for a key picture: not kept
        await camera.picture(key=True)
        assert kinds(await read(view, 2)) == ["config", "key"]
    await hub.close()


async def test_sound_for_the_viewers_that_ask(camera: FakeRtspServer) -> None:
    """With ``audio``, G.711 chunks follow the pictures; without it, only pictures."""
    hub = LiveHub()
    async with hub.view(camera.url(), audio=True) as hearing, hub.view(camera.url()) as deaf:
        await until(lambda: camera.playing)
        await camera.sound()  # before the first picture: not kept
        await camera.picture(key=True)
        await camera.sound()
        await camera.picture()
        items = await read(hearing, 4)
        assert kinds(items) == ["config", "key", "sound", "delta"]
        assert items[2] == AudioChunk(33_000, "ulaw", b"\xff" * 160)  # its clock began at the first sound
        assert kinds(await read(deaf, 3)) == ["config", "key", "delta"]
    await hub.close()


async def test_parameter_sets_from_the_description(camera: FakeRtspServer) -> None:
    """A stream that sends its parameter sets only in its description is decoded with them."""
    hub = LiveHub()
    async with hub.view(camera.url()) as view:
        await until(lambda: camera.playing)
        await camera.picture(key=True, in_band=False)
        assert kinds(await read(view, 2)) == ["config", "key"]
    await hub.close()


async def test_no_configuration_no_pictures(camera: FakeRtspServer) -> None:
    """Without parameter sets anywhere, nothing can decode the pictures: none are handed on."""
    camera.description = sdp(sprop=False)
    hub = LiveHub()
    async with hub.view(camera.url()) as view:
        await until(lambda: camera.playing)
        await camera.picture(key=True, in_band=False)
        await camera.picture(key=True)
        assert kinds(await read(view, 2)) == ["config", "key"]
    await hub.close()


async def test_a_group_too_big_to_replay(camera: FakeRtspServer) -> None:
    """Past ``max_gop_bytes``, a new viewer waits for the next key picture instead."""
    hub = LiveHub(max_gop_bytes=len(KEY) + 10)
    async with hub.view(camera.url()) as first:
        await until(lambda: camera.playing)
        await camera.picture(key=True)
        await camera.picture()
        await read(first, 3)
        async with hub.view(camera.url()) as late:
            await camera.picture()
            await camera.picture(key=True)
            assert kinds(await read(late, 2)) == ["config", "key"]
    await hub.close()


async def test_an_idle_session_ends(camera: FakeRtspServer) -> None:
    """Without viewers the session stays ``idle`` seconds, for one that comes back, then ends."""
    hub = LiveHub(idle=0.2)
    async with hub.view(camera.url()):
        await until(lambda: camera.playing)
    async with hub.view(camera.url()):
        assert len(camera.players) == 1  # the same session
    await until(lambda: "TEARDOWN" in camera.methods())
    await until(lambda: not hub.streams)
    await hub.close()


async def test_the_budget_of_sessions(camera: FakeRtspServer) -> None:
    """Past its budget, a stream not open yet is refused; one open is shared."""
    hub = LiveHub(budget=SessionBudget(1))
    async with hub.view(camera.url()):
        with pytest.raises(SessionsExhausted):
            async with hub.view(camera.url("/Streaming/Channels/102")):
                pass
        async with hub.view(camera.url()):
            pass
    await hub.close()
    budget = SessionBudget(2)
    assert budget.admit(["a"], "a") is Admission.SHARE
    assert budget.admit(["a"], "b") is Admission.OPEN
    assert budget.admit(["a", "b"], "c") is Admission.REFUSE


async def test_another_codec(camera: FakeRtspServer) -> None:
    """An H.265 stream: its viewers hear why, to fall back to another player."""
    camera.description = sdp("H265")
    hub = LiveHub()
    async with hub.view(camera.url()) as view:
        with pytest.raises(UnsupportedCodec, match="H265") as refused:
            await read(view, 1)
    assert refused.value.encoding == "H265"
    await hub.close()


async def test_the_device_refuses(camera: FakeRtspServer) -> None:
    """What ends the session ends every viewer with it; the next viewer opens a new one."""
    hub = LiveHub()
    async with hub.view(camera.url()) as first, hub.view(camera.url()) as second:
        await until(lambda: camera.playing)
        camera.hang_up()
        for view in (first, second):
            with pytest.raises(RtspError, match="closed"):
                await read(view, 1)
        assert not hub.streams
    async with hub.view(camera.url()):
        assert hub.streams
    await hub.close()


async def test_closing_the_hub(camera: FakeRtspServer) -> None:
    """When the hub closes, its viewers stop reading."""
    hub = LiveHub()
    async with hub.view(camera.url()) as view:
        await until(lambda: camera.playing)
        await hub.close()
        assert [item async for item in view] == []
    await until(lambda: "TEARDOWN" in camera.methods())


async def test_an_address_read_on_entering(camera: FakeRtspServer) -> None:
    """The address may come from a coroutine, read when the viewer enters."""
    hub = LiveHub()

    async def address() -> str:
        return camera.url()

    view = hub.view(address)
    assert view.stream is None
    async with view:
        assert view.stream == camera.url(account=False)
    await hub.close()


async def test_junk_on_the_channels(camera: FakeRtspServer) -> None:
    """RTCP, frames of channels not set up, and what is no RTP are skipped."""
    hub = LiveHub()
    async with hub.view(camera.url()) as view:
        await until(lambda: camera.playing)
        await camera.frame(1, b"\x80\xc9\x00\x01\x00\x00\x00\x01")
        await camera.frame(0, b"junk")
        await camera.frame(4, b"\x80\x60" + bytes(10))
        await camera.picture(key=True)
        assert kinds(await read(view, 2)) == ["config", "key"]
    await hub.close()


async def test_a_stream_without_sound(camera: FakeRtspServer) -> None:
    """Only the video is set up when the stream has no G.711 sound."""
    camera.description = sdp(audio=False)
    hub = LiveHub()
    async with hub.view(camera.url(), audio=True) as view:
        await until(lambda: camera.playing)
        await camera.picture(key=True)
        assert kinds(await read(view, 2)) == ["config", "key"]
    assert camera.methods().count("SETUP") == 1
    await hub.close()


async def test_the_device_hangs_up_while_idle(camera: FakeRtspServer) -> None:
    """A session that ends while it waits for viewers is gone at once."""
    hub = LiveHub(idle=60)
    async with hub.view(camera.url()):
        await until(lambda: camera.playing)
    camera.hang_up()
    await until(lambda: not hub.streams)
    await hub.close()
