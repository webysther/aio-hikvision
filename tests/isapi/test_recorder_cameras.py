"""A recorder's cameras: whether it reaches them, who they are, and those on its network.

But for the states of the fake recorder, the answers below are made up, with the fields a
recorder may send, loose types and missing parts.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

import aiohttp
import pytest

from aiohikvision.isapi.wire.faults import NotIsapi
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.models.recorder_cameras import CameraConnection, CameraState, FoundCamera
from aiohikvision.parsers.recorder_cameras import parse_camera_states, parse_found_cameras
from aiohikvision.services.recorder_cameras import RecorderCameras
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]

CHANNELS = "/ISAPI/ContentMgmt/InputProxy/channels"
SEARCH = "/ISAPI/ContentMgmt/InputProxy/search"


@asynccontextmanager
async def cameras(serve: Serve, fake: FakeIsapiDevice) -> AsyncIterator[RecorderCameras]:
    """Serve the fake recorder, and give its cameras."""
    server = await serve(fake)
    async with aiohttp.ClientSession() as session:
        yield RecorderCameras(
            IsapiLink(session, Endpoint("127.0.0.1", server.port), fake.username, fake.password)
        )


async def test_whether_the_recorder_reaches_its_cameras(serve: Serve) -> None:
    fake = FakeIsapiDevice("nvr")
    fake.documents[f"{CHANNELS}/2/status"] = (
        "<InputProxyChannelStatus><id>2</id><online>false</online>"
        "<chanDetectResult>errorUserNameOrPasswd</chanDetectResult></InputProxyChannelStatus>"
    )
    async with cameras(serve, fake) as service:
        first, second, *_ = await service.states()
        assert first == CameraState(
            1, online=True, connection=CameraConnection.CONNECTED, streams=(101, 102), password="strong"
        )
        assert second.password == "invalid"
        assert await service.state(2) == CameraState(
            2, online=False, connection=CameraConnection.BAD_CREDENTIALS
        )
        assert await service.state(9) is None


@pytest.mark.parametrize(
    ("written", "expected"),
    [
        ("chacnNoError", CameraConnection.BAD_CHANNEL),
        ("cipAddrConflictWithDev", CameraConnection.ADDRESS_CONFLICT),
        ("ipAddrConflicWithIpc", CameraConnection.ADDRESS_CONFLICT),
        ("netUnreachable", CameraConnection.UNREACHABLE),
        ("unknownError", CameraConnection.OTHER),
    ],
)
def test_what_is_wrong_with_a_camera(written: str, expected: CameraConnection) -> None:
    document = parse(
        "<InputProxyChannelStatusList><InputProxyChannelStatus><id>1</id>"
        "<streamingProxyChannelIdList><streamingProxyChannelId>main</streamingProxyChannelId>"
        "<streamingProxyChannelId/></streamingProxyChannelIdList>"
        f"<chanDetectResult>{written}</chanDetectResult></InputProxyChannelStatus>"
        "<InputProxyChannelStatus><online>true</online></InputProxyChannelStatus></InputProxyChannelStatusList>"
    )
    assert parse_camera_states(document) == (CameraState(1, connection=expected),)


async def test_who_a_camera_is(serve: Serve) -> None:
    fake = FakeIsapiDevice("nvr")
    fake.documents[f"{CHANNELS}/1/deviceInfo"] = (
        "<DeviceInfo><deviceName>REDACTED</deviceName><model>DS-0000CAM</model>"
        "<serialNumber>REDACTED</serialNumber><macAddress>00:00:5e:00:53:01</macAddress>"
        "<firmwareVersion>V5.7.3</firmwareVersion></DeviceInfo>"
    )
    fake.documents[f"{CHANNELS}/2/deviceInfo"] = "<DeviceInfo><deviceName>REDACTED</deviceName></DeviceInfo>"
    async with cameras(serve, fake) as service:
        camera = await service.identity(1)
        assert camera is not None
        assert (camera.model, camera.mac) == ("DS-0000CAM", "00:00:5e:00:53:01")
        assert await service.identity(2) is None
        assert await service.identity(3) is None


async def test_the_cameras_on_the_network(serve: Serve) -> None:
    fake = FakeIsapiDevice("nvr")
    fake.documents[SEARCH] = (
        "<VideoSourceList><VideoSourceDescriptor><id>1</id><proxyProtocol>HIKVISION</proxyProtocol>"
        "<ipAddress>192.0.2.20</ipAddress><serialNumber>REDACTED-1</serialNumber>"
        "<macAddress>00:00:5e:00:53:02</macAddress><firmwareVersion>V5.7.3</firmwareVersion>"
        "<managePortNo>8000</managePortNo><userName>never-read</userName><password>never-read</password>"
        "<srcInputPortNums>1</srcInputPortNums><deviceModel>DS-0000CAM</deviceModel></VideoSourceDescriptor>"
        "<VideoSourceDescriptor><id>2</id><hostName>camera.example</hostName></VideoSourceDescriptor>"
        "<VideoSourceDescriptor/></VideoSourceList>"
    )
    async with cameras(serve, fake) as service:
        first, second, third = await service.find()
        assert first == FoundCamera(
            "192.0.2.20",
            8000,
            "hikvision",
            "DS-0000CAM",
            "V5.7.3",
            1,
            serial="REDACTED-1",
            mac="00:00:5e:00:53:02",
        )
        assert not {"never-read", "REDACTED-1", "00:00:5e:00:53:02"} & set(repr(first).split("'"))
        assert second == FoundCamera("camera.example")
        assert third == FoundCamera(None)
        fake.documents[SEARCH] = "not a document"
        with pytest.raises(NotIsapi):
            await service.find()
    assert fake.writes == []


async def test_a_device_that_is_no_recorder(serve: Serve) -> None:
    async with cameras(serve, FakeIsapiDevice("camera_g3")) as service:
        assert await service.states() == ()
        assert await service.find() == ()
    assert parse_found_cameras(None) == ()


def test_every_value_has_its_code() -> None:
    assert [member.code for member in CameraConnection] == list(range(1, len(CameraConnection) + 1))
