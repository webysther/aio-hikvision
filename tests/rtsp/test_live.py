"""Live video: one RTSP session per stream for its viewers, each at its own pace (read with PyAV)."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import av
import av.error
import pytest
from yarl import URL

from aiohikvision import (
    AudioChunk,
    AudioConfig,
    DecoderConfig,
    LiveHub,
    RtspAuthFailed,
    RtspError,
    SessionBudget,
    SessionsExhausted,
    UnsupportedCodec,
    VideoChunk,
)
from aiohikvision.media.webcodecs import JPEG, h264_codec, has_parameter_sets
from aiohikvision.rtsp.live import Admission, LiveItem, LiveView
from aiohikvision.rtsp.source import scrub, without_account
from tests.fakes.rtsp import SPS, sdp
from tests.fakes.video import write_file
from tests.rtsp.conftest import until

if TYPE_CHECKING:
    from pathlib import Path

    from tests.fakes.rtsp import FakeRtspServer

CONFIG = DecoderConfig(h264_codec(SPS))
START = b"\x00\x00\x00\x01"


async def read(view: LiveView, count: int) -> list[LiveItem]:
    """Read some items of a viewer."""
    async with asyncio.timeout(30):
        return [await anext(view) for _ in range(count)]


async def read_all(view: LiveView) -> list[LiveItem]:
    """Read a viewer until its stream ends."""
    async with asyncio.timeout(30):
        return [item async for item in view]


def kinds(items: list[LiveItem]) -> list[str]:
    """Name each item: config, key, delta, sound config, sound."""
    names = []
    for item in items:
        if isinstance(item, DecoderConfig):
            names.append("config")
        elif isinstance(item, AudioConfig):
            names.append("sound config")
        elif isinstance(item, VideoChunk):
            names.append("key" if item.keyframe else "delta")
        else:
            names.append("sound")
    return names


def video(items: list[LiveItem]) -> list[str]:
    """Name the items of the video only."""
    return [name for name in kinds(items) if name in {"config", "key", "delta"}]


async def test_viewers_share_a_session(camera: FakeRtspServer) -> None:
    """Two viewers of a stream: one session; each gets the configuration, then the pictures."""
    hub = LiveHub()
    async with hub.view(camera.url()) as first, hub.view(camera.url()) as second:
        assert first.stream == camera.url(account=False)
        assert hub.streams == (first.stream,)
        await until(lambda: camera.playing)
        await camera.picture(key=True)
        await camera.picture()
        await camera.flush()
        for view in (first, second):
            config, key, delta = await read(view, 3)
            assert config == CONFIG
            assert isinstance(key, VideoChunk)
            assert (key.keyframe, key.timestamp_us) == (True, 0)
            assert key.data.startswith(START + SPS)  # Annex B, the parameter sets in band
            assert isinstance(delta, VideoChunk)
            assert (delta.keyframe, delta.timestamp_us) == (False, 33_333)
    assert len(camera.players) == 1
    # The account went in the digest answer only, once
    assert camera.failed_logins == 0
    await hub.close()


async def test_a_new_viewer_starts_at_once(camera: FakeRtspServer) -> None:
    """A viewer that comes later gets the pictures from the last key picture, not a wait for the next."""
    hub = LiveHub()
    async with hub.view(camera.url()) as first:
        await until(lambda: camera.playing)
        await camera.picture(key=True)
        await camera.picture()
        await camera.flush()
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
        await camera.flush()
        assert kinds(await read(view, 2)) == ["config", "key"]
    await hub.close()


async def test_sound_for_the_viewers_that_ask(camera: FakeRtspServer) -> None:
    """With ``audio``, the sound's configuration then G.711 chunks; without it, only pictures."""
    hub = LiveHub()
    async with hub.view(camera.url(), audio=True) as hearing, hub.view(camera.url()) as deaf:
        await until(lambda: camera.playing)
        await camera.picture(key=True)
        await camera.picture()
        await camera.sound()
        await camera.sound()
        await camera.flush()
        items = await read(hearing, 6)
        assert video(items) == ["config", "key", "delta"]
        assert AudioConfig("ulaw", 8000, 1) in items
        sound = [item for item in items if isinstance(item, AudioChunk)]
        assert [len(chunk.data) for chunk in sound] == [160, 160]
        assert kinds(await read(deaf, 3)) == ["config", "key", "delta"]
    await hub.close()


