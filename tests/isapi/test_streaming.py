"""The streams of a device: what each carries, its picture and its RTSP address."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, cast

import aiohttp
import pytest
from aiohttp import web

import aiohikvision
from aiohikvision import Device
from aiohikvision.isapi.wire.faults import BadCredentials, DeviceRejected, Unreachable, Unsupported
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink, Reply
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.models.streaming import (
    AudioCodec,
    Stream,
    StreamId,
    StreamKind,
    VideoCodec,
    VideoFormat,
)
from aiohikvision.parsers.streaming import (
    STREAM_ENCRYPTION,
    VIDEO_ENCRYPTION,
    parse_rtsp_port,
    parse_stream_encryption,
    parse_streams,
)
from aiohikvision.services.streaming import Streaming
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]
NS = 'xmlns="http://www.isapi.org/ver20/XMLSchema"'


@pytest.fixture
async def session() -> AsyncIterator[aiohttp.ClientSession]:
    """Yield a session for the links of a test."""
    async with aiohttp.ClientSession() as client:
        yield client


async def device_of(serve: Serve, session: aiohttp.ClientSession, fake: FakeIsapiDevice) -> Device:
    """Return the device of a fake, read through its link."""
    server = await serve(fake)
    return await Device.from_link(
        IsapiLink(session, Endpoint("127.0.0.1", server.port), fake.username, fake.password)
    )


async def streaming_of(serve: Serve, session: aiohttp.ClientSession, fake: FakeIsapiDevice) -> Streaming:
    """Return the streams of a fake device."""
    streaming = (await device_of(serve, session, fake)).streaming
    assert streaming is not None
    return streaming


async def test_the_streams_of_a_door_station(serve: Serve, session: aiohttp.ClientSession) -> None:
    """A DS-KD8003 streams 1080p and 720p H.264 at 30 frames, a key frame every 2 s, with G.711."""
    streaming = await streaming_of(serve, session, FakeIsapiDevice("door_station"))
    main, sub = await streaming.streams()
    assert main.id == StreamId(1, 1)
    assert main.kind is StreamKind.MAIN
    assert main.video == VideoFormat(VideoCodec.H264, 1920, 1080, 30.0, 60, 4096)
    assert main.video.gop_seconds == 2.0
    assert main.video.aspect == 16 / 9
    assert main.audio is AudioCodec.G711_ULAW
    assert main.name == "REDACTED"
    assert (sub.kind, sub.video.width if sub.video else None) == (StreamKind.SUB, 720 * 16 // 9)
    assert await streaming.stream("102") == sub
    assert await streaming.sessions() == 5


async def test_a_stream_the_device_does_not_describe(serve: Serve, session: aiohttp.ClientSession) -> None:
    """A stream the device does not describe is None; without a list, there are no streams."""
    fake = FakeIsapiDevice(
        "door_station",
        overrides={"/ISAPI/Streaming/channels/101": (404, ""), "/ISAPI/Streaming/channels": (404, "")},
    )
    streaming = await streaming_of(serve, session, fake)
    assert await streaming.stream(StreamId(1, 1)) is None
    assert await streaming.streams() == ()


async def test_streams_listed_by_their_place(serve: Serve, session: aiohttp.ClientSession) -> None:
    """A camera whose list numbers its streams 1 and 2 has them as 101 and 102.

    hikvision_next #159: a DS-2CD2132F-IS on V5.2.5 lists them so over ISAPI, and describes
    ``/ISAPI/Streaming/channels/101`` as 101.
    """
    listing = (
        f"<StreamingChannelList {NS}>"
        "<StreamingChannel><id>1</id><enabled>true</enabled><Video><videoCodecType>H.264</videoCodecType>"
        "<videoResolutionWidth>2048</videoResolutionWidth><videoResolutionHeight>1536</videoResolutionHeight>"
        "</Video></StreamingChannel>"
        "<StreamingChannel><id>2</id><enabled>true</enabled><Video><videoCodecType>H.264</videoCodecType>"
        "<videoResolutionWidth>640</videoResolutionWidth><videoResolutionHeight>480</videoResolutionHeight>"
        "</Video></StreamingChannel>"
        "</StreamingChannelList>"
    )
    fake = FakeIsapiDevice("camera_g2", overrides={"/ISAPI/Streaming/channels": (200, listing)})
    streaming = await streaming_of(serve, session, fake)
    main, sub = await streaming.streams()
    assert (main.id, sub.id) == (StreamId(1, 1), StreamId(1, 2))
    assert (main.video.width if main.video else None, sub.video.width if sub.video else None) == (2048, 640)


def test_a_place_among_stream_ids_is_no_stream() -> None:
    """An id that is only a place is read as one only when every id of the list is a place."""
    listing = parse(
        f"<StreamingChannelList {NS}>"
        "<StreamingChannel><id>2</id></StreamingChannel><StreamingChannel><id>101</id></StreamingChannel>"
        "</StreamingChannelList>"
    )
    assert parse_streams(listing) == (Stream(StreamId(1, 1)),)
    beyond = parse(
        f"<StreamingChannelList {NS}>"
        "<StreamingChannel><id>1</id></StreamingChannel><StreamingChannel><id>0</id></StreamingChannel>"
        "</StreamingChannelList>"
    )
    assert parse_streams(beyond) == ()


async def test_a_picture_of_a_stream(serve: Serve, session: aiohttp.ClientSession) -> None:
    """A picture is a JPEG, retrying statusCode 3 once; another non-picture is refused."""
    fake = FakeIsapiDevice("door_station")
    streaming = await streaming_of(serve, session, fake)
    assert (await streaming.snapshot()).startswith(b"\xff\xd8")
    await streaming.snapshot("102", width=640, height=360)
    assert fake.requests[-1] == (
        "GET",
        "/ISAPI/Streaming/channels/102/picture?videoResolutionWidth=640&videoResolutionHeight=360",
    )
    attempts = 0

    def transient_picture(method: str, body: str) -> web.StreamResponse:
        nonlocal attempts
        assert (method, body) == ("GET", "")
        attempts += 1
        if attempts == 1:
            return web.Response(text="<ResponseStatus><statusCode>3</statusCode></ResponseStatus>")
        return web.Response(body=b"\xff\xd8\xff\xe0fakejpeg\xff\xd9", content_type="image/jpeg")

    fake.responders["/ISAPI/Streaming/channels/101/picture"] = transient_picture
    assert (await streaming.snapshot()).startswith(b"\xff\xd8")
    assert attempts == 2
    fake.responders.pop("/ISAPI/Streaming/channels/101/picture")
    fake.overrides["/ISAPI/Streaming/channels/101/picture"] = (
        200,
        "<ResponseStatus><statusCode>3</statusCode></ResponseStatus>",
    )
    assert (await streaming.snapshot()).startswith(b"\xff\xd8")  # relayed
    fake.overrides["/ISAPI/ContentMgmt/StreamingProxy/channels/101/picture"] = (404, "")
    with pytest.raises(DeviceRejected, match="no picture"):
        await streaming.snapshot()


PICTURE = "/ISAPI/Streaming/channels/101/picture"
RELAYED = "/ISAPI/ContentMgmt/StreamingProxy/channels/101/picture"
SIZE = "?videoResolutionWidth=640&videoResolutionHeight=360"


class _FixedSizeCamera:
    """A link to a camera that refuses any picture asked for at a size."""

    cgi = False

    def __init__(self, refusal: Exception | bytes) -> None:
        self.refusal = refusal
        self.asked: list[str] = []

    async def read_bytes(self, path: str) -> Reply:
        self.asked.append(path)
        if "?" not in path:
            return Reply(200, "image/jpeg", b"\xff\xd8own size", 1.0)
        if isinstance(self.refusal, Exception):
            raise self.refusal
        return Reply(200, "text/html", self.refusal, 1.0)


@pytest.mark.parametrize(
    "refusal",
    [Unsupported("no"), DeviceRejected("no", 400, "invalidContent", status_code=6), b"<html/>"],
    ids=["unsupported", "rejected", "no_jpeg"],
)
async def test_a_size_the_camera_refuses(refusal: Exception | bytes) -> None:
    """It gives its own size instead; the size is asked for again the next time."""
    camera = _FixedSizeCamera(refusal)
    streaming = Streaming(cast("IsapiLink", camera))
    for _ in range(2):
        assert await streaming.snapshot(width=640, height=360) == b"\xff\xd8own size"
    assert camera.asked == [PICTURE + SIZE, PICTURE] * 2


async def test_a_relayed_picture_at_a_size(serve: Serve, session: aiohttp.ClientSession) -> None:
    """A recorder's channel without a picture gives its camera's, at the size asked for."""
    fake = FakeIsapiDevice("door_station", overrides={PICTURE: (404, ""), PICTURE + SIZE: (404, "")})
    streaming = await streaming_of(serve, session, fake)
    assert (await streaming.snapshot(width=640, height=360)).startswith(b"\xff\xd8")
    assert [path for _, path in fake.requests[-3:]] == [PICTURE + SIZE, PICTURE, RELAYED + SIZE]


async def test_a_device_error_is_asked_again(
    serve: Serve, session: aiohttp.ClientSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``statusCode`` 3 with ``subStatusCode`` (a ``DeviceRejected`` of the link) is asked once more."""
    monkeypatch.setattr("aiohikvision.services.streaming.SNAPSHOT_RETRY_DELAY", 0)
    fake = FakeIsapiDevice("door_station")
    streaming = await streaming_of(serve, session, fake)
    failing = (
        "<ResponseStatus><statusCode>3</statusCode><statusString>Device Error</statusString>"
        "<subStatusCode>deviceError</subStatusCode></ResponseStatus>"
    )
    attempts = 0

    def busy_once(method: str, body: str) -> web.StreamResponse:
        nonlocal attempts
        assert (method, body) == ("GET", "")
        attempts += 1
        if attempts == 1:
            return web.Response(text=failing)
        return web.Response(body=b"\xff\xd8\xff\xe0fakejpeg\xff\xd9", content_type="image/jpeg")

    fake.responders["/ISAPI/Streaming/channels/101/picture"] = busy_once
    assert (await streaming.snapshot()).startswith(b"\xff\xd8")
    assert attempts == 2
    fake.responders.pop("/ISAPI/Streaming/channels/101/picture")
    picture = "/ISAPI/Streaming/channels/101/picture"
    fake.overrides[picture] = (200, failing)
    fake.overrides["/ISAPI/ContentMgmt/StreamingProxy/channels/101/picture"] = (404, "")
    asked = len(fake.requests)
    with pytest.raises(DeviceRejected) as rejected:
        await streaming.snapshot()
    assert rejected.value.status_code == 3
    assert rejected.value.sub_status == "deviceError"
    assert [path for _, path in fake.requests[asked:]].count(picture) == 2  # once more, not again
    # Another refusal is not asked again
    fake.overrides[picture] = (
        200,
        "<ResponseStatus><statusCode>4</statusCode><subStatusCode>invalidContent</subStatusCode></ResponseStatus>",
    )
    asked = len(fake.requests)
    with pytest.raises(DeviceRejected):
        await streaming.snapshot()
    assert [path for _, path in fake.requests[asked:]].count(picture) == 1


