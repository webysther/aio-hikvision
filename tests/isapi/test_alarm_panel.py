"""An alarm panel: its partitions, zones, peripherals, batteries and links; arming and bypasses.

No panel was measured: the answers below are made up, with every field an AX PRO may send,
and with the loose types panels use (flags as text, numbers as text, keys with spaces).
"""

from __future__ import annotations

import json
import logging
from typing import TYPE_CHECKING, Any

import aiohttp
import pytest
from aiohttp import web

import aiohikvision
from aiohikvision import Device, Domain, Support
from aiohikvision.isapi.wire.faults import DeviceRejected, Forbidden, Unsupported
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.scrub import scrub_text
from aiohikvision.models.alarm_panel import (
    Arming,
    Battery,
    Connection,
    Links,
    PanelBattery,
    Partition,
    PeripheralKind,
    Presence,
)
from aiohikvision.parsers import alarm_panel as parse
from aiohikvision.report import COVERAGE, Coverage
from tests.fakes import FakeIsapiDevice
from tests.isapi.test_indoor_station import indoor_station

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

    from aiohikvision.services.alarm_panel import AlarmPanel

type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]

CAPABILITIES = (
    '<DeviceCap xmlns="http://www.hikvision.com/ver20/XMLSchema"><SysCap>'
    "<isSupportSecurityCP>true</isSupportSecurityCP></SysCap></DeviceCap>"
)
PANEL_INFO = (
    '<DeviceInfo version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema"><deviceName>REDACTED</deviceName>'
    "<model>{model}</model><serialNumber>REDACTED</serialNumber>"
    "<macAddress>00:00:5e:00:53:03</macAddress><firmwareVersion>V1.2.9</firmwareVersion>"
    "<firmwareReleasedDate>build 260101</firmwareReleasedDate><deviceType>{device_type}</deviceType></DeviceInfo>"
)
"""The deviceInfo of a panel, as AX PRO users posted theirs on hikaxpro_hacs's issues (#178)."""
PARTITIONS: dict[str, Any] = {
    "SubSysList": [
        {"SubSys": {"id": 1, "name": "REDACTED", "arming": "away", "alarm": False, "enabled": True}},
        {"SubSys": {"id": 2, "arming": "disarm", "alarm": "true", "enabled": "false"}},
        {"SubSys": {"id": 3, "arming": "nightMode"}},
        {"SubSys": {"name": "no id"}},
        "not an entry",
    ]
}
ZONES: dict[str, Any] = {
    "ZoneList": [
        {
            "Zone": {
                "id": 1,
                "name": "REDACTED",
                "status": "online",
                "tamperEvident": False,
                "shielded": False,
                "bypassed": "false",
                "armed": True,
                "alarm": False,
                "charge": "normal",
                "chargeValue": 87,
                "signal": "142",
                "temperature": 21,
                "detectorType": "magneticContact",
                "model": "DS-PDMC-EG2-WE",
                "zoneType": "Delay",
            }
        },
        {"Zone": {"id": 2, "status": "breakDown", "bypassed": True, "charge": "lowPower", "armed": "x"}},
        {"Zone": {"id": "3", "status": "heartbeatAbnormal", "signal": 12.0}},
    ]
}
PERIPHERALS: dict[str, Any] = {
    "ExDevStatus": {
        "SirenList": [
            {
                "Siren": {
                    "id": 1,
                    "seq": "REDACTED",
                    "name": "REDACTED",
                    "status": "off",
                    "tamperEvident": False,
                    "sirenAttrib": "wireless",
                    "charge": "normal",
                    "chargeValue": 100,
                    "signal": 200,
                    "model": "DS-PS1-E-WE",
                }
            }
        ],
        "KeypadList": [{"Keypad": {"id": 1, "seq": 1234, "status": "online", "keypadAttrib": "wired"}}],
        "RepeaterList": [{"Repeater": {"id": 1, "status": "offline", "charge": "lowPower"}}],
        "OutputList": [{"Output": {"id": 1, "status": "on", "linkage": "alarm"}}],
        "OutputModList": [{"OutputMod": {"id": 1, "status": "notRelated"}}],
        "CardReaderList": [{"CardReader": {"id": 1, "status": "online", "tamperEvident": "true"}}],
        "ExtensionList": [
            {"ExtensionModule": {"id": 1, "type": "wiredZone", "status": "online", "moduleAttrib": "fibre"}}
        ],
        # A key fob says no status: only its charge, as a DS-PWA64-L-WE (V1.2.9) lists one
        # (hikaxpro_hacs #178)
        "RemoteList": [{"Remote": {"id": 1, "seq": "REDACTED", "model": "0x81000", "charge": "lowPower"}}],
        "TransmitterList": [{"Transmitter": {"id": 1, "status": "online"}}],
    }
}
BATTERIES: dict[str, Any] = {
    "BatteryList": [
        {"Battery": {"id": 1, "status": "normal", "percent": "95", "voltage": 12}},
        {"Battery": {"id": 2, "status": "miss"}},
    ]
}
LINKS: dict[str, Any] = {
    "CommuniStatus": {
        "wired": "ipConflict",
        "wifi": "normal",
        "wifiSignal": 3,
        "mobile": "break",
        "mobileSignal": "2",
        "cloud": "normal",
    }
}
# One answer with everything, as status/host gives it; a key with spaces as some panels write it
HOST: dict[str, Any] = {
    "AlarmHostStatus": {
        **PARTITIONS,
        **ZONES,
        **PERIPHERALS,
        **BATTERIES,
        **LINKS,
        "HostStatus": {" tamperEvident": "false", "temperature": "31.5", "mode": "normal"},
        " ACPowerStatus ": {"connect": "normal"},
    }
}


