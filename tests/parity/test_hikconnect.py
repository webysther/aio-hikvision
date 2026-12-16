"""Parity with hikconnect: its ``HikConnect`` and the library, on the same double of the app's cloud.

hikconnect is read at 460a719 (3.5.2), its last commit under the MIT license, and
``aiohikvision.cloud.app`` is adapted from it. Both log in to the double, whose video, sound and
messages come from servers of its own; neither reaches Hikvision's cloud.
"""

from __future__ import annotations

import asyncio
import base64
import json
from contextlib import aclosing, asynccontextmanager
from typing import TYPE_CHECKING, Any, Final

import pytest
from aiohttp import web

import aiohikvision
from aiohikvision import CallStatus, CaptchaNeeded, CloudAccount, HikConnectApp, VideoChunk
from aiohikvision.cloud._requests import Pace
from aiohikvision.models.cloud import AreaMode, CloudTalkMode
from aiohikvision.services.intercom.indoor import RELAY_STATUS_PATH, Scene
from tests.cloud.test_app_video import CODE, encrypt, packets, pictures
from tests.fakes import (
    FakeAppCloud,
    FakeIsapiDevice,
    FakePushServer,
    FakeStreamServer,
    FakeTalkServer,
    video,
)
from tests.fakes.app_cloud import CAPTCHA, PICTURE, SERIAL, device_entry, encrypted_picture
from tests.fakes.app_servers import encryption_extension, media_head, program_stream, public_key, rtp
from tests.isapi.test_indoor_station import indoor_station, relay_page
from tests.parity._harness import load, row

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from aiohikvision.cloud.app.device import AppDevice

pytestmark = [
    pytest.mark.parity,
    # hikconnect makes a session class of its own from aiohttp's
    pytest.mark.filterwarnings("ignore:Inheritance class _HikConnectClient:DeprecationWarning"),
]

PROJECT: Final = "hikconnect"
CALLS: Final = "Calls through the cloud: state, who rings, answer, reject, hang up"
VIDEO: Final = "Live video through the cloud, encrypted by the device too"
AREAS: Final = "The alarm areas of the app: read, arm, make, change, remove"
LOGIN: Final = "/v3/users/login/v6"
SOUND: Final = b"\xd5" * 160
COMMANDS: Final = {
    "answer": ("answer_call",) * 2,
    "reject": ("cancel_call", "reject_call"),
    "hangUp": ("hangup_call", "hang_up"),
}
SCENES: Final = {1: Scene.AT_HOME, 2: Scene.OUT, 3: Scene.ASLEEP, 4: Scene.CUSTOM}


@asynccontextmanager
async def both(cloud: FakeAppCloud, *, log_in: bool = True) -> AsyncIterator[tuple[Any, CloudAccount]]:
    """Give hikconnect's client and the library's account, on the same cloud."""
    module = load("hikconnect", "hikconnect.api", requires=("cryptography",), bare=("hikconnect",))
    route = HikConnectApp(address=cloud.address)
    route.pace = Pace(1000, 1.0)
    async with module.HikConnect() as theirs, CloudAccount(cloud.username, cloud.password, route) as ours:
        theirs.BASE_URL = cloud.address
        if log_in:
            await theirs.login(cloud.username, cloud.password)
        yield theirs, ours


async def sessions_of_both(cloud: FakeAppCloud, theirs: Any, ours: CloudAccount) -> AppDevice:
    """Return the library's device, with the double taking the session of both."""
    (device,) = await ours.devices()
    assert isinstance(ours.route, HikConnectApp)
    theirs.client.set_session_id((await ours.route.session()).value)
    cloud.requests.clear()
    cloud.relayed.clear()
    return ours.at(device)


