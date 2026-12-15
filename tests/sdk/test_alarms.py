"""The alarm channel of port 8000, on a double of a device."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import aiohttp
import pytest

from aiohikvision import DeviceRejected, Forbidden, Unreachable
from aiohikvision.isapi.wire.link import Endpoint
from aiohikvision.sdk import alarms
from aiohikvision.sdk.alarm_frames import OPEN_REQUEST, AlarmCommand
from aiohikvision.sdk.alarms import AlarmChannel, DeviceAlarm, NoticeCode, RawAlarm
from aiohikvision.sdk.frames import Status
from aiohikvision.sdk.link import SdkLink
from tests.fakes import FakeIsapiDevice, FakeSdkDevice
from tests.fakes.sdk import REFUSED
from tests.sdk.test_alarm_frames import KEEPALIVE, ZEROS, device_alarm, frame, notice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

WITHIN = 5
"""Seconds no test needs: one that hangs fails instead."""
MOTION = device_alarm(3, {68: b"\x01"})


@dataclass
class FakeAlarms:
    """The device's side of the channel."""

    statuses: list[int] = field(default_factory=list)
    """What it answers to each request, in order; then that it is done."""
    requests: list[bytes] = field(default_factory=list)
    sent: bytes = b""
    """The frames it sends once the channel is open."""
    drops: bool = False
    """It closes the connection after them."""
    heard: bytes = b""
    """What the library wrote on the channel."""
    gone: asyncio.Event = field(default_factory=asyncio.Event)
    """The library closed the connection."""
    exchanges: asyncio.Queue[bytes] = field(default_factory=asyncio.Queue)
    """The body of each exchange of the session."""
    exchange_status: int = Status.OK

    async def serve(self, body: bytes, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        """Answer a request for the channel, and send the frames."""
        self.requests.append(body)
        status = self.statuses.pop(0) if self.statuses else Status.OK
        writer.write(FakeSdkDevice.frame(status) + (self.sent if status == Status.OK else b""))
        if status == Status.OK and self.drops:
            return
        self.heard = await reader.read()
        self.gone.set()

    def exchange(self, body: bytes) -> tuple[int, bytes]:
        """Answer an exchange of the session."""
        self.exchanges.put_nowait(body)
        return self.exchange_status, b""


@pytest.fixture
async def device() -> AsyncIterator[FakeSdkDevice]:
    """Yield the port 8000 of a device."""
    async with FakeSdkDevice(FakeIsapiDevice("door_station")) as fake:
        yield fake


@pytest.fixture
def fake(device: FakeSdkDevice) -> FakeAlarms:
    """Return what answers the alarm channel."""
    fake = FakeAlarms()
    device.channels[AlarmCommand.OPEN] = fake.serve
    device.handlers[AlarmCommand.EXCHANGE] = fake.exchange
    return fake


@pytest.fixture
async def link(device: FakeSdkDevice) -> AsyncIterator[SdkLink]:
    """Yield a link to the device."""
    async with aiohttp.ClientSession() as session:
        account = {"username": device.isapi.username, "password": device.isapi.password}
        link = SdkLink(session, Endpoint("127.0.0.1", device.port), **account)
        yield link
        await link.close()


async def test_the_alarms_as_they_come(link: SdkLink, fake: FakeAlarms) -> None:
    """Keepalives and zeros are not alarms, an unknown alarm is one, and the client writes nothing back."""
    fake.sent = (
        ZEROS + KEEPALIVE + MOTION + ZEROS + frame(0x191, b"?") + KEEPALIVE + notice(NoticeCode.RINGING)
    )
    async with asyncio.timeout(WITHIN), AlarmChannel(link) as channel:
        read = [await anext(channel) for _ in range(3)]
        assert read[:2] == [DeviceAlarm(3, channels=(1,)), RawAlarm(0x191, b"?")]
        assert isinstance(read[2], alarms.IntercomNotice)
        assert read[2].code == NoticeCode.RINGING
    async with asyncio.timeout(WITHIN):
        await fake.gone.wait()
    assert (fake.requests, fake.heard) == ([OPEN_REQUEST], b"")


async def test_a_channel_the_device_closes(link: SdkLink, fake: FakeAlarms) -> None:
    """The alarms before are read, then its fault is raised, again to whoever asks again."""
    fake.sent, fake.drops = MOTION, True
    async with asyncio.timeout(WITHIN), AlarmChannel(link) as channel:
        assert await anext(channel) == DeviceAlarm(3, channels=(1,))
        for _ in range(2):
            with pytest.raises(Unreachable):
                await anext(channel)


async def test_a_device_that_falls_silent(
    link: SdkLink, fake: FakeAlarms, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A device that went without a word is told by its silence, and its connection is closed."""
    monkeypatch.setattr(alarms, "SILENT_FOR", 0.05)
    channel = AlarmChannel(link)
    await channel.open()
    async with asyncio.timeout(WITHIN):
        with pytest.raises(Unreachable, match="sent nothing"):
            await anext(channel)
        await fake.gone.wait()
    channel.close()


async def test_closing_ends_the_iteration(link: SdkLink, fake: FakeAlarms) -> None:
    """Whoever waits for an alarm meanwhile gets the end, not a fault."""
    channel = AlarmChannel(link)
    await channel.open()

    async def listen() -> list[object]:
        return [alarm async for alarm in channel]

    listening = asyncio.create_task(listen())
    await asyncio.sleep(0)
    channel.close()
    async with asyncio.timeout(WITHIN):
        assert await listening == []
        await fake.gone.wait()
        assert [alarm async for alarm in channel] == []


async def test_a_channel_is_opened_once(link: SdkLink, fake: FakeAlarms) -> None:
    """Reading one that is not open, or opening it again, is a mistake of the program."""
    channel = AlarmChannel(link)
    with pytest.raises(RuntimeError, match="not open"):
        await anext(channel)
    async with channel:
        with pytest.raises(RuntimeError, match="already"):
            await channel.open()
    assert len(fake.requests) == 1
    unopened = AlarmChannel(link)
    unopened.close()
    assert [alarm async for alarm in unopened] == []


# ---------------------------------------------------------------- opening


@pytest.mark.parametrize("status", [REFUSED, 0x0E])
async def test_a_device_without_the_choices(link: SdkLink, fake: FakeAlarms, status: int) -> None:
    """It is asked again without them, as the SDK asks a device whose login does not say it has them."""
    fake.statuses, fake.sent = [status], MOTION
    async with asyncio.timeout(WITHIN), AlarmChannel(link) as channel:
        assert await anext(channel) == DeviceAlarm(3, channels=(1,))
    assert fake.requests == [OPEN_REQUEST, b""]


@pytest.mark.parametrize(
    ("statuses", "fault", "asked"),
    [([0x02], Forbidden, 1), ([0x12], DeviceRejected, 1), ([REFUSED, 0x12], DeviceRejected, 2)],
)
async def test_a_channel_refused(
    link: SdkLink, fake: FakeAlarms, statuses: list[int], fault: type[Exception], asked: int
) -> None:
    """An account without the right, or a device with too many clients, is not asked again."""
    fake.statuses = statuses
    with pytest.raises(fault):
        await AlarmChannel(link).open()
    async with asyncio.timeout(WITHIN):
        await fake.gone.wait()
    assert len(fake.requests) == asked


# -------------------------------------------------------------- exchanges


async def test_the_exchanges_of_the_session(
    link: SdkLink, fake: FakeAlarms, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """They go without a body, even when nobody reads; a refused one is said once and stops nothing."""
    monkeypatch.setattr(alarms, "EXCHANGE_EVERY", 0.01)
    caplog.set_level("DEBUG", alarms.__name__)
    fake.sent, fake.exchange_status = MOTION, REFUSED
    async with asyncio.timeout(WITHIN), AlarmChannel(link) as channel:
        assert [await fake.exchanges.get() for _ in range(3)] == [b""] * 3
        assert await anext(channel) == DeviceAlarm(3, channels=(1,))
    assert caplog.text.count("did not take the exchange") == 1


async def test_an_exchange_a_device_does_not_answer(
    link: SdkLink, fake: FakeAlarms, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """What goes wrong with its connection stays out of the alarms."""
    monkeypatch.setattr(alarms, "EXCHANGE_EVERY", 0.01)
    caplog.set_level("DEBUG", alarms.__name__)
    asked = asyncio.Event()

    async def command(*_: object, **__: object) -> tuple[int, bytes]:
        asked.set()
        msg = "gone"
        raise Unreachable(msg)

    monkeypatch.setattr(link, "command", command)
    async with asyncio.timeout(WITHIN), AlarmChannel(link):
        await asked.wait()
        await asyncio.sleep(0)
    assert "Unreachable (gone)" in caplog.text
    assert fake.exchanges.empty()
