"""What the Hikvision Doorbell add-on (Hikvision-Addons) asks a door station over ISAPI, as the library does.

The add-on sends its ISAPI requests through Hikvision's SDK; the library sends them over HTTP, here to
the fake DS-KD8003 (``door_station``). What the add-on reads of the device and writes to it, the
library reads and writes the same: these tests hold the library to those values.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Final

import pytest

from aiohikvision import CallStatus, DoorStation, IndoorStation
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.services.intercom.people import Validity
from tests.fakes import FakeIsapiDevice
from tests.fakes.isapi import FIXTURES
from tests.fakes.served import connect, writes
from tests.isapi.test_door_station_people import RECORD, SETUP, Directory, Passwords, at

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from aiohttp.test_utils import TestServer

type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]

CALL_STATUS: Final = "/ISAPI/VideoIntercom/callStatus?format=json"
"""The document of where the door station's call stands."""
AUDIO_OUT: Final = "/ISAPI/System/Audio/AudioOut/channels/1"
"""The document of the door station's speaker, its volume and the volume of its calls."""
VOLUMES: Final = "AudioOutVolumelist/AudioOutVlome"
"""Where that document holds both volumes, spelled as the device spells it."""


def household() -> Directory:
    """Return a door station's persons and cards: one at all times with a card, one for a year with two.

    A search gives one entry a page: each takes several pages, as on a door station with more persons
    than a page holds.
    """
    return Directory(
        persons=[
            {
                "employeeNo": "1",
                "name": "First",
                "userType": "normal",
                "doorRight": "1",
                "numOfCard": 1,
                "RightPlan": [{"doorNo": 1, "planTemplateNo": "1"}],
                "roomNumber": 0,
                "callNumbers": ["1"],
            },
            {
                "employeeNo": "2",
                "name": "Second",
                "userType": "normal",
                "doorRight": "2",
                "numOfCard": 2,
                "RightPlan": [{"doorNo": 2, "planTemplateNo": "3"}],
                "Valid": {
                    "enable": True,
                    "beginTime": "2026-01-01T08:00:00",
                    "endTime": "2026-12-31T18:00:00",
                    "timeType": "local",
                },
            },
        ],
        cards=[
            {"employeeNo": "1", "cardNo": "0000000001", "cardType": "normalCard"},
            {"employeeNo": "2", "cardNo": "0000000002", "cardType": "normalCard"},
            {"employeeNo": "2", "cardNo": "0000000003", "cardType": "normalCard"},
        ],
        page=1,
    )


async def test_a_raw_request_answers_the_devices_own_text(serve: Serve) -> None:
    """A request sent as it is given answers the device's document untouched, its declaration included.

    The add-on's ISAPI entity shows what the device answers to a request typed in it; ``link.call()``
    hands back the same text.
    """
    fake = FakeIsapiDevice("door_station")
    server = await serve(fake)
    async with connect(fake, server) as hik:
        reply = await hik.device.link.call("GET", "/ISAPI/System/deviceInfo")
    assert reply.status == 200
    assert reply.text == (FIXTURES / "door_station" / "ISAPI_System_deviceInfo.xml").read_text()


async def test_the_serial_number_as_the_device_writes_it(serve: Serve) -> None:
    """``hik.serial`` is deviceInfo's ``serialNumber`` whole, the model's parentheses included.

    The add-on reads the same element for the device of its entities.
    """
    fake = FakeIsapiDevice("door_station")
    server = await serve(fake)
    async with connect(fake, server) as hik:
        assert hik.serial == "DS-KD8003-IME1(B)0120250101ENFX0000001"


@pytest.mark.parametrize(
    ("written", "status"),
    [("idle", CallStatus.IDLE), ("ring", CallStatus.RINGING), ("onCall", CallStatus.ON_CALL)],
)
async def test_where_its_call_stands(serve: Serve, written: str, status: CallStatus) -> None:
    """The door station's word for its call (``idle``, ``ring``, ``onCall``) is read as the library's status.

    The add-on's call status sensor shows the ``status`` of the same document, as the device writes it.
    """
    fake = FakeIsapiDevice("door_station")
    fake.overrides[CALL_STATUS] = (200, json.dumps({"CallStatus": {"status": written}}))
    server = await serve(fake)
    async with connect(fake, server) as hik:
        assert hik.door_station is not None
        assert await hik.door_station.call_status() is status


async def test_a_door_is_opened_once(serve: Serve) -> None:
    """Opening door 1 is one document, in ISAPI's namespace, that says to open it.

    The add-on's switch of the first door (its door 0) sends the same element, without the namespace and
    version of the root, once the SDK's own command failed.
    """
    fake = FakeIsapiDevice("door_station")
    server = await serve(fake)
    async with connect(fake, server) as hik:
        assert hik.door_station is not None
        await hik.door_station.open_door(1)
    assert writes(fake) == [
        (
            "/ISAPI/AccessControl/RemoteControl/door/1",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<RemoteControlDoor version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">'
            "<cmd>open</cmd></RemoteControlDoor>",
        )
    ]


