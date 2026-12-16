"""The stand-in for hikconnect."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

import pytest
from aiohttp import web

from aiohikvision.shim.hikconnect.api import HikConnect
from aiohikvision.shim.hikconnect.exceptions import (
    CallError,
    CaptchaRequired,
    DeviceOffline,
    IsapiError,
    LoginError,
    SnapshotError,
    UnlockError,
)
from tests.fakes import FakeAppCloud, FakeIsapiDevice
from tests.fakes.app_cloud import CAPTCHA, PICTURE, SERIAL

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

CALLER = "/ISAPI/VideoIntercom/callerInfo?format=json"
STATUS = f"/v3/devconfig/v1/call/{SERIAL}/status"


@pytest.fixture
async def cloud() -> AsyncIterator[FakeAppCloud]:
    """Give the cloud of the app, a door station behind it."""
    async with FakeAppCloud(FakeIsapiDevice("door_station")) as cloud:
        yield cloud


@pytest.fixture
async def api(cloud: FakeAppCloud) -> AsyncIterator[HikConnect]:
    """Give the stand-in, logged in."""
    async with HikConnect() as api:
        api.BASE_URL = cloud.address
        await api.login(cloud.username, cloud.password)
        yield api


async def test_the_login(cloud: FakeAppCloud, api: HikConnect) -> None:
    """It says until when it lasts, and is renewed when asked."""
    assert not api.is_refresh_login_needed()
    before = api.login_valid_until
    assert before is not None
    await api.refresh_login()
    assert api.login_valid_until is not None
    assert api.login_valid_until >= before
    assert cloud.address == api.BASE_URL
    api.login_valid_until = datetime.now() + timedelta(minutes=5)  # noqa: DTZ005  # as hikconnect's
    assert api.is_refresh_login_needed()


async def test_a_captcha() -> None:
    """The login waits for its code, then goes on with it."""
    async with (
        FakeAppCloud(FakeIsapiDevice("door_station"), wants_captcha=True) as cloud,
        HikConnect() as api,
    ):
        api.BASE_URL = cloud.address
        assert await api.get_captcha(cloud.username)  # before any login too
        with pytest.raises(CaptchaRequired):
            await api.login(cloud.username, cloud.password)
        assert await api.get_captcha(cloud.username)
        with pytest.raises(CaptchaRequired):
            await api.login(cloud.username, cloud.password, image_code="wrong")
        await api.login(cloud.username, cloud.password, image_code=CAPTCHA)
        assert not api.is_refresh_login_needed()


async def test_a_login_that_fails(cloud: FakeAppCloud) -> None:
    """A wrong password, and a client that never logged in."""
    api = HikConnect()
    api.BASE_URL = cloud.address
    assert api.is_refresh_login_needed()
    with pytest.raises(LoginError, match="log in first"):
        await api.refresh_login()
    with pytest.raises(LoginError):
        await api.login(cloud.username, "another")
    await api.close()
    await api.close()


async def test_the_devices(cloud: FakeAppCloud, api: HikConnect) -> None:
    """Each a dict, with its cameras."""
    (device,) = [device async for device in api.get_devices()]
    assert device["serial"] == SERIAL
    assert device["is_online"] is True
    cloud.devices[0].pop("supportExt", None)
    (silent,) = [device async for device in api.get_devices()]
    assert silent["talk"] == 0
    (camera,) = [camera async for camera in api.get_cameras(SERIAL)]
    assert camera["channel_number"] == 1


@pytest.mark.parametrize("isapi", [True, False])
async def test_the_doors_and_the_calls(cloud: FakeAppCloud, api: HikConnect, isapi: bool) -> None:
    """Each command, the way the caller says the device takes."""
    caller = {"buildingNo": 1, "lockNum": 2}
    cloud.isapi.overrides[CALLER] = (200, json.dumps({"CallerInfo": {"status": "ring", **caller}}))
    cloud.isapi.overrides["/ISAPI/VideoIntercom/callSignal?format=json"] = (200, '{"statusCode": 1}')
    cloud.call = json.dumps({"callStatus": 2, "callerInfo": caller})
    await api.unlock(SERIAL, 1, isapi=isapi)
    assert await api.get_call_status(SERIAL, isapi=isapi) == {
        "status": "ringing",
        "info": {"building_number": 1, "lock_number": 2},
    }
    await api.answer_call(SERIAL, isapi=isapi)
    await api.cancel_call(SERIAL, isapi=isapi)
    await api.hangup_call(SERIAL, isapi=isapi)


async def test_a_state_nobody_knows(cloud: FakeAppCloud, api: HikConnect) -> None:
    """It is said so."""
    cloud.call = json.dumps({"callStatus": 9})
    assert await api.get_call_status(SERIAL) == {"status": "unknown", "info": {}}


async def test_what_the_cloud_or_the_device_refuses(cloud: FakeAppCloud, api: HikConnect) -> None:
    """Each with the error of hikconnect's."""
    refusal = {"statusCode": 6, "subStatusCode": "badParameters"}
    for path in (
        "/ISAPI/VideoIntercom/callerInfo",
        "/ISAPI/VideoIntercom/callSignal",
        "/ISAPI/VideoIntercom/callStatus",
        "/ISAPI/AccessControl/RemoteControl/door/1",
    ):
        cloud.isapi.responders[path] = lambda *_: web.json_response(refusal, status=400)
    with pytest.raises(UnlockError):
        await api.unlock(SERIAL, 1, isapi=True)
    with pytest.raises(IsapiError):
        await api.get_call_status(SERIAL, isapi=True)
    with pytest.raises(CallError):
        await api.answer_call(SERIAL, isapi=True)
    cloud.raw[STATUS] = (200, {"meta": {"code": 2009, "message": "device offline"}})
    with pytest.raises(DeviceOffline):
        await api.get_call_status(SERIAL)
    cloud.raw[STATUS] = (200, {"meta": {"code": 9999, "message": "?"}})
    with pytest.raises(DeviceOffline):
        await api.get_call_status(SERIAL)


async def test_a_picture(cloud: FakeAppCloud, api: HikConnect) -> None:
    """A JPEG, or the error of one that cannot be had."""
    assert await api.get_snapshot(SERIAL, 1) == PICTURE
    cloud.picture = b"no picture"
    with pytest.raises(SnapshotError):
        await api.get_snapshot(SERIAL, 1)


def test_what_is_left_out() -> None:
    """The error says what does it in aiohikvision."""
    api: Any = HikConnect()
    with pytest.raises(AttributeError, match=r"use account\.at\(device\)\.live\(channel\)"):
        api.live_stream("K00000001", 1)
