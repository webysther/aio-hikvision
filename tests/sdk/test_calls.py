"""The calls of port 8000, on a double of an indoor station."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import aiohttp
import pytest

from aiohikvision import DeviceRejected, Unreachable, Unsupported
from aiohikvision.isapi.wire.link import Endpoint
from aiohikvision.sdk import calls
from aiohikvision.sdk.call_frames import END_OF_RING, KEEPALIVE_ANSWER, CallPortCommand, ring_signal
from aiohikvision.sdk.calls import Apartment, CallCommand, CallStatus, Ring
from aiohikvision.sdk.frames import Status
from aiohikvision.sdk.link import SdkLink
from aiohikvision.sdk.session import Channel
from tests.fakes import FakeIsapiDevice, FakeSdkDevice
from tests.fakes.sdk import REFUSED
from tests.sdk.test_call_frames import frame, item, signals

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

KEEPALIVE = frame(1001)
ROOM = Apartment(room=3)
WITHIN = 5
"""Seconds no test needs: one that hangs fails instead."""


@dataclass
class FakeStation:
    """The other side of a ring: what the tests make it say, and what it was told."""

    status: int = Status.OK
    """What it answers to whoever opens a ring."""
    opened: bytes = b""
    told: list[bytes] = field(default_factory=list)
    """The frames it got on the ring, in order."""
    writer: asyncio.StreamWriter | None = None
    heard: asyncio.Event = field(default_factory=asyncio.Event)
    gone: asyncio.Event = field(default_factory=asyncio.Event)
    """The library closed the connection."""

    async def serve(self, body: bytes, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        """Answer a ring, and note what comes on it until it is closed."""
        self.opened, self.writer = body, writer
        writer.write(FakeSdkDevice.frame(self.status))
        try:
            while True:
                head = await reader.readexactly(4)
                self.told.append(head + await reader.readexactly(int.from_bytes(head, "big") - 4))
                self.heard.set()
        finally:
            self.gone.set()

    def say(self, *frames: bytes) -> None:
        """Send frames, all at once."""
        assert self.writer is not None
        self.writer.write(b"".join(frames))

    def drop(self) -> None:
        """Close the connection."""
        assert self.writer is not None
        self.writer.close()

    async def hears(self, count: int) -> list[bytes]:
        """Wait until it got so many frames, and return them."""
        async with asyncio.timeout(WITHIN):
            while len(self.told) < count:
                self.heard.clear()
                await self.heard.wait()
        return self.told


@pytest.fixture
async def device() -> AsyncIterator[FakeSdkDevice]:
    """Yield the port 8000 of a device."""
    async with FakeSdkDevice(FakeIsapiDevice("door_station")) as fake:
        yield fake


@pytest.fixture
def station(device: FakeSdkDevice) -> FakeStation:
    """Return what answers the rings."""
    station = FakeStation()
    device.channels[CallPortCommand.RING] = station.serve
    return station


@pytest.fixture
async def link(device: FakeSdkDevice) -> AsyncIterator[SdkLink]:
    """Yield a link to it."""
    async with aiohttp.ClientSession() as session:
        account = {"username": device.isapi.username, "password": device.isapi.password}
        link = SdkLink(session, Endpoint("127.0.0.1", device.port), **account)
        yield link
        await link.close()


# -------------------------------------------------------------------- ring


async def test_a_call_answered_and_ended_by_them(link: SdkLink, station: FakeStation) -> None:
    """The ring carries the apartment; every signal is answered as the SDK does; the end stays known."""
    async with Ring(link, ROOM) as ring:
        assert await station.hears(1) == [ring_signal(CallCommand.REQUEST, ROOM)]
        assert station.opened == bytes((0, 0x84)) + bytes(130)
        station.say(signals(item(2)))
        assert await ring.wait(WITHIN) is CallCommand.ANSWER
        assert (ring.answered, ring.over) == (True, False)
        station.say(signals(item(5)))
        assert await ring.wait(WITHIN) is CallCommand.HANG_UP
        assert await ring.wait(WITHIN) is CallCommand.HANG_UP
        assert (ring.answered, ring.over) == (True, True)
    await station.gone.wait()
    assert station.told[1:] == [KEEPALIVE_ANSWER, KEEPALIVE_ANSWER, END_OF_RING]


@pytest.mark.parametrize(
    ("number", "signal"),
    [(3, CallCommand.REJECT), (4, CallCommand.BELL_TIMEOUT), (6, CallCommand.DEVICE_ON_CALL)],
)
async def test_a_call_nobody_takes(
    link: SdkLink, station: FakeStation, number: int, signal: CallCommand
) -> None:
    """It is over: nothing is left to cancel."""
    async with Ring(link) as ring:
        station.say(signals(item(number)))
        assert await ring.wait(WITHIN) is signal
        assert (ring.answered, ring.over) == (False, True)
    await station.gone.wait()
    assert station.told == [ring_signal(CallCommand.REQUEST), KEEPALIVE_ANSWER, END_OF_RING]


async def test_a_ring_is_cancelled(link: SdkLink, station: FakeStation) -> None:
    """Closing it before anybody answers cancels it, once, and tells whoever waits."""
    ring = Ring(link, ROOM)
    await ring.open()
    waiting = asyncio.create_task(ring.wait())
    await station.hears(1)
    await ring.close()
    await ring.close()
    assert await waiting is CallCommand.CANCEL
    await station.gone.wait()
    assert station.told[1:] == [ring_signal(CallCommand.CANCEL, ROOM), END_OF_RING]


async def test_an_answered_call_is_hung_up(link: SdkLink, station: FakeStation) -> None:
    """Closing it after the answer hangs up."""
    async with Ring(link) as ring:
        station.say(signals(item(2)))
        await ring.wait(WITHIN)
    await station.gone.wait()
    assert station.told[2:] == [ring_signal(CallCommand.HANG_UP), END_OF_RING]


async def test_whoever_rings_is_cancelled(link: SdkLink, station: FakeStation) -> None:
    """The indoor station stops ringing with the task that made it ring."""

    async def ring_them() -> None:
        async with Ring(link) as ring:
            await ring.wait()

    ringing = asyncio.create_task(ring_them())
    await station.hears(1)
    ringing.cancel()
    with pytest.raises(asyncio.CancelledError):
        await ringing
    await station.gone.wait()
    assert station.told[1:] == [ring_signal(CallCommand.CANCEL), END_OF_RING]


async def test_whoever_opens_is_cancelled(
    link: SdkLink, station: FakeStation, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A request that may have left is cancelled too."""
    send = Channel.send

    async def send_and_stop(channel: Channel, sent: bytes) -> None:
        await send(channel, sent)
        monkeypatch.undo()
        raise asyncio.CancelledError

    monkeypatch.setattr(Channel, "send", send_and_stop)
    with pytest.raises(asyncio.CancelledError):
        await Ring(link).open()
    await station.gone.wait()
    assert station.told == [
        ring_signal(CallCommand.REQUEST),
        ring_signal(CallCommand.CANCEL),
        END_OF_RING,
    ]


