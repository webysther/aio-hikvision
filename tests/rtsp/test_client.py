"""The RTSP client: digest tried once, tracks interleaved, the session kept alive and torn down."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest

from aiohikvision import RtspAuthFailed, RtspClient, RtspError, SessionsExhausted
from aiohikvision.rtsp.client import Interleaved, without_account
from tests.rtsp.conftest import until

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from tests.fakes.rtsp import FakeRtspServer


async def playing(camera: FakeRtspServer, wait: float = 10.0) -> RtspClient:
    """Return a client playing the main stream's tracks, waiting ``wait`` seconds for an answer or media."""
    client = RtspClient(camera.url(), timeout=wait)
    await client.connect()
    description = await client.describe()
    video, audio, _ = description.media
    assert await client.setup(video, 0) == 0
    assert await client.setup(audio, 2) == 2
    await client.play(description.control)
    return client


async def take(frames: AsyncIterator[Interleaved], count: int) -> list[Interleaved]:
    """Read some frames."""
    return [await anext(frames) for _ in range(count)]


async def test_a_stream_is_played(camera: FakeRtspServer) -> None:
    """OPTIONS, DESCRIBE signed after its challenge, SETUP of each track, PLAY, then the frames."""
    client = await playing(camera)
    frames = client.frames()
    await until(lambda: camera.playing)
    await camera.picture()
    await camera.sound()
    video, audio = await take(frames, 2)
    assert (video.channel, audio.channel) == (0, 2)
    assert camera.methods() == ["OPTIONS", "DESCRIBE", "DESCRIBE", "SETUP", "SETUP", "PLAY"]
    # The account never goes in an address
    assert all("operator" not in uri for _, uri, _ in camera.requests)
    base = camera.url(account=False)
    assert [uri for method, uri, _ in camera.requests if method == "SETUP"] == [
        f"{base}/trackID=1",
        f"{base}/trackID=2",
    ]
    assert camera.requests[-1][2]["session"] == camera.playing[0].session
    assert camera.failed_logins == 0
    await frames.aclose()
    await client.close()
    await until(lambda: camera.methods()[-1] == "TEARDOWN")
    await client.close()  # again: nothing


async def test_a_wrong_password_is_tried_once(camera: FakeRtspServer) -> None:
    """A refused account is not tried again: a device locks it after a few."""
    client = RtspClient(camera.url(), password="wrong")  # noqa: S106  # wrong on purpose
    await client.connect()
    with pytest.raises(RtspAuthFailed) as refused:
        await client.describe()
    assert refused.value.status == 401
    assert refused.value.translation_key == "bad_credentials"
    assert camera.failed_logins == 1
    await client.close()
    assert "TEARDOWN" not in camera.methods()


async def test_no_account(camera: FakeRtspServer) -> None:
    """Without an account, the challenge is not answered."""
    client = RtspClient(camera.url(account=False))
    await client.connect()
    with pytest.raises(RtspAuthFailed):
        await client.describe()
    assert camera.methods() == ["OPTIONS", "DESCRIBE"]
    await client.close()


async def test_no_more_sessions(camera: FakeRtspServer) -> None:
    """453 Not Enough Bandwidth: the device serves no more sessions."""
    camera.max_sessions = 0
    client = RtspClient(camera.url())
    await client.connect()
    with pytest.raises(SessionsExhausted, match="no more sessions"):
        await client.describe()
    await client.close()


async def test_a_stream_that_is_not_there(camera: FakeRtspServer) -> None:
    """Another status is an RtspError with it."""
    client = RtspClient(camera.url("/Streaming/Channels/901"))
    await client.connect()
    with pytest.raises(RtspError) as refused:
        await client.describe()
    assert refused.value.status == 404
    await client.close()


async def test_the_session_is_kept_alive(camera: FakeRtspServer) -> None:
    """A GET_PARAMETER every half of the session's timeout; a 401 of an expired nonce is answered once."""
    camera.session_timeout = 1
    camera.refuse_keepalives = 1
    client = await playing(camera)
    frames = client.frames()
    reading = asyncio.ensure_future(take(frames, 1))
    await until(lambda: camera.methods().count("GET_PARAMETER") >= 3, timeout=3)
    assert camera.failed_logins == 0
    await camera.picture()
    await reading
    await frames.aclose()
    await client.close()


