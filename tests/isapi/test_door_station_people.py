"""The persons, cards, door passwords and caller of a door station."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import TYPE_CHECKING, Any

import aiohttp
import pytest
from aiohttp import web

from aiohikvision.isapi.wire.faults import NotIsapi
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.services.intercom import CallStatus, DoorStationInfo, Intercom
from aiohikvision.services.intercom import people as people_module
from aiohikvision.services.intercom._json import text
from aiohikvision.services.intercom.caller import CallerInfo, parse_caller
from aiohikvision.services.intercom.people import (
    ALWAYS_VALID,
    Card,
    Person,
    Validity,
    parse_card,
    parse_person,
    person_document,
)
from aiohikvision.services.intercom.pins import PUBLIC_TYPES, DoorPassword, parse_door_passwords
from aiohikvision.services.system import System
from aiohikvision.services.write import VerifyMismatch
from tests.fakes import FakeIsapiDevice
from tests.fakes.isapi import FIXTURES

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

PERSONS = "/ISAPI/AccessControl/UserInfo/Search"
SETUP = "/ISAPI/AccessControl/UserInfo/SetUp"
DELETE = "/ISAPI/AccessControl/UserInfo/Delete"
CARDS = "/ISAPI/AccessControl/CardInfo/Search"
RECORD = "/ISAPI/AccessControl/CardInfo/Record"
CARD_DELETE = "/ISAPI/AccessControl/CardInfo/Delete"
CALLER = "/ISAPI/VideoIntercom/callerInfo?format=json"
PINS = "/ISAPI/VideoIntercom/PrivilegePasswordStatus"
OK = {"statusCode": 1, "statusString": "OK", "subStatusCode": "ok"}
NOT_SUPPORTED = (404, '{"statusCode": 4, "statusString": "Invalid Operation", "subStatusCode": "notSupport"}')
# A DS-KD8003 (V3.7.3): its two persons and their cards, anonymized
DOOR_PERSONS = json.loads(
    (FIXTURES / "door_station" / "ISAPI_AccessControl_UserInfo_Search_format_json.json").read_text()
)
DOOR_CARDS = json.loads(
    (FIXTURES / "door_station" / "ISAPI_AccessControl_CardInfo_Search_format_json.json").read_text()
)


def at(written: str) -> datetime:
    """A time as a door station writes it: its own, without a zone."""
    return datetime.fromisoformat(written)


class Station(Intercom):
    """The intercom of a door station on its own link, who it is read here."""

    async def read_info(self) -> DoorStationInfo:
        return await self.read(await System(self.link).identity())


@dataclass
class Directory:
    """The persons and cards of a door station, searched and written as a DS-KD8003 does.

    A search gives ``page`` entries at most and says ``MORE`` while some are left. ``keeps``
    False answers every write OK and changes nothing; ``renames`` changes a person's name.
    """

    persons: list[dict[str, Any]] = field(
        default_factory=lambda: list(DOOR_PERSONS["UserInfoSearch"]["UserInfo"])
    )
    cards: list[dict[str, Any]] = field(
        default_factory=lambda: list(DOOR_CARDS["CardInfoSearch"]["CardInfo"])
    )
    page: int = 30
    keeps: bool = True
    renames: str | None = None
    always_more: bool = False
    conditions: list[dict[str, Any]] = field(default_factory=list)
    written: list[tuple[str, dict[str, Any]]] = field(default_factory=list)

    def attach(self, device: FakeIsapiDevice) -> None:
        device.responders[PERSONS] = self.search("UserInfoSearch", "UserInfo", lambda: self.persons)
        device.responders[CARDS] = self.search("CardInfoSearch", "CardInfo", lambda: self.cards)
        device.responders[SETUP] = self.write(SETUP, self.set_up)
        device.responders[DELETE] = self.write(DELETE, self.delete)
        device.responders[RECORD] = self.write(RECORD, self.record)
        device.responders[CARD_DELETE] = self.write(CARD_DELETE, self.delete_cards)

    def search(
        self, root: str, items: str, entries: Callable[[], list[dict[str, Any]]]
    ) -> Callable[[str, str], web.Response]:
        def answer(method: str, body: str) -> web.Response:
            assert method == "POST"
            cond = json.loads(body)[f"{root}Cond"]
            self.conditions.append(cond)
            matches = [entry for entry in entries() if _matches(entry, cond)]
            start, size = cond["searchResultPosition"], min(cond["maxResults"], self.page)
            page = matches[start : start + size]
            more = self.always_more or start + size < len(matches)
            status = "MORE" if more else ("OK" if matches else "NO MATCH")
            block: dict[str, Any] = {
                "searchID": cond["searchID"],
                "responseStatusStrg": status,
                "numOfMatches": len(page),
                "totalMatches": len(matches),
            }
            if page:
                block[items] = page
            return web.json_response({root: block})

        return answer

    def write(self, path: str, apply: Callable[[dict[str, Any]], None]) -> Callable[[str, str], web.Response]:
        def answer(method: str, body: str) -> web.Response:
            document = json.loads(body)
            self.written.append((f"{method} {path}", document))
            if self.keeps:
                apply(document)
            return web.json_response(OK)

        return answer

    def set_up(self, document: dict[str, Any]) -> None:
        person = dict(document["UserInfo"])
        if self.renames is not None:
            person["name"] = self.renames
        self.persons = [p for p in self.persons if p["employeeNo"] != person["employeeNo"]] + [person]

    def delete(self, document: dict[str, Any]) -> None:
        gone = {entry["employeeNo"] for entry in document["UserInfoDelCond"]["EmployeeNoList"]}
        self.persons = [p for p in self.persons if p["employeeNo"] not in gone]

    def record(self, document: dict[str, Any]) -> None:
        self.cards.append(dict(document["CardInfo"]))

    def delete_cards(self, document: dict[str, Any]) -> None:
        cond = document["CardInfoDelCond"]
        self.cards = [card for card in self.cards if not _matches(card, cond)]


def _matches(entry: dict[str, Any], cond: dict[str, Any]) -> bool:
    """Whether an entry matches the employee or card numbers a condition lists, if any."""
    if "EmployeeNoList" in cond and entry["employeeNo"] not in {
        e["employeeNo"] for e in cond["EmployeeNoList"]
    }:
        return False
    return "CardNoList" not in cond or entry.get("cardNo") in {c["cardNo"] for c in cond["CardNoList"]}


@pytest.fixture
async def session() -> AsyncIterator[aiohttp.ClientSession]:
    async with aiohttp.ClientSession() as client:
        yield client


async def opened(
    serve: Callable[[FakeIsapiDevice], Awaitable[TestServer]],
    session: aiohttp.ClientSession,
    device: FakeIsapiDevice,
) -> Station:
    server = await serve(device)
    door = Station(IsapiLink(session, Endpoint("127.0.0.1", server.port), device.username, device.password))
    await door.read_info()
    return door


@pytest.fixture
def directory() -> Directory:
    return Directory()


@pytest.fixture
async def door(serve, session, directory) -> Station:
    device = FakeIsapiDevice("door_station")
    directory.attach(device)
    return await opened(serve, session, device)


# ------------------------------------------------------------------ reading


async def test_the_persons_of_a_door_station(door) -> None:
    persons = await door.people.persons()
    assert persons == (
        Person(
            employee_no="REDACTED-1",
            name="REDACTED",
            doors=(1,),
            validity=None,  # its period is kept, but not enabled
            room=1,
            floor=1,
            call_numbers=("1",),
            cards=1,
            fingerprints=0,
            faces=0,
            has_password=True,
        ),
        Person("REDACTED-2", "REDACTED", (1,), None, 1, 1, ("1",), 1, 0, 0, has_password=True),
    )
    # A name is personal data: it stays out of what a log would print
    assert "REDACTED'" not in repr(persons[0])


async def test_one_person_and_one_card(door, directory) -> None:
    assert (await door.people.person("REDACTED-2")).employee_no == "REDACTED-2"
    assert await door.people.person("nobody") is None
    assert directory.conditions[-1]["EmployeeNoList"] == [{"employeeNo": "nobody"}]
    assert await door.people.cards() == (
        Card("REDACTED", "REDACTED-1", "normalCard"),
        Card("REDACTED", "REDACTED-2", "normalCard"),
    )
    assert await door.people.cards("REDACTED-2") == (Card("REDACTED", "REDACTED-2", "normalCard"),)
    # Whose is a card: by its number
    directory.cards.append({"employeeNo": "REDACTED-2", "cardNo": "0000000042", "cardType": "normalCard"})
    assert await door.people.card("0000000042") == Card("0000000042", "REDACTED-2", "normalCard")
    assert await door.people.card("0000000043") is None
    assert "0000000042" not in repr(await door.people.card("0000000042"))


async def test_a_search_reads_every_page(door, directory) -> None:
    directory.page = 30
    directory.persons = [{"employeeNo": str(n), "name": f"P{n}"} for n in range(65)]
    persons = await door.people.persons()
    assert [p.employee_no for p in persons] == [str(n) for n in range(65)]
    assert [c["searchResultPosition"] for c in directory.conditions] == [0, 30, 60]
    # One search: the same id on each page
    assert len({c["searchID"] for c in directory.conditions}) == 1


async def test_a_search_stops_on_an_empty_page_or_after_its_last_page(
    door, directory, monkeypatch: pytest.MonkeyPatch
) -> None:
    directory.always_more = True
    directory.persons = [{"employeeNo": "1"}]
    # MORE with nothing on the page ends it
    assert len(await door.people.persons()) == 1
    assert len(directory.conditions) == 2
    directory.conditions.clear()
    directory.persons = [{"employeeNo": str(n)} for n in range(100)]
    directory.page = 1
    monkeypatch.setattr(people_module, "MAX_PAGES", 3)
    assert len(await door.people.persons()) == 3
    assert len(directory.conditions) == 3


async def test_a_search_answered_with_no_json(serve, session) -> None:
    device = FakeIsapiDevice("door_station")
    device.responders[PERSONS] = lambda _method, _body: web.Response(text="<html>no</html>")
    door = await opened(serve, session, device)
    with pytest.raises(NotIsapi, match="UserInfo/Search: invalid JSON"):
        await door.people.persons()


async def test_entries_without_their_numbers_are_left_out(door, directory) -> None:
    directory.persons = [{"name": "no number"}, {"employeeNo": "1", "UserInfo": "odd"}]
    directory.cards = [{"employeeNo": "1"}, {"employeeNo": "1", "cardNo": "7"}]
    assert [p.employee_no for p in await door.people.persons()] == ["1"]
    assert [c.card_no for c in await door.people.cards()] == ["7"]


def test_what_a_person_says() -> None:
    # doorRight first; else the doors of the plans
    assert parse_person({"employeeNo": "1", "doorRight": "1,2"}).doors == (1, 2)
    assert parse_person({"employeeNo": "1", "RightPlan": [{"doorNo": 2}, "odd", {}]}).doors == (2,)
    assert parse_person({"employeeNo": "1", "RightPlan": "odd"}).doors == ()
    # A period counts when enabled, as a flag or as text
    valid = {"enable": "true", "beginTime": "2026-01-01T08:00:00", "endTime": "2026-12-31T18:00:00"}
    assert parse_person({"employeeNo": "1", "Valid": valid}).validity == Validity(
        at("2026-01-01T08:00:00"), at("2026-12-31T18:00:00")
    )
    assert parse_person({"employeeNo": "1", "Valid": {**valid, "endTime": "soon"}}).validity is None
    assert parse_person({"employeeNo": "1", "Valid": {**valid, "beginTime": 0}}).validity is None
    # Room and floor 0 are none; a list of numbers that is no list is empty
    person = parse_person({"employeeNo": "1", "roomNumber": 0, "floorNumber": "0", "callNumbers": "1"})
    assert (person.room, person.floor, person.call_numbers, person.has_password) == (None, None, (), False)
    assert parse_person({"employeeNo": ""}) is None
    assert parse_card({"cardNo": "1"}) is None
    assert text("") is None


# ------------------------------------------------------------------ writing


async def test_a_new_person(door, directory) -> None:
    person = await door.people.set_person("7", "Visitor", doors=(2,))
    assert person == Person("7", "Visitor", (2,), None)
    method, document = directory.written[-1]
    assert method == "PUT " + SETUP
    assert document == {
        "UserInfo": {
            "userType": "normal",
            "employeeNo": "7",
            "name": "Visitor",
            "doorRight": "2",
            "RightPlan": [{"doorNo": 2, "planTemplateNo": "1"}],
            "Valid": {
                "enable": False,
                "beginTime": "2000-01-01T00:00:00",
                "endTime": "2037-12-31T23:59:59",
                "timeType": "local",
            },
        }
    }


async def test_a_person_changed_keeps_what_was_not_asked(door, directory) -> None:
    validity = Validity(at("2026-01-01T08:00:00"), at("2026-12-31T18:30:00"))
    person = await door.people.set_person("REDACTED-1", "Renamed", validity=validity)
    assert (person.name, person.validity, person.has_password, person.call_numbers) == (
        "Renamed",
        validity,
        True,
        ("1",),
    )
    _, document = directory.written[-1]
    sent = document["UserInfo"]
    # What the device counts is not sent back; its password and call numbers are
    assert not {"numOfFace", "numOfFP", "numOfCard"} & sent.keys()
    assert sent["localPassword"] == "REDACTED"
    assert sent["roomNumber"] == 1
    assert sent["Valid"] == {
        "enable": True,
        "beginTime": "2026-01-01T08:00:00",
        "endTime": "2026-12-31T18:30:00",
        "timeType": "local",
    }


def test_a_person_set_up_from_what_the_device_holds() -> None:
    held = {
        "employeeNo": "1",
        "roomNumber": 0,
        "floorNumber": 3,
        "RightPlan": [{"doorNo": 1, "planTemplateNo": "4"}],
        "Valid": {"enable": True, "beginTime": "2025-10-29T00:00:00", "endTime": "2035-10-29T23:59:59"},
        "dynamicCode": "",
    }
    document = person_document(held, "1", "Name", (1, 2), None)
    # Room 0 is refused by SetUp: left out; its plan's template kept; at all times now, its period kept
    assert "roomNumber" not in document
    assert "dynamicCode" not in document
    assert document["floorNumber"] == 3
    assert document["doorRight"] == "1,2"
    assert document["RightPlan"] == [
        {"doorNo": 1, "planTemplateNo": "4"},
        {"doorNo": 2, "planTemplateNo": "4"},
    ]
    assert document["Valid"] == {
        "enable": False,
        "beginTime": "2025-10-29T00:00:00",
        "endTime": "2035-10-29T23:59:59",
        "timeType": "local",
    }
    assert ALWAYS_VALID[0] < ALWAYS_VALID[1]


@pytest.mark.parametrize(
    ("employee_no", "name", "doors", "validity", "message"),
    [
        ("", "A", (1,), None, "employee_no must have 1 to 32 characters"),
        ("x" * 33, "A", (1,), None, "employee_no must have 1 to 32 characters"),
        ("1", "x" * 33, (1,), None, "name must have at most 32 characters"),
        ("1", "A", (), None, "a person needs a door"),
        (
            "1",
            "A",
            (1,),
            Validity(at("2026-02-01T00:00:00"), at("2026-01-01T00:00:00")),
            "validity must begin before it ends",
        ),
    ],
)
async def test_a_person_the_door_station_would_refuse(
    door, directory, employee_no, name, doors, validity, message
) -> None:
    with pytest.raises(ValueError, match=message):
        await door.people.set_person(employee_no, name, doors=doors, validity=validity)
    assert directory.written == []


async def test_a_person_that_does_not_stick(door, directory) -> None:
    directory.keeps = False
    with pytest.raises(VerifyMismatch) as caught:
        await door.people.set_person("7", "Visitor")
    assert caught.value.element == "employeeNo"
    directory.keeps, directory.renames = True, "Someone else"
    with pytest.raises(VerifyMismatch) as caught:
        await door.people.set_person("7", "Visitor")
    # Only the element is named: the values are personal data
    assert caught.value.element == "name"
    assert "Someone else" not in str(caught.value)


async def test_removing_a_person_removes_their_cards(door, directory) -> None:
    await door.people.remove_person("REDACTED-1")
    assert [method for method, _ in directory.written] == ["PUT " + CARD_DELETE, "PUT " + DELETE]
    assert directory.written[0][1] == {"CardInfoDelCond": {"EmployeeNoList": [{"employeeNo": "REDACTED-1"}]}}
    assert directory.written[1][1] == {"UserInfoDelCond": {"EmployeeNoList": [{"employeeNo": "REDACTED-1"}]}}
    assert [p.employee_no for p in await door.people.persons()] == ["REDACTED-2"]
    assert [c.employee_no for c in await door.people.cards()] == ["REDACTED-2"]
    # Without cards, only the person
    await door.people.set_person("7", "Visitor")
    directory.written.clear()
    await door.people.remove_person("7")
    assert [method for method, _ in directory.written] == ["PUT " + DELETE]


async def test_a_removal_that_does_not_stick(door, directory) -> None:
    directory.keeps = False
    with pytest.raises(VerifyMismatch, match="still has cards"):
        await door.people.remove_person("REDACTED-1")
    directory.cards = []
    with pytest.raises(VerifyMismatch, match="person is still there"):
        await door.people.remove_person("REDACTED-1")


async def test_cards_added_and_removed(door, directory) -> None:
    await door.people.add_card("REDACTED-2", "0000000042")
    assert directory.written[-1] == (
        "POST " + RECORD,
        {"CardInfo": {"employeeNo": "REDACTED-2", "cardNo": "0000000042", "cardType": "normalCard"}},
    )
    await door.people.remove_card("0000000042")
    assert directory.written[-1] == (
        "PUT " + CARD_DELETE,
        {"CardInfoDelCond": {"CardNoList": [{"cardNo": "0000000042"}]}},
    )
    assert await door.people.card("0000000042") is None
    with pytest.raises(ValueError, match="card_no must have 1 to 32 characters"):
        await door.people.add_card("REDACTED-2", "")


async def test_cards_that_do_not_stick(door, directory) -> None:
    directory.keeps = False
    with pytest.raises(VerifyMismatch, match="card did not stick"):
        await door.people.add_card("REDACTED-2", "0000000042")
    directory.cards.append({"employeeNo": "REDACTED-2", "cardNo": "0000000042"})
    with pytest.raises(VerifyMismatch, match="card is still there"):
        await door.people.remove_card("0000000042")


async def test_a_write_answered_with_nothing(serve, session) -> None:
    # Some firmware answers a write with an empty body: that is no failure
    device = FakeIsapiDevice("door_station")
    directory = Directory()
    directory.attach(device)
    device.responders[RECORD] = lambda _method, _body: web.Response(text="")
    door = await opened(serve, session, device)
    with pytest.raises(VerifyMismatch, match="card did not stick"):
        await door.people.add_card("REDACTED-2", "0000000042")


# ------------------------------------------------------------------ door passwords and caller


async def test_the_door_passwords_of_a_door_station(door) -> None:
    passwords = await door.read_door_passwords()
    by_name = {p.name: p for p in passwords}
    assert len(passwords) == 21
    assert passwords[0] == DoorPassword("engineering", configured=True)
    assert by_name["antiHijacking"].configured
    assert by_name["public1"] == DoorPassword("public1", configured=False, alias=None, lock_ids=(1,))
    assert by_name["sendCard"] == DoorPassword("sendCard", configured=False)


def test_door_passwords_as_other_firmware_writes_them() -> None:
    document = parse(
        "<PrivilegePasswordStatus><Configured>odd</Configured><public1Configured>TRUE</public1Configured>"
        "<passwordInfoList><passwordInfo><passwordType>public1</passwordType>"
        "<passwordAlias>Front</passwordAlias><lockIDList>1,0</lockIDList></passwordInfo>"
        "<passwordInfo><passwordAlias>no type</passwordAlias></passwordInfo></passwordInfoList>"
        "<public2Configured>false</public2Configured>"
        "<passwordInfoList><passwordInfo><passwordType>public2</passwordType>"
        "<lockIDList><lockID>2</lockID></lockIDList></passwordInfo></passwordInfoList>"
        "</PrivilegePasswordStatus>"
    )
    assert parse_door_passwords(document) == (
        DoorPassword("public1", configured=True, alias="Front", lock_ids=(1,)),
        DoorPassword("public2", configured=False, lock_ids=(2,)),
    )
    assert parse_door_passwords(None) == ()


async def test_a_door_station_without_door_passwords_or_caller(serve, session) -> None:
    device = FakeIsapiDevice("door_station")
    device.overrides[PINS] = NOT_SUPPORTED
    device.overrides[CALLER] = NOT_SUPPORTED
    door = await opened(serve, session, device)
    assert await door.read_door_passwords() == ()
    assert await door.read_caller() is None


async def test_the_caller(door) -> None:
    # A DS-KD8003 at rest
    assert await door.read_caller() == CallerInfo(
        building=1, unit=1, floor=1, zone=1, device_number=0, device_type=1, locks=1, status=CallStatus.IDLE
    )


def test_what_a_caller_says() -> None:
    assert parse_caller({"CallerInfo": {"floorNo": -2, "status": "ring"}}) == CallerInfo(
        floor=-2, status=CallStatus.RINGING
    )
    assert parse_caller({"CallerInfo": {"status": "onCall"}}).status is CallStatus.ON_CALL
    assert parse_caller({"CallerInfo": {"devNo": 3}}).status is None
    assert parse_caller({"CallerInfo": {}}) is None
    assert parse_caller("odd") is None


PASSWORD = "/ISAPI/VideoIntercom/PrivilegePasswordCfg"
PASSWORD_DELETE = "/ISAPI/VideoIntercom/DeletePrivilegePasswordList"


@dataclass
class Passwords:
    """The door passwords of a door station, kept as a DS-KD8003 (V3.7.3) keeps them.

    A password is written with a flag per lock and read back as its lock's number; ``keeps``
    False answers OK and changes nothing, ``drops_alias`` keeps no name, ``moves_lock`` keeps
    the other lock.
    """

    configured: dict[str, bool] = field(default_factory=lambda: {f"public{n}": False for n in range(1, 17)})
    aliases: dict[str, str] = field(default_factory=dict)
    locks: dict[str, int] = field(default_factory=dict)
    keeps: bool = True
    drops_alias: bool = False
    moves_lock: bool = False
    written: list[tuple[str, dict[str, Any]]] = field(default_factory=list)

    def attach(self, device: FakeIsapiDevice) -> None:
        device.responders[PINS] = lambda _method, _body: web.Response(
            text=self.status(), content_type="application/xml"
        )
        device.responders[PASSWORD] = self.write
        device.responders[PASSWORD_DELETE] = self.delete

    def status(self) -> str:
        flags = "".join(
            f"<{name}Configured>{str(on).lower()}</{name}Configured>" for name, on in self.configured.items()
        )
        infos = "".join(
            f"<passwordInfo><passwordType>{name}</passwordType><passwordAlias>{self.aliases.get(name, '')}"
            f"</passwordAlias><lockIDList>{self.locks.get(name, 1)}</lockIDList></passwordInfo>"
            for name in self.configured
        )
        return f"<PrivilegePasswordStatus>{flags}<passwordInfoList>{infos}</passwordInfoList></PrivilegePasswordStatus>"

    def write(self, method: str, body: str) -> web.Response:
        document = json.loads(body)
        self.written.append((method, document))
        cfg = document["PrivilegePasswordCfg"]
        name = next(n for n, number in PUBLIC_TYPES.items() if number == cfg["passwordType"])
        if self.keeps:
            self.configured[name] = True
            self.aliases[name] = "" if self.drops_alias else cfg["passwordAlias"]
            lock = cfg["lockIDList"].index(1) + 1
            self.locks[name] = 3 - lock if self.moves_lock else lock
        return web.json_response(OK)

    def delete(self, method: str, body: str) -> web.Response:
        document = json.loads(body)
        self.written.append((method, document))
        if self.keeps:
            for number in document["passwordTypeList"]:
                name = next(n for n, kind in PUBLIC_TYPES.items() if kind == number)
                self.configured[name] = False
                self.aliases.pop(name, None)
                self.locks.pop(name, None)
        return web.json_response(OK)


@pytest.fixture
async def guarded(serve, session) -> tuple[Station, Passwords, FakeIsapiDevice]:
    device = FakeIsapiDevice("door_station")
    passwords = Passwords()
    passwords.attach(device)
    return await opened(serve, session, device), passwords, device


def test_the_numbers_of_the_public_passwords() -> None:
    # As the door station's web page lists them: 8 is none of them
    assert PUBLIC_TYPES["public1"] == 5
    assert PUBLIC_TYPES["public2"] == 6
    assert PUBLIC_TYPES["public3"] == 7
    assert PUBLIC_TYPES["public4"] == 9
    assert PUBLIC_TYPES["public16"] == 21
    assert 8 not in PUBLIC_TYPES.values()


async def test_a_door_password_set_and_removed(guarded) -> None:
    door, passwords, device = guarded
    await door.set_door_password("public15", "246810", lock=2, alias="Gate")
    assert passwords.written[-1] == (
        "PUT",
        {
            "PrivilegePasswordCfg": {
                "passwordType": 20,
                "newPassword": "246810",
                "lockIDList": [0, 1],
                "passwordAlias": "Gate",
            }
        },
    )
    by_name = {p.name: p for p in await door.read_door_passwords()}
    assert by_name["public15"] == DoorPassword("public15", configured=True, alias="Gate", lock_ids=(2,))
    await door.set_door_password("public1", "1357")
    assert passwords.written[-1][1]["PrivilegePasswordCfg"]["lockIDList"] == [1, 0]
    # Removed with the account's password, once each
    await door.remove_door_passwords("public15", "public1", "public15")
    assert passwords.written[-1] == ("POST", {"passwordTypeList": [20, 5], "password": device.password})
    assert not any(p.configured for p in await door.read_door_passwords())


@pytest.mark.parametrize(
    ("name", "code", "lock", "alias", "message"),
    [
        ("engineering", "1234", 1, "", "only the public door passwords"),
        ("public1", "12a4", 1, "", "4 to 6 digits"),
        ("public1", "123", 1, "", "4 to 6 digits"),
        ("public1", "1234567", 1, "", "4 to 6 digits"),
        ("public1", "1234", 3, "", "lock 1 to 2"),
        ("public1", "1234", 0, "", "lock 1 to 2"),
        ("public1", "1234", 1, "x" * 65, "at most 64"),
    ],
)
async def test_a_door_password_the_door_station_would_refuse(
    guarded, name, code, lock, alias, message
) -> None:
    door, passwords, _ = guarded
    with pytest.raises(ValueError, match=message) as caught:
        await door.set_door_password(name, code, lock=lock, alias=alias)
    # The code never shows in the error
    assert code not in str(caught.value)
    assert passwords.written == []


async def test_a_door_password_set_already(guarded) -> None:
    door, passwords, _ = guarded
    passwords.configured["public3"] = True
    with pytest.raises(ValueError, match="public3 is set: remove it first"):
        await door.set_door_password("public3", "1234")
    assert passwords.written == []


async def test_a_door_password_that_does_not_stick(guarded) -> None:
    door, passwords, _ = guarded
    passwords.keeps = False
    with pytest.raises(VerifyMismatch) as caught:
        await door.set_door_password("public1", "1234")
    assert caught.value.element == "configured"
    passwords.keeps, passwords.drops_alias = True, True
    with pytest.raises(VerifyMismatch) as caught:
        await door.set_door_password("public2", "1234", alias="Gate")
    assert caught.value.element == "passwordAlias"
    passwords.drops_alias, passwords.moves_lock = False, True
    with pytest.raises(VerifyMismatch) as caught:
        await door.set_door_password("public3", "1234")
    assert caught.value.element == "lockIDList"


async def test_removing_door_passwords(guarded) -> None:
    door, passwords, _ = guarded
    with pytest.raises(ValueError, match="only the public door passwords"):
        await door.remove_door_passwords("antiHijacking")
    with pytest.raises(ValueError, match="name a door password"):
        await door.remove_door_passwords()
    assert passwords.written == []
    passwords.configured["public4"] = True
    passwords.keeps = False
    with pytest.raises(VerifyMismatch, match="still set: public4"):
        await door.remove_door_passwords("public4")
