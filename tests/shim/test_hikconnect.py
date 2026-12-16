"""The stand-in for hikconnect."""

from __future__ import annotations

import asyncio
import base64
import json
import logging
from contextlib import aclosing, asynccontextmanager
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

import aiohttp
import pytest
from aiohttp import web

from aiohikvision.cloud.app.live import read_tokens
from aiohikvision.services.intercom.indoor import RELAY_STATUS_PATH
from aiohikvision.shim.hikconnect import push as shim_push
from aiohikvision.shim.hikconnect.api import HikConnect
from aiohikvision.shim.hikconnect.exceptions import (
    CallError,
    CaptchaRequired,
    CloudUnreachable,
    DeviceOffline,
    HikConnectError,
    IsapiError,
    LoginError,
    PushError,
    SnapshotError,
    StreamError,
    UnlockError,
)
from aiohikvision.shim.hikconnect.push import parse_message
from aiohikvision.shim.hikconnect.redact import mask_serial, redact, redact_error
from aiohikvision.shim.hikconnect.talk import CODEC_NAMES, CODECS
from tests.cloud.test_app_video import packets, pictures
from tests.fakes import FakeAppCloud, FakeIsapiDevice, FakePushServer, FakeStreamServer, FakeTalkServer
from tests.fakes.app_cloud import CAPTCHA, PICTURE, SERIAL, encrypted_picture
from tests.fakes.app_servers import media_head
from tests.isapi.test_indoor_station import indoor_station, relay_page

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable

    from aiohikvision.shim.hikconnect.stream import Frame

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


async def test_what_the_cloud_answers_is_in_the_log(
    cloud: FakeAppCloud, api: HikConnect, caplog: pytest.LogCaptureFixture
) -> None:
    """At the debug level, without what must not be posted: the log is how users show what happened."""
    caplog.set_level(logging.DEBUG, "aiohikvision.shim.hikconnect")
    await api.login(cloud.username, cloud.password)
    await api.refresh_login()
    assert [device["serial"] async for device in api.get_devices()] == [SERIAL]
    await api.get_call_status(SERIAL)
    await api.get_call_status(SERIAL, isapi=True)
    await api.get_captcha(cloud.username)
    await read_tokens(api._route, 1)  # as the live video asks for them
    lines = [record.getMessage() for record in caplog.records if record.name.endswith("_route")]
    for start in (
        "GET /v3/userdevices/v1/devices/pagelist: 200 {",
        f"GET /v3/devconfig/v1/call/{mask_serial(SERIAL)}/status: 200 {{",
        "POST /v3/userdevices/v1/isapi ('GET /ISAPI/VideoIntercom/callerInfo",
        "GET /v3/captcha: 200 (",
        "POST /api/user/token/get: 200 (",
    ):
        assert any(line.startswith(start) for line in lines), start
    for secret in (SERIAL, cloud.username, cloud.password, "stream-token"):
        assert secret not in caplog.text

    caplog.clear()
    caplog.set_level(logging.INFO, "aiohikvision.shim.hikconnect")
    await api.get_call_status(SERIAL)
    assert not caplog.records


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


async def test_a_captcha_answered_by_another_client() -> None:
    """Home Assistant makes a client for each try: the code goes with the first login of the second."""
    async with FakeAppCloud(FakeIsapiDevice("door_station"), wants_captcha=True) as cloud:
        async with HikConnect() as first:
            first.BASE_URL = cloud.address
            with pytest.raises(CaptchaRequired):
                await first.login(cloud.username, cloud.password)
            assert await first.get_captcha(cloud.username)
        async with HikConnect() as second:
            second.BASE_URL = cloud.address
            await second.login(cloud.username, cloud.password, image_code=CAPTCHA)
            assert not second.is_refresh_login_needed()


async def test_another_login_keeps_the_account(cloud: FakeAppCloud, api: HikConnect) -> None:
    """What follows the account goes on; a refused password is forgotten, another server starts again."""
    account = api._account
    with pytest.raises(LoginError):
        await api.login(cloud.username, "another")
    with pytest.raises(LoginError):
        await api.refresh_login()
    with pytest.raises(LoginError):
        _ = [device async for device in api.get_devices()]
    await api.login(cloud.username, cloud.password)
    assert api._account is account
    async with FakeAppCloud(FakeIsapiDevice("door_station")) as other:
        api.BASE_URL = other.address
        await api.login(other.username, other.password)
        assert api._account is not account


