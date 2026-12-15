"""A camera of before ISAPI: the link finds its legacy paths and sends the paths that have one by it."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

import aiohttp
import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

import aiohikvision
from aiohikvision import Detection
from aiohikvision.isapi.wire.faults import NotIsapi, Unsupported
from aiohikvision.isapi.wire.legacy import legacy_path
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

INFO = '<?xml version="1.0"?><DeviceInfo><deviceName>Old</deviceName></DeviceInfo>'
MOTION = "<MotionDetection><enabled>true</enabled></MotionDetection>"
LEGACY = {"/System/deviceInfo": INFO, "/MotionDetection/2": MOTION}
CHALLENGE = 'Digest qop="auth", realm="r", nonce="n1"'
ANNOUNCED = "serves the paths of before ISAPI only"


class OldCamera:
    """Serves ``documents`` by path, to any digest; ``checks_first`` asks for it before looking a path up."""

    def __init__(self, documents: dict[str, str], *, checks_first: bool) -> None:
        self.documents = documents
        self.checks_first = checks_first
        self.asked: list[str] = []

    async def handle(self, request: web.Request) -> web.Response:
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
    opened: list[tuple[TestServer, aiohttp.ClientSession]] = []

    async def make(camera: OldCamera) -> IsapiLink:
        app = web.Application()
        app.router.add_route("*", "/{tail:.*}", camera.handle)
        server = TestServer(app)
        await server.start_server()
        session = aiohttp.ClientSession()
        opened.append((server, session))
        return IsapiLink(session, Endpoint(server.host, server.port, "http"), "admin", "pw-123")

    yield make
    for server, session in opened:
        await session.close()
        await server.close()


@pytest.mark.parametrize("checks_first", [False, True], ids=["looks_up_first", "checks_first"])
async def test_a_camera_of_before_isapi_is_read_by_its_legacy_paths(
    rig: Callable[[OldCamera], Awaitable[IsapiLink]], caplog: pytest.LogCaptureFixture, *, checks_first: bool
) -> None:
    """Whether the missing ISAPI path shows before authentication or after, the legacy paths are kept."""
    camera = OldCamera(LEGACY, checks_first=checks_first)
    link = await rig(camera)
    assert not link.legacy_paths
    with caplog.at_level(logging.INFO, logger="aiohikvision.isapi.wire.link"):
        info = await link.read_xml("/ISAPI/System/deviceInfo")
        motion = await link.read_xml("/ISAPI/System/Video/inputs/channels/2/motionDetection")
        streams = await link.read_xml("/ISAPI/Streaming/channels", optional=True)
    assert link.legacy_paths
    assert info is not None
    assert info.text("deviceName") == "Old"
    assert motion is not None
    assert motion.flag("enabled") is True
    assert streams is None  # a path without a legacy name goes as it is: such a camera has none
    assert "/MotionDetection/2" in camera.asked
    assert "/ISAPI/Streaming/channels" in camera.asked
    assert sum(ANNOUNCED in record.getMessage() for record in caplog.records) == 1
    assert "/ISAPI/System/deviceInfo" in link.served  # known by its ISAPI name
    assert "/ISAPI/System/deviceInfo" not in link.unsupported


async def test_a_device_without_either_path_is_not_isapi(
    rig: Callable[[OldCamera], Awaitable[IsapiLink]],
) -> None:
    """Missing before authentication, the ISAPI path and the legacy one: as before, not an ISAPI device."""
    link = await rig(OldCamera({}, checks_first=False))
    with pytest.raises(NotIsapi, match="HTTP 404"):
        await link.read_xml("/ISAPI/System/deviceInfo")
    assert not link.legacy_paths


async def test_a_device_that_lacks_only_device_info_keeps_its_isapi_paths(
    rig: Callable[[OldCamera], Awaitable[IsapiLink]],
) -> None:
    """Missing after authentication, with no legacy path either: the ISAPI path's absence stands."""
    camera = OldCamera({"/ISAPI/Streaming/channels": "<StreamingChannelList/>"}, checks_first=True)
    link = await rig(camera)
    with pytest.raises(Unsupported):
        await link.read_xml("/ISAPI/System/deviceInfo")
    assert not link.legacy_paths
    assert camera.asked.count("/System/deviceInfo") == 1
    assert await link.read_xml("/ISAPI/Streaming/channels") is not None
    assert await link.read_xml("/ISAPI/System/deviceInfo", optional=True) is None  # not asked again


async def test_only_a_read_of_who_the_device_is_looks_for_the_legacy_paths(
    rig: Callable[[OldCamera], Awaitable[IsapiLink]],
) -> None:
    camera = OldCamera({"/ISAPI/Streaming/channels": "<StreamingChannelList/>"}, checks_first=True)
    link = await rig(camera)
    with pytest.raises(Unsupported):
        await link.call("PUT", "/ISAPI/System/deviceInfo", body=INFO)
    with pytest.raises(Unsupported):
        await link.read_xml("/ISAPI/Event/triggers")
    assert "/System/deviceInfo" not in camera.asked


@pytest.mark.parametrize(
    ("path", "legacy"),
    [
        ("/ISAPI/System/deviceInfo", "/System/deviceInfo"),
        ("/ISAPI/system/DeviceInfo", "/System/deviceInfo"),
        ("/ISAPI/System/Video/inputs/channels/1/motionDetection", "/MotionDetection/1"),
        ("/ISAPI/System/Video/Inputs/channels/12/motionDetection", "/MotionDetection/12"),
        ("/ISAPI/System/Video/inputs/channels/1/motionDetection/capabilities", None),
        ("/ISAPI/Streaming/channels", None),
    ],
)
def test_the_legacy_name_of_a_path(path: str, legacy: str | None) -> None:
    assert legacy_path(path) == (legacy or path)


async def test_a_camera_of_before_isapi_through_connect(
    serve: Callable[[FakeIsapiDevice], Awaitable[TestServer]],
) -> None:
    """``connect()`` reads who it is, says so in its summary, and switches its motion detection."""
    fake = FakeIsapiDevice("camera_g2")
    motion = "/ISAPI/System/Video/inputs/channels/1/motionDetection"
    fake.documents = {
        "/System/deviceInfo": fake._index["/ISAPI/System/deviceInfo"][1],
        "/MotionDetection/1": fake._index[motion][1],
    }
    fake.overrides = {path: (404, "") for path in fake._index if path.startswith("/ISAPI/")}
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.name == "Back Fence"
        assert "Paths: those of before ISAPI, only who it is and its motion detection" in hik.device.summary()
        assert hik.camera is not None
        await hik.camera.switch(Detection.MOTION, on=False)
    assert [(method, path) for method, path, _ in fake.writes] == [("PUT", "/MotionDetection/1")]