async def test_the_rtsp_address(serve: Serve, session: aiohttp.ClientSession) -> None:
    """The RTSP address carries the account, encoded, on the port the device says."""
    fake = FakeIsapiDevice("door_station", password="p@ss:w/rd")
    streaming = await streaming_of(serve, session, fake)
    assert (
        await streaming.rtsp_url() == "rtsp://operator:p%40ss%3Aw%2Frd@127.0.0.1:554/Streaming/Channels/101"
    )
    assert await streaming.rtsp_url("102", credentials=False) == "rtsp://127.0.0.1:554/Streaming/Channels/102"


async def test_an_rtsp_port_given_by_hand(serve: Serve, session: aiohttp.ClientSession) -> None:
    """A port given by hand replaces the one the device reports, which is never asked for."""
    fake = FakeIsapiDevice("door_station")
    server = await serve(fake)
    device = await Device.from_link(
        IsapiLink(session, Endpoint("127.0.0.1", server.port), fake.username, fake.password),
        rtsp_port=10554,
    )
    assert device.streaming is not None
    assert await device.streaming.rtsp_port() == 10554
    assert (
        await device.streaming.rtsp_url("102", credentials=False)
        == "rtsp://127.0.0.1:10554/Streaming/Channels/102"
    )
    assert ("GET", "/ISAPI/Security/adminAccesses") not in fake.requests