async def test_a_cloud_out_of_reach(cloud: FakeAppCloud, api: HikConnect) -> None:
    """The error is one of hikconnect's and one of aiohttp, as the integrations catch either."""
    assert issubclass(CloudUnreachable, HikConnectError)
    assert issubclass(CloudUnreachable, aiohttp.ClientError)
    for path in (
        "/v3/userdevices/v1/devices/pagelist",
        "/v3/userdevices/v1/cameras/info",
        "/v3/apigateway/login",
        "/v3/users/publickey",
        f"/v3/devices/group/{SERIAL}/list",
    ):
        cloud.raw[path] = (503, "")
    with pytest.raises(CloudUnreachable):
        _ = [device async for device in api.get_devices()]
    with pytest.raises(CloudUnreachable):
        _ = [camera async for camera in api.get_cameras(SERIAL)]
    with pytest.raises(CloudUnreachable):
        _ = [area async for area in api.get_areas(SERIAL)]
    with pytest.raises(CloudUnreachable):
        await api.refresh_login()
    with pytest.raises(CloudUnreachable):
        await api.login(cloud.username, cloud.password)


async def test_the_channel_of_a_call(cloud: FakeAppCloud, api: HikConnect) -> None:
    """A device is asked on the channel the caller gives, and a relay on none."""
    cloud.isapi.overrides[CALLER] = (200, '{"CallerInfo": {"status": "idle"}}')
    cloud.isapi.overrides["/ISAPI/VideoIntercom/callSignal?format=json"] = (200, '{"statusCode": 1}')
    cloud.isapi.responders["/ISAPI/SecurityCP/control/outputs/1"] = lambda *_: web.json_response(
        {"statusCode": 1, "statusString": "OK"}
    )
    await api.get_call_status(SERIAL, isapi=True, channel_number=3)
    await api.answer_call(SERIAL, isapi=True, channel_number=3)
    await api.unlock(SERIAL, 2, isapi=True)
    await api.set_relay(SERIAL, 1, True)  # noqa: FBT003  # as hikconnect takes it
    asked = cloud.asked("/v3/userdevices/v1/isapi")
    assert [request.get("channelNo") for request in asked] == ["3", "3", "2", None]


def test_decrypt_a_picture() -> None:
    """By the verification code of the device."""
    assert HikConnect.decrypt_image(encrypted_picture("ABCDEF"), "ABCDEF") == PICTURE
    with pytest.raises(SnapshotError):
        HikConnect.decrypt_image(encrypted_picture("ABCDEF"), "FEDCBA")


# --------------------------------------------------------- video and sound


@pytest.mark.parametrize(("codec", "name", "number"), [("h264", "h264", 1), ("hevc", "h265", 5)])
async def test_live_video(cloud: FakeAppCloud, api: HikConnect, codec: str, name: str, number: int) -> None:
    """Each picture is a ``Frame``, on a clock of 90 kHz."""
    sent = pictures(codec)
    media = [packet for n, data in enumerate(sent) for packet in packets(data, 3601 * n, codec, size=1000)]
    frames: list[Frame] = []
    async with FakeStreamServer(media, media_head(4, number)) as server, asyncio.timeout(30):
        cloud.servers = {"VTM": {SERIAL: {"domain": "127.0.0.1", "port": server.port}}}
        async with aclosing(api.live_stream(SERIAL, 1, main_stream=False)) as playing:
            async for frame in playing:
                frames.append(frame)
                if len(frames) == 3:
                    break
    assert [frame.codec for frame in frames] == [name] * 3
    assert [frame.pts for frame in frames] == [0, 3601, 7202]
    assert frames[0].keyframe


async def test_no_video_and_no_talk(api: HikConnect) -> None:
    """A device the cloud has no server for."""
    with pytest.raises(StreamError):
        await anext(api.live_stream(SERIAL, 1))
    with pytest.raises(StreamError):
        async with api.talk(SERIAL, 1):
            pass


