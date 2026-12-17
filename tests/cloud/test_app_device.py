"""A device through the cloud of the Hik-Connect app: ISAPI, doors, calls, pictures and alarm areas."""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING, Any

import pytest
from aiohttp import web

import aiohikvision
from aiohikvision import (
    CallStatus,
    CloudAccount,
    CloudDevice,
    DeviceRejected,
    HikConnectApp,
    HikConnectDevice,
    NoCall,
    NotIsapi,
    Unreachable,
    Unsupported,
    VerificationCodeNeeded,
)
from aiohikvision.__main__ import PASSWORD_VARIABLE, main
from aiohikvision.cloud import routes
from aiohikvision.cloud.app import route as route_module
from aiohikvision.cloud.statuses import RelayRefused
from aiohikvision.models.cloud import AreaMode, CloudCaller, CloudTalkMode
from aiohikvision.parsers.cloud import parse_app_devices, parse_area
from tests.fakes.app_cloud import NO_CALL, PICTURE, SERIAL, device_entry, encrypted_picture

if TYPE_CHECKING:
    from pathlib import Path

    from aiohikvision.cloud.app.device import AppDevice
    from tests.fakes import FakeAppCloud

CODE = "ABCDEF"
CALLER = "/ISAPI/VideoIntercom/callerInfo?format=json"
SIGNAL = "/ISAPI/VideoIntercom/callSignal?format=json"
OPERATION = f"/v3/devconfig/v1/call/{SERIAL}/operation"
CALL = f"/v3/devconfig/v1/call/{SERIAL}/status"
UNLOCK = f"/v3/devconfig/v1/call/{SERIAL}/1/remote/unlock"
KEYED = "/v3/userdevices/v1/isapi"
PLAIN = "/api/device/isapi"
CAPTURE = "/v3/devices/security/capture"
SNAPSHOT = "/ISAPI/Streaming/channels/101/picture"


@pytest.fixture
async def device(account: CloudAccount) -> AppDevice:
    """Return the door station, as the account lists it."""
    (found,) = await account.devices()
    return account.at(found)


@pytest.fixture
async def older(app_cloud: FakeAppCloud, account: CloudAccount) -> AppDevice:
    """Return one the app does not ask by ISAPI."""
    app_cloud.devices = [device_entry(isapi=False)]
    (found,) = await account.devices()
    return account.at(found)


# ---------------------------------------------------------------- the library


async def test_a_door_station_is_the_same_as_over_http(
    app_cloud: FakeAppCloud, account: CloudAccount, caplog: pytest.LogCaptureFixture
) -> None:
    """The same documents give the same device, and its picture comes through the cloud."""
    async with aiohikvision.connect_cloud(account, SERIAL) as hik:
        assert hik.model == "DS-KD8003-IME1(B)"
        assert hik.door_station is not None
        assert hik.door_station.info.doors == (1, 2)
        assert hik.camera is not None
        assert await hik.camera.snapshot() == PICTURE
    assert {line.partition(" ")[0] for _, line, _ in app_cloud.relayed} == {"GET"}  # connecting only reads
    assert app_cloud.asked(CAPTURE)[0]["channelNo"] == "1"
    assert "never tried on a real device" not in caplog.text  # others do this with real accounts