async def test_an_account_rtsp_refused(serve: Serve, session: aiohttp.ClientSession) -> None:
    """RTSP refusing the account stops the link: no address with it, no request, until it is replaced."""
    fake = FakeIsapiDevice("door_station")
    streaming = await streaming_of(serve, session, fake)
    await streaming.rtsp_port()  # read once, before
    streaming.rtsp_refused(RuntimeError("rtsp://127.0.0.1:554/Streaming/Channels/101 refused the account"))
    assert isinstance(streaming.link.blocked, BadCredentials)
    asked = len(fake.requests)
    with pytest.raises(BadCredentials):
        await streaming.rtsp_url()
    with pytest.raises(BadCredentials):
        await streaming.streams()
    assert len(fake.requests) == asked  # nothing reached the device
    assert await streaming.rtsp_url(credentials=False) == "rtsp://127.0.0.1:554/Streaming/Channels/101"
    streaming.link.replace_credentials(fake.username, fake.password)
    assert (await streaming.rtsp_url()).startswith(f"rtsp://{fake.username}:")


async def test_a_device_without_streams(serve: Serve, session: aiohttp.ClientSession) -> None:
    """A device whose capabilities show no video has no streaming service."""
    fake = FakeIsapiDevice(
        "door_station",
        overrides={"/ISAPI/System/capabilities": (200, f"<DeviceCap {NS}><EventCap/></DeviceCap>")},
    )
    assert (await device_of(serve, session, fake)).streaming is None


