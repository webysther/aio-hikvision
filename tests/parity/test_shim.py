"""The stand-ins of ``aiohikvision.shim`` answer as the libraries they stand for, on the same fakes.

Each test makes the original and its stand-in with the same arguments, calls both the same way and
compares what they give and what they write. They carry no row of the feature table: the other
parity tests compare what the library itself does.
"""

from __future__ import annotations

import asyncio
import gc
import json
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, Final

import pytest

from aiohikvision.shim import hikaxpro as our_hikaxpro
from aiohikvision.shim.hikconnect import api as our_hikconnect
from aiohikvision.shim.hikvision import api as our_hikvision
from aiohikvision.shim.pyhik import constants as our_constants
from aiohikvision.shim.pyhik import hikvision as our_pyhik
from tests.cloud.test_app_video import CODE
from tests.fakes import FakeAppCloud, FakeIsapiDevice
from tests.fakes.app_cloud import SERIAL, device_entry, encrypted_picture
from tests.fakes.isapi import event_xml, xml_part
from tests.parity import test_hikaxpro as hikaxpro
from tests.parity import test_hikvision as hikvision
from tests.parity import test_pyhik as pyhik
from tests.parity._harness import load, writes, xml_differences

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable

    from tests.parity.conftest import Serve

pytestmark = [
    pytest.mark.parity,
    pytest.mark.filterwarnings("ignore:Inheritance class _HikConnectClient:DeprecationWarning"),
]

PROFILES: Final = ("camera_g2", "camera_g3", "camera_noio", "nvr", "door_station")
WAIT: Final = 30.0


# ------------------------------------------------------------------- pyHik


@asynccontextmanager
async def cameras(fake: FakeIsapiDevice, port: int | None) -> AsyncIterator[tuple[Any, Any]]:
    """Give pyHik's camera and its stand-in's."""
    async with pyhik.camera(fake, port) as theirs:
        ours = await pyhik.call(our_pyhik.HikCamera, "127.0.0.1", port, fake.username, fake.password)
        yield theirs, ours
        await pyhik.call(ours.disconnect)
    del ours
    gc.collect()


def states(camera: Any) -> dict[str, list[tuple[bool, int]]]:
    """Return how each event stands, without the time."""
    return {
        name: sorted((entry[0], entry[1]) for entry in entries)
        for name, entries in camera.current_event_states.items()
    }


@pytest.mark.parametrize("profile", PROFILES)
async def test_pyhik_reads_the_same_device(serve: Serve, profile: str) -> None:
    """The same id, names, events, channels, addresses and pictures."""
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    async with cameras(fake, server.port) as both:
        for name in (
            *("get_id", "get_name", "get_type", "current_motion_detection_state", "auth_failed"),
            *("device_model", "firmware_version", "firmware_build", "serial_number", "mac_address"),
            *("stream_connected", "stream_auth_failed", "host"),
        ):
            theirs, ours = (getattr(camera, name) for camera in both)
            assert ours == theirs, name
        assert states(both[1]) == states(both[0])
        asked: tuple[Callable[[Any], Any], ...] = (
            lambda camera: camera.get_channels(),
            lambda camera: camera.get_event_triggers(),
            lambda camera: camera.get_event_triggers({"center", "HTTP", "record", "email", "beep"}),
            lambda camera: camera.get_snapshot(),
            lambda camera: camera.get_stream_url(2, stream_type=2),
            lambda camera: camera.get_stream_url(protocol="http"),
            lambda camera: camera.get_motion_detection(),
        )
        for number, ask in enumerate(asked):
            theirs, ours = [await pyhik.call(ask, camera) for camera in both]
            assert ours == theirs, number


def test_pyhik_names_the_events_the_same() -> None:
    """The entities of an application are named after them."""
    assert our_constants.SENSOR_MAP == pyhik.pyhik("constants").SENSOR_MAP
    assert our_constants.VALID_NOTIFICATION_METHODS == pyhik.pyhik("constants").VALID_NOTIFICATION_METHODS


@pytest.mark.parametrize(
    "said",
    [
        {"deviceID": "48"},
        {"deviceID": "48", "macAddress": "00-00-5E-00-53-AB"},
        {"deviceID": "48", "serialNumber": "N/A"},
        {"deviceID": "48", "serialNumber": "00000000"},
        {"serialNumber": "DS-TEST0123", "macAddress": "00:00:00:00:00:00"},
        {"deviceID": "0123456789a"},
    ],
)
async def test_pyhik_gives_the_same_id(serve: Serve, said: dict[str, str]) -> None:
    """A device with a short id, or none, gets pyHik's made from its serial and its MAC."""
    facts = {"deviceName": "Yard", "serialNumber": "DS-TEST0123", "macAddress": "00:00:5e:00:53:ab", **said}
    elements = "".join(f"<{name}>{value}</{name}>" for name, value in facts.items())
    fake = FakeIsapiDevice(
        "camera_g2", overrides={"/ISAPI/System/deviceInfo": (200, f"<DeviceInfo>{elements}</DeviceInfo>")}
    )
    server = await serve(fake)
    async with cameras(fake, server.port) as (theirs, ours):
        assert ours.get_id == theirs.get_id
        assert (ours.serial_number, ours.mac_address) == (theirs.serial_number, theirs.mac_address)


