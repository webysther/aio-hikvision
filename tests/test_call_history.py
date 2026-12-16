"""The history of the calls: what it writes of each, its pictures, and what it forgets."""

from __future__ import annotations

import asyncio
import stat
import time
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import pytest

from aiohikvision import Call, CallHistory, CallOutcome, CallServer, CallState, EndReason, Transport
from aiohikvision.isapi.wire.faults import Unreachable
from tests.fakes import FakeDoorStation

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

DOOR = "192.0.2.10"
HOST = "127.0.0.1"
JPEG = b"\xff\xd8picture\xff\xd9"


def ringing(call_id: str = "call-1", ago: float = 0) -> Call:
    """Return a call that started some seconds ago."""
    return Call(id=call_id, door=DOOR, callee="200", caller="Gate", started_at=time.monotonic() - ago)


def ended(call: Call, reason: EndReason) -> Call:
    """End a call now."""
    call.state, call.end_reason, call.ended_at = CallState.ENDED, reason, time.monotonic()
    return call


@pytest.fixture
async def history(tmp_path: Path) -> AsyncIterator[CallHistory]:
    """Give an open history without pictures."""
    history = CallHistory(tmp_path / "calls.db")
    await history.open()
    yield history
    await history.close()


async def test_a_call_from_its_ring_to_its_end(history: CallHistory) -> None:
    """One call is one entry, whose times are those of the clock on the wall."""
    before = datetime.now(UTC)
    call = ringing(ago=10)
    history.take(call)
    after = datetime.now(UTC)
    (rings,) = await history.calls()
    assert (rings.door, rings.caller, rings.callee) == (DOOR, "Gate", "200")
    assert rings.outcome is None
    assert rings.answered_at is None
    assert rings.ended_at is None
    assert not rings.has_picture
    moment = timedelta(milliseconds=1)  # what reading two clocks one after the other is off by
    assert before - moment <= rings.started_at + timedelta(seconds=10) <= after + moment

    call.state, call.answered_at = CallState.ANSWERED, time.monotonic() - 5
    history.take(call)
    history.take(ended(call, EndReason.DOOR_HUNG_UP))
    history.take(call)  # a late word of the door about it
    (over,) = await history.calls()
    assert over.id == rings.id
    assert over.outcome is CallOutcome.ANSWERED
    assert over.answered_at is not None
    assert over.ended_at is not None
    assert over.started_at < over.answered_at < over.ended_at


@pytest.mark.parametrize(
    ("reason", "outcome"),
    [
        (EndReason.REJECTED, CallOutcome.REJECTED),
        (EndReason.CANCELLED, CallOutcome.MISSED),
        (EndReason.STOPPED, CallOutcome.MISSED),
    ],
)
async def test_a_call_nobody_answered(history: CallHistory, reason: EndReason, outcome: CallOutcome) -> None:
    """Refused is not missed."""
    call = ringing()
    history.take(call)
    history.take(ended(call, reason))
    assert [past.outcome for past in await history.calls()] == [outcome]


async def test_the_latest_first(history: CallHistory) -> None:
    """A Call-ID used again is another call; a limit keeps the latest."""
    for ago in (30, 20, 10):
        call = ringing(ago=ago)
        history.take(call)
        history.take(ended(call, EndReason.CANCELLED))
    calls = await history.calls()
    assert len({call.id for call in calls}) == 3
    assert [call.started_at for call in calls] == sorted((c.started_at for c in calls), reverse=True)
    assert await history.calls(1) == calls[:1]
    assert await history.remove(calls[0].id)
    assert not await history.remove(calls[0].id)
    assert await history.calls() == calls[1:]
    assert await history.clear() == 2
    assert await history.calls() == ()


