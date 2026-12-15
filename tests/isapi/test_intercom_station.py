"""A station of a building's intercom: its number, links, buttons, phone book and lifts.

The answers are a DS-KD8003's (V3.7.3); what it does not have (its voice, the links of a sub
station) follows the documented fields, with made-up values.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, time
from typing import TYPE_CHECKING, Any

import aiohttp
import pytest
from aiohttp import web

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.models.intercom import (
    CallButton,
    CallCamera,
    CloudCalls,
    FieldLimits,
    IntercomProtocol,
    LiftControl,
    LinkedStation,
    Nametag,
    PhoneEntry,
    PrivateSip,
    StationKind,
    StationLinks,
    StationNumber,
    Voice,
)
from aiohikvision.models.plans import (
    ButtonPlanMode,
    ButtonPress,
    HolidayPlan,
    Period,
    PlanLimits,
    PlanTemplate,
    weekly,
)
from aiohikvision.parsers import intercom as parse
from aiohikvision.parsers import plans as parse_plans
from aiohikvision.services.intercom import Intercom, IntercomSetting
from aiohikvision.services.write import VerifyMismatch
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

BASE = "/ISAPI/VideoIntercom/"
LINKS = f"{BASE}relatedDeviceAddress"
PRIVATE_SIP = f"{BASE}deviceCommunication?format=json"
NAMETAGS = f"{BASE}SubModules/1/CallCfg?format=json"
LIFT = f"{BASE}Elevators/1/ControlCfg?format=json"
VOICE = f"{BASE}Configurations/voice?format=json"
SEARCH = f"{BASE}PhoneNumberRecords/phoneSearch"
OK = {"statusCode": 1, "statusString": "OK", "subStatusCode": "ok"}


@pytest.fixture
async def door(
    serve: Callable[[FakeIsapiDevice], Awaitable[TestServer]],
) -> AsyncIterator[tuple[Intercom, FakeIsapiDevice]]:
    """Yield the intercom of a door station and the fake behind it."""
    fake = FakeIsapiDevice("door_station")
    server = await serve(fake)
    async with aiohttp.ClientSession() as session:
        link = IsapiLink(session, Endpoint("127.0.0.1", server.port), fake.username, fake.password)
        yield Intercom(link), fake


def ignore_writes(fake: FakeIsapiDevice, path: str, *, then: str | None = None) -> None:
    """Have a device answer OK to a write and keep what it had, or ``then``."""
    held = [fake._index[path][1]]  # the fixture

    def answer(method: str, _body: str) -> web.Response:
        if method == "GET":
            return web.Response(text=held[0], content_type="application/xml")
        held[0] = held[0] if then is None else then
        return web.json_response(OK)

    fake.responders[path.partition("?")[0]] = answer


def sent(fake: FakeIsapiDevice) -> Any:
    """Return the last JSON document sent."""
    return json.loads(fake.writes[-1][2])


# ---------------------------------------------------------------- what a field takes


async def test_every_setting_says_what_it_takes(door: tuple[Intercom, FakeIsapiDevice]) -> None:
    """The ranges and options of XML and JSON documents read one way; None without a document."""
    intercom, _ = door
    button = await intercom.read_limits(IntercomSetting.BUTTON, 1)
    assert button is not None
    assert button["callNumber"] == FieldLimits(1, 9999)
    assert button["callMethod"] == FieldLimits(options=("callNumber", "manageCenter"))
    communication = await intercom.read_limits(IntercomSetting.PRIVATE_SIP)
    assert communication is not None
    assert communication["ServerAddressList"] == FieldLimits(maximum=2)
    assert communication["ServerAddressList/unitType"].options == ("manage", "sip")
    number = await intercom.read_limits(IntercomSetting.STATION_NUMBER)
    assert number is not None
    assert number["floorNumber"] == FieldLimits(-10, 10)
    absent = {"INTERCOM_PASSWORD", "REMOTE_DOOR", "RINGS", "VOICE"}  # what this door station lacks
    for setting in IntercomSetting:
        limits = await intercom.read_limits(setting, 1 if "{number}" in setting else None)
        assert (limits is None) is (setting.name in absent), setting


def test_the_number_of_a_setting() -> None:
    """The one of a button, a module or a lift, and of nothing else."""
    assert IntercomSetting.NAMETAGS.path(2) == f"{BASE}SubModules/2/CallCfg/capabilities?format=json"
    with pytest.raises(ValueError, match="by its number"):
        IntercomSetting.BUTTON.path()
    with pytest.raises(ValueError, match="without a number"):
        IntercomSetting.BUTTONS.path(1)


def test_limits_of_odd_documents() -> None:
    """A flag among the options, nested fields; nothing from what is no document."""
    assert parse.parse_limits('{"Cap": {"on": {"@opt": [true, false]}, "name": "x"}}') == {
        "on": FieldLimits(options=("true", "false"))
    }
    assert parse.parse_limits("<A><B><C min='1' max='2'/></B></A>") == {"B/C": FieldLimits(1, 2)}
    for odd in ("", "<A>", "[1]", "nothing"):
        assert parse.parse_limits(odd) == {}


# ---------------------------------------------------------------- the station


async def test_the_number_of_a_station(door: tuple[Intercom, FakeIsapiDevice]) -> None:
    """Where it sits in the building, changed and read back."""
    station, fake = door[0].station, door[1]
    assert await station.number() == StationNumber(
        StationKind.DOOR_STATION, period=1, building=1, unit=1, floor=1, index=0
    )
    await station.set_number(building=2, floor=-1)
    number = await station.number()
    assert number is not None
    assert (number.building, number.unit, number.floor) == (2, 1, -1)
    assert "<industryType>builidings</industryType>" in fake.writes[-1][2]  # the rest as it was


async def test_what_a_number_cannot_be(door: tuple[Intercom, FakeIsapiDevice]) -> None:
    """Nothing to change, a floor 0, an element it lacks: nothing is sent."""
    station, fake = door[0].station, door[1]
    with pytest.raises(ValueError, match="nothing to change"):
        await station.set_number()
    with pytest.raises(ValueError, match="no floor 0"):
        await station.set_number(floor=0)
    with pytest.raises(Unsupported, match="roomNumber"):
        await station.set_number(room=3)
    with pytest.raises(Unsupported, match="roomNumber"):
        await station.set_number(room=3, index=1, restart=True)
    assert fake.writes == []


async def test_becoming_a_sub_station_restarts_it(door: tuple[Intercom, FakeIsapiDevice]) -> None:
    """Only when asked for, and it is not read back: it restarts."""
    station, fake = door[0].station, door[1]
    with pytest.raises(ValueError, match="restart=True"):
        await station.set_number(index=1)
    assert fake.writes == []
    await station.set_number(index=1, restart=True)
    assert fake.requests[-1][0] == "PUT"
    await station.set_number(index=2)  # from a sub station to another: no restart
    assert fake.requests[-1][0] == "GET"


async def test_the_links_of_a_station(door: tuple[Intercom, FakeIsapiDevice]) -> None:
    """Those set only; an address, v4 or v6, and the port of the center are written where they go."""
    station, fake = door[0].station, door[1]
    offered = (LinkedStation.MASTER_STATION, LinkedStation.SIP_SERVER, LinkedStation.CENTER)
    assert await station.links() == StationLinks({}, offered)
    await station.set_link(LinkedStation.MASTER_STATION, "192.0.2.20")
    await station.set_link(LinkedStation.CENTER, "2001:db8::1", port=8000)
    links = await station.links()
    assert links is not None
    assert links.center_port == 8000
    assert links.addresses == {
        LinkedStation.MASTER_STATION: "192.0.2.20",
        LinkedStation.CENTER: "2001:db8::1",
    }
    assert "192.0.2.20" not in repr(links)
    await station.set_link(LinkedStation.MASTER_STATION, None)
    links = await station.links()
    assert links is not None
    assert list(links.addresses) == [LinkedStation.CENTER]
    writes = len(fake.writes)
    with pytest.raises(Unsupported):  # this one takes no host name
        await station.set_link(LinkedStation.CENTER, "center.example")
    for address, port, why in (
        ("not a host", None, "host name"),
        ("192.0.2.1", 0, "a port"),
        ("192.0.2.1", 80, "only the management center"),
    ):
        with pytest.raises(ValueError, match=why):
            await station.set_link(LinkedStation.SIP_SERVER, address, port=port)
    assert len(fake.writes) == writes


def test_a_link_by_its_host_name() -> None:
    """A station may name a device instead of giving its address."""
    document = parse.parse_xml(
        "<RelatedDeviceAddress><MainOutdoorAddress><addressingFormatType>hostname</addressingFormatType>"
        "<hostName>door.example</hostName></MainOutdoorAddress></RelatedDeviceAddress>"
    )
    links = parse.parse_links(document)
    assert links is not None
    assert links.addresses == {LinkedStation.MAIN_DOOR_STATION: "door.example"}
    assert parse.address_fields("door.example") == {
        "addressingFormatType": "hostname",
        "hostName": "door.example",
    }


async def test_the_private_sip(door: tuple[Intercom, FakeIsapiDevice]) -> None:
    """How it registers with the others; its password is sent, never read, never shown."""
    station, fake = door[0].station, door[1]
    offered = (LinkedStation.MASTER_STATION, LinkedStation.SIP_SERVER)
    assert await station.private_sip() == PrivateSip("10010100000", 5060, {}, offered, has_password=True)
    changed = await station.set_private_sip(
        addresses={LinkedStation.SIP_SERVER: "192.0.2.5"}, port=5062, password="made-up-1"
    )
    assert changed.addresses == {LinkedStation.SIP_SERVER: "192.0.2.5"}
    assert changed.port == 5062
    assert sent(fake)["DeviceCommunication"]["regPassword"] == "made-up-1"
    await station.set_private_sip(addresses={LinkedStation.SIP_SERVER: None})
    kept = await station.private_sip()
    assert kept is not None
    assert (kept.addresses, kept.port) == ({}, 5062)
    assert fake.writes[-1][0] == "PUT"


async def test_what_the_private_sip_refuses(door: tuple[Intercom, FakeIsapiDevice]) -> None:
    """What no station takes is not sent; what it does not keep is said."""
    station, fake = door[0].station, door[1]
    with pytest.raises(ValueError, match="nothing to change"):
        await station.set_private_sip()
    with pytest.raises(ValueError, match="8 to 16"):
        await station.set_private_sip(password="short")
    with pytest.raises(Unsupported, match="registers with no indoor_station"):
        await station.set_private_sip(addresses={LinkedStation.INDOOR_STATION: "192.0.2.7"})
    assert fake.writes == []
    ignore_writes(fake, PRIVATE_SIP)
    with pytest.raises(VerifyMismatch):
        await station.set_private_sip(port=5070)
    fake.responders.clear()
    fake.documents[PRIVATE_SIP] = "{}"
    assert await station.private_sip() is None
    with pytest.raises(Unsupported, match="has no DeviceCommunication"):
        await station.set_private_sip(port=5070)


async def test_how_a_station_works(door: tuple[Intercom, FakeIsapiDevice]) -> None:
    """Its locks, its mode, its protocol and the rest, read then changed."""
    station, fake = door[0].station, door[1]
    assert await station.locks() == {1: True}
    assert await station.work_mode() == "intercomMode"
    assert await station.protocol() is IntercomProtocol.PRIVATE
    assert await station.security_version() == 1
    assert await station.auto_sync() is True
    assert await station.cloud_calls() is CloudCalls.DEFAULT
    await station.set_work_mode("accessControlMode")
    await station.set_protocol(IntercomProtocol.SIP)
    await station.set_security_version(2)
    await station.set_auto_sync(enabled=False)
    fake.documents[f"{BASE}callCfg?format=json"] = '{"callCfg": {"callEZVIZType": 0}}'
    await station.set_cloud_calls(CloudCalls.PERSONAL)
    assert await station.work_mode() == "accessControlMode"
    assert await station.protocol() is IntercomProtocol.SIP
    assert await station.security_version() == 2
    assert await station.auto_sync() is False
    assert await station.cloud_calls() is CloudCalls.PERSONAL
    await station.show_camera(CallCamera.ADDED)
    assert sent(fake) == {"StreamSwitch": {"operation": "added"}}


async def test_the_voice_of_a_station(door: tuple[Intercom, FakeIsapiDevice]) -> None:
    """None on one without it; changed one part at a time."""
    station, fake = door[0].station, door[1]
    assert await station.voice() is None
    fake.documents[VOICE] = '{"Voice": {"enableSpeechRecognition": false, "enableVoiceBroadcast": true}}'
    station.link.unsupported.clear()
    assert await station.voice() == Voice(recognition=False, announcements=True)
    await station.set_voice(recognition=True)
    assert await station.voice() == Voice(recognition=True, announcements=True)
    with pytest.raises(ValueError, match="nothing to change"):
        await station.set_voice()


async def test_the_commands_of_a_station(door: tuple[Intercom, FakeIsapiDevice]) -> None:
    """Its password checked, a ring sound removed: one, or all."""
    station, fake = door[0].station, door[1]
    await station.check_password("a<b")
    assert "<password>a&lt;b</password>" in fake.writes[-1][2]
    for path in ("ring", "ring/ringID/3"):
        fake.overrides[BASE + path] = (200, "<ResponseStatus><statusCode>1</statusCode></ResponseStatus>")
    await station.remove_ring(3)
    await station.remove_ring()
    assert [path for method, path in fake.requests if method == "DELETE"] == [
        f"{BASE}ring/ringID/3",
        f"{BASE}ring",
    ]


async def test_a_device_without_any_of_it(
    serve: Callable[[FakeIsapiDevice], Awaitable[TestServer]],
) -> None:
    """Every read of a camera says None, or nothing."""
    fake = FakeIsapiDevice("camera_g3")
    server = await serve(fake)
    async with aiohttp.ClientSession() as session:
        link = IsapiLink(session, Endpoint("127.0.0.1", server.port), fake.username, fake.password)
        intercom = Intercom(link)
        station, buttons = intercom.station, intercom.buttons
        for read in (
            station.number,
            station.links,
            station.private_sip,
            station.locks,
            station.work_mode,
            station.protocol,
            station.security_version,
            station.auto_sync,
            station.cloud_calls,
            station.voice,
            intercom.lifts.control,
        ):
            assert await read() is None
        assert await buttons.all() == ()
        assert await buttons.on_screen() == ()
        assert await buttons.read(1) is None
        assert await buttons.nametags(1) is None
        assert await buttons.holiday_plans() == {}
        with pytest.raises(Unsupported):
            await intercom.phone_book.entries()


# ---------------------------------------------------------------- call buttons


async def test_the_buttons_of_a_door_station(door: tuple[Intercom, FakeIsapiDevice]) -> None:
    """Its own, and the ten its touch screen draws."""
    buttons, fake = door[0].buttons, door[1]
    assert await buttons.all() == (
        CallButton(1, ButtonPlanMode.CALL_NUMBER, number=1, calls_center=False, template=0),
    )
    assert await buttons.read(21) == CallButton(21, sub_module=1)
    assert [button.id for button in await buttons.on_screen()] == list(range(21, 31))
    # A door station that ignores the query lists its own
    fake.documents[f"{BASE}keyCfg?type=virtualKey"] = fake._index[f"{BASE}keyCfg"][1]
    assert await buttons.on_screen() == ()


async def test_a_button_of_the_screen_gets_a_room_and_a_text(
    door: tuple[Intercom, FakeIsapiDevice],
) -> None:
    """What is not asked stays as it was; a text is hidden from the logs."""
    buttons, fake = door[0].buttons, door[1]
    changed = await buttons.change(21, number=12, label="Flat 12 & 13")
    assert changed == CallButton(21, number=12, label="Flat 12 & 13", sub_module=1)
    assert "Flat" not in repr(changed)
    assert "<module>sub</module>" in fake.writes[-1][2]
    assert await buttons.change(21, number=0, label="") == CallButton(21, sub_module=1)


async def test_the_button_of_the_door_station_changes(door: tuple[Intercom, FakeIsapiDevice]) -> None:
    """A field it leaves out while it is not set is added."""
    buttons, fake = door[0].buttons, door[1]
    changed = await buttons.change(
        1, label="Ring", mode=ButtonPlanMode.CALL_CENTER, calls_center=True, template=2
    )
    assert changed == CallButton(1, ButtonPlanMode.CALL_CENTER, 1, "Ring", calls_center=True, template=2)
    assert "<templateNo>2</templateNo><customInfo>Ring</customInfo>" in fake.writes[-1][2]


async def test_what_a_button_refuses(door: tuple[Intercom, FakeIsapiDevice]) -> None:
    """Nothing is sent for what it cannot be; what it does not keep is said."""
    buttons, fake = door[0].buttons, door[1]
    with pytest.raises(ValueError, match="nothing to change"):
        await buttons.change(1)
    with pytest.raises(ValueError, match="at most 32"):
        await buttons.change(1, label="x" * 33)
    with pytest.raises(ValueError, match="only in a plan"):
        await buttons.change(1, mode=ButtonPlanMode.OPEN_DOOR)
    fake.documents[f"{BASE}keyCfg/5"] = "<KeyCfg></KeyCfg>"
    with pytest.raises(Unsupported, match="is no button"):
        await buttons.change(5, number=3)
    assert fake.writes == []
    ignore_writes(fake, f"{BASE}keyCfg/1")
    with pytest.raises(VerifyMismatch, match="button 1"):
        await buttons.change(1, number=3)


async def test_the_nametags_of_a_module(door: tuple[Intercom, FakeIsapiDevice]) -> None:
    """The room of each button; those not asked stay."""
    buttons, fake = door[0].buttons, door[1]
    assert await buttons.nametags(1) == tuple(Nametag(button) for button in range(1, 7))
    changed = await buttons.set_nametags(1, {2: 102, 3: None})
    assert changed[:3] == (Nametag(1), Nametag(2, 102), Nametag(3))
    writes = len(fake.writes)
    with pytest.raises(ValueError, match="nothing to change"):
        await buttons.set_nametags(1, {})
    with pytest.raises(Unsupported, match="no button 9"):
        await buttons.set_nametags(1, {9: 1})
    assert len(fake.writes) == writes
    ignore_writes(fake, NAMETAGS)
    with pytest.raises(VerifyMismatch, match="sub module 1"):
        await buttons.set_nametags(1, {1: 5})


async def test_the_week_of_the_buttons(door: tuple[Intercom, FakeIsapiDevice]) -> None:
    """Call by day, the center in the evening, the door by a long press: written and read back."""
    plans, fake = door[0].buttons.plans, door[1]
    assert await plans.limits() == PlanLimits(
        4,
        64,
        4,
        4,
        5,
        (ButtonPlanMode.CALL_CENTER, ButtonPlanMode.CALL_NUMBER, ButtonPlanMode.OPEN_DOOR),
    )
    periods = (
        *weekly(time(8), time(18), ButtonPlanMode.CALL_NUMBER),
        *weekly(time(18), time(20), ButtonPlanMode.CALL_CENTER),
        *weekly(time(20), time(22), ButtonPlanMode.OPEN_DOOR, press=ButtonPress.LONG),
    )
    plan = await plans.set_week_plan(1, periods)
    assert fake.writes[-1][1] == f"{BASE}keyCfg/weekPlan/1?format=json"
    entries = sent(fake)["KeyCfgWeekPlan"]["WeekPlanCfg"]
    assert entries[0] == {
        "id": 1,
        "enable": True,
        "week": "Monday",
        "TimeSegment": {"beginTime": "08:00:00", "endTime": "18:00:00"},
        "callMethod": "callNumber",
        "keyPress": "short",
    }
    assert {key: entries[2][key] for key in ("callMethod", "customFunctionType", "keyPress")} == {
        "callMethod": "callNumber",
        "customFunctionType": "openLock",
        "keyPress": "long",
    }
    assert [(period.mode, period.press) for period in plan.periods[:3]] == [
        (ButtonPlanMode.CALL_NUMBER, ButtonPress.SHORT),
        (ButtonPlanMode.CALL_CENTER, ButtonPress.SHORT),
        (ButtonPlanMode.OPEN_DOOR, ButtonPress.LONG),
    ]
    assert await plans.set_template(1, name="Week", week_plan=1, enabled=True) == PlanTemplate(
        enabled=True, name="Week", week_plan=1, holiday_groups=(1,)
    )
    with pytest.raises(ValueError, match="at most 5 periods"):
        await plans.set_week_plan(
            1,
            [
                period
                for hour in range(6)
                for period in weekly(time(hour), time(hour, 30), ButtonPlanMode.CALL_NUMBER)
            ],
        )


async def test_a_press_a_door_station_does_not_give_back(door: tuple[Intercom, FakeIsapiDevice]) -> None:
    """A DS-KD8003 drops how the button is pressed: fine for a short press, not for a long one."""
    plans, fake = door[0].buttons.plans, door[1]
    held = ['{"KeyCfgWeekPlan": {"enable": false, "WeekPlanCfg": []}}']

    def answer(method: str, body: str) -> web.Response:
        if method == "GET":
            return web.Response(text=held[0], content_type="application/json")
        document = json.loads(body)
        for entry in document["KeyCfgWeekPlan"]["WeekPlanCfg"]:
            entry.pop("keyPress")
        held[0] = json.dumps(document)
        return web.json_response(OK)

    fake.responders[f"{BASE}keyCfg/weekPlan/4"] = answer
    call = weekly(time(8), time(18), ButtonPlanMode.CALL_NUMBER)
    plan = await plans.set_week_plan(4, call)
    assert {period.press for period in plan.periods} == {None}  # it does not say
    with pytest.raises(VerifyMismatch, match="did not stick"):
        await plans.set_week_plan(
            4, weekly(time(8), time(18), ButtonPlanMode.OPEN_DOOR, press=ButtonPress.LONG)
        )


def test_only_a_button_is_pressed() -> None:
    """A door's plan takes no press."""
    period = Period(time(8), time(9), ButtonPlanMode.CALL_NUMBER, press=ButtonPress.LONG)
    with pytest.raises(ValueError, match="only a period of call buttons"):
        parse_plans.check_periods([period], parse_plans.DOORS, week=False)