def requests_of(cloud: FakeAppCloud) -> list[Any]:
    """Return the requests the cloud got, and forget them: ISAPI as it is relayed, others as they came."""
    taken: list[Any] = [
        (method, path, {key: value for key, value in content.items() if key != "sessionId"})
        for method, path, content in cloud.requests
        if "isapi" not in path and "pagelist" not in path
    ]
    taken += [(key, line, body.strip()) for key, line, body in cloud.relayed]
    cloud.requests.clear()
    cloud.relayed.clear()
    return taken


# --------------------------------------------------------------- the account


@row(PROJECT, "Asynchronous (asyncio)")
@row(PROJECT, "Log in with the user and password of the Hik-Connect app")
@pytest.mark.parametrize("has_new_login", [True, False])
async def test_the_login(has_new_login: bool) -> None:
    """Both log in with the same requests, on a server with the login of today or the older one.

    Before: ``async with HikConnect() as api: await api.login(username, password)``, and
    ``refresh_login()`` when ``is_refresh_login_needed()``. After: ``async with
    CloudAccount(username, password) as account``. Differs: the library logs in at the first request,
    renews the session by itself, keeps to five requests a second, and stops asking once the cloud
    refuses the credentials.
    """
    async with (
        FakeAppCloud(FakeIsapiDevice("door_station"), has_new_login=has_new_login) as cloud,
        both(cloud) as (_, ours),
    ):
        asked = [(method, path) for method, path, _ in cloud.requests]
        cloud.requests.clear()
        await ours.log_in()
        assert [(method, path) for method, path, _ in cloud.requests] == asked


@row(PROJECT, "A login that asks for a captcha")
async def test_a_captcha() -> None:
    """Both stop for a person, and go on with the code of the picture.

    Before: ``CaptchaRequired``, then ``get_captcha(username)`` and ``login(username, password,
    image_code=code)``. After: ``CaptchaNeeded``, then ``await account.captcha()`` and ``await
    account.answer_captcha(code)``.
    """
    async with (
        FakeAppCloud(FakeIsapiDevice("door_station"), wants_captcha=True) as cloud,
        both(cloud, log_in=False) as (theirs, ours),
    ):
        with pytest.raises(Exception, match="CAPTCHA"):
            await theirs.login(cloud.username, cloud.password)
        with pytest.raises(CaptchaNeeded):
            await ours.log_in()
        assert await theirs.get_captcha(cloud.username) == await ours.captcha()
        await theirs.login(cloud.username, cloud.password, image_code=CAPTCHA)
        await ours.answer_captcha(CAPTCHA)
        codes = [asked.get("imageCode") for asked in cloud.asked(LOGIN)]
        assert [code or None for code in codes] == [None, None, CAPTCHA, CAPTCHA]


@row(PROJECT, "The devices of the account: whether each is online, its addresses, its updates")
@pytest.mark.parametrize("status", [1, 2])
async def test_the_devices(status: int) -> None:
    """Both read the same of each device.

    Before: ``async for device in api.get_devices()``, a dict. After: ``for device in await
    account.devices()``, a ``HikConnectDevice``: ``id``, ``serial``, ``name``, ``model``,
    ``version``, ``online``, ``local_address``, ``public_address``, ``wifi_signal``,
    ``update_available``, ``encrypted``, ``locks``, ``relays``, ``answers_isapi``, ``intercom``.
    Differs: ``talk`` is a ``CloudTalkMode`` instead of the number of the cloud.
    """
    async with FakeAppCloud(FakeIsapiDevice("door_station")) as cloud:
        cloud.status["globalStatus"] = status
        cloud.status["optionals"] = {"lockNum": '{"1": 2}'}
        async with both(cloud) as (theirs, ours):
            (their,) = [device async for device in theirs.get_devices()]
            (our,) = await ours.devices()
    assert isinstance(our, aiohikvision.HikConnectDevice)
    assert CloudTalkMode.from_code(their.pop("talk")) is our.talk
    assert their == {
        "id": our.id,
        "name": our.name,
        "serial": our.serial,
        "type": our.model,
        "version": our.version,
        "locks": our.locks,
        "local_ip": our.local_address,
        "wan_ip": our.public_address,
        "is_online": our.online,
        "wifi_signal": our.wifi_signal,
        "update_available": our.update_available,
        "is_encrypted": our.encrypted,
        "relays": our.relays,
        "isapi": our.answers_isapi,
        "is_intercom": our.intercom,
    }


