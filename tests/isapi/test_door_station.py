"""DoorStation against the fake device with the answers of a DS-KD8003 (anonymized)."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import aiohttp
import pytest
from aiohttp import web

import aiohikvision
from aiohikvision.isapi.wire.faults import BadCredentials, Unsupported
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.models.firmware import Firmware
from aiohikvision.models.identity import Identity
from aiohikvision.parsers.identity import parse_identity
from aiohikvision.services.intercom import CallStatus, DoorStationInfo, Intercom, NotADoorStation, NotALock
from aiohikvision.services.intercom import _doors as intercom_doors
from aiohikvision.services.intercom import capabilities as intercom_capabilities
from aiohikvision.services.intercom.outputs import Output, OutputUse, parse_outputs
from aiohikvision.services.intercom.talk import TalkChannel, TalkEnd, TalkError
from aiohikvision.services.system import System
from tests.fakes import FakeIsapiDevice, FakeTalkDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer


class Station(Intercom):
    """The intercom of a door station on its own link, as level 3 has it (who it is read here)."""

    async def read_info(self) -> DoorStationInfo:
        return await self.read(await System(self.link).identity())

    async def check(self) -> None:
        await System(self.link).identity()


def _station(session: aiohttp.ClientSession, host: str, username: str, password: str, port: int) -> Station:
    return Station(IsapiLink(session, Endpoint(host, port), username, password))


FRAME = bytes(range(160))

OUTPUTS = (
    '<IOOutputPortList xmlns="http://www.isapi.org/ver20/XMLSchema">'
    "<IOOutputPort><id>1</id><name>COM1</name><IOUseType>electricLock</IOUseType></IOOutputPort>"
    "<IOOutputPort><id>2</id><name>COM2</name><IOUseType>{second}</IOUseType></IOOutputPort>"
    "</IOOutputPortList>"
)


@pytest.fixture
async def session() -> AsyncIterator[aiohttp.ClientSession]:
    async with aiohttp.ClientSession() as client:
        yield client


async def station(
    serve: Callable[[FakeIsapiDevice], Awaitable[TestServer]],
    session: aiohttp.ClientSession,
    device: FakeIsapiDevice,
    password: str | None = None,
) -> Station:
    server = await serve(device)
    return _station(session, "127.0.0.1", device.username, password or device.password, server.port)


async def test_what_a_door_station_is(serve, session) -> None:
    door = await station(serve, session, FakeIsapiDevice("door_station"))
    info = await door.read_info()
    assert info.identity.model == "DS-KD8003-IME1(B)"
    assert info.identity.name == "Door Station"
    assert info.identity.firmware == Firmware((3, 7, 3), 260915)
    assert str(info.identity.firmware) == "V3.7.3 build 260915"
    assert info.identity.device_id == "00000000-0000-4000-8000-000000000001"
    assert info.identity.stable_id == "dskd8003ime1b0120250101enfx0000001"
    # Its deviceInfo says what kind of VIS it is and how many outputs, not how many locks.
    assert (info.identity.sub_type, info.identity.outputs, info.identity.locks) == ("doorStation", 2, None)
    assert info.doors == (1, 2)
    assert info.call_status
    assert info.talk == TalkChannel("1", "G.711ulaw")
    # COM2 drives a mechanical doorbell: door 2 is listed, but it does not open.
    # Its capabilities (as a DS-KD8003 V3.7.3 answers) say what else it could drive.
    assert info.outputs == (
        Output(1, "COM1", OutputUse.ELECTRIC_LOCK, (OutputUse.ELECTRIC_LOCK,)),
        Output(
            2, "COM2", OutputUse.DOORBELL, (OutputUse.DISABLED, OutputUse.ELECTRIC_LOCK, OutputUse.DOORBELL)
        ),
    )
    assert info.locks == (1,)
    # The names its web page gives the doors
    assert info.door_names == ((1, "Door1"), (2, "Door2"))
    assert (info.door_name(1), info.door_name(3)) == ("Door1", None)
    assert door.info is info
    assert await door.call_status() == "idle"


async def test_doors_without_a_name(serve, session) -> None:
    unnamed = (
        '<DoorParam xmlns="http://www.isapi.org/ver20/XMLSchema">'
        "<doorName> </doorName><openDuration>7</openDuration></DoorParam>"
    )
    device = FakeIsapiDevice(
        "door_station",
        overrides={
            "/ISAPI/AccessControl/Door/param/1": (404, ""),
            "/ISAPI/AccessControl/Door/param/2": (200, unnamed),
        },
    )
    door = await station(serve, session, device)
    info = await door.read_info()
    # Door 1 has no parameters and door 2 an empty name: neither is named
    assert info.door_names == ()
    assert info.door_name(2) is None


async def test_opening_a_door(serve, session) -> None:
    device = FakeIsapiDevice("door_station")
    door = await station(serve, session, device)
    await door.open_door(2)  # what its outputs drive is not known yet: it is tried
    method, path, body = device.writes[-1]
    assert (method, path) == ("PUT", "/ISAPI/AccessControl/RemoteControl/door/2")
    assert "<cmd>open</cmd>" in body


async def test_a_door_station_without_the_request_to_open(serve, session) -> None:
    """Over HTTP its video intercom opens door 1; one without that either says it."""
    device = FakeIsapiDevice("door_station")
    path = "/ISAPI/AccessControl/RemoteControl/door/1"
    refusal = (
        "<ResponseStatus><statusCode>4</statusCode><subStatusCode>notSupport</subStatusCode></ResponseStatus>"
    )
    device.responders[path] = lambda _method, _body: web.Response(status=403, text=refusal)
    device.responders[path.replace("1", "2")] = device.responders[path]
    door = await station(serve, session, device)
    await door.open_door(1)
    assert device.writes[-1][1] == "/ISAPI/VideoIntercom/remoteOpenDoor"
    assert "<command>unlock</command>" in device.writes[-1][2]
    sent = len(device.writes)
    with pytest.raises(Unsupported):  # it opens door 1 only
        await door.open_door(2)
    assert len(device.writes) == sent + 1
    device.responders["/ISAPI/VideoIntercom/remoteOpenDoor"] = device.responders[path]
    with pytest.raises(Unsupported):
        await door.open_door(1)


async def test_a_door_without_a_lock_does_not_open(serve, session) -> None:
    device = FakeIsapiDevice("door_station")
    door = await station(serve, session, device)
    await door.read_info()
    with pytest.raises(NotALock) as raised:
        await door.open_door(2)
    assert (raised.value.door, raised.value.use) == (2, OutputUse.DOORBELL)
    assert raised.value.translation_key == "not_a_lock"
    assert not device.writes
    await door.open_door(1)
    assert device.writes[-1][1] == "/ISAPI/AccessControl/RemoteControl/door/1"


async def test_the_outputs_are_read_again(serve, session) -> None:
    device = FakeIsapiDevice("door_station")
    door = await station(serve, session, device)
    await door.read_info()
    # Its web page sets COM2 to drive a lock
    device.overrides["/ISAPI/System/IO/outputs"] = (200, OUTPUTS.format(second="electricLock"))
    assert [output.use for output in await door.read_outputs()] == [OutputUse.ELECTRIC_LOCK] * 2
    assert door.info is not None
    assert door.info.locks == (1, 2)
    await door.open_door(2)


async def test_a_door_station_that_lists_no_outputs(serve, session) -> None:
    device = FakeIsapiDevice("door_station", overrides={"/ISAPI/System/IO/outputs": (404, "")})
    door = await station(serve, session, device)
    info = await door.read_info()
    # Every door it can open remotely is tried
    assert info.outputs == ()
    assert info.locks == (1, 2)
    assert await door.read_outputs() == ()


async def test_outputs_and_inputs_read_before_what_it_is(serve, session) -> None:
    door = await station(serve, session, FakeIsapiDevice("door_station"))
    assert door.info is None
    assert await door.read_outputs()
    assert await door.read_inputs()
    # Nothing to keep them in yet: read_info reads them with the rest
    assert door.info is None


@pytest.mark.parametrize(
    ("door_doc", "intercom_doc", "locks", "doors"),
    [
        # The remote door control lists the doors: taken at its word, whatever the lock count.
        ('<RemoteControlDoor><doorNo min="1" max="2"/></RemoteControlDoor>', None, 4, (1, 2)),
        # It says nothing: one door per electric lock of deviceInfo.
        (None, "<VideoIntercomCap/>", 2, (1, 2)),
        (
            None,
            "<VideoIntercomCap><isSupportRemoteOpenDoor>true</isSupportRemoteOpenDoor></VideoIntercomCap>",
            3,
            (1, 2, 3),
        ),
        # Without a lock count, what the intercom capabilities say.
        (
            None,
            "<VideoIntercomCap><isSupportRemoteOpenDoor>true</isSupportRemoteOpenDoor></VideoIntercomCap>",
            None,
            (1,),
        ),
        (None, None, None, ()),
        (None, None, 1, (1,)),
    ],
)
def test_the_doors_a_door_station_opens(
    door_doc: str | None, intercom_doc: str | None, locks: int | None, doors: tuple[int, ...]
) -> None:
    capabilities = intercom_capabilities.parse_capabilities(
        parse(intercom_doc) if intercom_doc else None, parse(door_doc) if door_doc else None
    )
    identity = Identity(serial="S", model="M", name="N", firmware=Firmware.parse("F"), locks=locks)
    assert intercom_doors(capabilities, identity) == doors


def test_counts_a_device_writes() -> None:
    info = parse(
        "<DeviceInfo><serialNumber>S</serialNumber><electroLockNum>2</electroLockNum>"
        "<alarmOutNum>none</alarmOutNum></DeviceInfo>"
    )
    identity = parse_identity(info)
    assert (identity.locks, identity.outputs, identity.sub_type) == (2, None, None)


def test_what_the_outputs_drive_and_could() -> None:
    ns = 'xmlns="http://www.isapi.org/ver20/XMLSchema"'
    capabilities = parse(
        f"<IOOutputPortList {ns}>"
        '<IOOutputPort><id>1</id><IOUseType opt="electricLock">electricLock</IOUseType></IOOutputPort>'
        '<IOOutputPort><id>2</id><IOUseType opt="disable,electricLock,mechanicalDoorbell">'
        "disable</IOUseType></IOOutputPort></IOOutputPortList>"
    )
    read = parse_outputs(parse(OUTPUTS.format(second="disable")), capabilities)
    assert read == (
        Output(1, "COM1", OutputUse.ELECTRIC_LOCK, (OutputUse.ELECTRIC_LOCK,)),
        Output(
            2, "COM2", OutputUse.DISABLED, (OutputUse.DISABLED, OutputUse.ELECTRIC_LOCK, OutputUse.DOORBELL)
        ),
    )
    # A use this library does not know, and no capabilities
    assert parse_outputs(parse(OUTPUTS.format(second="siren")))[1].use is OutputUse.OTHER
    assert parse_outputs(None) == ()
    info = DoorStationInfo(
        identity=Identity(serial="S", model="M", name="N", firmware=Firmware.parse("F")),
        doors=(1, 2),
        call_status=True,
        talk=None,
        outputs=read,
    )
    assert info.locks == (1,)
    assert info.output_of(3) is None


async def test_a_camera_is_no_door_station(serve, session) -> None:
    door = await station(serve, session, FakeIsapiDevice("camera_g3"))
    with pytest.raises(NotADoorStation):
        await door.read_info()


@pytest.mark.parametrize(
    ("firmware", "device_type", "sub_type"),
    [
        # A DS-KH6320-WTE1 on V2.2.24 says DVR (Hikvision-Addons #194)
        ("V2.2.24", "DVR", ""),
        # One on V2.2.100 says VIS, as a door station does, and indoor (Hikvision-Addons #260)
        ("V2.2.100", "VIS", "<subDeviceType>indoor</subDeviceType>"),
    ],
    ids=["dvr", "vis"],
)
async def test_an_indoor_station_is_no_door_station(
    serve, session, firmware: str, device_type: str, sub_type: str
) -> None:
    """Its intercom says nothing here: its deviceType does not make it a door station."""
    fake = FakeIsapiDevice("camera_g3")
    fake.overrides["/ISAPI/System/deviceInfo"] = (
        200,
        f"<DeviceInfo><deviceName>REDACTED</deviceName><serialNumber>S</serialNumber>"
        f"<model>DS-KH6320-WTE1</model><firmwareVersion>{firmware}</firmwareVersion>"
        f"<deviceType>{device_type}</deviceType>{sub_type}</DeviceInfo>",
    )
    door = await station(serve, session, fake)
    with pytest.raises(NotADoorStation):
        await door.read_info()


async def test_wrong_credentials(serve, session) -> None:
    door = await station(serve, session, FakeIsapiDevice("door_station"), password="wrong")
    with pytest.raises(BadCredentials):
        await door.read_info()


@pytest.fixture
async def speaker() -> AsyncIterator[FakeTalkDevice]:
    device = FakeTalkDevice()
    yield device
    await device.close()


async def talking_station(session: aiohttp.ClientSession, speaker: FakeTalkDevice) -> Station:
    host, port = await speaker.start()
    door = _station(session, host, speaker.username, speaker.password, port)
    with pytest.raises(TalkError, match="no_talk"):
        await door.talk(lambda _: None)
    door.info = DoorStationInfo(
        identity=Identity(serial="S", model="M", name="N", firmware=Firmware.parse("F")),
        doors=(1,),
        call_status=True,
        talk=TalkChannel("1", "G.711ulaw"),
    )
    return door


async def test_talking_through_the_speaker(session, speaker) -> None:
    door = await talking_station(session, speaker)
    ends: list[TalkEnd] = []
    speaker.heard = FRAME
    heard = asyncio.Event()
    first = await door.talk(ends.append, on_sound=lambda _: heard.set())
    assert door.talking is first
    await asyncio.wait_for(heard.wait(), 30)
    assert first.codec == "G.711ulaw"
    first.send(FRAME)
    second = await door.talk(ends.append)
    assert ends == [TalkEnd.REPLACED]
    assert first.ended
    assert door.talking is second
    second.send(FRAME)
    await asyncio.sleep(0.05)
    await door.close()
    assert ends == [TalkEnd.REPLACED, TalkEnd.UNLOADED]
    assert door.talking is None
    await door.close()


async def test_checking_the_door_station(serve, session) -> None:
    door = await station(serve, session, FakeIsapiDevice("door_station"))
    await door.check()
    bad = await station(serve, session, FakeIsapiDevice("door_station"), password="wrong")
    with pytest.raises(BadCredentials):
        await bad.check()


async def test_a_door_station_through_connect(serve) -> None:
    """Level 3: connect gives the door station of a device whose kind is a door station."""
    fake = FakeIsapiDevice("door_station")
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        door = hik.door_station
        assert door is not None
        assert door.device is hik.device
        assert door.link is hik.device.link  # one link: one count of failed logins
        assert door.host == "127.0.0.1"
        assert door.info.doors == (1, 2)
        assert (await door.read_info()).identity == hik.device.identity
        await door.check()
        await door.open_door(1)
        assert fake.writes[-1][1] == "/ISAPI/AccessControl/RemoteControl/door/1"
        status = await door.call_status()
        assert status is None or isinstance(status, CallStatus)


async def test_a_camera_has_no_door_station(serve) -> None:
    fake = FakeIsapiDevice("camera_g3")
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.door_station is None


def test_the_call_status_a_door_station_writes() -> None:
    assert CallStatus.of("ringing") is CallStatus.RINGING
    assert CallStatus.of("on_call") is CallStatus.ON_CALL
    assert CallStatus.of(None) is None
    assert CallStatus.of("dialing") is None