async def test_the_holidays_of_the_buttons(door: tuple[Intercom, FakeIsapiDevice]) -> None:
    """Those in use at once, by their number; all removed in one request."""
    buttons, fake = door[0].buttons, door[1]
    path = f"{BASE}keyCfg/holidayPlan?format=json"
    assert await buttons.holiday_plans() == {}
    plan = {"enable": True, "beginDate": "2026-12-24", "endDate": "2026-12-26", "HolidayPlanCfg": []}
    fake.documents[path] = json.dumps({"KeyCfgHolidayPlanList": [plan, {**plan, "id": 5}]})
    expected = HolidayPlan(enabled=True, begin=date(2026, 12, 24), end=date(2026, 12, 26))
    assert await buttons.holiday_plans() == {1: expected, 5: expected}
    with pytest.raises(VerifyMismatch, match="kept holiday plans"):
        await buttons.clear_holiday_plans()
    assert sent(fake) == {"ClearKeyCfg": {"ClearFlags": {"keyCfgHolidayPlan": True}}}
    fake.documents[path] = '{"KeyCfgHolidayPlanList": []}'
    await buttons.clear_holiday_plans()
    cleared = {"enable": False, "beginDate": "0000-00-00", "endDate": "0000-00-00", "HolidayPlanCfg": []}
    fake.documents[f"{BASE}keyCfg/holidayPlan/1?format=json"] = json.dumps({"KeyCfgHolidayPlan": cleared})
    assert await buttons.plans.holiday_plan(1) == HolidayPlan(enabled=False)  # as a DS-KD8003 leaves it


