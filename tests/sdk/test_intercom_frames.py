"""The bytes of the intercom's commands, against those of Hikvision's SDK.

The requests are the frames the SDK (6.1) sent to a stand-in on loopback for the same fields. The answers
were made by hand, and the SDK read in them the values expected here.
"""

from __future__ import annotations

import hashlib
import struct
from datetime import UTC, datetime
from ipaddress import IPv4Address, IPv6Address
from typing import Any

import pytest

from aiohikvision.sdk.intercom_frames import (
    INTERCOM_ABILITY,
    PICTURE_SIZE,
    DoorCommand,
    LinkedAddresses,
    NoticeLevel,
    StationNumber,
    Unit,
    ability_request,
    control_request,
    notice_request,
    read_linked_addresses,
    read_station_number,
    unlock_request,
)

JPEG = b"\xff\xd8picture\xff\xd9"
NOTICE: dict[str, Any] = {
    "title": "Front door",
    "text": "Parcel",
    "number": "N1",
    "at": datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC),
    "level": NoticeLevel.NOTIFICATION,
}


def notice(**changes: object) -> bytes:
    """Build the notice of the tests, with something changed."""
    fields: dict[str, Any] = {**NOTICE, **changes}
    return notice_request(**fields)


# ------------------------------------------------------------------ notice


def test_a_notice_without_a_picture() -> None:
    """Each text in its field, and the places of the pictures empty."""
    body = notice(text="Parcel\nç")
    start = "05c80000 07ea010203040500 4e31".replace(" ", "")
    assert body.startswith(bytes.fromhex(start))
    assert body[44:54] == b"Front door"
    assert body[108:117] == b"Parcel\n\xc3\xa7"
    assert body[1132:] == b"\x04" + bytes(347)
    # The whole of the SDK's frame
    digest = "decd74fc08ba370b71c3e65a6d2bc7ba86d8770e89444f5ab76ab8ee796e1670"
    assert hashlib.sha256(body).hexdigest() == digest


def test_a_notice_with_a_picture() -> None:
    """Its bytes follow the fields, which say there is one and its size."""
    body = notice(picture=JPEG)
    assert body[1132:1140].hex() == "040100000000000b"
    assert body[1140:1480] == bytes(340)
    assert body[1480:] == JPEG
    digest = "06f29a52fb429377d1140583fd537092f4b7f637b761b4540cb647e5b44c84cb"
    assert hashlib.sha256(body).hexdigest() == digest


def test_a_notice_that_fills_its_fields() -> None:
    """Each text leaves the last byte of its field 0."""
    picture = b"\xff\xd8".ljust(PICTURE_SIZE - 2, b"a") + b"\xff\xd9"
    body = notice(title="t" * 63, text="d" * 1023, number="n" * 31, picture=picture)
    assert body[12:1132] == b"n" * 31 + b"\0" + b"t" * 63 + b"\0" + b"d" * 1023 + b"\0"
    assert body[1136:1140] == struct.pack(">I", 512 * 1024)
    assert len(body) == 1480 + 512 * 1024


@pytest.mark.parametrize(
    ("change", "said"),
    [
        ({"title": ""}, "the title must have 1 to 63 bytes"),
        ({"title": "ç" * 32}, "not 64"),
        ({"title": "two\nlines"}, "the title has control characters"),
        ({"text": " \n"}, "the text must have 1 to 1023 bytes"),
        ({"text": "d" * 1024}, "not 1024"),
        ({"text": "bell\x07"}, "the text has control characters"),
        ({"text": "next\x85line"}, "the text has control characters"),
        ({"number": "n" * 32}, "the number must have 1 to 31 bytes"),
        ({"picture": b"\x89PNG"}, "JPEG of 512 KiB"),
        ({"picture": JPEG[:-1]}, "a whole JPEG"),
        ({"picture": b"\xff\xd8" + bytes(PICTURE_SIZE) + b"\xff\xd9"}, "512 KiB"),
    ],
)
def test_a_notice_that_does_not_fit(change: dict[str, object], said: str) -> None:
    """It is refused before it is sent: the device would show part of it."""
    with pytest.raises(ValueError, match=said):
        notice(**change)


# -------------------------------------------------------------------- door


def test_unlocking_a_door() -> None:
    """The first door is the lock 0 of the first controller."""
    body = unlock_request(1, reason="abcd")
    assert body[:16].hex() == "00ac000000000001" + "01000000" + "61626364"
    assert body[16:44] == bytes(28)
    assert body[44:] == b"\x01" + bytes(127)
    assert unlock_request(2, reason="abcd", command=DoorCommand.CLOSE)[8:12].hex() == "00000001"


def test_controlling_a_door() -> None:
    """The door, from 1, and the command."""
    sent = [control_request(2, command).hex() for command in DoorCommand]
    assert sent == [f"000000020000000{command}" for command in range(4)]


def test_a_door_that_is_none() -> None:
    """There is no door 0: it is not the first one."""
    with pytest.raises(ValueError, match="from 1"):
        unlock_request(0, reason="abcd")
    with pytest.raises(ValueError, match="from 1"):
        control_request(0, DoorCommand.OPEN)


