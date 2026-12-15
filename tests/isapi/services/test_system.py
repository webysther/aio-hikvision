"""How a device is kept: its clock, weekly restart, hardware switches, firmware, ports and language.

The answers are made up, with the fields a device may send, loose types and missing parts; but
those of the profile ``door_station`` (its time, time server, serial port and language), which
a DS-KD8003 gave.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, time, timedelta, timezone
from typing import TYPE_CHECKING

import aiohttp
import pytest
from aiohttp import web

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.models.maintenance import (
    AutoRestart,
    FirmwareUpdate,
    HardwareSwitch,
    Language,
    SerialPort,
    TimeServer,
    UpgradeProgress,
    UpgradeState,
)
from aiohikvision.parsers.maintenance import parse_auto_restart, parse_upgrade
from aiohikvision.services.system import System
from aiohikvision.services.write import VerifyMismatch
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]

TIME = "/ISAPI/System/time"
TIME_ZONE = f"{TIME}/timeZone"
SERVERS = f"{TIME}/ntpServers"
RESTART = "/ISAPI/System/autoMaintenance?format=json"
HARDWARE = "/ISAPI/System/Hardware"
DEFOG = f"{HARDWARE}/defog"
UPGRADE = "/ISAPI/System/onlineUpgrade"
LANGUAGE = "/ISAPI/System/DeviceLanguage"
OK = "<ResponseStatus><statusCode>1</statusCode><subStatusCode>ok</subStatusCode></ResponseStatus>"
CENTRAL_EUROPE = "CST-1:00:00DST01:00:00,M3.5.0/02:00:00,M10.5.0/02:00:00"
NOON = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


@pytest.fixture
async def session() -> AsyncIterator[aiohttp.ClientSession]:
    async with aiohttp.ClientSession() as client:
        yield client


async def system_of(serve: Serve, session: aiohttp.ClientSession, fake: FakeIsapiDevice) -> System:
    server = await serve(fake)
    return System(IsapiLink(session, Endpoint("127.0.0.1", server.port), fake.username, fake.password))


def keeps(document: str) -> Callable[[str, str], web.Response]:
    """Answer a path with a document, and 200 to a write it does not keep."""
    return lambda method, _: web.Response(
        text=document if method == "GET" else OK, content_type="application/xml"
    )


# ---------------------------------------------------------------- clock


async def test_the_clock_is_set_by_hand_in_the_offset_of_the_device(serve, session) -> None:
    fake = FakeIsapiDevice("door_station")
    system = await system_of(serve, session, fake)
    await system.set_clock(NOON)
    method, path, body = fake.writes[-1]
    assert (method, path) == ("PUT", TIME)
    assert "<timeMode>manual</timeMode>" in body
    assert "<localTime>2026-01-01T13:00:00+01:00</localTime>" in body
    assert f"<timeZone>{CENTRAL_EUROPE}</timeZone>" in body  # kept
    clock = await system.clock()
    assert clock is not None
    assert (clock.mode, clock.local_time) == ("manual", NOON)
    await system.follow_time_servers()
    assert "<timeMode>NTP</timeMode>" in fake.writes[-1][2]


@pytest.mark.parametrize("written", ["", "<localTime>2025-06-01T08:00:00</localTime>", "<localTime/>"])
async def test_the_clock_of_a_device_that_does_not_tell_its_offset(serve, session, written) -> None:
    fake = FakeIsapiDevice("nvr")
    fake.documents[TIME] = f"<Time><timeMode>NTP</timeMode>{written}</Time>"
    system = await system_of(serve, session, fake)
    await system.set_clock(NOON.astimezone(timezone(timedelta(hours=8))))
    assert fake.writes[-1][2] == (
        "<Time><timeMode>manual</timeMode><localTime>2026-01-01T20:00:00</localTime></Time>"
    )


async def test_a_clock_that_is_not_set(serve, session) -> None:
    fake = FakeIsapiDevice("nvr")
    system = await system_of(serve, session, fake)
    with pytest.raises(ValueError, match="time zone"):
        await system.set_clock(datetime(2026, 1, 1, 12, 0))  # noqa: DTZ001 - without one, on purpose
    with pytest.raises(Unsupported):
        await system.set_clock(NOON)
    fake.responders[TIME] = keeps("<Time><localTime>2026-01-01T12:00:00Z</localTime></Time>")
    with pytest.raises(Unsupported, match="timeMode"):
        await system.set_clock(NOON)
    fake.responders[TIME] = keeps("<Time><timeMode>NTP</timeMode></Time>")
    with pytest.raises(VerifyMismatch) as mode:
        await system.set_clock(NOON)
    assert mode.value.element == "timeMode"
    fake.responders[TIME] = keeps(
        "<Time><timeMode>manual</timeMode><localTime>2026-01-01T09:00:00Z</localTime></Time>"
    )
    with pytest.raises(VerifyMismatch) as local:
        await system.set_clock(NOON)
    assert local.value.element == "localTime"


async def test_the_time_zone(serve, session) -> None:
    fake = FakeIsapiDevice("door_station")
    system = await system_of(serve, session, fake)
    await system.set_time_zone("CST5:00:00")
    assert [(path, "<timeZone>CST5:00:00</timeZone>" in body) for _, path, body in fake.writes] == [
        (TIME_ZONE, True)
    ]
    # A device that answers the zone alone as plain text: in the whole document
    fake.documents[TIME_ZONE] = CENTRAL_EUROPE
    await system.set_time_zone("CST-9:00:00")
    assert fake.writes[-1][1] == TIME
    clock = await system.clock()
    assert clock is not None
    assert clock.time_zone == "CST-9:00:00"


async def test_the_time_server_of_a_door_station(serve, session) -> None:
    fake = FakeIsapiDevice("door_station")  # it was asked for the server, not for the list
    system = await system_of(serve, session, fake)
    assert await system.time_servers() == (TimeServer(1, "192.0.2.33", 123, 10080),)
    await system.set_time_server("ntp.example.org", interval_minutes=60)
    body = fake.writes[-1][2]
    assert fake.writes[-1][:2] == ("PUT", f"{SERVERS}/1")
    assert "<addressingFormatType>hostname</addressingFormatType><hostName>ntp.example.org</hostName>" in body
    assert "<portNo>123</portNo>" in body
    assert await system.time_servers() == (TimeServer(1, "ntp.example.org", 123, 60),)
    await system.set_time_server("192.0.2.34", port=124)
    assert await system.time_servers() == (TimeServer(1, "192.0.2.34", 124, 60),)
    await system.set_time_server("2001:db8::1")
    assert "<ipv6Address>2001:db8::1</ipv6Address>" in fake.writes[-1][2]


async def test_the_time_servers_of_a_list(serve, session) -> None:
    fake = FakeIsapiDevice("nvr")
    fake.documents[SERVERS] = (
        "<NTPServerList>"
        "<NTPServer><id>1</id><addressingFormatType>hostname</addressingFormatType>"
        "<hostName>ntp.example.org</hostName><ipAddress>192.0.2.1</ipAddress></NTPServer>"
        "<NTPServer><id>2</id><addressingFormatType>ipaddress</addressingFormatType>"
        "<ipAddress>0.0.0.0</ipAddress><ipv6Address>2001:db8::1</ipv6Address><portNo>soon</portNo></NTPServer>"
        "<NTPServer><id>3</id></NTPServer><NTPServer><hostName>no id</hostName></NTPServer>"
        "</NTPServerList>"
    )
    system = await system_of(serve, session, fake)
    assert await system.time_servers() == (
        TimeServer(1, "ntp.example.org"),
        TimeServer(2, "2001:db8::1"),
        TimeServer(3, None),
    )


async def test_a_time_server_that_is_not_set(serve, session) -> None:
    fake = FakeIsapiDevice("nvr")
    system = await system_of(serve, session, fake)
    assert await system.time_servers() == ()
    with pytest.raises(ValueError, match="nothing"):
        await system.set_time_server()
    with pytest.raises(Unsupported):
        await system.set_time_server("192.0.2.1")
    fake.documents[f"{SERVERS}/2"] = "<NTPServer><id>2</id></NTPServer>"
    with pytest.raises(Unsupported, match="addressingFormatType"):
        await system.set_time_server("192.0.2.1", server=2)
    with pytest.raises(Unsupported, match="portNo"):
        await system.set_time_server(port=123, server=2)
    assert fake.writes == []
    fake.responders[f"{SERVERS}/1"] = keeps(
        "<NTPServer><id>1</id><addressingFormatType>ipaddress</addressingFormatType>"
        "<ipAddress>192.0.2.1</ipAddress></NTPServer>"
    )
    with pytest.raises(VerifyMismatch):
        await system.set_time_server("192.0.2.2")


# ------------------------------------------------------- weekly restart


@pytest.mark.parametrize(
    ("written", "read", "changed"),
    [
        (
            {"enabled": False, "dayOfWeek": 1, "rebootTime": "03:00:00"},
            AutoRestart(enabled=False, weekday=1, at=time(3)),
            {"enabled": True, "dayOfWeek": 7, "rebootTime": "04:30:00"},
        ),
        (
            {"enabled": "false", "dayOfWeek": "2", "rebootTime": "2026-01-01T03:15+08:00"},
            AutoRestart(enabled=False, weekday=2, at=time(3, 15)),
            {"enabled": "true", "dayOfWeek": "7", "rebootTime": "2026-01-01T04:30+08:00"},
        ),
        (
            {"enabled": "true", "dayOfWeek": 9, "rebootTime": "", "other": 1},
            AutoRestart(enabled=True),
            {"enabled": "true", "dayOfWeek": 7, "rebootTime": "04:30:00", "other": 1},
        ),
    ],
)
async def test_the_weekly_restart(serve, session, written, read, changed) -> None:
    fake = FakeIsapiDevice("nvr")
    fake.documents[RESTART] = json.dumps({"AutoMaintenance": written})
    system = await system_of(serve, session, fake)
    assert await system.auto_restart() == read
    await system.set_auto_restart(enabled=True, weekday=7, at=time(4, 30))
    assert json.loads(fake.writes[-1][2]) == {"AutoMaintenance": changed}
    assert await system.auto_restart() == AutoRestart(enabled=True, weekday=7, at=time(4, 30))


async def test_only_what_is_asked_of_the_weekly_restart(serve, session) -> None:
    fake = FakeIsapiDevice("nvr")
    body = {"enabled": True, "dayOfWeek": 1, "rebootTime": "03:00"}
    fake.documents[RESTART] = json.dumps({"AutoMaintenance": body})
    system = await system_of(serve, session, fake)
    await system.set_auto_restart(enabled=False)
    assert json.loads(fake.writes[-1][2]) == {"AutoMaintenance": {**body, "enabled": False}}
    await system.set_auto_restart(at=time(5))
    assert json.loads(fake.writes[-1][2])["AutoMaintenance"]["rebootTime"] == "05:00"
    with pytest.raises(ValueError, match="nothing"):
        await system.set_auto_restart()
    with pytest.raises(ValueError, match="Monday"):
        await system.set_auto_restart(weekday=0)


async def test_a_device_without_a_weekly_restart(serve, session) -> None:
    fake = FakeIsapiDevice("nvr")
    system = await system_of(serve, session, fake)
    assert await system.auto_restart() is None
    with pytest.raises(Unsupported):
        await system.set_auto_restart(enabled=True)
    fake.documents[RESTART] = json.dumps({"Other": {}})
    with pytest.raises(Unsupported):
        await system.set_auto_restart(enabled=True)
    assert parse_auto_restart({"rebootTime": "99:99"}) == AutoRestart(enabled=False)


# ------------------------------------------------------------- hardware


async def test_the_switches_of_the_hardware(serve, session) -> None:
    fake = FakeIsapiDevice("camera_g2")
    fake.documents[HARDWARE] = (
        "<HardwareService><IrLightSwitch><mode>open</mode></IrLightSwitch><ABF><enabled>false</enabled></ABF>"
        "<LED><enabled>true</enabled></LED><Defog><enabled>TRUE</enabled></Defog>"
        "<Deicing><enabled/></Deicing><PtzPower><enabled>true</enabled></PtzPower></HardwareService>"
    )
    system = await system_of(serve, session, fake)
    assert await system.hardware() == {
        HardwareSwitch.INFRARED_LIGHT: True,
        HardwareSwitch.STATUS_LED: True,
        HardwareSwitch.AUTO_BACK_FOCUS: False,
        HardwareSwitch.DEFOG: True,
    }
    await system.switch_hardware(HardwareSwitch.INFRARED_LIGHT, on=False)
    await system.switch_hardware(HardwareSwitch.STATUS_LED, on=False)
    await system.switch_hardware(HardwareSwitch.DEFOG, on=False)
    await system.switch_hardware(HardwareSwitch.AUTO_BACK_FOCUS, on=True)
    assert "<PtzPower><enabled>true</enabled></PtzPower>" in fake.writes[-1][2]
    assert await system.hardware() == {
        HardwareSwitch.INFRARED_LIGHT: False,
        HardwareSwitch.STATUS_LED: False,
        HardwareSwitch.AUTO_BACK_FOCUS: True,
        HardwareSwitch.DEFOG: False,
    }
    await system.switch_hardware(HardwareSwitch.INFRARED_LIGHT, on=True)
    assert "<mode>open</mode>" in fake.writes[-1][2]
    with pytest.raises(Unsupported):
        await system.switch_hardware(HardwareSwitch.MANUAL_DEICING, on=True)


async def test_the_defogging_on_its_own(serve, session) -> None:
    fake = FakeIsapiDevice("camera_g2")
    system = await system_of(serve, session, fake)
    assert await system.hardware() == {}
    with pytest.raises(Unsupported):
        await system.switch_hardware(HardwareSwitch.DEFOG, on=True)
    fake = FakeIsapiDevice("camera_g2")
    fake.documents[DEFOG] = "<Defog><enabled>false</enabled></Defog>"
    system = await system_of(serve, session, fake)
    assert await system.hardware() == {HardwareSwitch.DEFOG: False}
    await system.switch_hardware(HardwareSwitch.DEFOG, on=True)
    assert fake.writes == [("PUT", DEFOG, "<Defog><enabled>true</enabled></Defog>")]
    fake.documents[DEFOG] = "<Defog/>"
    assert await system.hardware() == {}


# ------------------------------------------------------------- firmware


@pytest.mark.parametrize(
    ("version", "server", "found"),
    [
        (
            "<newVersionAvailable>true</newVersionAvailable><newVersion>V5.8.1</newVersion>"
            "<changeLog>Fixes.</changeLog>",
            "<connectStatus>true</connectStatus>",
            FirmwareUpdate(available=True, version="V5.8.1", notes="Fixes.", server_reached=True),
        ),
        (
            "<newVersionAvailable>false</newVersionAvailable><newVersion>V5.7.0</newVersion>",
            "<connectStatus>false</connectStatus>",
            FirmwareUpdate(available=False, server_reached=False),
        ),
        ("<newVersion>V5.8.1</newVersion>", None, FirmwareUpdate(available=True, version="V5.8.1")),
        ("", "", FirmwareUpdate(available=False)),
        (None, "<connectStatus>true</connectStatus>", None),
    ],
)
async def test_the_firmware_offered(serve, session, version, server, found) -> None:
    fake = FakeIsapiDevice("nvr")
    if version is not None:
        fake.documents[f"{UPGRADE}/version"] = f"<OnlineUpgradeVersion>{version}</OnlineUpgradeVersion>"
    if server is not None:
        fake.documents[f"{UPGRADE}/server"] = f"<OnlineUpgradeServer>{server}</OnlineUpgradeServer>"
    system = await system_of(serve, session, fake)
    assert await system.firmware_update() == found
    assert fake.writes == []


async def test_the_progress_of_an_upgrade(serve, session) -> None:
    fake = FakeIsapiDevice("nvr")
    fake.documents["/ISAPI/System/upgradeStatus"] = (
        "<upgradeStatus><upgrading>true</upgrading><percent>40</percent></upgradeStatus>"
    )
    system = await system_of(serve, session, fake)
    assert await system.upgrade_progress() == UpgradeProgress(UpgradeState.UPGRADING, 40)
    absent = await system_of(serve, session, FakeIsapiDevice("nvr"))
    assert await absent.upgrade_progress() is None


def test_how_an_upgrade_ended() -> None:
    idle = parse("<upgradeStatus><upgrading>false</upgrading><percent>0</percent></upgradeStatus>")

    def online(status: str) -> UpgradeProgress | None:
        return parse_upgrade(
            idle, parse(f"<OnlineUpgradeStatus><status>{status}</status></OnlineUpgradeStatus>")
        )

    assert online("notUpgrade") == UpgradeProgress(UpgradeState.IDLE)
    assert online("successful") == UpgradeProgress(UpgradeState.SUCCEEDED)
    assert online("writeFlashError") == UpgradeProgress(UpgradeState.WRITE_FAILED)
    assert online("melted") == UpgradeProgress(UpgradeState.OTHER)
    assert online("") == UpgradeProgress(UpgradeState.IDLE)
    assert parse_upgrade(idle, None) == UpgradeProgress(UpgradeState.IDLE)


# ------------------------------------------------- serial ports, language


async def test_the_serial_ports(serve, session) -> None:
    door = await system_of(serve, session, FakeIsapiDevice("door_station"))
    assert await door.serial_ports() == (SerialPort(1, mode="disabled"),)
    fake = FakeIsapiDevice("nvr")
    system = await system_of(serve, session, fake)
    assert await system.serial_ports() == ()
    fake.documents["/ISAPI/System/Serial/ports"] = (
        "<SerialPortList><SerialPort><id>2</id><enabled>true</enabled><serialPortType>RS485</serialPortType>"
        "<duplexMode>half</duplexMode><baudRate>9600</baudRate><dataBits>8</dataBits>"
        "<parityType>none</parityType><stopBits>1</stopBits><flowCtrl>none</flowCtrl>"
        "<rs485WorkMode>Led</rs485WorkMode></SerialPort><SerialPort><workMode>console</workMode></SerialPort>"
        "</SerialPortList>"
    )
    fresh = await system_of(serve, session, fake)
    assert await fresh.serial_ports() == (
        SerialPort(
            2,
            enabled=True,
            kind="RS485",
            mode="Led",
            baud_rate=9600,
            data_bits=8,
            parity="none",
            stop_bits="1",
            duplex="half",
            flow_control="none",
        ),
    )


async def test_the_language_of_a_door_station(serve, session) -> None:
    fake = FakeIsapiDevice("door_station")
    system = await system_of(serve, session, fake)
    language = await system.language()
    assert language is not None
    assert (language.current, language.restarts, language.changes_firmware) == ("Italian", False, False)
    assert "BrazilianPortuguese" in language.options
    await system.set_language("German")
    assert fake.writes[-1][1] == LANGUAGE
    assert "<language>German</language>" in fake.writes[-1][2]
    with pytest.raises(Unsupported, match="Klingon"):
        await system.set_language("Klingon")


async def test_a_language_that_is_not_changed(serve, session) -> None:
    fake = FakeIsapiDevice("nvr")
    absent = await system_of(serve, session, fake)
    assert await absent.language() is None
    with pytest.raises(Unsupported):
        await absent.set_language("English")
    fake = FakeIsapiDevice("nvr")
    fake.documents[LANGUAGE] = "<DeviceLanguage><language>English</language></DeviceLanguage>"
    system = await system_of(serve, session, fake)
    assert await system.language() == Language("English")
    await system.set_language("French")  # it does not say what it offers: it is asked
    fake.documents[f"{LANGUAGE}/capabilities"] = (
        '<DeviceLanguage><language opt="English,French"/>'
        "<upgradeFirmWareEnabled>true</upgradeFirmWareEnabled></DeviceLanguage>"
    )
    fresh = await system_of(serve, session, fake)
    with pytest.raises(Unsupported, match="firmware"):
        await fresh.set_language("English")
    assert len(fake.writes) == 1