# ---------------------------------------------------------------- phone book


@dataclass
class Phones:
    """The phone book of a door station, a page of ``page`` entries at a time."""

    records: dict[str, dict[str, Any]] = field(default_factory=dict)
    page: int = 30
    ignores: bool = False

    def attach(self, fake: FakeIsapiDevice) -> None:
        fake.responders[SEARCH] = self._search
        fake.responders[f"{BASE}PhoneNumberRecords"] = lambda _method, body: self._write("7", body)
        for number in ("1", "7"):
            fake.responders[f"{BASE}PhoneNumberRecords/{number}"] = self._at(number)

    def _at(self, number: str) -> Callable[[str, str], web.Response]:
        return lambda method, body: self._write(number, "" if method == "DELETE" else body)

    def _write(self, number: str, body: str) -> web.Response:
        if not self.ignores:
            self.records.pop(number, None)
            if body:
                record = json.loads(body)["PhoneNumberRecord"]
                numbers = record.pop("PhoneNumbers")
                self.records[number] = {"id": int(number), **record, "phoneNumbers": numbers}
        return web.json_response(OK)

    def _search(self, _method: str, body: str) -> web.Response:
        asked = json.loads(body)["PhoneSearchDescription"]
        rooms, start = asked["RoomNoList"], asked["searchResultPosition"]
        found = [record for record in self.records.values() if not rooms or record["roomNo"] in rooms]
        return web.json_response(
            {
                "PhoneSearchResult": {
                    "totalMatches": len(found),
                    "PhoneNumberRecords": found[start : start + self.page],
                }
            }
        )