async def test_two_way_audio(cloud: FakeAppCloud, api: HikConnect) -> None:
    """Sound goes both ways in the codec of the device, and a talk that ended says so."""
    sound = b"\xd5" * 160
    async with FakeTalkServer() as server, asyncio.timeout(30):
        cloud.servers = {"TTS": {SERIAL: {"domain": "127.0.0.1", "port": server.port}}}
        async with api.talk(SERIAL, 1) as talk:
            assert CODEC_NAMES[talk.codec] == talk.codec_name
            assert (talk.codec_name, talk.codec) in CODECS
            await talk.send(sound)
            assert await anext(talk.received()) == sound
            server.cut()
            with pytest.raises(StreamError):
                _ = [heard async for heard in talk.received()]
            with pytest.raises(StreamError):
                await talk.send(sound)
        async with api.talk(SERIAL, 1) as talk:
            await talk.close()
            assert [heard async for heard in talk.received()] == []


# ---------------------------------------------------------------- messages

RING = {"ext": f"3,3,0,{SERIAL},1,x"}


@asynccontextmanager
async def pushing(cloud: FakeAppCloud) -> AsyncIterator[FakePushServer]:
    """Give the server of the messages."""
    async with FakePushServer(lambda: cloud._valid or "") as server, asyncio.timeout(30):
        cloud.push_server = ("127.0.0.1", server.port)
        yield server


async def test_the_messages(cloud: FakeAppCloud, api: HikConnect) -> None:
    """Each comes as the cloud wrote it; a callback that fails stops none, and the state is hikconnect's."""
    taken: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
    states: list[dict[str, Any]] = []

    def take(message: dict[str, Any]) -> None:
        taken.put_nowait(message)
        raise RuntimeError

    async with pushing(cloud) as server:
        server.to_send = [server.message(RING), server.message({"ext": "x"})]
        push = api.push(take, None, states.append)
        assert not push.connected.is_set()
        running = asyncio.create_task(push.run())
        assert [await taken.get(), await taken.get()] == [RING, {"ext": "x"}]
        assert push.connected.is_set()
        running.cancel()
        with pytest.raises(asyncio.CancelledError):
            await running
        assert not push.connected.is_set()
        assert states[-1] == push.state
        assert set(push.state) == {"dev_serial", "session_key", "devid", "masterkey", "update_time"}
        assert isinstance(push.state["update_time"], int)
        # With the state, the next start renews its key (7) instead of making another client (4)
        server.requests.clear()
        running = asyncio.create_task(api.push(taken.put_nowait, push.state).run())
        assert await taken.get() == RING
        running.cancel()
        assert server.requests == [7, 10]


async def test_a_client_the_cloud_forgot(cloud: FakeAppCloud, api: HikConnect) -> None:
    """Its id and its key leave the state, and another is made."""
    monkey = pytest.MonkeyPatch()
    monkey.setattr("aiohikvision.cloud.app.push.RETRY_STEP", 0.0)
    states: list[dict[str, Any]] = []
    taken: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
    async with pushing(cloud) as server:
        server.to_send = [server.message(RING)]
        server.refuses = [4]
        running = asyncio.create_task(api.push(taken.put_nowait, {"devid": "00"}, states.append).run())
        assert await taken.get() == RING
        running.cancel()
    monkey.undo()
    assert "devid" not in states[0]
    assert states[-1]["devid"] == server.client_id.hex()