@pytest.fixture
async def session() -> AsyncIterator[aiohttp.ClientSession]:
    """Yield a session for the links of a test."""
    async with aiohttp.ClientSession() as client:
        yield client


def panel_of(**answers: dict[str, Any] | tuple[int, str]) -> FakeIsapiDevice:
    """Return a fake alarm panel that answers these status paths (by their last part)."""
    paths = {
        "host": parse.STATUS_PATH,
        "partitions": parse.PARTITIONS_PATH,
        "zones": parse.ZONES_PATH,
        "peripherals": parse.PERIPHERALS_PATH,
        "batteries": parse.BATTERIES_PATH,
        "links": parse.LINKS_PATH,
    }
    overrides = {
        paths[name]: answer if isinstance(answer, tuple) else (200, json.dumps(answer))
        for name, answer in answers.items()
    }
    return FakeIsapiDevice(
        "camera_noio", overrides={"/ISAPI/System/capabilities": (200, CAPABILITIES), **overrides}
    )


async def panel(serve: Serve, session: aiohttp.ClientSession, fake: FakeIsapiDevice) -> AlarmPanel:
    """Return the alarm panel service of a fake device."""
    server = await serve(fake)
    device = await Device.from_link(
        IsapiLink(session, Endpoint("127.0.0.1", server.port), fake.username, fake.password)
    )
    assert device.capabilities.support(Domain.ALARM_PANEL).value == "present"
    assert device.alarm_panel is not None
    return device.alarm_panel


async def test_the_whole_state_in_one_read(serve: Serve, session: aiohttp.ClientSession) -> None:
    fake = panel_of(host=HOST)
    status = await (await panel(serve, session, fake)).status()
    assert [request for request in fake.requests if "SecurityCP" in request[1]] == [
        ("GET", parse.STATUS_PATH)
    ]
    assert status.partitions[:2] == (
        Partition(1, "REDACTED", Arming.AWAY, alarm=False, enabled=True),
        Partition(2, None, Arming.DISARMED, alarm=True, enabled=False),
    )
    assert status.partitions[2].arming is Arming.OTHER  # a mode this library does not know
    assert len(status.partitions) == 3  # an entry without an id, and one that is no entry, left out
    assert [zone.id for zone in status.zones] == [1, 2, 3]
    assert len(status.peripherals) == 9
    assert status.batteries == (PanelBattery(1, False, 95, 12), PanelBattery(2, True, None, None))
    assert status.links == Links(
        Connection.ADDRESS_CONFLICT, Connection.CONNECTED, 3, Connection.DISCONNECTED, 2, Connection.CONNECTED
    )
    assert (status.mains, status.tampered, status.temperature) == (True, False, 31.5)


def test_a_zone_and_its_detector() -> None:
    door, broken, silent = parse.parse_zones(ZONES)
    assert door.name == "REDACTED"
    assert door.presence is Presence.ONLINE
    assert (door.armed, door.alarm, door.tampered, door.bypassed, door.shielded) == (
        True,
        False,
        False,
        False,
        False,
    )
    assert door.battery == Battery(low=False, percent=87)
    assert (door.signal, door.temperature) == (142, 21)
    assert (door.detector, door.model, door.zone_type) == ("magneticContact", "DS-PDMC-EG2-WE", "Delay")
    assert broken.presence is Presence.FAULT
    assert (broken.bypassed, broken.armed) == (True, None)  # "x" is no flag
    assert broken.battery == Battery(low=True, percent=None)
    assert silent.presence is Presence.HEARTBEAT_LOST
    assert (silent.id, silent.signal, silent.battery, silent.name) == (3, 12, None, None)


