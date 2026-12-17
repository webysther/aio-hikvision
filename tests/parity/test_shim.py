"""The stand-ins of ``aiohikvision.shim`` answer as the libraries they stand for, on the same fakes.

Each test makes the original and its stand-in with the same arguments, calls both the same way and
compares what they give and what they write. They carry no row of the feature table: the other
parity tests compare what the library itself does.
"""

from __future__ import annotations

import asyncio
import base64
import inspect
import json
from contextlib import aclosing, asynccontextmanager
from typing import TYPE_CHECKING, Any, Final

import pytest
from aiohttp import web

from aiohikvision.services.intercom.indoor import ALARM_PATH, RELAY_STATUS_PATH, SCENE_PATH
from aiohikvision.shim.hikconnect import api as our_hikconnect
from aiohikvision.shim.hikconnect import exceptions as our_errors
from aiohikvision.shim.hikconnect import push as our_push
from aiohikvision.shim.hikconnect import redact as our_redact
from aiohikvision.shim.hikconnect import talk as our_talk
from aiohikvision.shim.hikvision import api as our_hikvision
from tests.cloud.test_app_video import CODE, encrypt, packets, pictures
from tests.fakes import FakeAppCloud, FakeIsapiDevice, FakePushServer, FakeStreamServer, FakeTalkServer, video
from tests.fakes.app_cloud import SERIAL, device_entry, encrypted_picture
from tests.fakes.app_servers import encryption_extension, media_head, public_key, rtp
from tests.fakes.served import writes, xml_differences
from tests.isapi.test_indoor_station import indoor_station, relay_page
from tests.parity import test_hikvision as hikvision
from tests.parity._harness import load

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable

    from tests.parity.conftest import Serve

pytestmark = [
    pytest.mark.parity,
    pytest.mark.filterwarnings("ignore:Inheritance class _HikConnectClient:DeprecationWarning"),
]

PROFILES: Final = ("camera_g2", "camera_g3", "camera_noio", "nvr", "door_station")
WAIT: Final = 30.0


# --------------------------------------------------------------- hikvision


@pytest.mark.parametrize("release", ["2.0.4", "0.4"])
@pytest.mark.parametrize("profile", PROFILES)
async def test_hikvision_does_the_same(serve: Serve, profile: str, release: str) -> None:
    """The same firmware, name and motion detection, switched with the same document."""
    aliases = hikvision.CGI_04 if release == "0.4" else {}
    fake = FakeIsapiDevice(profile, basic=True, aliases=aliases, ignore_case=True)
    server = await serve(fake)
    theirs = await hikvision.create(release, server.port, fake)
    ours = await asyncio.to_thread(
        our_hikvision.CreateDevice, "127.0.0.1", server.port, fake.username, fake.password
    )
    written = []
    for device in (theirs, ours):
        assert await asyncio.to_thread(device.get_version)
        before = await asyncio.to_thread(device.is_motion_detection_enabled)
        await asyncio.to_thread(device.disable_motion_detection if before else device.enable_motion_detection)
        written.append(writes(fake))
    for name in ("deviceName", "model", "nothing"):
        assert await asyncio.to_thread(ours.get_about, name) == await asyncio.to_thread(
            theirs.get_about, name
        )
    (_, their_body), (_, our_body) = written[0][-1], written[1][-1]
    # hikvision takes the namespace out of what it writes
    assert [
        each for each in xml_differences(our_body, their_body, namespaces=False) if "enabled" in each
    ] == []


async def test_hikvision_writes_a_document_the_same(serve: Serve) -> None:
    """The document given goes as it is."""
    fake = FakeIsapiDevice("camera_g2", basic=True, ignore_case=True)
    server = await serve(fake)
    theirs = await hikvision.create("2.0.4", server.port, fake)
    ours = await asyncio.to_thread(
        our_hikvision.CreateDevice, "127.0.0.1", server.port, fake.username, fake.password
    )
    document = "<MotionDetection><enabled>true</enabled></MotionDetection>"
    written = []
    for device in (theirs, ours):
        await asyncio.to_thread(device.put_motion_detection_xml, document)
        written.append(writes(fake))
    assert written[0] == written[1] != []