@row(PROJECT, "A device's cameras, as the account has them")
async def test_the_cameras() -> None:
    """Both read the same cameras.

    Before: ``async for camera in api.get_cameras(serial)``. After: ``await
    account.at(device).cameras()``.
    """
    async with FakeAppCloud(FakeIsapiDevice("door_station")) as cloud, both(cloud) as (theirs, ours):
        their = [camera async for camera in theirs.get_cameras(SERIAL)]
        device = await sessions_of_both(cloud, theirs, ours)
        assert their == [
            {
                "id": camera.id,
                "name": camera.name,
                "channel_number": camera.channel,
                "signal_status": camera.online,
                "is_shown": camera.shown,
            }
            for camera in await device.cameras()
        ]


# --------------------------------------------------------- doors and calls


@row(PROJECT, "Open a door through the cloud")
@pytest.mark.parametrize("isapi", [True, False])
async def test_open_a_door(isapi: bool) -> None:
    """Both send the same request, by ISAPI or by the cloud's own.

    Before: ``api.unlock(serial, 1, 1, isapi=device["isapi"])``, the locks from 0. After: ``await
    account.at(device).open_door(2, channel=1)``, the doors from 1. Differs: the library picks the way
    the device takes by itself.
    """
    async with (
        FakeAppCloud(FakeIsapiDevice("door_station"), devices=[device_entry(isapi=isapi)]) as cloud,
        both(cloud) as (theirs, ours),
    ):
        device = await sessions_of_both(cloud, theirs, ours)
        await theirs.unlock(SERIAL, 1, 1, isapi=isapi)
        their = requests_of(cloud)
        await device.open_door(2, channel=1)
        assert requests_of(cloud) == their


@row(PROJECT, CALLS)
@pytest.mark.parametrize("isapi", [True, False])
@pytest.mark.parametrize("command", COMMANDS)
async def test_the_commands_of_a_call(isapi: bool, command: str) -> None:
    """Both send the same command.

    Before: ``api.answer_call(serial, isapi=…)``, ``cancel_call()``, ``hangup_call()``. After: ``await
    account.at(device).answer_call()``, ``reject_call()``, ``hang_up()``.
    """
    their_name, our_name = COMMANDS[command]
    fake = FakeIsapiDevice(
        "door_station",
        overrides={"/ISAPI/VideoIntercom/callSignal?format=json": (200, '{"statusCode": 1}')},
    )
    async with (
        FakeAppCloud(fake, devices=[device_entry(isapi=isapi)]) as cloud,
        both(cloud) as (theirs, ours),
    ):
        device = await sessions_of_both(cloud, theirs, ours)
        await getattr(theirs, their_name)(SERIAL, isapi=isapi)
        their = [_read_json(asked) for asked in requests_of(cloud)]
        await getattr(device, our_name)()
        assert [_read_json(asked) for asked in requests_of(cloud)] == their


def _read_json(asked: tuple[Any, Any, Any]) -> tuple[Any, Any, Any]:
    """Return a request with its JSON read: the spaces in it do not count."""
    first, second, content = asked
    return first, second, json.loads(content) if isinstance(content, str) else content