async def test_a_report_through_the_cloud_of_the_app(
    app_cloud: FakeAppCloud, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``--cloud`` alone is the app; nothing of the account is in the report."""
    monkeypatch.setenv(PASSWORD_VARIABLE, app_cloud.password)
    monkeypatch.setattr(routes, "PACE_WINDOW", 0.0)
    monkeypatch.setitem(HikConnectApp.__init__.__kwdefaults__ or {}, "address", app_cloud.address)
    output = tmp_path / "report.json"
    argv = ["report", SERIAL, "--username", app_cloud.username, "--output", str(output), "--cloud"]
    assert await asyncio.to_thread(main, argv) == 0
    report = output.read_text()
    assert "DS-KD8003-IME1(B)" in report
    for secret in (app_cloud.username, app_cloud.password, SERIAL):
        assert secret not in report


# ------------------------------------------------------------------- devices


async def test_what_the_cloud_says_of_a_device(app_cloud: FakeAppCloud, account: CloudAccount) -> None:
    """Where it is, what it has and how it is asked; its addresses are not shown."""
    (device,) = await account.devices()
    assert device == HikConnectDevice(
        id=f"DS-KD8003-IME1(B)0120260101WR{SERIAL}",
        serial=SERIAL,
        name="Entrance",
        category="VIS",
        model="DS-KD8003-IME1(B)",
        version="V3.7.3 build 260915",
        online=True,
        local_address="192.0.2.10",
        public_address="198.51.100.1",
        wifi_signal=80,
        update_available=False,
        encrypted=False,
        talk=CloudTalkMode.FULL_DUPLEX,
        locks={1: 2},
        relays=2,
        answers_isapi=True,
        intercom=True,
    )
    assert "192.0.2.10" not in repr(device)
    app_cloud.status["globalStatus"] = 2
    (gone,) = await account.devices()
    assert isinstance(gone, HikConnectDevice)
    assert (gone.online, gone.local_address, gone.public_address, gone.wifi_signal) == (
        False,
        None,
        None,
        None,
    )


def test_a_device_the_cloud_says_little_of() -> None:
    """What is missing is None, and no mistake in a part spoils the rest."""
    page = {"deviceInfos": [{"deviceSerial": "K1", "supportExt": "{broken"}, "x"], "statusInfos": []}
    (device,) = parse_app_devices(page)
    assert (device.id, device.online, device.talk, device.locks) == ("K1", None, None, {})
    assert parse_app_devices({}) == ()


async def test_the_cameras(app_cloud: FakeAppCloud, device: AppDevice) -> None:
    """One without an id is left out."""
    app_cloud.cameras.append({"cameraName": "no id"})
    (camera,) = await device.cameras()
    assert (camera.id, camera.channel, camera.name, camera.online, camera.shown) == (
        "camera-1",
        1,
        "Street",
        True,
        True,
    )


# --------------------------------------------------------------------- ISAPI


async def test_each_request_is_relayed_as_the_app_does(app_cloud: FakeAppCloud, device: AppDevice) -> None:
    """Those the app has a key for carry it; a space goes before XML only."""
    link = device.link
    await link.read_xml("/ISAPI/System/deviceInfo")
    await link.write_xml("/ISAPI/X", "<X/>")
    await link.call(
        "POST", "/ISAPI/SecurityCP/status/outputStatus", body="{}", content_type="application/json"
    )
    assert app_cloud.relayed == [
        ("", "GET /ISAPI/System/deviceInfo", ""),
        ("", "PUT /ISAPI/X", " <X/>"),
        ("100067", "POST /ISAPI/SecurityCP/status/outputStatus", "{}"),
    ]
    app_cloud.raw[PLAIN] = (200, {"resultCode": 0, "data": {"x": 1}})
    assert await link.read_json("/ISAPI/Y") == {"x": 1}
    app_cloud.raw[PLAIN] = (200, {"resultCode": 0})
    assert (await link.call("GET", "/ISAPI/Z")).body == b""


@pytest.mark.parametrize(("said", "shown"), [({"resultDes": "busy"}, "9: busy"), ({}, "9")])
async def test_a_refusal_of_the_relay(
    app_cloud: FakeAppCloud, device: AppDevice, said: dict[str, str], shown: str
) -> None:
    """It is the cloud's, and keeps its code."""
    app_cloud.raw[PLAIN] = (200, {"resultCode": 9, **said})
    with pytest.raises(RelayRefused, match=shown):
        await device.link.read_xml("/ISAPI/X")


# --------------------------------------------------------------------- doors


async def test_a_door_by_isapi(app_cloud: FakeAppCloud, device: AppDevice) -> None:
    """The channel travels in the request and next to it."""
    await device.open_door(2, channel=3)
    ((key, line, body),) = app_cloud.relayed
    assert (key, line) == ("100044", "PUT /ISAPI/AccessControl/RemoteControl/door/2")
    assert "<channelNo>3</channelNo><cmd>open</cmd>" in body
    assert app_cloud.asked(KEYED)[0]["channelNo"] == "3"


async def test_a_door_by_the_cloud(app_cloud: FakeAppCloud, older: AppDevice) -> None:
    """It is opened only when the device says it did."""
    await older.open_door()
    assert app_cloud.asked(UNLOCK) == [{"srcId": "1", "lockId": "0", "userType": "0"}]
    for data, shown in (('{"rc": 2}', r"rc 2"), (None, "did not open the door$")):
        app_cloud.raw[UNLOCK] = (200, {"meta": {"code": 200}, "data": data})
        with pytest.raises(DeviceRejected, match=shown):
            await older.open_door()


async def test_a_device_from_elsewhere(account: CloudAccount, app_cloud: FakeAppCloud) -> None:
    """One the account did not list is asked by the cloud's own requests."""
    await account.at(CloudDevice(SERIAL)).open_door()
    assert app_cloud.asked(UNLOCK)


# --------------------------------------------------------------------- calls


async def test_a_call_by_isapi(app_cloud: FakeAppCloud, device: AppDevice) -> None:
    """Where it stands, who rings, and the commands in the name of the account."""
    ringing = {"CallerInfo": {"status": "ring", "buildingNo": 1, "floorNo": 2, "unitNo": 3, "lockNum": 2}}
    app_cloud.isapi.overrides[CALLER] = (200, json.dumps(ringing))
    state, caller = await device.read_call()
    assert (state, caller) == (CallStatus.RINGING, CloudCaller(building=1, floor=2, unit=3, locks=2))
    app_cloud.isapi.overrides[CALLER] = (200, NO_CALL)
    assert await device.read_call() == (CallStatus.IDLE, CloudCaller())
    app_cloud.isapi.overrides[CALLER] = (200, NO_CALL.replace("invalidOperation", "notSupport"))
    with pytest.raises(Unsupported):
        await device.read_call()
    app_cloud.isapi.overrides[SIGNAL] = (200, '{"statusCode": 1}')
    app_cloud.relayed.clear()
    await device.answer_call()
    await device.reject_call()
    await device.hang_up()
    assert [json.loads(body)["CallSignal"] for _, _, body in app_cloud.relayed] == [
        {"channelID": 0, "cmdType": command, "sessionId": "person"}
        for command in ("answer", "reject", "hangUp")
    ]
    assert {key for key, _, _ in app_cloud.relayed} == {"100113"}
    # The device says it has no call (Hikvision-Addons #172, an indoor station told to hang up)
    no_request = {
        "statusCode": "4",
        "subStatusCode": "Unknow",
        "errorMsg": "noRequest",
        "errorCode": 1073770506,
    }
    app_cloud.isapi.responders[SIGNAL.partition("?")[0]] = lambda _method, _body: web.json_response(
        no_request
    )
    with pytest.raises(NoCall):
        await device.hang_up()


async def test_a_call_by_the_cloud(app_cloud: FakeAppCloud, older: AppDevice) -> None:
    """The cloud says nothing while nobody calls; a state nobody knows is None."""
    assert await older.read_call() == (CallStatus.IDLE, CloudCaller())
    assert app_cloud.asked(CALL)[0]["clientType"] == "55"
    for data, state in (
        ({"callStatus": 2, "callerInfo": {"devNo": 5}}, CallStatus.RINGING),
        ({"callStatus": 1, "verFlag": 1, "callerInfo": {"status": "onCall"}}, CallStatus.ON_CALL),
        ({"callStatus": 9}, None),
    ):
        app_cloud.call = json.dumps(data)
        assert (await older.read_call())[0] == state
    for command in (older.answer_call, older.reject_call, older.hang_up):
        await command()
    assert app_cloud.asked(OPERATION) == [{"cmdId": str(number), "handler": "person"} for number in (2, 3, 5)]


# ------------------------------------------------------------------ pictures


async def test_a_picture(app_cloud: FakeAppCloud, device: AppDevice) -> None:
    """It is taken, and fetched from another server without the session."""
    assert await device.snapshot(2) == PICTURE
    assert app_cloud.asked(CAPTURE) == [{"deviceSerial": SERIAL, "channelNo": "2", "isEncrypted": "0"}]
    app_cloud.picture = b"<html>gone</html>"
    with pytest.raises(NotIsapi, match="no picture"):
        await device.snapshot()
    app_cloud.raw[CAPTURE] = (200, {"meta": {"code": 200}})
    with pytest.raises(NotIsapi, match="where the picture is"):
        await device.snapshot()


async def test_an_encrypted_picture(app_cloud: FakeAppCloud, account: CloudAccount) -> None:
    """The verification code reads it, over the link too; without it, or with another, the fault says so."""
    app_cloud.status["isEncrypt"] = 1
    app_cloud.picture = encrypted_picture(CODE)
    (found,) = await account.devices()
    assert await account.at(found, verification_code=CODE).snapshot() == PICTURE
    assert app_cloud.asked(CAPTURE)[0]["isEncrypted"] == "1"
    link = account.at(found, verification_code=CODE).link
    assert (await link.read_bytes(SNAPSHOT)).body == PICTURE
    assert CODE in link.secrets
    for code in (None, "GHIJKL"):
        with pytest.raises(VerificationCodeNeeded):
            await account.at(found, verification_code=code).snapshot()


# --------------------------------------------------------------- alarm areas


async def test_the_alarm_areas(app_cloud: FakeAppCloud, device: AppDevice) -> None:
    """They are made, armed, changed and removed."""
    area = await device.areas.create("Yard", ["camera-1", "camera-2", "camera-1"])
    assert (area.id, area.name, area.mode) == (1, "Yard", None)
    assert area.created is not None
    assert await device.areas.cameras(1) == ("camera-1", "camera-2")
    modes = []
    for change in (device.areas.arm(1), device.areas.arm(1, silently=True), device.areas.disarm(1)):
        await change
        modes += [found.mode for found in await device.areas.read()]
    assert modes == [AreaMode.ARMED, AreaMode.ARMED_SILENTLY, AreaMode.DISARMED]
    same = await device.areas.change_cameras(1, add=["camera-2"])
    assert same is not None
    assert same.id == 1
    changed = await device.areas.change_cameras(1, add=["camera-3"], remove=["camera-1"])
    assert changed is not None
    assert app_cloud.members[changed.id] == ["camera-2", "camera-3"]
    app_cloud.areas[7] = app_cloud.areas.pop(changed.id) | {"groupId": 7}
    app_cloud.members[7] = ["camera-2"]
    assert await device.areas.change_cameras(7, remove=["camera-2"]) is None
    assert not app_cloud.areas


async def test_alarm_areas_that_cannot_be(app_cloud: FakeAppCloud, device: AppDevice) -> None:
    """An empty one is never asked for, and one lost on the way is told how to make again."""
    for refused in (device.areas.create("Yard", []), device.areas.replace(1, "Yard", [])):
        with pytest.raises(ValueError, match="at least one camera"):
            await refused
    app_cloud.members[5] = ["camera-1"]
    with pytest.raises(LookupError, match="no area 5"):
        await device.areas.change_cameras(5, add=["camera-2"])
    area = await device.areas.create("Yard", ["camera-1"])
    path = f"/v3/devices/group/{SERIAL}"
    app_cloud.raw[path] = (200, {"meta": {"code": 200}})
    with pytest.raises(NotIsapi, match="which area") as caught:
        await device.areas.replace(area.id, "Yard", ["camera-2"])
    assert "was removed and not made again" in caught.value.__notes__[0]


def test_an_area_the_cloud_says_little_of() -> None:
    """Without an id it is none; a time out of every calendar is none."""
    assert parse_area({"groupName": "x"}) is None
    area = parse_area({"groupId": 1, "createTime": 10**30, "mode": 1})
    assert area is not None
    assert (area.created, area.modified, area.mode) == (None, None, AreaMode.ARMED)


async def test_a_device_the_cloud_lost(app_cloud: FakeAppCloud, device: AppDevice) -> None:
    """Its requests say so."""
    app_cloud.raw[route_module._KEYED_PATH] = (200, {"meta": {"code": 2009}})
    with pytest.raises(Unreachable, match="2009"):
        await device.open_door()
    answer: dict[str, Any] = {"meta": {"code": 2003}}
    app_cloud.raw[CAPTURE] = (200, answer)
    with pytest.raises(Unreachable):
        await device.snapshot()