async def test_nothing_happens_yet(link: SdkLink, station: FakeStation) -> None:
    """A wait that ends leaves the ring as it was; what says nothing is not handed on."""
    async with Ring(link) as ring:
        station.say(KEEPALIVE, frame(1000), signals(item(99)), bytes.fromhex("00000006ffff"))
        with pytest.raises(TimeoutError):
            await ring.wait(0.05)
        assert not ring.over
        assert (await station.hears(3))[1:] == [KEEPALIVE_ANSWER] * 2
        station.say(signals(item(2)))
        assert await ring.wait(WITHIN) is CallCommand.ANSWER


async def test_the_connection_is_lost(link: SdkLink, station: FakeStation) -> None:
    """Whoever waits is told, each time; closing does not raise."""
    async with Ring(link) as ring:
        await station.hears(1)
        station.drop()
        for _ in range(2):
            with pytest.raises(Unreachable):
                await ring.wait(WITHIN)
        assert ring.over


async def test_closing_a_broken_connection(
    link: SdkLink, station: FakeStation, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The goodbye that cannot leave is no error: there is nothing left to end."""

    async def broken(_channel: Channel, _sent: bytes) -> None:
        msg = "ConnectionResetError: "
        raise Unreachable(msg)

    async with Ring(link):
        await station.hears(1)
        monkeypatch.setattr(Channel, "send", broken)
    await station.gone.wait()
    assert len(station.told) == 1


async def test_the_device_gives_up(link: SdkLink, station: FakeStation) -> None:
    """A status that is a failure for the SDK is one here."""
    async with Ring(link) as ring:
        station.say(frame(1003))
        with pytest.raises(DeviceRejected, match="status 1003"):
            await ring.wait(WITHIN)


async def test_a_device_gone_without_a_word(
    link: SdkLink, station: FakeStation, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Silence is the end of the call of a device that kept it alive before."""
    monkeypatch.setattr(calls, "SILENT_FOR", 0.05)
    async with Ring(link) as ring:
        with pytest.raises(TimeoutError):
            await ring.wait(0.1)  # it never sent a keepalive: its silence says nothing
        station.say(KEEPALIVE)
        with pytest.raises(Unreachable, match="said nothing"):
            await ring.wait(WITHIN)


async def test_a_device_that_refuses(link: SdkLink, station: FakeStation) -> None:
    """Its refusal is raised, and nothing stays open."""
    station.status = REFUSED
    ring = Ring(link)
    with pytest.raises(Unsupported):
        await ring.open()
    assert ring.over
    await ring.close()
    await station.gone.wait()
    assert station.told == []


async def test_a_ring_is_one_call(link: SdkLink, station: FakeStation) -> None:
    """Opening it again is an error of the program."""
    async with Ring(link) as ring:
        await station.hears(1)
        with pytest.raises(RuntimeError, match="make another"):
            await ring.open()


def test_an_apartment_that_cannot_be(link: SdkLink) -> None:
    """It is refused before anything is sent."""
    with pytest.raises(ValueError, match="cannot carry"):
        Ring(link, Apartment(room=70000))


# ------------------------------------------------------- the call it is in


async def test_a_command_of_the_call(device: FakeSdkDevice, link: SdkLink) -> None:
    """It carries what to do; a refusal is raised."""
    asked: list[bytes] = []
    status = int(Status.OK)

    def handle(body: bytes) -> tuple[int, bytes]:
        asked.append(body)
        return status, b""

    device.handlers[CallPortCommand.SIGNAL] = handle
    await calls.send_call_signal(link, CallCommand.ANSWER)
    assert asked == [bytes((0, 0x88, 0, 0, 0, 0, 0, 2)) + bytes(128)]
    status = REFUSED
    with pytest.raises(Unsupported):
        await calls.send_call_signal(link, CallCommand.HANG_UP)


async def test_where_the_call_stands(device: FakeSdkDevice, link: SdkLink) -> None:
    """The state is read from its answer; a refusal is raised."""
    answer = (int(Status.OK), bytes((0, 0x84, 0, 0, 2)) + bytes(127))
    device.handlers[CallPortCommand.STATUS] = lambda body: (REFUSED, b"") if body else answer
    assert await calls.read_call_status(link) is CallStatus.RINGING
    device.handlers[CallPortCommand.STATUS] = lambda _: (REFUSED, b"")
    with pytest.raises(Unsupported):
        await calls.read_call_status(link)