def test_each_kind_of_peripheral() -> None:
    peripherals = parse.parse_peripherals(PERIPHERALS)
    kinds = [peripheral.kind for peripheral in peripherals]
    assert kinds == list(PeripheralKind)
    siren, keypad, repeater, output, module, reader, extension, key_fob, transmitter = peripherals
    assert (siren.presence, siren.wireless, siren.serial, siren.model) == (
        Presence.OFF,
        True,
        "REDACTED",
        "DS-PS1-E-WE",
    )
    assert siren.battery == Battery(low=False, percent=100)
    assert (keypad.wireless, keypad.serial, keypad.battery) == (False, "1234", None)
    assert (repeater.presence, repeater.wireless, repeater.battery) == (
        Presence.OFFLINE,
        None,
        Battery(True, None),
    )
    assert output.presence is Presence.ON
    assert module.presence is Presence.NOT_LINKED
    assert reader.tampered is True
    assert extension.wireless is None  # neither wired nor wireless
    assert (key_fob.presence, key_fob.battery, key_fob.serial, key_fob.model) == (
        None,
        Battery(low=True, percent=None),
        "REDACTED",
        "0x81000",
    )
    assert (transmitter.id, transmitter.presence) == (1, Presence.ONLINE)
    status = parse.parse_status(HOST)
    assert status.peripherals_of(PeripheralKind.SIREN) == (siren,)
    assert status.peripherals_of(PeripheralKind.REMOTE) == (key_fob,)


async def test_a_key_fob_read_on_its_own(serve: Serve, session: aiohttp.ClientSession) -> None:
    """A key fob of ``status/exDevStatus``: the panel lists it apart from the other peripherals."""
    fobs = {"ExDevStatus": {"RemoteList": PERIPHERALS["ExDevStatus"]["RemoteList"]}}
    alarm_panel = await panel(serve, session, panel_of(host=(404, ""), peripherals=fobs))
    (key_fob,) = await alarm_panel.peripherals()
    assert (key_fob.kind, key_fob.id, key_fob.battery) == (PeripheralKind.REMOTE, 1, Battery(True, None))


# What the detectors of AX PRO panels say besides their state, as their users posted it
# (hikaxpro_hacs #178, a DS-PWA64-L-WE, V1.2.9; #45 and #80, AX PRO panels of a model not given):
# a door contact open or not, a contact with a shock and tilt sensor, a temperature and humidity
# sensor, a water leak detector.
DETECTORS: dict[str, Any] = {
    "ZoneList": [
        {
            "Zone": {
                "id": 7,
                "detectorType": "magneticContact",
                "magnetOpenStatus": True,
                "subSystemNo": 1,
                "zoneAttrib": "wireless",
                "isViaRepeater": False,
                "isMasking": False,
            }
        },
        {
            "Zone": {
                "id": 8,
                "detectorType": "magnetShockDetector",
                "MagnetShockCurrentStatus": {
                    "magnetOpenStatus": False,
                    "magnetShockStatus": True,
                    "magnetTiltStatus": "false",
                },
                "isMasking": "true",
            }
        },
        {
            "Zone": {
                "id": 5,
                "detectorType": "wirelessTemperatureHumidityDetector",
                "temperature": 22,
                "humidity": 43,
                "subSystemNo": "2",
                "isViaRepeater": True,
            }
        },
        {
            "Zone": {
                "id": 9,
                "detectorType": "waterLeakDetector",
                "waterDetectorAlarm": "no",
                "zoneAttrib": "wired",
            }
        },
        {
            "Zone": {
                "id": 10,
                "waterDetectorAlarm": "YES",
                "MagnetShockCurrentStatus": "x",
                "zoneAttrib": "bus",
            }
        },
    ]
}


