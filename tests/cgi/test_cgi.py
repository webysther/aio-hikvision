"""A camera of before ISAPI: the link finds its CGI, and sends the paths CGI has by their name there."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime
from typing import TYPE_CHECKING

import aiohttp
import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

import aiohikvision
from aiohikvision import Detection, EventSource
from aiohikvision.isapi.wire.faults import NotIsapi, Unsupported
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink, as_written
from tests.fakes import FakeIsapiDevice
from tests.fakes.isapi import event_xml, xml_part

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

INFO = '<?xml version="1.0"?><DeviceInfo><deviceName>Old</deviceName></DeviceInfo>'
MOTION = "<MotionDetection><enabled>true</enabled></MotionDetection>"
CGI = {"/System/deviceInfo": INFO, "/MotionDetection/2": MOTION}
CHALLENGE = 'Digest qop="auth", realm="r", nonce="n1"'
ANNOUNCED = "has no ISAPI, only Hikvision's older CGI"


def motion_now() -> bytes:
    """Return motion as CGI posts it, stamped now: an event of before the stream opened is dropped."""
    now = datetime.now(UTC).isoformat(timespec="seconds")
    return xml_part(event_xml("VMD", when=now, namespace="http://www.hikvision.com/ver10/XMLSchema"))


class OldCamera:
    """Serves ``documents`` by path, to any digest; ``checks_first`` asks for it before looking a path up."""

    def __init__(self, documents: dict[str, str], *, checks_first: bool) -> None:
        """Take what it serves and when it asks for authentication."""
        self.documents = documents
        self.checks_first = checks_first
        self.asked: list[str] = []

    async def handle(self, request: web.Request) -> web.Response:
        """Answer a request, and remember its path."""
        self.asked.append(request.path)
        known = request.path in self.documents
        if not request.headers.get("Authorization", "").startswith("Digest") and (known or self.checks_first):
            return web.Response(status=401, headers={"WWW-Authenticate": CHALLENGE})
        if not known:
            return web.Response(
                status=404, text="<ResponseStatus><statusCode>4</statusCode></ResponseStatus>"
            )
        return web.Response(text=self.documents[request.path], content_type="application/xml")


@pytest.fixture
async def rig() -> AsyncIterator[Callable[[OldCamera], Awaitable[IsapiLink]]]:
    """Serve a camera and make a link to it."""
    opened: list[tuple[TestServer, aiohttp.ClientSession]] = []

    async def make(camera: OldCamera) -> IsapiLink:
        app = web.Application()
        app.router.add_route("*", "/{tail:.*}", camera.handle)
        server = TestServer(app)
        await server.start_server()
        assert server.port is not None
        session = aiohttp.ClientSession()
        opened.append((server, session))
        return IsapiLink(session, Endpoint(server.host, server.port, "http"), "admin", "pw-123")

    yield make
    for server, session in opened:
        await session.close()
        await server.close()


@pytest.mark.parametrize("checks_first", [False, True], ids=["looks_up_first", "checks_first"])
async def test_a_camera_of_before_isapi_is_read_by_cgi(
    rig: Callable[[OldCamera], Awaitable[IsapiLink]], caplog: pytest.LogCaptureFixture, *, checks_first: bool
) -> None:
    """Whether the missing ISAPI path shows before authentication or after, CGI is kept."""
    camera = OldCamera(CGI, checks_first=checks_first)
    link = await rig(camera)
    assert not link.cgi
    with caplog.at_level(logging.INFO, logger="aiohikvision.isapi.wire.link"):
        info = await link.read_xml("/ISAPI/System/deviceInfo")
        motion = await link.read_xml("/ISAPI/System/Video/inputs/channels/2/motionDetection")
        capabilities = await link.read_xml("/ISAPI/System/capabilities", optional=True)
    assert link.cgi
    assert info is not None
    assert info.text("deviceName") == "Old"
    assert motion is not None
    assert motion.flag("enabled") is True
    assert capabilities is None  # a path without a CGI name goes as it is, and is missing
    assert "/MotionDetection/2" in camera.asked
    assert "/ISAPI/System/capabilities" in camera.asked
    assert sum(ANNOUNCED in record.getMessage() for record in caplog.records) == 1
    assert "/ISAPI/System/deviceInfo" in link.served  # known by its ISAPI name
    assert "/ISAPI/System/deviceInfo" not in link.unsupported


async def test_a_device_without_either_path_is_not_isapi(
    rig: Callable[[OldCamera], Awaitable[IsapiLink]],
) -> None:
    """Missing before authentication, the ISAPI path and the CGI one: not a device the library can read."""
    link = await rig(OldCamera({}, checks_first=False))
    with pytest.raises(NotIsapi, match="HTTP 404"):
        await link.read_xml("/ISAPI/System/deviceInfo")
    assert not link.cgi


async def test_a_device_that_lacks_only_device_info_keeps_its_isapi_paths(
    rig: Callable[[OldCamera], Awaitable[IsapiLink]],
) -> None:
    """Missing after authentication, with no CGI either: the ISAPI path's absence stands."""
    camera = OldCamera({"/ISAPI/Streaming/channels": "<StreamingChannelList/>"}, checks_first=True)
    link = await rig(camera)
    with pytest.raises(Unsupported):
        await link.read_xml("/ISAPI/System/deviceInfo")
    assert not link.cgi
    assert camera.asked.count("/System/deviceInfo") == 1
    assert await link.read_xml("/ISAPI/Streaming/channels") is not None
    assert await link.read_xml("/ISAPI/System/deviceInfo", optional=True) is None  # not asked again