# -------------------------------------------------------------- hikconnect


def original(module: str) -> Any:
    """Import a module of hikconnect."""
    return load("hikconnect", f"hikconnect.{module}", requires=("cryptography",), bare=("hikconnect",))


@asynccontextmanager
async def accounts(cloud: FakeAppCloud) -> AsyncIterator[tuple[Any, Any]]:
    """Give hikconnect's client and its stand-in's, each logged in."""
    module = original("api")
    async with module.HikConnect() as theirs, our_hikconnect.HikConnect() as ours:
        for client in (theirs, ours):
            client.BASE_URL = cloud.address
            await client.login(cloud.username, cloud.password)
        # The cloud of the double knows one session at a time
        theirs.client.set_session_id((await ours._route.session()).value)
        yield theirs, ours


@pytest.mark.parametrize("isapi", [True, False])
async def test_hikconnect_does_the_same(isapi: bool) -> None:
    """The same devices, cameras, calls and pictures, and the same requests."""
    caller = {"buildingNo": 1, "floorNo": 2, "unitNo": 4, "devType": 6}
    fake = FakeIsapiDevice(
        "door_station",
        overrides={
            "/ISAPI/VideoIntercom/callerInfo?format=json": (
                200,
                json.dumps({"CallerInfo": {"status": "ring", **caller}}),
            ),
            "/ISAPI/VideoIntercom/callSignal?format=json": (200, '{"statusCode": 1}'),
        },
    )
    call = json.dumps({"callStatus": 2, "callerInfo": caller})
    entry = device_entry(isapi=isapi)
    async with FakeAppCloud(fake, devices=[entry], call=call) as cloud:
        cloud.status["optionals"] = {"lockNum": '{"1": 2}'}
        cloud.status["isEncrypt"] = 1
        cloud.picture = encrypted_picture(CODE)
        async with accounts(cloud) as both:
            theirs, ours = [[each async for each in client.get_devices()] for client in both]
            assert ours == theirs
            theirs, ours = [[each async for each in client.get_cameras(SERIAL)] for client in both]
            assert ours == theirs
            asked: tuple[Callable[[Any], Any], ...] = (
                lambda client: client.unlock(SERIAL, 1, 1, isapi=isapi),
                lambda client: client.get_call_status(SERIAL, isapi=isapi),
                lambda client: client.answer_call(SERIAL, isapi=isapi),
                lambda client: client.cancel_call(SERIAL, isapi=isapi),
                lambda client: client.hangup_call(SERIAL, isapi=isapi),
                lambda client: client.get_snapshot(SERIAL, 1, True, CODE),
            )
            for number, ask in enumerate(asked):
                cloud.requests.clear()
                cloud.relayed.clear()
                answers, requests = [], []
                for client in both:
                    answers.append(await ask(client))
                    requests.append(_requests_of(cloud))
                assert answers[1] == answers[0], number
                assert requests[1] == requests[0], number


def _requests_of(cloud: FakeAppCloud) -> list[Any]:
    """Return the requests the cloud got, and forget them."""
    taken: list[Any] = [
        (method, path, {key: value for key, value in content.items() if key != "sessionId"})
        for method, path, content in cloud.requests
        if "isapi" not in path
    ]
    taken += [(key, line, "".join(body.split())) for key, line, body in cloud.relayed]
    cloud.requests.clear()
    cloud.relayed.clear()
    return taken