def record(number: int, room: str) -> dict[str, Any]:
    """An entry as a DS-KD8003 returns it."""
    place = {"periodNumber": 1, "buildingNumber": 1, "unitNumber": 1}
    return {"id": number, **place, "roomNo": room, "phoneNumbers": [{"phoneNumber": "1000"}]}


async def test_the_phone_book(door: tuple[Intercom, FakeIsapiDevice]) -> None:
    """Read a page at a time, all of it or some rooms; its numbers stay out of the logs."""
    book, phones = door[0].phone_book, Phones({"1": record(1, "1"), "2": record(2, "2")}, page=1)
    phones.attach(door[1])
    entries = await book.entries()
    assert entries[0] == PhoneEntry("1", "1", ("1000",), 1, 1, 1)
    assert [entry.room for entry in entries] == ["1", "2"]
    assert [entry.id for entry in await book.entries([2])] == ["2"]
    assert "1000" not in repr(entries)


async def test_the_phone_book_changes(door: tuple[Intercom, FakeIsapiDevice]) -> None:
    """An entry added, changed and removed, each read back."""
    book, phones = door[0].phone_book, Phones()
    phones.attach(door[1])
    added = await book.add(3, ["1001", "1002"], building=2)
    assert added == PhoneEntry("7", "3", ("1001", "1002"), building=2)
    changed = await book.change(added, ["1003"])
    assert changed == PhoneEntry("7", "3", ("1003",), building=2)
    await book.remove(changed)
    assert phones.records == {}