def test_asking_for_an_ability() -> None:
    """Its number, then the document that narrows it."""
    assert ability_request(INTERCOM_ABILITY) == b"\0\0\0\x14"
    assert ability_request(0x11, b"<A/>") == b"\0\0\0\x11<A/>"


# --------------------------------------------------------- linked stations


def address(ipv4: str, ipv6: str = "::") -> bytes:
    """Write an address as a device does: the IPv4 one reversed, the IPv6 one, 4 bytes reserved."""
    return IPv4Address(ipv4).packed[::-1] + IPv6Address(ipv6).packed + bytes(4)


def linked(unit: int, fields: bytes) -> bytes:
    """Answer with the addresses a station of a unit is linked to."""
    return (struct.pack(">HHB3x", 392, 0, unit) + fields).ljust(392, b"\0")


FOUR = b"".join(address(f"192.0.2.{host}") for host in (10, 11, 12, 13))


def test_the_stations_of_an_indoor_one() -> None:
    """The SDK gives struOutdoorUnit, struManageUnit, struSIPServer, struAgainUnit, struIndoorUnit."""
    body = linked(3, FOUR + b"\x01\x02\x01\x00" + address("0.0.0.0", "2001:db8::14"))  # noqa: S104  # none
    assert read_linked_addresses(body) == LinkedAddresses(
        Unit.INDOOR_STATION,
        door_station="192.0.2.10",
        master_station="192.0.2.11",
        sip_server="192.0.2.12",
        doorphone="192.0.2.13",
        indoor_station="2001:db8::14",
    )


@pytest.mark.parametrize("unit", [1, 4, 5, 7])
def test_the_stations_of_a_door_station(unit: int) -> None:
    """The SDK gives them as struMainOutdoorUnit, struManageUnit and struSIPServer, and no other."""
    read = read_linked_addresses(linked(unit, FOUR))
    expected = LinkedAddresses(
        Unit(unit), door_station="192.0.2.10", master_station="192.0.2.11", sip_server="192.0.2.12"
    )
    assert read == expected


def test_the_stations_of_the_others() -> None:
    """A master station has a SIP server; a doorphone has the port of its center between addresses."""
    assert read_linked_addresses(linked(2, FOUR)) == LinkedAddresses(
        Unit.MASTER_STATION, sip_server="192.0.2.10"
    )
    doorphone = FOUR[:48] + b"\x1f\x40\0\0" + FOUR[48:]
    assert read_linked_addresses(linked(6, doorphone)) == LinkedAddresses(
        Unit.DOORPHONE,
        sip_server="192.0.2.10",
        master_station="192.0.2.11",
        indoor_station="192.0.2.12",
        doorphone="192.0.2.13",
    )


@pytest.mark.parametrize("body", [b"", linked(3, b"")[:20], linked(3, b""), linked(9, FOUR)])
def test_a_station_linked_to_none(body: bytes) -> None:
    """Zeros, a short answer and a unit nobody knows are no address, and no error."""
    read = read_linked_addresses(body)
    assert read == LinkedAddresses(read.unit)
    assert read.unit in (None, Unit.INDOOR_STATION)


def test_no_address_in_a_log() -> None:
    """What is printed of them names the station alone."""
    text = repr(read_linked_addresses(linked(1, FOUR)))
    assert "DOOR_STATION" in text
    assert "192" not in text


# ------------------------------------------------------------------ number


def station(unit: int, *numbers: int, automatic: int = 0) -> bytes:
    """Answer with the number of a station of a unit."""
    fields = struct.pack(f">{len(numbers)}H", *numbers)
    return (struct.pack(">HHBB2x", 264, 0, unit, automatic) + fields).ljust(264, b"\0")


@pytest.mark.parametrize("unit", [1, 5, 6, 7])
def test_the_number_of_a_door_station(unit: int) -> None:
    """wPeriod, wBuildingNumber, wUnitNumber, wFloorNumber (which may be a basement) and wDevIndex."""
    read = read_station_number(station(unit, 9, 2, 3, 0xFFFF, 1, automatic=1))
    assert read == StationNumber(
        Unit(unit), automatic=True, project=9, building=2, entrance=3, floor=-1, number=1
    )


def test_the_number_of_the_others() -> None:
    """An indoor station has a floor and a room; a guard's and a fence's, the project alone."""
    indoor = StationNumber(Unit.INDOOR_STATION, automatic=False, floor=1, room=12, number=4)
    assert read_station_number(station(3, 1, 12, 4)) == indoor
    for unit in (Unit.MASTER_STATION, Unit.OUTER_DOOR_STATION):
        expected = StationNumber(unit, automatic=False, project=9, number=2)
        assert read_station_number(station(unit, 9, 2)) == expected


def test_a_number_cut_short() -> None:
    """What came is read; a unit nobody knows has no numbers."""
    assert read_station_number(station(3, 1, 12, 4)[:11]) == StationNumber(
        Unit.INDOOR_STATION, automatic=False, floor=1
    )
    assert read_station_number(station(9, 1, 2)) == StationNumber(None, automatic=False)
    assert read_station_number(b"") == StationNumber(None, automatic=False)