def test_hikconnect_leaves_no_method_out() -> None:
    """Every public method is there and takes the same arguments; so is every error."""
    theirs = original("api").HikConnect
    for name, method in inspect.getmembers(theirs, callable):
        if name.startswith("_"):
            continue
        asked = inspect.signature(method).parameters
        taken = inspect.signature(getattr(our_hikconnect.HikConnect, name)).parameters
        assert [(each.name, each.kind, each.default) for each in taken.values()] == [
            (each.name, each.kind, each.default) for each in asked.values()
        ], name
    errors = inspect.getmembers(original("exceptions"), inspect.isclass)
    for name, error in errors:
        ours = getattr(our_errors, name)
        assert {base.__name__ for base in error.__mro__} <= {base.__name__ for base in ours.__mro__}, name
    for module, ours in (("redact", our_redact), ("push", our_push), ("talk", our_talk)):
        for name in {
            "redact": ("mask_serial", "mask_serials", "redact", "redact_error", "SECRET_KEYS"),
            "push": ("Push", "parse_message"),
            "talk": ("Talk", "CODECS", "CODEC_NAMES", "DEFAULT_CODEC"),
        }[module]:
            assert hasattr(original(module), name)
            assert hasattr(ours, name)
    assert our_redact.SECRET_KEYS == original("redact").SECRET_KEYS
    assert dict(our_talk.CODECS) == dict(original("talk").CODECS)
    assert original("talk").DEFAULT_CODEC == our_talk.DEFAULT_CODEC


async def _same(both: tuple[Any, Any], cloud: FakeAppCloud, *asked: Callable[[Any], Any]) -> None:
    """Ask both the same, and compare the answers and the requests."""
    for number, ask in enumerate(asked):
        _requests_of(cloud)
        answers, requests = [], []
        for client in both:
            answers.append(await ask(client))
            requests.append(_requests_of(cloud))
        assert answers[1] == answers[0], number
        assert requests[1] == requests[0], number


async def _areas(client: Any) -> list[Any]:
    return [area async for area in client.get_areas(SERIAL)]


async def test_hikconnect_keeps_the_alarm_areas_the_same() -> None:
    """The same areas, made, armed, changed and removed by the same requests."""
    async with FakeAppCloud(FakeIsapiDevice("door_station")) as cloud, accounts(cloud) as both:

        def start() -> None:
            cloud.areas = {1: {"groupId": 1, "groupName": "Yard", "groupDevSerial": SERIAL, "groupType": 1}}
            cloud.areas[1] |= {"createTime": 1_700_000_000_000, "modifyTime": 1_700_000_000_000, "mode": 0}
            cloud.members = {1: ["camera-1"]}

        start()
        await _same(
            both,
            cloud,
            _areas,
            lambda client: client.get_area(SERIAL, 1),
            lambda client: client.arm_area(SERIAL, 1),
            lambda client: client.arm_area_silent(SERIAL, 1),
            lambda client: client.disarm_area(SERIAL, 1),
        )
        changes: tuple[Callable[[Any], Any], ...] = (
            lambda client: client.create_area(SERIAL, "Door", ["camera-1", "camera-2"]),
            lambda client: client.update_area(SERIAL, 1, "Gate", ["camera-2"]),
            lambda client: client.edit_area_members(SERIAL, 1, add_ids=["camera-2", "camera-1"]),
            lambda client: client.edit_area_members(SERIAL, 1, remove_ids=["camera-1"]),
            lambda client: client.delete_area(SERIAL, 1),
        )
        for change in changes:
            outcomes = []
            for client in both:
                start()
                _requests_of(cloud)
                outcomes.append((await change(client), _requests_of(cloud), cloud.areas, cloud.members))
            assert outcomes[1] == outcomes[0]