async def test_what_the_phone_book_refuses(door: tuple[Intercom, FakeIsapiDevice]) -> None:
    """No numbers, too many, too long: nothing is sent; what it does not keep is said."""
    book, fake = door[0].phone_book, door[1]
    for numbers, why in (([], "1 to 4 numbers"), (["1"] * 5, "1 to 4 numbers"), (["1" * 33], "1 to 32")):
        with pytest.raises(ValueError, match=why):
            await book.add(1, numbers)
    assert fake.writes == []
    Phones({"1": record(1, "1")}, ignores=True).attach(fake)
    with pytest.raises(VerifyMismatch, match="did not keep"):
        await book.add(1, ["1000"])  # the one it had already is not the one added
    (entry,) = await book.entries()
    with pytest.raises(VerifyMismatch, match="kept the entry"):
        await book.remove(entry)
    fake.responders[SEARCH] = lambda _method, _body: web.json_response({})
    with pytest.raises(Unsupported, match="PhoneSearchResult"):
        await book.entries()


async def test_a_search_that_never_ends_stops(
    door: tuple[Intercom, FakeIsapiDevice], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A door station that repeats its answer is not asked for ever."""
    monkeypatch.setattr("aiohikvision.services.intercom.phone_book.MAX_PAGES", 3)
    answer = {"PhoneSearchResult": {"totalMatches": 99, "PhoneNumberRecords": [record(1, "1")]}}
    door[1].responders[SEARCH] = lambda _method, _body: web.json_response(answer)
    assert len(await door[0].phone_book.entries()) == 3


# ---------------------------------------------------------------- lifts, the module's picture


async def test_a_lift(door: tuple[Intercom, FakeIsapiDevice]) -> None:
    """Its controller is read and changed, its account sent and never read; it is called to a floor."""
    lifts, fake = door[0].lifts, door[1]
    assert await lifts.control() == LiftControl(enabled=False, model="DS-K2210", basements=0)
    await lifts.set_control(
        1, enabled=True, address="192.0.2.9", port=8000, basements=2, username="lift", password="made-up"
    )
    assert await lifts.control() == LiftControl(
        enabled=True, model="DS-K2210", address="192.0.2.9", port=8000, basements=2
    )
    assert sent(fake)["ElevatorControlCfg"]["password"] == "made-up"
    await lifts.set_control(password="made-up-2")
    assert sent(fake)["ElevatorControlCfg"]["password"] == "made-up-2"
    with pytest.raises(ValueError, match="nothing to change"):
        await lifts.set_control()
    await lifts.call(3, authorized=(3, 4))
    assert "<floorNumber>3</floorNumber><authorizedFloorList><number>3</number>" in fake.writes[-1][2]
    await lifts.call(-1)
    assert "<floorNumber>-1</floorNumber></CallElevatorCfg>" in fake.writes[-1][2]


async def test_the_picture_of_the_sub_modules(door: tuple[Intercom, FakeIsapiDevice]) -> None:
    """Where the door station keeps it; None when it says nothing."""
    screen, fake = door[0].screen, door[1]
    answers = [{"subModulePicture": {"filePath": "/made/up.jpg"}}, {}]
    fake.responders[f"{BASE}SubModuleMgr/GetSubModulePicture"] = lambda _method, _body: web.json_response(
        answers.pop(0)
    )
    assert await screen.module_picture() == "/made/up.jpg"
    assert await screen.module_picture() is None