@row(PROJECT, CALLS)
@pytest.mark.parametrize("isapi", [True, False])
@pytest.mark.parametrize(
    ("number", "word", "state"),
    [(1, "idle", CallStatus.IDLE), (2, "ring", CallStatus.RINGING), (3, "onCall", CallStatus.ON_CALL)],
)
async def test_where_a_call_stands(isapi: bool, number: int, word: str, state: CallStatus) -> None:
    """Both read the same state, and who rings.

    Before: ``api.get_call_status(serial, isapi=…)``, a dict with ``status`` and ``info``. After:
    ``state, caller = await account.at(device).read_call()``, a ``CallStatus`` and a ``CloudCaller``.
    """
    caller = {"buildingNo": 1, "floorNo": 2, "zoneNo": 3, "unitNo": 4, "devNo": 5, "devType": 6, "lockNum": 2}
    document = json.dumps({"CallerInfo": {"status": word, **caller}})
    fake = FakeIsapiDevice(
        "door_station", overrides={"/ISAPI/VideoIntercom/callerInfo?format=json": (200, document)}
    )
    call = json.dumps({"callStatus": number, "callerInfo": caller})
    async with (
        FakeAppCloud(fake, devices=[device_entry(isapi=isapi)], call=call) as cloud,
        both(cloud) as (theirs, ours),
    ):
        device = await sessions_of_both(cloud, theirs, ours)
        their = await theirs.get_call_status(SERIAL, isapi=isapi)
        our_state, our_caller = await device.read_call()
    words = {"idle": CallStatus.IDLE, "ringing": CallStatus.RINGING, "call in progress": CallStatus.ON_CALL}
    assert words[their["status"]] is our_state is state
    assert their["info"] == {
        "building_number": our_caller.building,
        "floor_number": our_caller.floor,
        "zone_number": our_caller.zone,
        "unit_number": our_caller.unit,
        "device_number": our_caller.number,
        "device_type": our_caller.kind,
        "lock_number": our_caller.locks,
    }


# --------------------------------------------------------- pictures and sound


@row(PROJECT, "Snapshot through the cloud, encrypted ones too")
@pytest.mark.parametrize("encrypted", [True, False])
async def test_a_snapshot(encrypted: bool) -> None:
    """Both get the same picture, decrypted.

    Before: ``api.get_snapshot(serial, 1, is_encrypted, verification_code)``. After: ``await
    account.at(device, verification_code=code).snapshot(1)``, or ``await hik.camera.snapshot()`` after
    ``connect_cloud(account, device, verification_code=code)``.
    """
    async with FakeAppCloud(FakeIsapiDevice("door_station")) as cloud:
        cloud.status["isEncrypt"] = int(encrypted)
        cloud.picture = encrypted_picture(CODE) if encrypted else PICTURE
        async with both(cloud) as (theirs, ours):
            device = await sessions_of_both(cloud, theirs, ours)
            their = await theirs.get_snapshot(SERIAL, 1, encrypted, CODE)
            asked = requests_of(cloud)
            assert await ours.at(device.device, verification_code=CODE).snapshot() == their == PICTURE
            assert requests_of(cloud) == asked