async def test_what_a_detector_says(serve: Serve, session: aiohttp.ClientSession) -> None:
    alarm_panel = await panel(serve, session, panel_of(host=(404, ""), zones=DETECTORS))
    contact, shock, climate, leak, other = await alarm_panel.zones()
    assert (contact.open, contact.shock, contact.tilt) == (True, None, None)
    assert (contact.partition, contact.wireless, contact.via_repeater, contact.masked) == (
        1,
        True,
        False,
        False,
    )
    assert (shock.open, shock.shock, shock.tilt, shock.masked) == (False, True, False, True)
    assert (climate.temperature, climate.humidity, climate.partition, climate.via_repeater) == (
        22,
        43,
        2,
        True,
    )
    assert (climate.open, climate.water_alarm) == (None, None)
    assert (leak.water_alarm, leak.wireless) == (False, False)
    assert (other.water_alarm, other.open, other.wireless) == (True, None, None)


def test_a_zone_that_says_nothing_more() -> None:
    """The new fields of a zone are None when its detector leaves them out."""
    (door, *_) = parse.parse_zones(ZONES)
    assert (door.open, door.shock, door.tilt, door.humidity, door.partition) == (None,) * 5
    assert (door.masked, door.water_alarm, door.wireless, door.via_repeater) == (None,) * 4


@pytest.mark.parametrize(
    "document",
    [None, [], "text", {"AlarmHostStatus": "x"}, {"AlarmHostStatus": {"ZoneList": "x", "HostStatus": []}}],
)
def test_an_answer_of_another_shape_says_nothing(document: object) -> None:
    status = parse.parse_status(document)
    assert status == parse.parse_status({})
    assert (status.zones, status.links, status.mains, status.tampered) == ((), None, None, None)
    assert parse.parse_links(document) is None


def test_values_of_another_type_say_nothing() -> None:
    (zone,) = parse.parse_zones(
        {
            "ZoneList": [
                {"Zone": {"id": True, "name": "  "}},
                {"Zone": {"id": 4, "name": 5, "model": True, "signal": "strong"}},
            ]
        }
    )
    assert (zone.id, zone.name, zone.model, zone.signal) == (4, "5", None, None)
    links = parse.parse_links({"CommuniStatus": {"wired": "fibre", "wifiSignal": [1]}})
    assert links == Links(wired=Connection.OTHER)
    status = parse.parse_status(
        {"AlarmHostStatus": {"HostStatus": {"temperature": True}, "ACPowerStatus": {"connect": "unknown"}}}
    )
    assert (status.temperature, status.mains) == (None, None)
    assert parse.parse_status({"AlarmHostStatus": {"HostStatus": {"temperature": 30}}}).temperature == 30.0
    assert parse.parse_status({"AlarmHostStatus": {"HostStatus": {"temperature": "hot"}}}).temperature is None
    assert parse.parse_zones({"ZoneList": [{"Zone": {"id": "one"}}, {"Zone": {"id": {}}}]}) == ()


async def test_each_part_on_its_own(serve: Serve, session: aiohttp.ClientSession) -> None:
    """A panel without status/host still gives the parts it answers, each its own request."""
    fake = panel_of(
        host=(404, ""),
        partitions=PARTITIONS,
        zones=ZONES,
        peripherals=PERIPHERALS,
        batteries=BATTERIES,
        links=LINKS,
    )
    alarm_panel = await panel(serve, session, fake)
    status = await alarm_panel.status()
    assert status == parse.parse_status(
        {"AlarmHostStatus": {**PARTITIONS, **ZONES, **PERIPHERALS, **BATTERIES, **LINKS}}
    )
    assert await alarm_panel.zones() == status.zones


async def test_a_panel_that_answers_nothing(serve: Serve, session: aiohttp.ClientSession) -> None:
    alarm_panel = await panel(serve, session, panel_of())
    status = await alarm_panel.status()
    assert (status.partitions, status.zones, status.peripherals, status.batteries, status.links) == (
        (),
        (),
        (),
        (),
        None,
    )


async def test_only_an_alarm_panel_has_one(serve: Serve) -> None:
    """A door station has no alarm panel; a panel shows it at level 3."""
    door = FakeIsapiDevice("door_station")
    server = await serve(door)
    async with aiohikvision.connect("127.0.0.1", door.username, door.password, port=server.port) as hik:
        assert hik.alarm_panel is None
    fake = panel_of(host=HOST)
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.alarm_panel is not None
        assert (await hik.alarm_panel.status()).mains is True
    assert COVERAGE[Domain.ALARM_PANEL] is Coverage.SERVICE


def without_capabilities(fake: FakeIsapiDevice) -> FakeIsapiDevice:
    """Return a fake device that sends no capabilities, so that its domains are unknown."""
    fake.overrides["/ISAPI/System/capabilities"] = (404, "")
    return fake


