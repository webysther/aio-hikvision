"""The stand-in for hikvision."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from aiohikvision.shim.hikvision.api import CreateDevice
from aiohikvision.shim.hikvision.error import HikvisionError, MissingParamError
from tests.fakes import FakeIsapiDevice
from tests.shim.conftest import call

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from aiohttp.test_utils import TestServer

    type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]

MOTION = "/ISAPI/System/Video/inputs/channels/1/motionDetection"
INFO = "/ISAPI/System/deviceInfo"
ERROR = (500, "<ResponseStatus><statusCode>3</statusCode></ResponseStatus>")


async def test_a_camera(serve: Serve) -> None:
    """What it says of itself, and its motion detection on and off."""
    fake = FakeIsapiDevice("camera_g2")
    server = await serve(fake)
    device = await call(CreateDevice, "127.0.0.1", server.port, fake.username, fake.password)
    version = await call(device.get_version)
    assert version is not None
    assert version.startswith("V")
    assert await call(device.get_about, "nothing") is None
    assert "<firmwareVersion>" in (await call(device.get_about) or "")
    await call(device.enable_motion_detection)
    assert await call(device.is_motion_detection_enabled)
    await call(device.disable_motion_detection)
    assert not await call(device.is_motion_detection_enabled)


async def test_a_sensitivity_of_zero(serve: Serve) -> None:
    """It detects nothing: switching the detection gives it the one asked for."""
    document = (
        "<MotionDetection><enabled>false</enabled><MotionDetectionLayout>"
        "<sensitivityLevel>0</sensitivityLevel></MotionDetectionLayout></MotionDetection>"
    )
    fake = FakeIsapiDevice("camera_g2")
    fake.documents[MOTION] = document
    server = await serve(fake)
    device = await call(
        CreateDevice, "127.0.0.1", server.port, fake.username, fake.password, sensitivity_level=60
    )
    await call(device.enable_motion_detection)
    assert fake.documents[MOTION] == document.replace("false", "true").replace(">0<", ">60<")


async def test_a_camera_that_fails(serve: Serve) -> None:
    """Nothing is raised once it is made."""
    fake = FakeIsapiDevice("camera_g2")
    server = await serve(fake)
    device = await call(CreateDevice, "127.0.0.1", server.port, fake.username, fake.password)
    fake.overrides |= {INFO: ERROR, MOTION: ERROR}
    assert await call(device.get_version) is None
    assert await call(device.is_motion_detection_enabled) is False
    await call(device.enable_motion_detection)
    fake.overrides.clear()
    device = await call(CreateDevice, "127.0.0.1", server.port, fake.username, fake.password)
    fake.password = "changed"  # noqa: S105  # of the fake
    assert await call(device.is_motion_detection_enabled) is False


async def test_the_errors(serve: Serve) -> None:
    """Without an address, and with a camera that refuses the account."""
    with pytest.raises(MissingParamError) as missing:
        CreateDevice()
    assert str(missing.value) == missing.value.message
    server = await serve(FakeIsapiDevice("camera_g2"))
    with pytest.raises(HikvisionError, match="Original exception: BadCredentials") as refused:
        await call(CreateDevice, "127.0.0.1", server.port, "operator", "another")
    assert refused.value.original is not None


async def test_a_document_written_as_given(serve: Serve, caplog: pytest.LogCaptureFixture) -> None:
    """Whole, with nothing read first; a refusal is logged."""
    fake = FakeIsapiDevice("camera_g2")
    server = await serve(fake)
    device = await call(CreateDevice, "127.0.0.1", server.port, fake.username, fake.password)
    document = "<MotionDetection><enabled>true</enabled></MotionDetection>"
    await call(device.put_motion_detection_xml, document)
    assert fake.writes == [("PUT", MOTION, document)]
    fake.password = "changed"  # noqa: S105  # of the fake
    await call(device.put_motion_detection_xml, document)
    assert "Unable to set the motion detection" in caplog.text