async def test_hikconnect_controls_an_indoor_station_the_same() -> None:
    """The same relays, alarm and scene, by the same requests."""
    fake = indoor_station()
    relays = relay_page(
        {"id": 0, "name": "Gate", "status": "off", "duration": 3},
        {"id": 1, "status": "on", "duration": 3, "durationConstOutputEnable": True},
        {"id": 2, "status": "offline"},
    )
    fake.responders[RELAY_STATUS_PATH.partition("?")[0]] = lambda *_: web.json_response(relays)
    done = {"statusCode": 1, "statusString": "OK"}
    fake.responders["/ISAPI/SecurityCP/control/outputs/1"] = lambda *_: web.json_response(done)
    async with FakeAppCloud(fake) as cloud, accounts(cloud) as both:
        answers = [await client.get_relays(SERIAL, 3) for client in both]
        assert answers[1] == answers[0]
        ((their_key, their_line, their_body), (our_key, our_line, our_body)) = cloud.relayed
        assert (our_key, our_line) == (their_key, their_line)
        their_search, our_search = (json.loads(body)["OutputCond"] for body in (their_body, our_body))
        assert our_search == their_search | {"searchID": our_search["searchID"]}
        await _same(
            both,
            cloud,
            lambda client: client.set_relay(SERIAL, 1, True),
            lambda client: client.set_relay(SERIAL, 1, False),
            lambda client: client.get_intercom_capabilities(SERIAL),
            lambda client: client.set_alarm_armed(SERIAL, True),
            lambda client: client.is_alarm_armed(SERIAL),
            lambda client: client.set_alarm_armed(SERIAL, False),
            lambda client: client.is_alarm_armed(SERIAL),
        )
        for said in ({"nowMode": "goOut"}, {"SceneNowMode": {"sceneId": 4}}):
            fake.responders[SCENE_PATH] = lambda *_, said=said: web.json_response(said)
            await _same(both, cloud, lambda client: client.get_scene(SERIAL))
        fake.responders[SCENE_PATH] = lambda *_: web.json_response(done)
        await _same(both, cloud, lambda client: client.set_scene(SERIAL, 3))
        refused = {
            "statusCode": 6,
            "statusString": "Invalid",
            "subStatusCode": "x",
            "errorMsg": "noSetAlarmPassword",
        }
        fake.responders[ALARM_PATH] = lambda *_: web.json_response(refused)
        said_by = []
        for client in both:
            with pytest.raises(type(client).set_scene.__globals__["IsapiError"]) as caught:
                await client.set_alarm_armed(SERIAL, True)
            said_by.append(str(caught.value))
        assert said_by[1] == said_by[0]


@pytest.mark.parametrize("way", ["h264", "hevc", "encrypted"])
async def test_hikconnect_plays_the_same_frames(way: str) -> None:
    """The same codec, pictures, key pictures and times."""
    code = CODE if way == "encrypted" else None
    if code is None:
        media = [
            packet
            for number, data in enumerate(pictures(way))
            for packet in packets(data, 3601 * number, way, size=1000)
        ]
        head = media_head(4, {"h264": 1, "hevc": 5}[way])
    else:
        extension = encryption_extension(kind=2)
        media = [
            rtp(encrypt(unit, 2), 3600 * number, extension=extension)
            for number, picture in enumerate(pictures())
            for unit in video.nal_units(picture)
        ]
        head = media_head()
    async with (
        FakeStreamServer(media, head) as server,
        FakeAppCloud(FakeIsapiDevice("door_station")) as cloud,
    ):
        cloud.servers = {
            "VTM": {SERIAL: {"domain": "127.0.0.1", "port": server.port}},
            "TTS": {SERIAL: {"publicKey": {"key": base64.b64encode(public_key()).decode(), "version": 1}}},
        }
        async with accounts(cloud) as both, asyncio.timeout(WAIT):
            seen: list[list[Any]] = [[], []]
            for client, frames in zip(both, seen, strict=True):
                async with aclosing(client.live_stream(SERIAL, 1, verification_code=code)) as playing:
                    async for frame in playing:
                        frames.append(frame)
                        if len(frames) == 3:
                            break
    assert [tuple(frame) for frame in seen[1]] == [tuple(frame) for frame in seen[0]]
    assert seen[1][0]._fields == seen[0][0]._fields


async def test_hikconnect_talks_the_same() -> None:
    """The same codec and the same sound, both ways."""
    sound = b"\xd5" * 160
    async with FakeTalkServer() as server, FakeAppCloud(FakeIsapiDevice("door_station")) as cloud:
        cloud.servers = {"TTS": {SERIAL: {"domain": "127.0.0.1", "port": server.port}}}
        async with accounts(cloud) as both, asyncio.timeout(WAIT):
            heard = []
            for client in both:
                async with client.talk(SERIAL, 1) as talk:
                    await talk.send(sound)
                    async with aclosing(talk.received()) as received:
                        heard.append((talk.codec, talk.codec_name, await anext(received)))
    assert heard[1] == heard[0]


