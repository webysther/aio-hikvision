"""What a door station's remote door control and video intercom say they can do, and its call status."""

from __future__ import annotations

from typing import TYPE_CHECKING

import aiohttp
import pytest

from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.services.intercom.capabilities import (
    IntercomCapabilities,
    parse_capabilities,
    read_call_status,
    read_capabilities,
)
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from aiohttp.test_utils import TestServer

CALL_STATUS = "/ISAPI/VideoIntercom/callStatus?format=json"
DOOR_CONTROL = "/ISAPI/AccessControl/RemoteControl/door/capabilities"


@pytest.mark.parametrize(
    ("door_doc", "doors"),
    [
        # It lists no "open" among its commands: no door to open, the commands kept as written
        (
            '<RemoteControlDoor><doorNo min="1" max="2"/><cmd opt="close,alwaysClose"/></RemoteControlDoor>',
            (),
        ),
        # It takes "open" but gives no doorNo, or a range without both ends, or not in numbers: door 1
        ('<RemoteControlDoor><cmd opt="open,close"/></RemoteControlDoor>', (1,)),
        ('<RemoteControlDoor><doorNo min="1"/><cmd opt="open"/></RemoteControlDoor>', (1,)),
        ('<RemoteControlDoor><doorNo min="one" max="two"/></RemoteControlDoor>', (1,)),
        # Doors are numbered from 1: a range from 0 holds no door 0
        ('<RemoteControlDoor><doorNo min="0" max="2"/><cmd opt="open"/></RemoteControlDoor>', (1, 2)),
        # An indoor station's (Hikvision-Addons #327, #260; 0 to 16 on a DS-KH9310-WTE1(B), #372): the
        # doors of the door stations it opens, by channel and as it watches or calls, none of its own
        (
            '<RemoteControlDoor><doorNo min="0" max="99"/><cmd opt="open"/><channelNo min="1" max="50"/>'
            '<controlType opt="monitor,calling"/></RemoteControlDoor>',
            (1,),
        ),
        (
            '<RemoteControlDoor><doorNo min="0" max="16">0</doorNo><cmd opt="open"/>'
            '<controlType opt="monitor,calling"/></RemoteControlDoor>',
            (1,),
        ),
    ],
)
def test_the_doors_of_the_remote_door_control(door_doc: str, doors: tuple[int, ...]) -> None:
    document = parse(door_doc)
    assert parse_capabilities(None, document) == IntercomCapabilities(
        doors=doors, doors_listed=True, door_commands=tuple(document.options("cmd"))
    )


@pytest.mark.parametrize("answer", ["not json", '{"CallStatus": "ringing"}', "[]"])
async def test_a_call_status_that_is_not_its_json(
    serve: Callable[[FakeIsapiDevice], Awaitable[TestServer]], answer: str
) -> None:
    device = FakeIsapiDevice("door_station", overrides={CALL_STATUS: (200, answer)})
    server = await serve(device)
    async with aiohttp.ClientSession() as session:
        link = IsapiLink(session, Endpoint("127.0.0.1", server.port), device.username, device.password)
        assert await read_call_status(link) is None


async def test_the_doors_of_an_indoor_station_are_none_of_its_own(
    serve: Callable[[FakeIsapiDevice], Awaitable[TestServer]],
) -> None:
    """Read from the device, the 0 to 99 of an indoor station (Hikvision-Addons #327) make one door."""
    indoor = '<RemoteControlDoor><doorNo min="0" max="99"/><controlType opt="monitor,calling"/></RemoteControlDoor>'
    device = FakeIsapiDevice("door_station", overrides={DOOR_CONTROL: (200, indoor)})
    server = await serve(device)
    async with aiohttp.ClientSession() as session:
        link = IsapiLink(session, Endpoint("127.0.0.1", server.port), device.username, device.password)
        found = await read_capabilities(link)
    assert found is not None
    assert found.doors == (1,)