async def test_keepalives_refused_twice(camera: FakeRtspServer) -> None:
    """A second 401 in a row is a refused account."""
    camera.session_timeout = 1
    camera.refuse_keepalives = 2
    client = await playing(camera)
    with pytest.raises(RtspAuthFailed):
        await take(client.frames(), 1)
    await client.close()


async def test_options_keep_alive_without_get_parameter(camera: FakeRtspServer) -> None:
    """A device that does not list GET_PARAMETER is kept alive with OPTIONS."""
    camera.session_timeout = 1
    camera.public = "OPTIONS, DESCRIBE, SETUP, PLAY, TEARDOWN"
    client = await playing(camera)
    frames = client.frames()
    reading = asyncio.ensure_future(take(frames, 1))
    await until(lambda: camera.methods()[-1] == "OPTIONS", timeout=2)
    await camera.picture()
    await reading
    await frames.aclose()
    await client.close()


async def test_the_session_is_lost(camera: FakeRtspServer) -> None:
    """454 Session Not Found to a keepalive ends the stream."""
    camera.session_timeout = 1
    camera.session_lost = True
    client = await playing(camera)
    with pytest.raises(RtspError, match="session"):
        await take(client.frames(), 1)
    await client.close()


async def test_nothing_comes(camera: FakeRtspServer) -> None:
    """No media for the timeout ends the stream."""
    client = await playing(camera, wait=0.2)
    with pytest.raises(RtspError, match="no media"):
        await take(client.frames(), 1)
    await client.close()


async def test_the_device_hangs_up(camera: FakeRtspServer) -> None:
    """A closed connection ends the stream."""
    client = await playing(camera)
    await until(lambda: camera.playing)
    camera.hang_up()
    with pytest.raises(RtspError, match="closed"):
        await take(client.frames(), 1)
    await client.close()


async def test_requests_of_the_device_are_ignored(camera: FakeRtspServer) -> None:
    """A request the device sends (ANNOUNCE) is skipped, as the media of other channels is not."""
    client = await playing(camera)
    frames = client.frames()
    await until(lambda: camera.playing)
    await camera.say("ANNOUNCE rtsp://192.0.2.10/ RTSP/1.0\r\nCSeq: 9\r\nContent-Length: 2\r\n\r\nhi")
    await camera.frame(1, b"rtcp")
    (frame,) = await take(frames, 1)
    assert frame == Interleaved(1, b"rtcp")
    await frames.aclose()
    await client.close()


async def test_not_connected() -> None:
    """A request before connecting is refused."""
    client = RtspClient("rtsp://192.0.2.10/Streaming/Channels/101")
    with pytest.raises(RtspError, match="not connected"):
        await client.describe()
    with pytest.raises(RtspError, match="not connected"):
        await client._read_message()


def test_an_address_without_its_account() -> None:
    """The account is taken out; the port and an IPv6 host stay."""
    assert without_account("rtsp://a%40b:p%3Ass@192.0.2.10:8554/x?y=1") == "rtsp://192.0.2.10:8554/x?y=1"
    assert without_account("rtsp://u:p@[2001:db8::1]/x") == "rtsp://[2001:db8::1]/x"
    client = RtspClient("rtsp://a%40b:p%3Ass@192.0.2.10/x")
    assert (client.host, client.port) == ("192.0.2.10", 554)
    assert (client._username, client._password) == ("a@b", "p:ss")


async def test_media_during_a_request_is_skipped(camera: FakeRtspServer) -> None:
    """While a request waits for its answer, the frames that come first are not it."""
    client = await playing(camera)
    await until(lambda: camera.playing)
    await camera.picture()
    response = await client.request("GET_PARAMETER", client.url)
    assert response.status == 200
    await client.close()


def test_the_session_header() -> None:
    """Its id, and its timeout when it says one; other parameters are skipped."""
    client = RtspClient("rtsp://192.0.2.10/x")
    client._take_session(None)
    assert client.session is None
    told = RtspClient("rtsp://192.0.2.10/x")
    told._take_session("12345; foo=1; timeout=30")
    assert (told.session, told.session_timeout) == ("12345", 30)