MESSAGES: Final[tuple[dict[str, Any], ...]] = (
    *({"ext": f"3,{event},0,{SERIAL},1,x"} for event in ("3", "4", "20", "21", "100", "999")),
    *({"ext": f"14,0,{SERIAL},2,0,0,{state}"} for state in "1239"),
    {"ext": f"1,2026-12-15 10:00:00,{SERIAL},2,10002,x", "alert": "Motion"},
    {"ext": f"1,0,{SERIAL},x,13371"},
    {"ext": f"1,0,{SERIAL},2,x"},
    {"ext": f'99,0,deviceOffline,{{"deviceSerial":"{SERIAL}"}}'},
    {"ext": "99,0,deviceOffline,{"},
    {"ext": json.dumps({"x-type": "zoneStatus", "deviceSerial": f"{SERIAL}-1", "zone": 1})},
    {"ext": '{"x-type": "zoneStatus"}'},
    {"ext": "{"},
    {"ext": "3,3"},
    {"ext": ""},
    {"ext": 3},
    {},
)


def test_hikconnect_reads_the_same_messages() -> None:
    """Each kind of message, and those that are none, hidden in the same way in a log."""
    theirs, hides = original("push"), original("redact")
    for message in MESSAGES:
        assert our_push.parse_message(message) == theirs.parse_message(message)
        assert our_redact.redact(message) == hides.redact(message)
    ext = base64.b64encode(json.dumps({"deviceSerial": SERIAL, "phone": "0123456789"}).encode()).decode()
    for said in (
        {"ext": f"3,3,0,{SERIAL},1,{ext}", "deviceSerial": SERIAL, "note": f"{SERIAL} from 8.8.8.8"},
        {"sessionId": "0123456789", "netIp": "8.8.8.8", "localIp": "192.0.2.1", "email": "", "userId": 7},
        [f'{{"deviceSerial":"{SERIAL}","password":"abc"}}', "https://example.com/a?b=c, 999.1.1.1", None],
        f"<serialNumber>{SERIAL}</serialNumber><isSupportSerial>true</isSupportSerial>",
        {"ext": f'{{"deviceSerial":"{SERIAL}'},
    ):
        assert our_redact.redact(said) == hides.redact(said)
        error = ValueError(str(said))
        assert our_redact.redact_error(error) == hides.redact_error(error)


async def test_hikconnect_goes_on_with_the_same_client_of_the_messages() -> None:
    """The same messages; the state either keeps, the other goes on with."""
    ring = {"ext": f"3,3,0,{SERIAL},1,x"}
    async with (
        FakeAppCloud(FakeIsapiDevice("door_station")) as cloud,
        FakePushServer(lambda: cloud._valid or "") as server,
    ):
        cloud.push_server = ("127.0.0.1", server.port)
        server.to_send = [server.message(ring)]
        async with accounts(cloud) as both, asyncio.timeout(WAIT):
            kept = []
            for client, other in (both, both[::-1]):
                states: list[dict[str, Any]] = []
                await _first_message(client, None, states.append)
                kept.append(states[-1])
                server.requests.clear()
                await _first_message(other, states[-1], None)
                # It renews the key of the client (7), and makes no other (4)
                assert server.requests == [7, 10]
    assert [(name, type(value)) for name, value in kept[1].items()] == [
        (name, type(value)) for name, value in kept[0].items()
    ]


async def _first_message(
    client: Any, state: dict[str, Any] | None, on_state: Callable[[dict[str, Any]], None] | None
) -> dict[str, Any]:
    """Follow the messages until one comes."""
    taken: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
    running = asyncio.create_task(client.push(taken.put_nowait, state, on_state).run())
    try:
        return await taken.get()
    finally:
        running.cancel()