def test_the_rtsp_port() -> None:
    """The RTSP port is the one the device enables, 554 otherwise."""
    moved = parse(
        f"<AdminAccessProtocolList {NS}><AdminAccessProtocol><protocol>RTSP</protocol>"
        "<portNo>8554</portNo></AdminAccessProtocol></AdminAccessProtocolList>"
    )
    assert parse_rtsp_port(moved) == 8554
    assert parse_rtsp_port(None) == 554
    off = parse(
        f"<AdminAccessProtocolList {NS}><AdminAccessProtocol><protocol>RTSP</protocol>"
        "<enabled>false</enabled><portNo>8554</portNo></AdminAccessProtocol></AdminAccessProtocolList>"
    )
    assert parse_rtsp_port(off) == 554


def test_the_streams_of_a_recorder() -> None:
    """A recorder lists the streams of its channels: H.265 and H.264, without sound."""
    from pathlib import Path  # noqa: PLC0415  # only this test reads a fixture

    listing = (Path(__file__).parents[1] / "fakes/fixtures/nvr/ISAPI_Streaming_channels.xml").read_text()
    streams = parse_streams(parse(listing))
    assert [stream.id.isapi for stream in streams][:3] == ["101", "102", "104"]
    assert streams[0].video is not None
    assert streams[0].video.codec is VideoCodec.H265
    assert streams[0].audio is None
    assert streams[2].kind is StreamKind.OTHER


def test_what_a_stream_list_may_hold() -> None:
    """Streams turned off, or with ids ISAPI does not use, are left out; one stream alone is read."""
    listing = parse(
        f"<StreamingChannelList {NS}>"
        "<StreamingChannel><id>201</id><Video><videoCodecType>MJPEG</videoCodecType>"
        "<videoQualityControlType>CBR</videoQualityControlType><constantBitRate>512</constantBitRate>"
        "</Video><Audio><enabled>true</enabled><audioCompressionType>G.722.1</audioCompressionType></Audio>"
        "</StreamingChannel>"
        "<StreamingChannel><id>103</id><Video><enabled>false</enabled></Video></StreamingChannel>"
        "<StreamingChannel><id>101</id><enabled>false</enabled></StreamingChannel>"
        "<StreamingChannel><id>1</id></StreamingChannel>"
        "</StreamingChannelList>"
    )
    third, second = parse_streams(listing)
    assert third == Stream(StreamId(1, 3))
    assert third.kind is StreamKind.THIRD
    assert second.video == VideoFormat(VideoCodec.MJPEG, bitrate_kbps=512)
    assert second.video.gop_seconds is None
    assert second.video.aspect is None
    assert second.audio is AudioCodec.G722
    assert parse_streams(None) == ()
    one = parse_streams(parse(f"<StreamingChannel {NS}><id>102</id></StreamingChannel>"))
    assert one == (Stream(StreamId(1, 2)),)


@pytest.mark.parametrize(
    ("text", "codec"),
    [
        ("H.264", VideoCodec.H264),
        ("h265", VideoCodec.H265),
        ("MJPEG", VideoCodec.MJPEG),
        ("SVAC", VideoCodec.OTHER),
    ],
)
def test_video_codecs(text: str, codec: VideoCodec) -> None:
    """The codec of a stream's video, as devices write it."""
    assert VideoCodec.of(text) is codec