async def test_the_picture_of_a_call(tmp_path: Path) -> None:
    """It is taken once, as it rings, and kept with its call in a file of its owner only."""
    asked: list[str] = []

    async def picture(call: Call) -> bytes:
        asked.append(call.id)
        return JPEG

    path = tmp_path / "calls.db"
    history = CallHistory(path, picture=picture)
    await history.open()
    call = ringing()
    history.take(call)
    history.take(ended(call, EndReason.CANCELLED))
    await history.close()
    assert asked == ["call-1"]
    assert stat.S_IMODE(path.stat().st_mode) == 0o600

    again = CallHistory(path)  # the next run of the program
    await again.open()
    (past,) = await again.calls()
    assert past.has_picture
    assert await again.picture(past.id) == JPEG
    assert await again.picture("another") is None
    await again.close()


async def test_a_picture_that_fails(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    """The call is kept without it."""

    async def picture(_call: Call) -> bytes:
        msg = "timed out"
        raise Unreachable(msg)

    history = CallHistory(tmp_path / "calls.db", picture=picture)
    await history.open()
    history.take(ringing())
    async with asyncio.timeout(30):
        while "without its picture" not in caplog.text:  # noqa: ASYNC110 (polls the log)
            await asyncio.sleep(0.01)
    (past,) = await history.calls()
    assert not past.has_picture
    assert await history.picture(past.id) is None
    await history.close()


async def test_old_calls_are_forgotten(tmp_path: Path) -> None:
    """Those older than ``keep`` go when the file opens and at each call; None keeps them."""
    path = tmp_path / "calls.db"
    history = CallHistory(path, keep=None)
    await history.open()
    for call_id, days in (("old", 8), ("recent", 2)):
        history.take(ringing(call_id, ago=timedelta(days=days).total_seconds()))
    assert len(await history.calls()) == 2
    await history.close()

    week = CallHistory(path, keep=timedelta(days=7))
    await week.open()
    assert len(await week.calls()) == 1
    week.keep = timedelta(days=1)
    week.take(ringing("new"))
    assert len(await week.calls()) == 1
    await week.close()


async def test_a_file_that_cannot_be_written(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    """The call goes on, and the log says it was not kept."""
    history = CallHistory(tmp_path / "calls.db")  # never opened
    history.take(ringing())
    await history.close()
    assert "was not written in the history: the history is not open" in caplog.text


async def test_as_the_listener_of_a_call_server(tmp_path: Path) -> None:
    """A door that rings and gives up, over SIP on loopback, is a missed call."""
    history = CallHistory(tmp_path / "calls.db")
    await history.open()
    server = CallServer(
        Transport(local_addr=(HOST, 0), allowed_hosts={HOST}), advertise=HOST, on_change=history.take
    )
    await server.start()
    udp = server.transport._udp_transport
    assert udp is not None
    door = FakeDoorStation(HOST)
    await door.start((HOST, int(udp.get_extra_info("sockname")[1])))
    try:
        call = door.call("200")
        await asyncio.wait_for(call.ringing.wait(), 30)
        call.cancel()
        async with asyncio.timeout(30):
            while server.current(HOST) is not None:  # noqa: ASYNC110 (polls state)
                await asyncio.sleep(0.01)
        (past,) = await history.calls()
        assert past.outcome is CallOutcome.MISSED
        assert past.callee == "200"
    finally:
        await door.stop()
        await server.stop()
        await history.close()


async def test_closing_after_everything_was_written(tmp_path: Path) -> None:
    """Writes that just ended, before the event loop forgot them, do not hold the close for ever."""
    history = CallHistory(tmp_path / "calls.db")
    await history.open()
    history.take(ringing())
    (writing,) = history._tasks
    closed: list[asyncio.Task[None]] = []
    # Added before the history's own, this runs the close while its write is done and still listed
    writing.remove_done_callback(history._tasks.discard)
    writing.add_done_callback(lambda _: closed.append(asyncio.create_task(history.close())))
    await writing
    await asyncio.sleep(0)
    await asyncio.wait_for(closed[0], 30)
    assert not history._tasks