async def test_the_speakers_volume_leaves_the_calls_volume_alone(serve: Serve) -> None:
    """Muting the speaker writes its volume alone, and so does giving it back: the calls' stays at 7.

    The add-on mutes the door station with volume 0 and unmutes it with the volume of before, its talk
    volume as the device has it; ``write_setting()`` of ``output_volume`` writes the same documents.
    """
    fake = FakeIsapiDevice("door_station")
    server = await serve(fake)
    async with connect(fake, server) as hik:
        door = hik.door_station
        assert door is not None
        speaker = next(setting for setting in await door.read_settings() if setting.key == "output_volume")
        for volume in (0, 7):
            await door.write_setting(speaker, volume)
    assert [
        (path, parse(body).text(f"{VOLUMES}/volume"), parse(body).text(f"{VOLUMES}/talkVolume"))
        for path, body in writes(fake)
    ] == [(AUDIO_OUT, "0", "7"), (AUDIO_OUT, "7", "7")]


@pytest.mark.parametrize("mode", ["on", "off"])
async def test_the_backlight_of_its_call_buttons(serve: Serve, mode: str) -> None:
    """A mode of the backlight is one document written, the mode as given and the custom hours kept.

    The add-on's backlight select writes the same mode, at the same place.
    """
    fake = FakeIsapiDevice("door_station")
    server = await serve(fake)
    async with connect(fake, server) as hik:
        door = hik.door_station
        assert door is not None
        backlight = next(
            setting for setting in await door.read_settings() if setting.key == "button_backlight"
        )
        await door.write_setting(backlight, mode)
    assert [(path, json.loads(body)) for path, body in writes(fake)] == [
        (
            "/ISAPI/VideoIntercom/SubModuleBacklight?format=json",
            {
                "backlightMode": mode,
                "customBacklightTime": {"beginTime": "18:00:00", "endTime": "06:00:00"},
                "hostSyncEnabled": True,
            },
        )
    ]


async def test_a_person_added_with_a_card(serve: Serve) -> None:
    """A new person is one document and their card another, in that order: nothing else is written.

    The add-on's form adds a person to door 2 with a card, and saves them with the same two documents. A
    new person is valid at all times, on the first plan of their door.
    """
    fake = FakeIsapiDevice("door_station")
    directory = household()
    directory.attach(fake)
    server = await serve(fake)
    async with connect(fake, server) as hik:
        assert hik.door_station is not None
        await hik.door_station.people.set_person("3", "Visitor", doors=(2,))
        await hik.door_station.people.add_card("3", "0000000042")
    assert directory.written == [
        (
            f"PUT {SETUP}",
            {
                "UserInfo": {
                    "userType": "normal",
                    "employeeNo": "3",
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
            },
        ),
        (
            f"POST {RECORD}",
            {"CardInfo": {"employeeNo": "3", "cardNo": "0000000042", "cardType": "normalCard"}},
        ),
    ]


async def test_a_person_renamed_is_written_whole(serve: Serve) -> None:
    """A new name is written with the rest of the person: their door, plan, period and type, not their counts.

    The add-on loads a person in its form, changes the name and saves it; ``set_person()`` writes the
    same document, and nothing else.
    """
    fake = FakeIsapiDevice("door_station")
    directory = household()
    directory.attach(fake)
    server = await serve(fake)
    async with connect(fake, server) as hik:
        assert hik.door_station is not None
        validity = Validity(at("2026-01-01T08:00:00"), at("2026-12-31T18:00:00"))
        await hik.door_station.people.set_person("2", "Renamed", doors=(2,), validity=validity)
    assert directory.written == [
        (
            f"PUT {SETUP}",
            {
                "UserInfo": {
                    "employeeNo": "2",
                    "name": "Renamed",
                    "userType": "normal",
                    "doorRight": "2",
                    "RightPlan": [{"doorNo": 2, "planTemplateNo": "3"}],
                    "Valid": {
                        "enable": True,
                        "beginTime": "2026-01-01T08:00:00",
                        "endTime": "2026-12-31T18:00:00",
                        "timeType": "local",
                    },
                }
            },
        )
    ]


@pytest.mark.parametrize(("name", "number"), [("public4", 9), ("public16", 21)])
async def test_a_public_password_is_one_write(serve: Serve, name: str, number: int) -> None:
    """A public password of lock 1 is one document: its number, its code, a flag per lock and its name.

    The add-on's save button of the passwords writes the same number, code and name; its locks are
    ``[1]``, where the library writes the flag of each lock, as the door station's web page does.
    """
    fake = FakeIsapiDevice("door_station")
    passwords = Passwords()
    passwords.attach(fake)
    server = await serve(fake)
    async with connect(fake, server) as hik:
        assert hik.door_station is not None
        await hik.door_station.set_door_password(name, "246810", lock=1, alias="Gate")
    assert passwords.written == [
        (
            "PUT",
            {
                "PrivilegePasswordCfg": {
                    "passwordType": number,
                    "newPassword": "246810",
                    "lockIDList": [1, 0],
                    "passwordAlias": "Gate",
                }
            },
        )
    ]


def test_a_door_station_has_no_command_for_its_calls() -> None:
    """A door station is given no answer, reject or hang up: its calls are answered over SIP.

    The add-on sends a door station's buttons the request of an indoor station (``callSignal``), which a
    DS-KD8003 is reported to take and ignore. The library leaves those commands to indoor stations on
    purpose, so that none of them seems to answer a door station's call: ``CallServer`` answers,
    rejects and hangs up the calls a door station makes to it.
    """
    commands = ("answer_call", "reject_call", "hang_up")
    assert [name for name in commands if hasattr(DoorStation, name)] == []
    assert [name for name in commands if hasattr(IndoorStation, name)] == list(commands)