async def test_pyhik_tells_the_same_events(serve: Serve) -> None:
    """The same callbacks, with the same key, when the stream opens and when motion turns on and off."""

    def over() -> bytes:
        now = datetime.now(UTC).isoformat()
        return xml_part(event_xml("VMD", "inactive", when=now))

    fake = FakeIsapiDevice("camera_g2", stream_parts=[pyhik.motion, over], stream_gap=0.3, stream_hold=1)
    server = await serve(fake)
    told: list[list[tuple[str, bool, bool]]] = [[], []]
    async with cameras(fake, server.port) as both:
        for camera, heard in zip(both, told, strict=True):
            sensor = f"{camera.get_id}.Motion.1"

            def say(key: str, camera: Any = camera, heard: list[tuple[str, bool, bool]] = heard) -> None:
                heard.append((key, camera.stream_connected, camera.fetch_attributes("Motion", 1)[0]))

            camera.add_update_callback(say, sensor)
            await pyhik.call(camera.start_stream)
        async with asyncio.timeout(WAIT):
            while any(len(heard) < 3 for heard in told):  # noqa: ASYNC110  # threads fill them
                await asyncio.sleep(0.02)
        theirs, ours = (camera.fetch_attributes("Motion", 1) for camera in both)
        assert [type(each) for each in ours] == [type(each) for each in theirs]
        assert (ours[0], ours[1], ours[2], ours[4]) == (theirs[0], theirs[1], theirs[2], theirs[4])
    assert told[1][:3] == told[0][:3]


@pytest.mark.parametrize("profile", PROFILES)
async def test_pyhik_switches_the_motion_detection_the_same(serve: Serve, profile: str) -> None:
    """The same document written to the same path."""
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    async with cameras(fake, server.port) as both:
        if both[0].current_motion_detection_state is None:
            pytest.skip("no motion detection")
        written = []
        for camera in both:
            await pyhik.call(camera.disable_motion_detection)
            assert camera.current_motion_detection_state is False
            written.append(writes(fake))
    (their_path, their_body), (our_path, our_body) = written[0][0], written[1][0]
    assert our_path == their_path
    assert xml_differences(our_body, their_body) == []


@pytest.mark.parametrize("profile", PROFILES)
async def test_pyhik_lists_the_same_channels(serve: Serve, profile: str) -> None:
    """``get_video_channels`` gives the same ones."""
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    theirs, ours = [
        await pyhik.call(module.get_video_channels, "127.0.0.1", server.port, fake.username, fake.password)
        for module in (pyhik.pyhik(), our_pyhik)
    ]
    assert [(each.id, each.name, each.enabled) for each in ours] == [
        (each.id, each.name, each.enabled) for each in theirs
    ]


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


# ---------------------------------------------------------------- hikaxpro


async def test_hikaxpro_does_the_same(serve: Serve) -> None:
    """The same answers of the panel, and the same requests to arm it."""
    fake = hikaxpro.panel()
    command = {"statusCode": 1, "statusString": "OK"}
    for path in (
        *("arm/0xffffffff?ways=away&format=json", "arm/1?ways=stay&format=json"),
        *("disarm/1?format=json", "bypass/3?format=json", "Recoverbypass/3?format=json"),
    ):
        fake.overrides[f"/ISAPI/SecurityCP/control/{path}"] = (200, json.dumps(command))
    server = await serve(fake)
    theirs = await hikaxpro.hikaxpro(fake, server.port)
    ours = our_hikaxpro.HikAxPro(theirs.host, fake.username, fake.password)
    assert await asyncio.to_thread(ours.connect) is True
    asked: tuple[Callable[[Any], Any], ...] = (
        lambda panel: panel.subsystem_status(),
        lambda panel: panel.zone_status(),
        lambda panel: panel.peripherals_status(),
        lambda panel: panel.get_interface_mac_address(1),
        lambda panel: panel.get_interface_mac_address(9),
        lambda panel: panel.arm_away(),
        lambda panel: panel.arm_home(1, "1234"),
        lambda panel: panel.disarm(1),
        lambda panel: panel.bypass_zone(3),
        lambda panel: panel.recover_bypass_zone(3),
        lambda panel: panel.is_logged_in(),
    )
    fake.writes.clear()
    for number, ask in enumerate(asked):
        answers, requests = [], []
        for panel in (theirs, ours):
            answers.append(await asyncio.to_thread(ask, panel))
            requests.append([(verb, path, json.loads(body or "null")) for verb, path, body in fake.writes])
            fake.writes.clear()
        assert answers[1] == answers[0], number
        assert requests[1] == requests[0], number


# -------------------------------------------------------------- hikconnect


@asynccontextmanager
async def accounts(cloud: FakeAppCloud) -> AsyncIterator[tuple[Any, Any]]:
    """Give hikconnect's client and its stand-in's, each logged in."""
    module = load("hikconnect", "hikconnect.api", requires=("cryptography",), bare=("hikconnect",))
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