async def test_parameter_sets_from_the_description(camera: FakeRtspServer) -> None:
    """A stream that sends its parameter sets only in its description gets them in band."""
    hub = LiveHub()
    async with hub.view(camera.url()) as view:
        await until(lambda: camera.playing)
        await camera.picture(key=True, in_band=False)
        await camera.flush()
        config, key = await read(view, 2)
        assert config == CONFIG
        assert isinstance(key, VideoChunk)
        assert has_parameter_sets("h264", key.data)
    await hub.close()


async def test_no_parameter_sets_no_pictures(camera: FakeRtspServer) -> None:
    """Without parameter sets anywhere, nothing can decode the pictures: none until some come."""
    camera.description = sdp(sprop=False)
    hub = LiveHub()
    async with hub.view(camera.url()) as view:
        await until(lambda: camera.playing)
        await camera.picture(key=True, in_band=False)
        await camera.picture(key=True)
        await camera.flush()
        config, key = await read(view, 2)
        assert config == CONFIG
        assert isinstance(key, VideoChunk)
        assert has_parameter_sets("h264", key.data)
    await hub.close()


async def test_a_group_too_big_to_replay(camera: FakeRtspServer) -> None:
    """Past ``max_gop_bytes``, a new viewer waits for the next key picture instead."""
    hub = LiveHub(max_gop_bytes=700)
    async with hub.view(camera.url()) as first:
        await until(lambda: camera.playing)
        await camera.picture(key=True)
        await camera.picture()
        await camera.flush()
        await read(first, 3)
        async with hub.view(camera.url()) as late:
            await camera.picture()
            await camera.picture(key=True)
            await camera.flush()
            assert kinds(await read(late, 2)) == ["config", "key"]
    await hub.close()


async def test_an_idle_session_ends(camera: FakeRtspServer) -> None:
    """Without viewers the session stays ``idle`` seconds, for one that comes back, then ends."""
    hub = LiveHub(idle=0.3)
    async with hub.view(camera.url()) as view:
        await until(lambda: camera.playing)
        await camera.picture(key=True)
        await camera.flush()
        await read(view, 2)
    async with hub.view(camera.url()):
        assert len(camera.players) == 1  # the same session
    await until(lambda: not hub.streams)
    await camera.picture()  # the reading thread sees it stopped
    await until(lambda: "TEARDOWN" in camera.methods())
    await hub.close()


async def test_the_device_hangs_up_while_idle(camera: FakeRtspServer) -> None:
    """A session that ends while it waits for viewers is gone at once."""
    hub = LiveHub(idle=60)
    async with hub.view(camera.url()):
        await until(lambda: camera.playing)
    camera.hang_up()
    await until(lambda: not hub._sessions)  # its task ended, not only its reading thread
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


async def test_a_wrong_password_is_tried_once(camera: FakeRtspServer) -> None:
    """A refused account is not tried again (a device locks it after a few), and is not said."""
    hub = LiveHub()
    wrong = camera.url().replace(camera.password, "wrong")
    async with hub.view(wrong) as view:
        with pytest.raises(RtspAuthFailed) as refused:
            await read(view, 1)
    assert camera.failed_logins == 1
    assert "wrong" not in str(refused.value)
    assert refused.value.translation_key == "bad_credentials"
    # Every viewer after it, of any stream of that account, is refused without a login
    for _ in range(3):
        with pytest.raises(RtspAuthFailed):
            async with hub.view(wrong):
                pass
    assert camera.failed_logins == 1
    assert not hub.streams
    # Another account is another address: it is tried
    async with hub.view(camera.url()):
        await until(lambda: camera.playing)
    assert camera.failed_logins == 1
    await hub.close()


async def test_a_refusal_handed_to_its_caller(camera: FakeRtspServer) -> None:
    """With ``on_refused`` the caller takes the refusal (it stops giving the address): the hub forgets it."""
    hub = LiveHub()
    wrong = camera.url().replace(camera.password, "wrong")
    refusals: list[RtspAuthFailed] = []
    async with hub.view(wrong, on_refused=refusals.append) as view, hub.view(wrong) as other:
        for viewer in (view, other):
            with pytest.raises(RtspAuthFailed):
                await read(viewer, 1)
    assert len(refusals) == 1  # one session, one login, one refusal
    assert camera.failed_logins == 1
    async with hub.view(wrong, on_refused=refusals.append) as view:
        with pytest.raises(RtspAuthFailed):
            await read(view, 1)
    assert (len(refusals), camera.failed_logins) == (2, 2)
    await hub.close()