@pytest.mark.parametrize(
    ("text", "codec"),
    [
        ("G.711ulaw", AudioCodec.G711_ULAW),
        ("G.711alaw", AudioCodec.G711_ALAW),
        ("AAC", AudioCodec.AAC),
        ("MP2L2", AudioCodec.MP2L2),
        ("G.726", AudioCodec.G726),
        ("MP3", AudioCodec.MP3),
        ("PCM", AudioCodec.PCM),
        ("OPUS", AudioCodec.OPUS),
        ("UNKOWN", AudioCodec.UNKNOWN),
        ("unknown", AudioCodec.UNKNOWN),
        (None, AudioCodec.OTHER),
    ],
)
def test_audio_codecs(text: str | None, codec: AudioCodec) -> None:
    """The codec of a stream's sound, as devices write it."""
    assert AudioCodec.of(text) is codec


def test_stream_ids() -> None:
    """A stream id is its channel times 100 plus its place; other texts are no stream id."""
    assert StreamId.parse("101") == StreamId(1, 1)
    assert StreamId.parse(1602) == StreamId(16, 2)
    assert str(StreamId(2, 1)) == "201"
    for text in ("1", "1a1", ""):
        with pytest.raises(ValueError, match="stream id"):
            StreamId.parse(text)


def test_a_stream_in_a_few_words() -> None:
    """A stream the device describes little is told with what is known."""
    from aiohikvision.services.streaming import describe  # noqa: PLC0415  # only this test

    assert describe(Stream(StreamId(1, 3))) == "103 no sound"
    assert describe(Stream(StreamId(1, 1), video=VideoFormat(VideoCodec.MJPEG))) == "101 mjpeg no sound"


@pytest.mark.parametrize(
    ("overrides", "encrypted"),
    [
        ({STREAM_ENCRYPTION: (200, '{"enable": true}')}, True),
        ({STREAM_ENCRYPTION: (200, '{"enable": false}')}, False),
        # Older firmware answers in XML only (what pyHik reads)
        ({VIDEO_ENCRYPTION: (200, f"<VideoEncryption {NS}><enabled>true</enabled></VideoEncryption>")}, True),
        # A JSON answer that says nothing falls back to the XML one
        (
            {
                STREAM_ENCRYPTION: (200, "{}"),
                VIDEO_ENCRYPTION: (200, f"<VideoEncryption {NS}><enabled>false</enabled></VideoEncryption>"),
            },
            False,
        ),
        # A DS-KD8003 answers neither: 404 notSupport
        ({}, None),
    ],
)
async def test_whether_the_video_is_encrypted(
    serve: Serve,
    session: aiohttp.ClientSession,
    overrides: dict[str, tuple[int, str]],
    encrypted: bool | None,
) -> None:
    streaming = await streaming_of(serve, session, FakeIsapiDevice("door_station", overrides=overrides))
    assert await streaming.encryption() is encrypted


def test_an_encryption_answer_that_is_not_a_flag() -> None:
    assert parse_stream_encryption([True]) is None
    assert parse_stream_encryption({"enable": "true"}) is None


async def test_the_video_encryption_of_a_device(serve: Serve) -> None:
    """Asked of the device as a whole; a device without streams says nothing."""
    fake = FakeIsapiDevice("door_station", overrides={STREAM_ENCRYPTION: (200, '{"enable": true}')})
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert await hik.video_encryption() is True
    blind = FakeIsapiDevice(
        "door_station",
        overrides={"/ISAPI/System/capabilities": (200, f"<DeviceCap {NS}><EventCap/></DeviceCap>")},
    )
    server = await serve(blind)
    async with aiohikvision.connect("127.0.0.1", blind.username, blind.password, port=server.port) as hik:
        assert await hik.video_encryption() is None


async def test_a_picture_that_does_not_come_in_time(serve: Serve) -> None:
    """``within`` bounds the wait for one picture, whatever the link gives every request."""

    async def slow(_method: str, _body: str) -> web.StreamResponse:
        await asyncio.sleep(0.2)
        return web.Response(body=b"\xff\xd8late", content_type="image/jpeg")

    fake = FakeIsapiDevice("door_station", responders={"/ISAPI/Streaming/channels/101/picture": slow})
    server = await serve(fake)
    async with aiohttp.ClientSession() as session:
        link = IsapiLink(session, Endpoint("127.0.0.1", server.port), fake.username, fake.password)
        streaming = Streaming(link)
        with pytest.raises(Unreachable, match=r"no picture within 0\.05 seconds"):
            await streaming.snapshot(within=0.05)
        assert await streaming.snapshot(within=5) == b"\xff\xd8late"
