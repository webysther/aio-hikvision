"""What the device's objects do through port 8000 that they cannot over HTTP, on a double of it."""

from __future__ import annotations

import asyncio
import struct
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

import aiohttp
import pytest

import aiohikvision
from aiohikvision import EventSource, TalkEnd, Unreachable, Unsupported
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.models.calls import CallStatus
from aiohikvision.sdk.alarm_frames import AlarmCommand, NoticeCode
from aiohikvision.sdk.alarms import IntercomNotice
from aiohikvision.sdk.call_frames import CallPortCommand
from aiohikvision.sdk.frames import Status
from aiohikvision.sdk.intercom_frames import IntercomCommand
from aiohikvision.sdk.voice_frames import VoiceCodec, VoiceCommand
from aiohikvision.services.intercom import Intercom
from aiohikvision.services.intercom.call_signal import CallCommand
from aiohikvision.services.intercom.indoor import Indoor
from tests.fakes import FakeIsapiDevice, FakeSdkDevice
from tests.sdk.test_alarm_frames import device_alarm, frame, notice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from aiohikvision import DoorStation, Hikvision

DOOR = "/ISAPI/AccessControl/RemoteControl/door/1"


@pytest.fixture
async def device() -> AsyncIterator[FakeSdkDevice]:
    """Yield the port 8000 of a door station."""
    async with FakeSdkDevice(FakeIsapiDevice("door_station")) as fake:
        yield fake


@asynccontextmanager
async def connected(device: FakeSdkDevice) -> AsyncIterator[tuple[Hikvision, DoorStation]]:
    """Connect to it."""
    account = (device.isapi.username, device.isapi.password)
    async with aiohikvision.connect("127.0.0.1", *account, port=device.port, sdk=True) as hik:
        assert hik.door_station is not None
        yield hik, hik.door_station


async def test_a_door_without_its_isapi_request(device: FakeSdkDevice) -> None:
    """The port's command opens it only when the device has no ISAPI request: never both."""
    opened: list[bytes] = []

    def unlock(body: bytes) -> tuple[int, bytes]:
        opened.append(body)
        return Status.OK, b""

    device.handlers[IntercomCommand.UNLOCK] = unlock
    async with connected(device) as (_, door):
        await door.open_door(1)
        assert opened == []
        device.answers[DOOR] = (0x0D, b"")
        await door.open_door(1)
        assert len(opened) == 1
        device.answers[DOOR] = (Status.BUSY, b"")
        with pytest.raises(aiohikvision.DeviceRejected):
            await door.open_door(1)
    assert len(opened) == 1


async def test_a_notice_needs_the_port(device: FakeSdkDevice) -> None:
    """It is sent through port 8000, and says how to connect when the device is reached over HTTP."""
    device.handlers[IntercomCommand.NOTICE] = lambda _: (Status.OK, b"")
    async with connected(device) as (hik, _):
        assert await Indoor(hik.device.link).notify("Front door", "A parcel")
    assert device.commands.count(IntercomCommand.NOTICE) == 1
    async with aiohttp.ClientSession() as session:
        over_http = IsapiLink(session, Endpoint("127.0.0.1", 80), "admin", "x")
        with pytest.raises(Unsupported, match="sdk=True"):  # nothing is sent
            await Indoor(over_http).notify("Front door", "A parcel")


