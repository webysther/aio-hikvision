"""The intercom's commands of port 8000, on a double of a device."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

import aiohttp
import pytest

from aiohikvision import DeviceRejected, NotIsapi, Unsupported
from aiohikvision.isapi.wire.link import Endpoint
from aiohikvision.sdk import intercom
from aiohikvision.sdk.frames import Status
from aiohikvision.sdk.intercom_frames import IntercomCommand
from aiohikvision.sdk.link import SdkLink
from tests.fakes import FakeIsapiDevice, FakeSdkDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable

ASKED = b"\xff\xff\xff\xff"
"""The channel of a question about the whole device."""


@pytest.fixture
async def device() -> AsyncIterator[FakeSdkDevice]:
    """Yield the port 8000 of a device."""
    async with FakeSdkDevice(FakeIsapiDevice("door_station")) as fake:
        yield fake


@pytest.fixture
async def link(device: FakeSdkDevice) -> AsyncIterator[SdkLink]:
    """Yield a link to it."""
    async with aiohttp.ClientSession() as session:
        account = {"username": device.isapi.username, "password": device.isapi.password}
        link = SdkLink(session, Endpoint("127.0.0.1", device.port), **account)
        yield link
        await link.close()


@pytest.fixture
def answer(device: FakeSdkDevice) -> Callable[..., list[bytes]]:
    """Return what makes the device answer a command; the list it returns gets the bodies sent."""

    def answers(command: int, body: bytes = b"", status: int = Status.OK) -> list[bytes]:
        asked: list[bytes] = []

        def handle(request: bytes) -> tuple[int, bytes]:
            asked.append(request)
            return status, body

        device.handlers[command] = handle
        return asked

    return answers


async def test_a_notice(link: SdkLink, answer: Callable[..., list[bytes]]) -> None:
    """It is sent with its time, its number and its picture."""
    asked = answer(IntercomCommand.NOTICE)
    at = datetime(2026, 1, 2, 3, 4, 5, 6, tzinfo=UTC)
    number = await intercom.notify(link, "Front door", "Parcel", picture=b"\xff\xd8\xff\xd9", at=at)
    assert number == "20260102030405000006"
    assert asked[0][4:32] == bytes.fromhex("07ea010203040500") + number.encode()
    assert asked[0].endswith(b"\xff\xd8\xff\xd9")


async def test_a_notice_now(link: SdkLink, answer: Callable[..., list[bytes]]) -> None:
    """Its time is this machine's, and its number may be the caller's."""
    asked = answer(IntercomCommand.NOTICE)
    before = datetime.now().astimezone().replace(microsecond=0)
    assert await intercom.notify(link, "Front door", "Parcel", number="N1") == "N1"
    year, month, day, hour, minute, second = int.from_bytes(asked[0][4:6], "big"), *asked[0][6:11]
    sent = datetime(year, month, day, hour, minute, second, tzinfo=before.tzinfo)
    assert before <= sent <= datetime.now().astimezone()


async def test_a_notice_that_does_not_fit(link: SdkLink, device: FakeSdkDevice) -> None:
    """Nothing is sent, not even a login."""
    with pytest.raises(ValueError, match="title"):
        await intercom.notify(link, "", "Parcel")
    assert device.commands == []
    assert device.logins == 0


async def test_opening_a_door(link: SdkLink, answer: Callable[..., list[bytes]]) -> None:
    """The second door is the lock 1, and who opened it is said."""
    asked = answer(IntercomCommand.UNLOCK)
    await intercom.open_door(link, 2)
    assert asked[0][8:24] == b"\x01\x00\x00\x01aiohikvision"


async def test_a_door_that_does_not_open(link: SdkLink, answer: Callable[..., list[bytes]]) -> None:
    """A device without the command is told from one that is busy."""
    answer(IntercomCommand.UNLOCK, status=0x0D)
    with pytest.raises(Unsupported):
        await intercom.open_door(link)
    answer(IntercomCommand.UNLOCK, status=0x18)
    with pytest.raises(DeviceRejected) as caught:
        await intercom.open_door(link)
    assert caught.value.retryable


async def test_holding_a_door(
    link: SdkLink,
    answer: Callable[..., list[bytes]],
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """It is sent, and the log says nobody tried it."""
    monkeypatch.setattr("aiohikvision.services._untried._SAID", set())
    asked = answer(IntercomCommand.CONTROL_DOOR)
    await intercom.control_door(link, 1, intercom.DoorCommand.STAY_OPEN)
    assert asked == [b"\0\0\0\x01\0\0\0\x02"]
    assert "intercom.control_door was never tried" in caplog.text


async def test_the_linked_stations(
    link: SdkLink, answer: Callable[..., list[bytes]], caplog: pytest.LogCaptureFixture
) -> None:
    """The door station of an indoor one is read, and its address is nowhere in the log."""
    caplog.set_level("DEBUG")
    asked = answer(
        IntercomCommand.LINKED_ADDRESSES, b"\x01\x88\0\0\x03\0\0\0" + bytes((10, 2, 0, 192)) + bytes(380)
    )
    linked = await intercom.read_linked_addresses(link)
    assert asked == [ASKED]
    assert linked.door_station == "192.0.2.10"
    assert "192.0.2" not in caplog.text


async def test_the_number_of_a_station(link: SdkLink, answer: Callable[..., list[bytes]]) -> None:
    """What the device is, and where."""
    asked = answer(IntercomCommand.STATION_NUMBER, b"\x01\x08\0\0\x03\0\0\0\0\x01\0\x0c" + bytes(252))
    station = await intercom.read_station_number(link)
    assert asked == [ASKED]
    assert (station.unit, station.floor, station.room) == (intercom.Unit.INDOOR_STATION, 1, 12)


@pytest.mark.parametrize(
    ("ability", "outputs"),
    [
        (
            '<?xml version="1.0"?><IpViewDevAbility><IO><IOOutNo min="1" max="2"/></IO></IpViewDevAbility>\0',
            2,
        ),
        ('<IpViewDevAbility><IOOutNo min="1"/></IpViewDevAbility>', None),
        ("<IpViewDevAbility/>", None),
    ],
)
async def test_the_outputs(
    link: SdkLink, answer: Callable[..., list[bytes]], ability: str, outputs: int | None
) -> None:
    """The ability of the device says how many it has, or nothing of them."""
    asked = answer(IntercomCommand.ABILITY, ability.encode())
    assert await intercom.count_outputs(link) == outputs
    assert asked == [b"\0\0\0\x14"]


async def test_an_ability_that_is_no_document(link: SdkLink, answer: Callable[..., list[bytes]]) -> None:
    """It is said so."""
    answer(IntercomCommand.ABILITY)
    with pytest.raises(NotIsapi, match="0x14"):
        await intercom.read_ability(link)
