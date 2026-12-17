"""What the Hikvision Doorbell add-on (Hikvision-Addons) asks an indoor station, as the library asks it.

The add-on commands an indoor station's calls, doors, scene and alarm over ISAPI, sent through
Hikvision's SDK, and hands the SDK a structure to ring it or to show it a notice; the library sends the
same requests over HTTP, and the same fields through port 8000 (``connect(..., sdk=True)``). Its
Asterisk guide registers with an indoor station as an extension, as ``indoor_extension()`` does. The
indoor station is the one of ``tests/isapi/test_indoor_station.py``.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
from dataclasses import replace
from typing import TYPE_CHECKING, Final

import pytest

import aiohikvision
from aiohikvision import CallServer, Scene, Transport, indoor_extension
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.sdk.call_frames import CallPortCommand
from aiohikvision.sdk.frames import Status
from aiohikvision.sdk.intercom_frames import IntercomCommand
from aiohikvision.services.intercom.indoor import ALARM_PATH
from tests.fakes import FakeIsapiDevice, FakeSdkDevice
from tests.fakes.served import connect, writes
from tests.fakes.sip_server import FakeSipServer
from tests.isapi.test_indoor_station import alarm_document, indoor_station
from tests.test_calls import HOST, until

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

    from aiohikvision import IndoorStation

type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]

WITHIN: Final = 30
"""Seconds no test needs: one that hangs fails instead."""
RING_FRAME: Final = 144
"""The bytes of a ring the library sends on its connection: their count and size, then one signal."""
PICTURE: Final = b"\xff\xd8\xff\xe0" + bytes(200) + b"\xff\xd9"
"""A JPEG, as far as a notice looks at one: its start and its end."""
SECRET: Final = "REDACTED-1"  # noqa: S105  # an invented one
"""The registration password of the indoor station."""


@contextlib.asynccontextmanager
async def through_the_port(device: FakeSdkDevice) -> AsyncIterator[IndoorStation]:
    """Connect to the indoor station through its port 8000."""
    account = (device.isapi.username, device.isapi.password)
    async with aiohikvision.connect("127.0.0.1", *account, port=device.port, sdk=True) as hik:
        assert hik.indoor_station is not None
        yield hik.indoor_station


@pytest.mark.parametrize(
    ("command", "written"),
    [("answer_call", "answer"), ("reject_call", "reject"), ("hang_up", "hangUp")],
)
async def test_the_commands_of_its_call(serve: Serve, command: str, written: str) -> None:
    """Each command is one ``callSignal`` of its ``cmdType`` alone.

    The add-on's answer, reject and hang up buttons send an indoor station the same documents.
    """
    fake = indoor_station()
    server = await serve(fake)
    async with connect(fake, server) as hik:
        assert hik.indoor_station is not None
        await getattr(hik.indoor_station, command)()
    assert [(path, json.loads(body)) for path, body in writes(fake)] == [
        ("/ISAPI/VideoIntercom/callSignal?format=json", {"CallSignal": {"cmdType": written}})
    ]


async def test_it_opens_the_door_of_its_door_station(serve: Serve) -> None:
    """Door 1 is opened from the monitor of channel 1: one document, in ISAPI's namespace.

    The add-on's switch of the first door of an indoor station sends the same elements, in the same
    order, without the namespace and version of the root.
    """
    fake = indoor_station()
    server = await serve(fake)
    async with connect(fake, server) as hik:
        assert hik.indoor_station is not None
        await hik.indoor_station.open_door(1)
    assert writes(fake) == [
        (
            "/ISAPI/AccessControl/RemoteControl/door/1",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<RemoteControlDoor version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">'
            "<channelNo>1</channelNo><cmd>open</cmd><controlType>monitor</controlType></RemoteControlDoor>",
        )
    ]


@pytest.mark.parametrize(
    ("scene", "written"),
    [(Scene.AT_HOME, "atHome"), (Scene.OUT, "goOut"), (Scene.ASLEEP, "goToBed"), (Scene.CUSTOM, "custom")],
)
async def test_each_scene_is_one_write(serve: Serve, scene: Scene, written: str) -> None:
    """A scene is one ``nowMode`` written, in the device's word, and read back as that scene.

    The add-on's at home, go out, go to bed and custom buttons write the same ``nowMode``, at the same
    place. The indoor station is at home before: that one is written all the same.
    """
    fake = indoor_station()
    server = await serve(fake)
    async with connect(fake, server) as hik:
        assert hik.indoor_station is not None
        await hik.indoor_station.set_scene(scene)
        assert await hik.indoor_station.read_scene() is scene
    ((path, body),) = writes(fake)  # after the read back: writes() forgets the documents
    assert (path, parse(body).text("nowMode")) == ("/ISAPI/VideoIntercom/scene/nowMode", written)


@pytest.mark.parametrize(
    ("armed", "before", "written"),
    [
        (True, "closeAlarm", "setupAlarm"),
        (False, "setupAlarm", "closeAlarm"),
        (False, "closeAlarm", "closeAlarm"),
    ],
)
async def test_its_alarm_armed_and_disarmed(serve: Serve, armed: bool, before: str, written: str) -> None:
    """Arming is one ``setupAlarm`` written, disarming one ``closeAlarm``, cased so; each is read back.

    The add-on's set up and close alarm buttons write the same commands, at the same place, whatever
    the alarm's state. An alarm already disarmed, as the indoor station starts, is disarmed all the
    same: one ``closeAlarm`` written, as a scene already chosen is. Reading the alarm back would take
    any case: the command written is what pins it.
    """
    fake = indoor_station()
    fake.documents[ALARM_PATH] = alarm_document(before)
    server = await serve(fake)
    async with connect(fake, server) as hik:
        assert hik.indoor_station is not None
        await hik.indoor_station.set_alarm(armed=armed)
        assert await hik.indoor_station.read_alarm() is armed
    ((path, body),) = writes(fake)  # after the read back: writes() forgets the documents
    assert (path, parse(body).text("commandType")) == ("/ISAPI/SecurityCP/AlarmControlByPhone", written)


async def test_ringing_an_apartment() -> None:
    """A ring asks for a call to the building, unit, floor and room given, and the apartment's main station.

    The add-on hands Hikvision's SDK the same numbers (``send_call_to_device(floor, room, building,
    unit)``): its unit is the library's ``entrance``, and the station of the apartment is the first, 0.
    """
    async with FakeSdkDevice(indoor_station()) as device:
        asked: asyncio.Future[bytes] = asyncio.get_running_loop().create_future()

        async def ring(_body: bytes, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
            writer.write(FakeSdkDevice.frame(Status.OK))
            asked.set_result(await reader.readexactly(RING_FRAME))
            await reader.read()

        device.channels[CallPortCommand.RING] = ring
        async with through_the_port(device) as indoor, indoor.ring(floor=2, room=3, building=4, entrance=5):
            sent = await asyncio.wait_for(asked, WITHIN)
    # Its size (144) and one signal: the signal's size (136) and version (0), a request (0), then
    # project 0, building 4, entrance 5, floor 2, room 3, station 0 and unit type 0
    head = "00000090 00000001 0088 0000 00000000"
    assert sent == bytes.fromhex(f"{head} 0000 0004 0005 0002 0003 0000 00") + bytes(115)


async def test_a_notice_with_a_picture() -> None:
    """Its title and text fill their fields; it is a notification (4) with one picture, which comes last.

    The add-on hands Hikvision's SDK the same title (``byNoticeTheme``), text (``byNoticeDetail``),
    level and picture for ``send_notice("Front door|A parcel", picture)``: a notice of its own kind,
    rather than an alarm (3).
    """
    shown: list[bytes] = []

    def show(body: bytes) -> tuple[int, bytes]:
        shown.append(body)
        return Status.OK, b""

    async with FakeSdkDevice(indoor_station()) as device:
        device.handlers[IntercomCommand.NOTICE] = show
        async with through_the_port(device) as indoor:
            await indoor.notify("Front door", "A parcel", picture=PICTURE)
    (body,) = shown
    assert body[44:108] == b"Front door".ljust(64, b"\0")
    assert body[108:1132] == b"A parcel".ljust(1024, b"\0")
    assert body[1132:1134] == bytes((4, 1))
    assert body[1480:] == PICTURE


async def test_registering_as_its_extension() -> None:
    """Extension 5 registers as 10000000005 for 600 seconds, telling in XML the device it is.

    The Asterisk guide of the add-on registers with an indoor station the same way
    (``hikvision_register.py``): the same number, ``Expires`` and ``Content-Type``, and a ``regXML`` of
    the same elements, with its version and the serial number an indoor station looks for.
    """
    other = FakeSipServer(user="10000000005", password=SECRET)
    port = await other.start()
    calls = CallServer(Transport(local_addr=(HOST, 0)), advertise=HOST)
    await calls.start()
    try:
        extension = calls.register(replace(indoor_extension(HOST, SECRET), port=port))
        await until(lambda: extension.registered)
    finally:
        await calls.stop()
        other.stop()
    first = other.requests[0]
    assert (first.get_header("to"), first.get_header("expires"), first.get_header("content-type")) == (
        f"<sip:10000000005@{HOST}:{port}>",
        "600",
        "text/xml",
    )
    document = parse(first.text)
    assert (document.name, [element.name for element in document.children()]) == (
        "regXML",
        ["version", "regDevName", "regDevSerial", "regDevMacAddr"],
    )
    assert (document.text("version"), document.text("regDevSerial")) == ("V2.0.0", "Q12345678")