async def test_the_messages_never_stop_for_good(
    cloud: FakeAppCloud, api: HikConnect, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A refused account is tried again, as a login may have mended it."""
    monkeypatch.setattr(shim_push, "RETRY_AFTER", 0.01)
    taken: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
    with pytest.raises(LoginError):
        await api.login(cloud.username, "another")
    async with pushing(cloud) as server:
        server.to_send = [server.message(RING)]
        running = asyncio.create_task(api.push(taken.put_nowait).run())
        await asyncio.sleep(0.05)
        assert taken.empty()
        await api.login(cloud.username, cloud.password)
        assert await taken.get() == RING
        running.cancel()


async def test_the_registration_of_the_messages(cloud: FakeAppCloud, api: HikConnect) -> None:
    """Whether the cloud takes it, and where the messages start."""
    assert await api.register_push() is True
    cloud.takes_push = False
    assert await api.register_push() is False
    with pytest.raises(PushError):
        await api.get_push_server()
    cloud.push_server = ("192.0.2.1", 8666)
    assert await api.get_push_server() == ("192.0.2.1", 8666)


@pytest.mark.parametrize(
    ("message", "read"),
    [
        (RING, {"type": "call", "serial": SERIAL, "channel": 1, "status": "ringing"}),
        (
            {"ext": f"1,0,{SERIAL},2,10002,x", "alert": "Motion"},
            {"type": "alarm", "serial": SERIAL, "channel": 2, "alarm_type": 10002, "message": "Motion"},
        ),
        (
            {"ext": f'99,0,deviceOffline,{{"deviceSerial":"{SERIAL}"}}'},
            {"type": "offline", "serial": SERIAL},
        ),
        (
            {"ext": '{"x-type": "zone"}'},
            {"type": "status", "serial": "", "kind": "zone", "content": {"x-type": "zone"}},
        ),
        ({}, {"type": "other"}),
    ],
)
def test_read_a_message(message: dict[str, Any], read: dict[str, Any]) -> None:
    """Under the names of hikconnect."""
    assert parse_message(message) == read


# ------------------------------------------------------------- alarm areas


async def test_the_alarm_areas(cloud: FakeAppCloud, api: HikConnect) -> None:
    """Made, read, armed, changed and removed."""
    made = await api.create_area(SERIAL, "Yard", ["camera-1"])
    assert (made["group_id"], made["group_name"], made["device_serial"]) == (1, "Yard", SERIAL)
    for arming, mode in ((api.arm_area, 1), (api.arm_area_silent, 2), (api.disarm_area, 0)):
        await arming(SERIAL, 1)
        assert [area["mode"] async for area in api.get_areas(SERIAL)] == [mode]
    assert await api.get_area(SERIAL, 1) == [
        {"group_id": 1, "device_serial": SERIAL, "member_id": "camera-1"}
    ]
    assert await api.edit_area_members(SERIAL, 1, add_ids=["camera-2"], remove_ids=["camera-1"]) == {
        "action": "updated",
        "group_id": 1,
        "member_ids": ["camera-2"],
    }
    assert await api.edit_area_members(SERIAL, 1, remove_ids=["camera-2"], group_name="Yard") == {
        "action": "deleted",
        "group_id": 1,
    }
    assert cloud.areas == {}


async def test_the_alarm_areas_refused(cloud: FakeAppCloud, api: HikConnect) -> None:
    """Each with the error of hikconnect's."""
    with pytest.raises(ValueError, match="At least one"):
        await api.edit_area_members(SERIAL, 1)
    cloud.members[7] = ["camera-1"]
    with pytest.raises(LookupError):
        await api.edit_area_members(SERIAL, 7, add_ids=["camera-2"])
    path = f"/v3/devices/group/{SERIAL}"
    cloud.raw[path] = (200, {"meta": {"code": 200}})
    with pytest.raises(ValueError, match="which area"):
        await api.create_area(SERIAL, "Yard", ["camera-1"])
    cloud.raw[path] = cloud.raw[f"{path}/7"] = (200, {"meta": {"code": 500}})
    with pytest.raises(ValueError, match="500"):
        await api.create_area(SERIAL, "Yard", ["camera-1"])
    with pytest.raises(ValueError, match="500"):
        await api.delete_area(SERIAL, 7)
    for code, error in ((70002, DeviceOffline), (500, ValueError)):
        cloud.raw[f"{path}/switchDefenceMode"] = (200, {"meta": {"code": code}})
        with pytest.raises(error):
            await api.arm_area(SERIAL, 7)


# -------------------------------------------------------- indoor stations


@pytest.fixture
async def indoor(cloud: FakeAppCloud, api: HikConnect) -> HikConnect:
    """Give the stand-in with an indoor station on the cloud."""
    station = indoor_station()
    cloud.isapi.documents.update(station.documents)
    cloud.isapi.overrides.update(station.overrides)
    cloud.isapi.responders.update(station.responders)
    return api


SCENE = "/ISAPI/VideoIntercom/scene/nowMode"


async def test_an_indoor_station(cloud: FakeAppCloud, indoor: HikConnect) -> None:
    """Its alarm, its scene and its relays."""
    assert await indoor.get_intercom_capabilities(SERIAL) == {"alarm": True, "scenes": True}
    for armed in (True, False):
        await indoor.set_alarm_armed(SERIAL, armed)
        assert await indoor.is_alarm_armed(SERIAL) is armed
    for said, scene in (({"nowMode": "goToBed"}, 3), ({"SceneNowMode": {"sceneId": "2"}}, 2)):
        cloud.isapi.responders[SCENE] = _answering(said)
        assert await indoor.get_scene(SERIAL) == scene
    cloud.isapi.responders[SCENE] = _answering({"statusCode": 1, "statusString": "OK"})
    await indoor.set_scene(SERIAL, 4)
    assert json.loads(cloud.relayed[-1][2]) == {"SceneNowMode": {"sceneId": 4}}
    relays = relay_page(
        {"id": 5, "name": "Gate", "status": "off", "duration": 3},
        {"status": "on", "duration": 3, "durationConstOutputEnable": True},
        {"status": "offline"},
    )
    cloud.isapi.responders[RELAY_STATUS_PATH.partition("?")[0]] = _answering(relays)
    assert await indoor.get_relays(SERIAL, 3) == [
        {"id": 0, "name": "Gate", "is_on": False, "duration": 3},
        {"id": 1, "name": "", "is_on": True, "duration": 0},
        {"id": 2, "name": "", "is_on": None, "duration": 0},
    ]


def _answering(said: object) -> Callable[[str, str], web.Response]:
    return lambda _method, _body: web.Response(
        text=said if isinstance(said, str) else json.dumps(said), content_type="application/json"
    )


@pytest.mark.parametrize("said", ["no document", '{"nowMode"', "[]", "{}", '{"nowMode": "party"}'])
async def test_an_indoor_station_that_answers_something_else(
    cloud: FakeAppCloud, indoor: HikConnect, said: str
) -> None:
    """It is an error of ISAPI."""
    for path in (SCENE, RELAY_STATUS_PATH.partition("?")[0], "/ISAPI/SecurityCP/AlarmControlByPhone"):
        cloud.isapi.responders[path] = _answering(said)
    for asked in (indoor.get_scene(SERIAL), indoor.get_relays(SERIAL, 1), indoor.is_alarm_armed(SERIAL)):
        with pytest.raises(IsapiError):
            await asked


@pytest.mark.parametrize(
    ("said", "hint"),
    [
        ({"errorMsg": "noSetAlarmPassword"}, "set the arm/disarm password"),
        ({"errorCode": 1073784445}, "enable the alarm function"),
        ({}, "Invalid Content"),
    ],
)
async def test_what_to_do_about_a_refusal(
    cloud: FakeAppCloud, indoor: HikConnect, said: dict[str, Any], hint: str
) -> None:
    """An indoor station refuses until it is set up: the error says how."""
    refusal = {"statusCode": 6, "statusString": "Invalid Content", "subStatusCode": "x", **said}
    cloud.isapi.responders["/ISAPI/SecurityCP/AlarmControlByPhone"] = _answering(refusal)
    with pytest.raises(IsapiError, match=hint):
        await indoor.set_alarm_armed(SERIAL, True)  # noqa: FBT003  # as hikconnect takes it


# --------------------------------------------------------------------- log


def test_what_a_log_may_show() -> None:
    """Serial numbers, secrets, links and public addresses are hidden, in JSON within JSON too."""
    ext = base64.b64encode(json.dumps({"deviceSerial": SERIAL}).encode()).decode()
    said = {
        "deviceSerial": SERIAL,
        "note": f"{SERIAL} at 8.8.8.8 and 192.168.1.2, 999.1.1.1, see https://example.com/x",
        "sessionId": "0123456789",
        "netIp": "8.8.8.8",
        "password": "short",
        "email": "",
        "list": [1, SERIAL],
        3: None,
        "messages": [
            {"ext": f"3,3,0,{SERIAL},1,{ext}"},
            {"ext": json.dumps({"deviceSerial": SERIAL})},
            {"ext": '{"deviceSerial":"K00000001'},
            {"ext": f'99,0,deviceOffline,{{"deviceSerial":"{SERIAL}"}}'},
            {"ext": "x"},
        ],
    }
    hidden = redact(said)
    assert SERIAL not in json.dumps(hidden)
    assert ext not in json.dumps(hidden)
    assert hidden["note"] == "***001 at ***.8 and 192.168.1.2, 999.1.1.1, see <url>"
    assert (hidden["sessionId"], hidden["netIp"], hidden["password"]) == ("***789", "***.8", "***")
    assert (hidden["email"], hidden[3], hidden["list"]) == ("", None, [1, "***001"])
    assert mask_serial(12) == "***"
    assert redact_error(ValueError(f'{{"deviceSerial": "{SERIAL}"}}')) == '{"deviceSerial": "***001"}'
    assert redact_error(TimeoutError()) == "TimeoutError"