@pytest.mark.parametrize(
    "make",
    [
        lambda: FakeIsapiDevice("nvr"),
        lambda: FakeIsapiDevice("camera_g2"),
        lambda: FakeIsapiDevice("door_station"),
        indoor_station,
    ],
    ids=["recorder", "camera", "door station", "indoor station"],
)
async def test_no_alarm_panel_of_a_device_without_capabilities(
    serve: Serve, make: Callable[[], FakeIsapiDevice]
) -> None:
    """A recorder, a camera, a door or an indoor station that sends no capabilities has no alarm panel.

    Its domains are then unknown, which gave each of them one, as it did to many devices users
    posted on issues.
    """
    fake = without_capabilities(make())
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.device.capabilities.support(Domain.ALARM_PANEL) is Support.UNKNOWN
        assert (hik.alarm_panel, hik.device.alarm_panel, hik.device.alarm_panel_config) == (None, None, None)


@pytest.mark.parametrize(("model", "device_type"), [("DS-PWA64-L-WE", "PWA"), ("DS-PHA20-P", "PHA")])
async def test_an_alarm_panel_without_capabilities(serve: Serve, model: str, device_type: str) -> None:
    """A panel that sends no capabilities is one by its model and deviceType, as AX PRO users' panels say."""
    fake = without_capabilities(panel_of(host=HOST))
    fake.overrides["/ISAPI/System/deviceInfo"] = (
        200,
        PANEL_INFO.format(model=model, device_type=device_type),
    )
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.device.capabilities.support(Domain.ALARM_PANEL) is Support.UNKNOWN
        assert hik.alarm_panel is not None
        assert hik.device.alarm_panel_config is not None
        assert (await hik.alarm_panel.status()).mains is True


async def test_an_alarm_panel_whose_capabilities_leave_it_out(serve: Serve) -> None:
    """A panel whose capabilities leave the security control out is still one by its model and deviceType.

    No panel was seen leaving the flag out: who the device says it is wins over a missing flag.
    """
    fake = panel_of(host=HOST)
    fake.overrides["/ISAPI/System/capabilities"] = (
        200,
        '<DeviceCap xmlns="http://www.hikvision.com/ver20/XMLSchema"><SysCap>'
        "<isSupportDeviceInfo>true</isSupportDeviceInfo></SysCap></DeviceCap>",
    )
    fake.overrides["/ISAPI/System/deviceInfo"] = (
        200,
        PANEL_INFO.format(model="DS-PWA96-M-WE", device_type="PWA"),
    )
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.device.capabilities.support(Domain.ALARM_PANEL) is Support.ABSENT
        assert hik.alarm_panel is not None
        assert hik.device.alarm_panel_config is not None
        assert (await hik.alarm_panel.status()).mains is True


CODE = "246813"
"""A made-up operation code."""


def controls(fake: FakeIsapiDevice) -> list[tuple[str, str, str]]:
    """Return the control requests the fake panel was sent: method, path and body."""
    return [write for write in fake.writes if "/SecurityCP/control/" in write[1]]


def refusal(status: int, sub_status: str) -> Callable[[str, str], web.StreamResponse]:
    """Return a responder that refuses as a panel does, with a JSON ResponseStatus."""

    def respond(method: str, body: str) -> web.StreamResponse:
        del method, body
        return web.json_response({"statusCode": 4, "subStatusCode": sub_status}, status=status)

    return respond


async def test_arming_and_disarming(serve: Serve, session: aiohttp.ClientSession) -> None:
    """Each partition by its id or by the model, every partition with None; no code, no body."""
    fake = panel_of()
    alarm_panel = await panel(serve, session, fake)
    await alarm_panel.arm_away(1)
    await alarm_panel.arm_stay(Partition(2, None, Arming.DISARMED, alarm=False, enabled=True))
    await alarm_panel.disarm()
    await alarm_panel.clear_alarm(3)
    await alarm_panel.clear_alarm()
    assert controls(fake) == [
        ("PUT", "/ISAPI/SecurityCP/control/arm/1?ways=away&format=json", ""),
        ("PUT", "/ISAPI/SecurityCP/control/arm/2?ways=stay&format=json", ""),
        ("PUT", "/ISAPI/SecurityCP/control/disarm/0xffffffff?format=json", ""),
        ("PUT", "/ISAPI/SecurityCP/control/clearAlarm/3?format=json", ""),
        ("PUT", "/ISAPI/SecurityCP/control/clearAlarm/0xffffffff?format=json", ""),
    ]