async def _listen(_body: bytes, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    """Open the voice, and take what is said until it ends."""
    writer.write(FakeSdkDevice.frame(Status.OK))
    await reader.read()


async def test_talking_through_the_port(device: FakeSdkDevice) -> None:
    """The talk of a door station is the same for who talks, and ends with it."""
    device.channels[VoiceCommand.TALK] = _listen
    ends: list[TalkEnd] = []
    async with connected(device) as (_, door):
        assert door.info is not None
        assert door.info.talk is not None
        assert door.info.talk.codec == "G.711ulaw"
        talk = await door.talk(ends.append, on_sound=lambda _: None)
        talk.send(b"\xff" * 160)
        assert talk.sent == 160
        await talk.close(TalkEnd.STOPPED)
        assert door.talking is None
    assert ends == [TalkEnd.STOPPED]


async def test_a_voice_in_another_codec(device: FakeSdkDevice) -> None:
    """The library sends G.711 only: such a device has no talk."""
    device.handlers[VoiceCommand.CODEC] = lambda _: (Status.OK, bytes((VoiceCodec.AAC,)))
    async with connected(device) as (_, door):
        assert door.info is not None
        assert door.info.talk is None


STATUS_PATH = "/ISAPI/VideoIntercom/callStatus?format=json"
SIGNAL_PATH = "/ISAPI/VideoIntercom/callSignal?format=json"


async def test_where_a_call_stands(device: FakeSdkDevice) -> None:
    """The port's command is asked when ISAPI does not say; one that refuses both says nothing."""
    ringing = b"\x00\x84\x00\x00\x02".ljust(132, b"\0")
    async with connected(device) as (hik, door):
        device.answers[STATUS_PATH] = (Status.OK, b'{"CallStatus": {"status": "idle"}}')
        assert await door.call_status() is CallStatus.IDLE
        assert CallPortCommand.STATUS not in device.commands
    async with connected(device) as (hik, door):
        device.answers[STATUS_PATH] = (0x0D, b"")
        assert await door.call_status() is None
        device.handlers[CallPortCommand.STATUS] = lambda _: (Status.OK, ringing)
        assert await Indoor(hik.device.link).call_status() is CallStatus.RINGING


async def test_a_command_to_the_call(device: FakeSdkDevice) -> None:
    """The port's own is sent only when the device has no ISAPI request for it."""
    device.handlers[CallPortCommand.SIGNAL] = lambda _: (Status.OK, b"")
    async with connected(device) as (hik, _):
        indoor = Indoor(hik.device.link)
        await indoor.answer_call()
        assert CallPortCommand.SIGNAL not in device.commands
        device.answers[SIGNAL_PATH] = (0x0D, b"")
        await indoor.hang_up()
        assert device.commands.count(CallPortCommand.SIGNAL) == 1
    async with aiohttp.ClientSession() as session:
        over_http = IsapiLink(session, Endpoint("127.0.0.1", 80), "admin", "x")
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(over_http, "call", _unsupported)
            with pytest.raises(Unsupported):
                await Indoor(over_http).hang_up()


async def _unsupported(*_args: object, **_kwargs: object) -> None:
    """Answer as a device without the request."""
    raise Unsupported


async def _refuse_the_ring(_body: bytes, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    """Accept the ring, then have somebody refuse it."""
    writer.write(FakeSdkDevice.frame(Status.OK))
    request = await reader.readexactly(144)
    writer.write(struct.pack(">III", 148, 1000, 1) + request[8:12] + struct.pack(">I", 3) + request[16:])
    await reader.read()


async def test_ringing_an_indoor_station(device: FakeSdkDevice) -> None:
    """It rings while somebody waits, and says what the household did."""
    device.channels[CallPortCommand.RING] = _refuse_the_ring
    async with connected(device) as (hik, _), Indoor(hik.device.link).ring(room=3, floor=2) as ring:
        assert await ring.wait(within=5) is CallCommand.REJECT


MOTION = device_alarm(3, {68: b"\x01"})


def _reports(device: FakeSdkDevice, *alarms: bytes, stays: bool = True) -> list[bytes]:
    """Have the device send alarms to each who listens; return the requests it got."""
    asked: list[bytes] = []

    async def serve(body: bytes, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        asked.append(body)
        writer.write(FakeSdkDevice.frame(Status.OK) + b"".join(alarms))
        if stays:
            await reader.read()

    device.channels[AlarmCommand.OPEN] = serve
    return asked


def _tells_the_time(device: FakeSdkDevice, local_time: str) -> None:
    """Have the device's clock say a time."""
    document = f"<Time><timeMode>NTP</timeMode><localTime>{local_time}</localTime></Time>"
    device.answers["/ISAPI/System/time"] = (Status.OK, document.encode())


async def _turned_on(device: FakeSdkDevice, count: int) -> list[EventSource]:
    """Return the first events that turn on in ``hik.events``."""
    async with connected(device) as (hik, _):
        assert hik.events is not None
        watching = hik.events.watch()
        seen = [(await asyncio.wait_for(anext(watching), 30))[0] for _ in range(count)]
        assert hik.events.connected
        await watching.aclose()
    return seen


async def test_events_come_through_the_port(device: FakeSdkDevice) -> None:
    """Motion, an input and a ring turn on in ``hik.events``, as from the alert stream."""
    _tells_the_time(device, "2026-01-02T03:04:04+05:00")
    unknown = frame(0x999, b"\1" * 20)
    _reports(device, MOTION, device_alarm(0, {4: b"\x02"}), unknown, notice(NoticeCode.RINGING))
    seen = await _turned_on(device, 3)
    assert seen == [EventSource("vmd", 1), EventSource("io", 2), EventSource("doorbell", 1)]
    assert seen[0].kind == "motion"


async def test_a_ring_of_before_does_not_ring(device: FakeSdkDevice) -> None:
    """A DS-KD8003 sends alarms of hours ago again: by its own clock, that ring is over."""
    _tells_the_time(device, "2026-01-02T04:50:00+05:00")
    _reports(device, notice(NoticeCode.RINGING), MOTION)
    assert await _turned_on(device, 1) == [EventSource("vmd", 1)]


async def test_a_ring_of_a_device_without_a_clock(device: FakeSdkDevice) -> None:
    """Nothing tells an old ring from a new one once the channel is open for a while: it rings."""
    device.answers["/ISAPI/System/time"] = (0x0D, b"")

    async def serve(_body: bytes, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        writer.write(FakeSdkDevice.frame(Status.OK))
        await asyncio.sleep(0.05)
        writer.write(notice(NoticeCode.RINGING))
        await reader.read()

    device.channels[AlarmCommand.OPEN] = serve
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("aiohikvision.isapi.wire.feed.REPLAY_WINDOW", 0.0)
        assert await _turned_on(device, 1) == [EventSource("doorbell", 1)]


async def test_events_are_listened_to_again(device: FakeSdkDevice, monkeypatch: pytest.MonkeyPatch) -> None:
    """A channel the device closed is opened again, and the monitor says it was closed meanwhile."""
    monkeypatch.setattr("aiohikvision.isapi.wire.feed.BACKOFF_FIRST", 0.0)
    asked = _reports(device, stays=False)
    async with connected(device) as (hik, _):
        assert hik.events is not None
        events = hik.events
        states: list[bool] = []
        again = asyncio.Event()

        def changed() -> None:
            states.append(events.connected)
            if len(asked) > 1:
                again.set()

        events.subscribe(changed)
        running = asyncio.create_task(events.run())
        await asyncio.wait_for(again.wait(), 30)
        running.cancel()
    assert states[:3] == [True, False, True]


async def test_the_alarms_of_an_intercom(device: FakeSdkDevice) -> None:
    """The door station tells them over the port only."""
    _reports(device, notice(NoticeCode.TAMPER), stays=False)
    async with connected(device) as (_, door), door.alarms() as alarms:
        alarm = await anext(alarms)
        assert isinstance(alarm, IntercomNotice)
        assert alarm.code == NoticeCode.TAMPER
        with pytest.raises(Unreachable):
            await anext(alarms)
    async with aiohttp.ClientSession() as session:
        over_http = IsapiLink(session, Endpoint("127.0.0.1", 80), "admin", "x")
        with pytest.raises(Unsupported, match="sdk=True"):
            Intercom(over_http).alarms()
