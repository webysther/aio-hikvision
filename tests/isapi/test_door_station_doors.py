"""Holding a door of a door station open, against the answers of a DS-KD8003."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

import aiohttp
import pytest

from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.services.intercom import DoorStationInfo, Intercom, NotALock
from aiohikvision.services.intercom.access_log import DoorMode
from aiohikvision.services.intercom.door_mode import parse_door_modes
from aiohikvision.services.system import System
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

DOOR_1 = "/ISAPI/AccessControl/RemoteControl/door/1"
WORK_STATUS = "/ISAPI/AccessControl/AcsWorkStatus?format=json"


class Station(Intercom):
    """The intercom of a door station on its own link, who it is read here."""

    async def read_info(self) -> DoorStationInfo:
        return await self.read(await System(self.link).identity())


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


async def test_holding_a_door_open(serve, session) -> None:
    # A DS-KD8003 (V3.7.3): open, close, hold open and back to normal; both doors normal
    device = FakeIsapiDevice("door_station")
    door = await opened(serve, session, device)
    assert door.info is not None
    assert door.info.door_commands == ("open", "close", "alwaysOpen", "resume")
    assert door.info.holds_doors_open
    assert await door.read_door_modes() == {1: DoorMode.NORMAL, 2: DoorMode.NORMAL}

    await door.hold_door_open(1)
    await door.hold_door_open(1, held=False)
    commands = [(method, path, body) for method, path, body in device.writes if path == DOOR_1]
    assert [method for method, _, _ in commands] == ["PUT", "PUT"]
    assert "<cmd>alwaysOpen</cmd>" in commands[0][2]
    assert "<cmd>resume</cmd>" in commands[1][2]
    # Door 2 rings a doorbell: it has no lock to hold open
    with pytest.raises(NotALock):
        await door.hold_door_open(2)


async def test_a_door_station_that_does_not_hold_doors(serve, session) -> None:
    caps = """<RemoteControlDoor><doorNo min="1" max="1"/><cmd opt="open"/></RemoteControlDoor>"""
    device = FakeIsapiDevice(
        "door_station",
        overrides={
            "/ISAPI/AccessControl/RemoteControl/door/capabilities": (200, caps),
            WORK_STATUS: (403, "<ResponseStatus><statusCode>4</statusCode></ResponseStatus>"),
        },
    )
    door = await opened(serve, session, device)
    assert door.info is not None
    assert not door.info.holds_doors_open
    assert await door.read_door_modes() == {}


def test_what_the_working_status_says() -> None:
    assert parse_door_modes(None) == {}
    assert parse_door_modes({"AcsWorkStatus": {"doorStatus": "4"}}) == {}
    status = {"AcsWorkStatus": {"doorStatus": [1, 2, 3, "4", 4]}}
    assert parse_door_modes(json.loads(json.dumps(status))) == {
        2: DoorMode.ALWAYS_OPEN,
        3: DoorMode.ALWAYS_CLOSED,
        5: DoorMode.NORMAL,
    }