async def test_a_code_goes_in_the_body(
    serve: Serve, session: aiohttp.ClientSession, caplog: pytest.LogCaptureFixture
) -> None:
    """The operation code is sent as JSON, and is never logged."""
    caplog.set_level(logging.DEBUG)
    fake = panel_of()
    alarm_panel = await panel(serve, session, fake)
    await alarm_panel.arm_away(code=CODE)
    await alarm_panel.arm_stay(1, code=CODE)
    await alarm_panel.disarm(1, code=CODE)
    body = json.dumps({"Operate": {"moduleOperateCode": CODE}})
    assert controls(fake) == [
        ("PUT", "/ISAPI/SecurityCP/control/arm/0xffffffff?ways=away&format=json", body),
        ("PUT", "/ISAPI/SecurityCP/control/arm/1?ways=stay&format=json", body),
        ("PUT", "/ISAPI/SecurityCP/control/disarm/1?format=json", body),
    ]
    assert {content_type for path, content_type, _ in fake.uploads if "/control/" in path} == {
        "application/json"
    }
    assert CODE not in caplog.text
    assert CODE not in scrub_text(body)


async def test_a_refused_write_raises_the_panels_fault(
    serve: Serve, session: aiohttp.ClientSession, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    fake = panel_of()
    fake.responders["/ISAPI/SecurityCP/control/disarm/1"] = refusal(400, "badParameters")
    fake.responders["/ISAPI/SecurityCP/control/arm/1"] = refusal(403, "lowPrivilege")
    fake.responders["/ISAPI/SecurityCP/control/bypass/7"] = refusal(400, "notSupport")
    alarm_panel = await panel(serve, session, fake)
    with pytest.raises(DeviceRejected) as refused:
        await alarm_panel.disarm(1, code=CODE)
    assert (refused.value.status, refused.value.sub_status) == (400, "badParameters")
    with pytest.raises(Forbidden):
        await alarm_panel.arm_away(1)
    with pytest.raises(Unsupported):
        await alarm_panel.bypass(7)
    assert CODE not in caplog.text


async def test_bypassing_a_zone(serve: Serve, session: aiohttp.ClientSession) -> None:
    """A zone by its id or by the model; its bypass ended at bypassRecover."""
    fake = panel_of()
    alarm_panel = await panel(serve, session, fake)
    (zone, *_) = parse.parse_zones(ZONES)
    await alarm_panel.bypass(0)
    await alarm_panel.bypass(zone)
    await alarm_panel.end_bypass(zone)
    assert controls(fake) == [
        ("PUT", "/ISAPI/SecurityCP/control/bypass/0?format=json", ""),
        ("PUT", "/ISAPI/SecurityCP/control/bypass/1?format=json", ""),
        ("PUT", "/ISAPI/SecurityCP/control/bypassRecover/1?format=json", ""),
    ]


async def test_ending_a_bypass_at_the_other_path(serve: Serve, session: aiohttp.ClientSession) -> None:
    """A panel that does not know bypassRecover is asked at Recoverbypass; other refusals raise."""
    fake = panel_of()
    fake.responders["/ISAPI/SecurityCP/control/bypassRecover/2"] = refusal(404, "notSupport")
    fake.responders["/ISAPI/SecurityCP/control/bypassRecover/3"] = refusal(400, "badParameters")
    alarm_panel = await panel(serve, session, fake)
    await alarm_panel.end_bypass(parse.parse_zones(ZONES)[1])  # zone 2
    assert controls(fake) == [
        ("PUT", "/ISAPI/SecurityCP/control/bypassRecover/2?format=json", ""),
        ("PUT", "/ISAPI/SecurityCP/control/Recoverbypass/2?format=json", ""),
    ]
    with pytest.raises(DeviceRejected):
        await alarm_panel.end_bypass(3)
    assert controls(fake)[-1][1] == "/ISAPI/SecurityCP/control/bypassRecover/3?format=json"


async def test_arming_at_level_3(serve: Serve) -> None:
    fake = panel_of(host=HOST)
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.alarm_panel is not None
        await hik.alarm_panel.arm_stay(1)
        await hik.alarm_panel.end_bypass(4)
    assert controls(fake) == [
        ("PUT", "/ISAPI/SecurityCP/control/arm/1?ways=stay&format=json", ""),
        ("PUT", "/ISAPI/SecurityCP/control/bypassRecover/4?format=json", ""),
    ]