async def _play(stream: FakeStreamServer, *, sealed: bool, code: str | None, count: int) -> None:
    """Play a stream with both, and compare the pictures and their times."""
    async with stream, FakeAppCloud(FakeIsapiDevice("door_station")) as cloud:
        key = base64.b64encode(public_key()).decode() if sealed else ""
        cloud.servers = {
            "VTM": {SERIAL: {"domain": "127.0.0.1", "port": stream.port}},
            "TTS": {SERIAL: {"publicKey": {"key": key, "version": 1}}},
        }
        async with both(cloud) as (theirs, ours), asyncio.timeout(30):
            device = await sessions_of_both(cloud, theirs, ours)
            frames: list[Any] = []
            async with aclosing(theirs.live_stream(SERIAL, 1, verification_code=code)) as reading:
                async for frame in reading:
                    frames.append(frame)
                    if len(frames) == count:
                        break
            chunks: list[VideoChunk] = []
            async with aclosing(ours.at(device.device, verification_code=code).live()) as playing:
                async for part in playing:
                    if isinstance(part, VideoChunk):
                        chunks.append(part)
                    if len(chunks) == count:
                        break
    assert [(frame.data, frame.keyframe) for frame in frames] == [
        (chunk.data, chunk.keyframe) for chunk in chunks
    ]
    first = frames[0].pts
    assert [(frame.pts - first) * 1000 // 90 for frame in frames] == [chunk.timestamp_us for chunk in chunks]


@row(PROJECT, VIDEO)
@pytest.mark.parametrize("codec", ["h264", "hevc"])
@pytest.mark.parametrize("container", ["rtp", "ps"])
@pytest.mark.parametrize("way", ["sealed chunks", "sealed packets", "clear"])
async def test_live_video(codec: str, container: str, way: str) -> None:
    """Both play the same pictures at the same times, in the containers and encryptions of the cloud.

    Before: ``async for frame in api.live_stream(serial, 1)``, a ``Frame`` with ``pts`` on a 90 kHz
    clock. After: ``async for part in account.at(device).live(1)``: first a ``DecoderConfig``, then
    ``VideoChunk`` with ``timestamp_us``, as ``hik.camera.live()`` gives them. Differs: the time starts
    at 0.
    """
    sent = pictures(codec)
    if container == "rtp":
        media = [
            packet for n, data in enumerate(sent) for packet in packets(data, 3600 * n, codec, size=1000)
        ]
    else:
        stream = program_stream(sent, codec={"h264": 0x1B, "hevc": 0x24}[codec])
        media = [rtp(stream[at : at + 900], at) for at in range(0, len(stream), 900)]
        if way == "clear":
            media = [stream[at : at + 900] for at in range(0, len(stream), 900)]
    head = media_head({"rtp": 4, "ps": 2}[container] if way == "clear" else 4, {"h264": 1, "hevc": 5}[codec])
    server = FakeStreamServer(media, head, chunked=way == "sealed chunks")
    await _play(server, sealed=way != "clear", code=None, count=3)


@row(PROJECT, VIDEO)
async def test_live_video_the_device_encrypts() -> None:
    """Both read it with the verification code of the device.

    Before: ``api.live_stream(serial, 1, verification_code=code)``. After: ``account.at(device,
    verification_code=code).live(1)``.
    """
    extension = encryption_extension(kind=2)
    media = [
        rtp(encrypt(unit, 2), 3600 * time, extension=extension)
        for time, picture in enumerate(pictures())
        for unit in video.nal_units(picture)
    ]
    await _play(FakeStreamServer(media), sealed=True, code=CODE, count=3)


@row(PROJECT, "Two-way audio through the cloud")
async def test_two_way_audio() -> None:
    """Both start a talk with the same request, in the codec of the device, and hear what comes.

    Before: ``async with api.talk(serial, 1) as session``: ``session.codec``, a number,
    ``send()``, ``received()``. After: ``async with await account.at(device).talk(1) as talk``:
    ``talk.codec``, a ``TalkCodec``, ``send()``, ``received()``.
    """
    async with FakeTalkServer() as server, FakeAppCloud(FakeIsapiDevice("door_station")) as cloud:
        cloud.servers = {"TTS": {SERIAL: {"domain": "127.0.0.1", "port": server.port}}}
        async with both(cloud) as (theirs, ours), asyncio.timeout(30):
            device = await sessions_of_both(cloud, theirs, ours)
            heard = []
            async with theirs.talk(SERIAL, 1) as session:
                codec = session.codec
                await session.send(SOUND)
                async for sound in session.received():
                    heard.append(sound)
                    break
            async with await device.talk(1) as talk:
                assert talk.codec.code == codec
                await talk.send(SOUND)
                async for sound in talk.received():
                    heard.append(sound)
                    break
            await asyncio.sleep(0.02)
    assert heard == [SOUND, SOUND]
    first, second = (json.loads(started)["url"].replace("token-1", "token-0") for started in server.started)
    assert first == second
    first, second = (stopped.replace("token-1", "token-0") for stopped in server.stopped)
    assert first == second


# ----------------------------------------------------------------- messages


@row(PROJECT, "Rings, alarms and devices gone, as the cloud tells them")
@pytest.mark.parametrize("lower", [True, False])
async def test_the_messages(lower: bool) -> None:
    """Both go through the same handshake, and read the same messages.

    Before: ``api.push(on_message, state, on_state).run()``, then ``parse_message(message)``. After:
    ``async for message in account.messages(state, on_state=…)``, a ``CloudMessage`` with its
    ``kind``, ``serial``, ``channel``, ``call``, ``alarm``, ``text`` and ``topic``. Differs: a state
    hikconnect kept is not read: the cloud makes a new client.
    """
    module = load("hikconnect", "hikconnect.push", requires=("cryptography",), bare=("hikconnect",))
    ring = {"ext": f"3,3,0,{SERIAL},1,x"}
    alarm = {"ext": f"1,2026-12-15 10:00:00,{SERIAL},2,10002,x", "alert": "Motion"}
    gone = {"ext": f'99,0,deviceOffline,{{"deviceSerial":"{SERIAL}"}}'}
    async with (
        FakeAppCloud(FakeIsapiDevice("door_station")) as cloud,
        FakePushServer(lambda: cloud._valid or "", lower=lower) as server,
    ):
        cloud.push_server = ("127.0.0.1", server.port)
        server.to_send = [server.message(document) for document in (ring, alarm, gone)]
        async with both(cloud) as (theirs, ours), asyncio.timeout(30):
            taken: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
            running = asyncio.create_task(theirs.push(taken.put_nowait).run())
            their = [module.parse_message(await taken.get()) for _ in range(3)]
            running.cancel()
            handshake = server.requests.copy()
            server.requests.clear()
            our = []
            async with aclosing(ours.messages()) as messages:
                async for message in messages:
                    our.append(message)
                    if len(our) == 3:
                        break
            assert server.requests == handshake
    assert [message.get("serial") for message in their] == [message.serial for message in our]
    assert [message.get("channel") for message in their] == [message.channel for message in our]
    assert [message.get("alarm_type") for message in their] == [None, our[1].alarm, None]
    assert their[0]["status"] == "ringing"
    assert our[0].call is CallStatus.RINGING


# -------------------------------------------------------------- alarm areas


@row(PROJECT, AREAS)
async def test_the_alarm_areas() -> None:
    """Both make, read, arm, change and remove an area with the same requests.

    Before: ``create_area()``, ``get_areas()``, ``get_area()``, ``arm_area()``,
    ``arm_area_silent()``, ``disarm_area()``, ``edit_area_members()``, ``delete_area()``. After:
    ``account.at(device).areas``: ``create()``, ``read()``, ``cameras()``, ``arm()``,
    ``arm(silently=True)``, ``disarm()``, ``change_cameras()``, ``remove()``.
    """
    async with FakeAppCloud(FakeIsapiDevice("door_station")) as cloud, both(cloud) as (theirs, ours):
        areas = (await sessions_of_both(cloud, theirs, ours)).areas
        await theirs.create_area(SERIAL, "Yard", ["camera-1", "camera-2"])
        their = requests_of(cloud)
        cloud.areas.clear()
        await areas.create("Yard", ["camera-1", "camera-2"])
        assert requests_of(cloud) == their
        for their_call, our_call in (
            (theirs.arm_area(SERIAL, 1), areas.arm(1)),
            (theirs.arm_area_silent(SERIAL, 1), areas.arm(1, silently=True)),
            (theirs.disarm_area(SERIAL, 1), areas.disarm(1)),
        ):
            await their_call
            their = requests_of(cloud)
            await our_call
            assert requests_of(cloud) == their
        (area,) = await areas.read()
        assert (area.id, area.name, area.mode) == (1, "Yard", AreaMode.DISARMED)
        (read,) = [each async for each in theirs.get_areas(SERIAL)]
        assert area.id in read.values()
        assert area.name in read.values()
        requests_of(cloud)
        await theirs.delete_area(SERIAL, 1)
        their = requests_of(cloud)
        cloud.areas[1] = {"groupId": 1}
        await areas.remove(1)
        assert requests_of(cloud) == their


# ---------------------------------------------------------- indoor stations


@asynccontextmanager
async def indoor() -> AsyncIterator[tuple[FakeAppCloud, Any, Any]]:
    """Give the cloud with an indoor station, hikconnect's client and the library's indoor station."""
    async with (
        FakeAppCloud(indoor_station()) as cloud,
        both(cloud) as (theirs, ours),
        aiohikvision.connect_cloud(ours, SERIAL) as hik,
    ):
        assert hik.indoor_station is not None
        assert isinstance(ours.route, HikConnectApp)
        theirs.client.set_session_id((await ours.route.session()).value)
        requests_of(cloud)
        yield cloud, theirs, hik.indoor_station


@row(PROJECT, "An indoor station's scene (at home, out, asleep, custom)")
async def test_its_scene() -> None:
    """Both read the scene of an indoor station through the cloud.

    Before: ``api.get_scene(serial)`` and ``set_scene(serial, scene_id)``, a number. After: ``async
    with connect_cloud(account, device) as hik``, then ``await hik.indoor_station.read_scene()`` and
    ``set_scene()``, a ``Scene``. Differs: the library asks for XML, as it does on the network, and
    reads the scene again after it changes it.
    """
    async with indoor() as (cloud, theirs, station):
        document = json.dumps({"nowMode": "goOut"})
        cloud.isapi.overrides["/ISAPI/VideoIntercom/scene/nowMode?format=json"] = (200, document)
        await station.set_scene(Scene.OUT)
        assert SCENES[await theirs.get_scene(SERIAL)] is await station.read_scene()


@row(PROJECT, "An indoor station's alarm on and off, and its state")
async def test_its_alarm() -> None:
    """Both switch the alarm of an indoor station with the same document, and read it.

    Before: ``api.is_alarm_armed(serial)`` and ``set_alarm_armed(serial, True)``. After: ``await
    hik.indoor_station.read_alarm()`` and ``set_alarm(armed=True)``.
    """
    async with indoor() as (cloud, theirs, station):
        for armed in (True, False):
            await theirs.set_alarm_armed(SERIAL, armed)
            (their,) = requests_of(cloud)
            await station.set_alarm(armed=armed)
            assert their[1].replace("PUT ", "") in str(requests_of(cloud))
            assert await theirs.is_alarm_armed(SERIAL) is await station.read_alarm() is armed
            requests_of(cloud)


@row(PROJECT, "An indoor station's relays")
async def test_its_relays() -> None:
    """Both read the relays of an indoor station, and switch one with the same request.

    Before: ``api.get_relays(serial, device["relays"])`` and ``set_relay(serial, relay_id, True)``, the
    relays by their place in the list. After: ``await hik.indoor_station.read_relays()`` and
    ``set_relay(relay.id, on=True)``.
    """
    async with indoor() as (cloud, theirs, station):
        page = relay_page({"id": 0, "name": "Gate", "status": "off"}, {"id": 1, "status": "on"})
        path = RELAY_STATUS_PATH.partition("?")[0]
        cloud.isapi.responders[path] = lambda _method, _body: web.json_response(page)
        their = await theirs.get_relays(SERIAL, 2)
        our = await station.read_relays()
        assert [relay["is_on"] for relay in their] == [relay.on for relay in our]
        requests_of(cloud)
        await theirs.set_relay(SERIAL, our[0].id, True)
        sent = [_read_json(asked) for asked in requests_of(cloud)]
        await station.set_relay(our[0].id, on=True)
        assert [_read_json(asked) for asked in requests_of(cloud)] == sent