async def test_the_device_refuses_the_stream(camera: FakeRtspServer) -> None:
    """Another refusal (no more sessions, 453) is an RtspError, without the account."""
    camera.max_sessions = 0
    hub = LiveHub()
    async with hub.view(camera.url()) as view:
        with pytest.raises(RtspError) as refused:
            await read(view, 1)
    assert camera.password not in str(refused.value)
    await hub.close()


async def test_a_codec_no_browser_decodes(tmp_path: Path) -> None:
    """MPEG-4 Part 2 video: its viewers hear why, to fall back to another player."""
    path = write_file(tmp_path / "stream.nut", "mpeg4")
    hub = LiveHub()
    async with hub.view(str(path)) as view:
        with pytest.raises(UnsupportedCodec, match="mpeg4") as refused:
            await read(view, 1)
    assert refused.value.codec == "mpeg4"
    await hub.close()


async def test_the_device_goes_quiet(camera: FakeRtspServer) -> None:
    """No packet for the timeout ends the stream with an RtspError."""
    hub = LiveHub(timeout=0.5)
    async with hub.view(camera.url()) as view:
        await until(lambda: camera.playing)
        with pytest.raises(RtspError):
            await read(view, 1)
    await hub.close()


async def test_the_device_hangs_up(camera: FakeRtspServer) -> None:
    """A stream the device closes ends for every viewer; the next viewer opens a new session."""
    hub = LiveHub()
    async with hub.view(camera.url()) as first, hub.view(camera.url()) as second:
        await until(lambda: camera.playing)
        await camera.picture(key=True)
        camera.hang_up()
        for view in (first, second):
            assert video(await read_all(view)) == ["config", "key"]
        assert not hub.streams
    async with hub.view(camera.url()):
        assert hub.streams
    await hub.close()


async def test_closing_the_hub(camera: FakeRtspServer) -> None:
    """When the hub closes, its viewers stop reading, and the session is torn down."""
    hub = LiveHub()
    async with hub.view(camera.url()) as view:
        await until(lambda: camera.playing)
        await hub.close()
        assert [item async for item in view] == []
    await camera.picture()
    await camera.flush()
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


@pytest.mark.parametrize(
    ("codec", "sound", "decoder", "audio"),
    [
        ("libx265", "pcm_alaw", "hev1.1.6.L", AudioConfig("alaw", 8000, 1)),
        ("mjpeg", "aac", JPEG, None),
        ("libx264", "libopus", "avc1.", AudioConfig("opus", 48000, 1)),
        ("libx264", "g726", "avc1.", None),  # a sound no browser decodes is left out
    ],
)
async def test_every_codec_a_browser_decodes(
    tmp_path: Path, codec: str, sound: str, decoder: str, audio: AudioConfig | None
) -> None:
    """H.265 and MJPEG pictures, G.711, AAC and Opus sound; the stream ends with its file."""
    path = write_file(tmp_path / "stream.nut", codec, sound)
    hub = LiveHub(max_lag=100)
    async with hub.view(str(path), audio=True) as view:
        items = await read_all(view)
    assert isinstance(items[0], DecoderConfig)
    assert items[0].codec.startswith(decoder)
    pictures = [item for item in items if isinstance(item, VideoChunk)]
    assert len(pictures) == 12
    assert pictures[0].keyframe
    if codec == "mjpeg":
        assert all(picture.keyframe and picture.data.startswith(b"\xff\xd8") for picture in pictures)
    configs = [item for item in items if isinstance(item, AudioConfig)]
    if audio is None and sound == "aac":
        (config,) = configs
        assert (config.codec, config.sample_rate) == ("mp4a.40.2", 8000)
        assert config.description  # its AudioSpecificConfig
    else:
        assert configs == ([audio] if audio else [])
    await hub.close()


async def test_a_closing_session_is_not_joined(camera: FakeRtspServer) -> None:
    """A viewer that comes while a session closes opens a new one; the closing one counts in the budget."""
    hub = LiveHub(idle=0, budget=SessionBudget(1))
    async with hub.view(camera.url()):
        await until(lambda: camera.playing)
    # Stopped, but its thread waits for the next packet, which the quiet camera does not send
    await until(lambda: not hub.streams)
    assert len(camera.playing) == 1
    with pytest.raises(SessionsExhausted):
        async with hub.view(camera.url("/Streaming/Channels/102")):
            pass
    await camera.picture(key=True)  # the closing session sees it stopped, and tears down
    await camera.flush()
    # Its thread ends a moment after the camera hears of it
    await until(lambda: "TEARDOWN" in camera.methods() and all(session.finished for session in hub._closing))
    async with hub.view(camera.url()) as view:
        await until(lambda: len(camera.playing) == 1 and len(camera.players) == 2)
        await camera.picture(key=True)
        await camera.flush()
        assert kinds(await read(view, 2)) == ["config", "key"]
        assert hub.streams == (view.stream,)
    await hub.close()