async def test_only_a_read_of_who_the_device_is_looks_for_cgi(
    rig: Callable[[OldCamera], Awaitable[IsapiLink]],
) -> None:
    """A write, or a read of anything else, never looks for CGI."""
    camera = OldCamera({"/ISAPI/Streaming/channels": "<StreamingChannelList/>"}, checks_first=True)
    link = await rig(camera)
    with pytest.raises(Unsupported):
        await link.call("PUT", "/ISAPI/System/deviceInfo", body=INFO)
    with pytest.raises(Unsupported):
        await link.read_xml("/ISAPI/Event/triggers")
    assert "/System/deviceInfo" not in camera.asked


async def test_a_camera_of_before_isapi_through_connect(
    serve: Callable[[FakeIsapiDevice], Awaitable[TestServer]], caplog: pytest.LogCaptureFixture
) -> None:
    """``connect()`` reads who it is, says so in its summary, and switches its motion detection.

    Nothing is said about that switch, the one write of CGI that was tried on real devices.
    """
    fake = FakeIsapiDevice("camera_g2").only_cgi()
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.device.link.cgi
        assert hik.name == "Back Fence"
        assert "No ISAPI, only CGI: what ISAPI added later is missing" in hik.device.summary()
        assert hik.camera is not None
        await hik.camera.switch(Detection.MOTION, on=False)
    assert [(method, path) for method, path, _ in fake.writes] == [("PUT", "/MotionDetection/1")]
    assert "never tried" not in caplog.text


@pytest.mark.parametrize("digest", [True, False], ids=["digest", "basic"])
async def test_the_events_of_a_camera_of_before_isapi(
    serve: Callable[[FakeIsapiDevice], Awaitable[TestServer]], *, digest: bool
) -> None:
    """It lists what it notifies and follows its alert stream, signed for the path it was sent by.

    A trigger's number is its place in the list, not its channel; one that only drives an
    output is not notified. CGI authenticates with Basic, which plain HTTP needs the option for.
    """
    fake = FakeIsapiDevice(
        "camera_g2",
        basic=not digest,
        digest=digest,
        stream_parts=[motion_now],
        stream_hold=0.5,
    ).only_cgi()
    server = await serve(fake)
    async with aiohikvision.connect(
        "127.0.0.1", fake.username, fake.password, port=server.port, allow_basic_over_http=not digest
    ) as hik:
        assert hik.events is not None
        assert hik.events.sources == (EventSource("io", 1), EventSource("vmd", 1))
        async with asyncio.timeout(30):
            async for source, state in hik.events.watch():
                assert (source, state.active) == (EventSource("vmd", 1), True)
                break
    assert ("GET", "/Event/notification/alertStream") in fake.requests
    assert ("GET", "/ISAPI/Event/notification/alertStream") not in fake.requests
    assert fake.failed_logins == 0


async def test_a_camera_of_before_isapi_that_fails_on_its_triggers(
    serve: Callable[[FakeIsapiDevice], Awaitable[TestServer]],
) -> None:
    """Its list of triggers is the one of before ISAPI already: it is not asked for twice."""
    fake = FakeIsapiDevice("camera_g2").only_cgi()
    fake.overrides["/Event/triggers"] = (
        500,
        "<ResponseStatus><statusCode>6</statusCode><subStatusCode>deviceError</subStatusCode></ResponseStatus>",
    )
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.events is not None
        assert hik.events.sources == ()
    assert fake.requests.count(("GET", "/Event/triggers")) == 1


async def test_a_path_as_written_is_sent_so(rig: Callable[[OldCamera], Awaitable[IsapiLink]]) -> None:
    """As written, an ISAPI path goes as it is and CGI is not tried instead; the other tasks keep CGI."""
    camera = OldCamera(CGI, checks_first=False)
    link = await rig(camera)
    with as_written():
        # The link learns the device speaks CGI, and still sends the ISAPI path as it is
        with pytest.raises(Unsupported):
            await link.read_xml("/ISAPI/System/deviceInfo")
        assert link.cgi
        assert (await link.read_text("/System/deviceInfo") or "").startswith("<")
    info = await link.read_xml("/ISAPI/System/deviceInfo")
    assert info is not None
    # Known to speak CGI: an ISAPI path as written still goes so, and is missing
    with as_written(), pytest.raises(Unsupported):
        await link.read_xml("/ISAPI/System/Video/inputs/channels/2/motionDetection")
    assert "/ISAPI/System/Video/inputs/channels/2/motionDetection" in camera.asked
    assert await link.read_xml("/ISAPI/System/Video/inputs/channels/2/motionDetection") is not None