async def test_a_session_whose_reading_ended(camera: FakeRtspServer) -> None:
    """Between the end of its reading and the end of its task, a session is not joined either."""
    hub = LiveHub()
    async with hub.view(camera.url()) as first:
        await until(lambda: camera.playing)
        (session,) = hub._sessions.values()  # the moment the reading thread ends
        session.stop.set()
        assert not hub.streams
        async with hub.view(camera.url()) as second:
            assert hub._sessions[second.stream or ""] is not session
            await camera.picture(key=True)  # the first session's thread ends
            await camera.flush()
            assert video(await read_all(first)) == []
            assert hub.streams == (second.stream,)
    await hub.close()


async def test_a_refusal_while_the_session_ends(camera: FakeRtspServer) -> None:
    """A refusal the reading thread saw, before its task ends, is raised to a viewer of that account."""
    hub = LiveHub()
    async with hub.view(camera.url()):
        await until(lambda: camera.playing)
        (session,) = hub._sessions.values()
        # What the reading thread does when the device refuses the account
        session.refused = RtspAuthFailed("refused")
        session.finished = True
        session.stop.set()
        with pytest.raises(RtspAuthFailed):
            async with hub.view(camera.url()):
                pass
        await hub.close()
        assert not hub._closing  # its reading had stopped: it holds nothing of the device's
    await hub.close()


async def test_a_new_viewer_with_a_long_group_of_pictures(camera: FakeRtspServer) -> None:
    """The replayed pictures do not count against ``max_lag``: a long group does not drop the viewer."""
    hub = LiveHub(max_lag=2)
    async with hub.view(camera.url()) as first:
        await until(lambda: camera.playing)
        await camera.picture(key=True)
        for _ in range(4):
            await camera.picture()
        await camera.flush()
        await until(lambda: first.skipped == 1)
        async with hub.view(camera.url()) as late:
            # Five pictures to replay, more than max_lag, and one more live: none dropped
            await camera.picture()
            items = await read(late, 7)
            assert video(items) == ["config", "key", "delta", "delta", "delta", "delta", "delta"]
            assert late.skipped == 0
            for _ in range(3):  # past max_lag unread live pictures, it starts again
                await camera.picture()
            await until(lambda: late.skipped == 1)
    await hub.close()


def test_accounts_are_kept_out() -> None:
    """Out of an address to log or compare, and out of FFmpeg's messages."""
    assert without_account("rtsp://a%40b:p%3Ass@192.0.2.10:8554/x?y=1") == "rtsp://192.0.2.10:8554/x?y=1"
    assert without_account("rtsp://u:p@[2001:db8::1]/x") == "rtsp://[2001:db8::1]/x"
    assert without_account("/srv/stream.mkv") == "/srv/stream.mkv"
    message = "Server returned 401: 'rtsp://admin:s3cret@192.0.2.10:554/Streaming/Channels/101'"
    assert scrub(message) == "Server returned 401: 'rtsp://192.0.2.10:554/Streaming/Channels/101'"


@pytest.mark.parametrize(
    "password", ["p'ss", 'p"ss', "p@ss", "p:ss", "p%40ss", "it's\"@:%40/ x", "a@b@c", "@"]
)
def test_any_password_is_kept_out_of_ffmpeg(password: str) -> None:
    """Quotes, ``@``, ``:`` or escapes in the password: FFmpeg's messages say none of it."""
    encoded = str(
        URL.build(scheme="rtsp", user="ad@min", password=password, host="192.0.2.10", port=554, path="/x")
    )
    raw = f"rtsp://admin:{password.replace('/', '').replace(' ', '')}@192.0.2.10:554/x"
    for url in (encoded, raw):
        for error in (
            av.error.HTTPUnauthorizedError(-825242872, "Server returned 401 Unauthorized", url),
            av.error.ExitError(-1414092869, "Immediate exit requested", url),
            av.error.FFmpegError(-110, "Connection timed out", url),
        ):
            message = scrub(str(error))
            assert "192.0.2.10:554/x" in message
            assert "admin" not in message
            assert "ss" not in message.replace("192.0.2.10", "")
            assert password.strip("@") == "" or password not in message
        assert scrub(f"opening {url} failed") == "opening rtsp://192.0.2.10:554/x failed"
