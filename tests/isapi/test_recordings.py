"""The clock a device searches its recordings in, learned, and the searches shared between callers.

The clocks of ``services.media`` are the test's: ``datetime.now`` and ``time.monotonic`` move only
when the test moves them.
"""

from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

from aiohikvision import Recording, SearchClock
from aiohikvision.behaviours import Behaviours
from aiohikvision.isapi.wire.faults import DeviceRejected
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.parsers.media import SEARCH, TIME, isapi_time
from aiohikvision.services import media as media_service
from aiohikvision.services.media import (
    NOW_TOLERANCE,
    OFFSET_TTL,
    PAST_SEARCH_SECONDS,
    RECENT_SEARCH_SECONDS,
    Recordings,
)

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.isapi.wire.xmlview import XmlNode

NOW = datetime(2026, 11, 27, 15, 48, tzinfo=UTC)
TRACK = "101"
WALL = timedelta(hours=2)
"""How far the clock of the device of most tests is ahead of UTC."""


@dataclass
class Clock:
    """The time ``services.media`` reads: the present in UTC, and a monotonic clock."""

    now: datetime = NOW
    monotonic: float = 1000.0

    def advance(self, seconds: float) -> None:
        """Move both clocks on."""
        self.now += timedelta(seconds=seconds)
        self.monotonic += seconds


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    """Give ``services.media`` the test's clocks."""
    found = Clock()
    monkeypatch.setattr(
        media_service,
        "datetime",
        SimpleNamespace(now=lambda tz: found.now, max=datetime.max.replace(tzinfo=UTC)),
    )
    monkeypatch.setattr(media_service, "time", SimpleNamespace(monotonic=lambda: found.monotonic))
    return found


def _written(moment: datetime) -> str:
    """A time as the device writes it in a search answer: its clock, said to be UTC."""
    return f"{moment:%Y-%m-%dT%H:%M:%S}Z"


@dataclass
class _Device:
    """The search and the clock of a device.

    ``files`` are what it recorded, with their times as it writes them (``start``, ``end``,
    ``name``); every search answers all of them, in one page. ``wall`` is how far its clock is
    ahead of UTC; None answers no time document.
    """

    clock: Clock
    wall: timedelta | None = WALL
    files: list[tuple[str, str, str]] = field(default_factory=list)
    searches: list[tuple[str, str]] = field(default_factory=list)
    """The start and end of each search, as written."""
    time_reads: int = 0
    failures: int = 0
    """How many searches to come fail."""
    held: asyncio.Event | None = None
    """When set, the next search waits for it."""
    asked: asyncio.Event = field(default_factory=asyncio.Event)
    unsupported: set[str] = field(default_factory=set)

    async def read_xml(self, path: str, *, optional: bool = False) -> XmlNode | None:
        assert (path, optional) == (TIME, True)
        self.time_reads += 1
        if self.wall is None:
            return None
        return parse(f"<Time><localTime>{(self.clock.now + self.wall):%Y-%m-%dT%H:%M:%S}</localTime></Time>")

    async def call(self, method: str, path: str, *, body: str) -> SimpleNamespace:
        assert (method, path) == ("POST", SEARCH)
        start = re.search(r"<startTime>(.*?)</startTime>", body)
        end = re.search(r"<endTime>(.*?)</endTime>", body)
        assert start is not None
        assert end is not None
        self.searches.append((start[1], end[1]))
        self.asked.set()
        if self.held is not None:
            held, self.held = self.held, None
            await held.wait()
        if self.failures:
            self.failures -= 1
            msg = "HTTP 500"
            raise DeviceRejected(msg, 500, "deviceBusy")
        matches = "".join(
            f"<searchMatchItem><trackID>{TRACK}</trackID><timeSpan><startTime>{begin}</startTime>"
            f"<endTime>{until}</endTime></timeSpan><mediaSegmentDescriptor><playbackURI>"
            f"rtsp://192.0.2.10/Streaming/tracks/101/?starttime={begin}&amp;name={name}</playbackURI>"
            "</mediaSegmentDescriptor></searchMatchItem>"
            for begin, until, name in self.files
        )
        page = (
            "<CMSearchResult><responseStatusStrg>OK</responseStatusStrg>"
            f"<matchList>{matches}</matchList></CMSearchResult>"
        )
        return SimpleNamespace(xml=lambda: parse(page))


def _recordings(device: _Device, search_clock: SearchClock = SearchClock.WALL_CLOCK) -> Recordings:
    return Recordings(cast("IsapiLink", device), Behaviours(search_clock=search_clock))


def test_events_tell_nothing_with_a_small_offset() -> None:
    """A device a few minutes off UTC cannot be told from one in UTC by its events."""
    clip = Recording(TRACK, NOW, NOW + timedelta(seconds=40), "rtsp://192.0.2.10/x", "vmd")
    assert media_service.basis_from_events([clip], [NOW], 2 * NOW_TOLERANCE) is None


async def test_a_device_searching_on_its_wall_clock(clock: Clock) -> None:
    """A recording ending at the device's present, read as UTC, is in the future: its wall clock."""
    device = _Device(clock, files=[(_written(NOW + WALL - timedelta(minutes=10)), _written(NOW + WALL), "a")])
    recordings = _recordings(device)
    found = await recordings.search(TRACK, NOW - timedelta(hours=1), NOW)
    assert [(item.start, item.end) for item in found] == [(NOW - timedelta(minutes=10), NOW)]
    # The clock is learned with a search in UTC around both presents, then searched on the wall
    assert device.searches[0][1] == isapi_time(NOW + WALL + NOW_TOLERANCE, timedelta(0))
    assert device.searches[1][0] == isapi_time(NOW - timedelta(hours=1), WALL)
    assert recordings._utc_basis is False


async def test_a_device_searching_in_utc(clock: Clock) -> None:
    """A recording ending at UTC's present while the wall is ahead: the device searches in UTC."""
    device = _Device(clock, files=[(_written(NOW - timedelta(minutes=10)), _written(NOW), "a")])
    recordings = _recordings(device)
    await recordings.search(TRACK, NOW - timedelta(hours=1), NOW)
    assert device.searches[1][0] == isapi_time(NOW - timedelta(hours=1), timedelta(0))
    assert await recordings.wall_offset() == timedelta(0)


async def test_events_tell_the_clock(clock: Clock) -> None:
    """With no recording near either present, the events it holds decide; a burst counts once."""
    event = NOW - timedelta(hours=3)
    device = _Device(
        clock, files=[(_written(event - timedelta(seconds=5)), _written(event + timedelta(seconds=30)), "a")]
    )
    recordings = _recordings(device)
    recordings.note_event(event)
    recordings.note_event(event + timedelta(seconds=20))  # the same burst
    recordings.note_event(event + timedelta(minutes=2))
    assert list(recordings._events) == [event, event + timedelta(minutes=2)]
    await recordings.search(TRACK, NOW - timedelta(hours=4), NOW)
    # The search to learn by reaches back to the oldest event
    assert device.searches[0][0] == isapi_time(event - NOW_TOLERANCE, timedelta(0))
    assert recordings._utc_basis is True


async def test_a_device_whose_clock_is_utc_learns_nothing(clock: Clock) -> None:
    """A device whose clock is UTC tells nothing by its recordings: no search to learn by."""
    device = _Device(clock, wall=None)
    recordings = _recordings(device)
    assert await recordings.search(TRACK, NOW - timedelta(hours=1), NOW) == ()
    assert len(device.searches) == 1
    assert recordings._utc_basis is None


async def test_a_failed_search_leaves_the_clock_unknown(clock: Clock) -> None:
    """The search to learn by fails: the clock stays unknown, and the search goes on the wall clock."""
    device = _Device(clock, failures=1)
    recordings = _recordings(device)
    assert await recordings.search(TRACK, NOW - timedelta(hours=1), NOW) == ()
    assert recordings._utc_basis is None
    assert device.searches[1][0] == isapi_time(NOW - timedelta(hours=1), WALL)
    # Tried again only once the clock is read again, or an event came since
    await recordings.search(TRACK, NOW - timedelta(hours=1), NOW)
    assert len(device.searches) == 3
    recordings.note_event(NOW + timedelta(seconds=1))
    clock.advance(1)
    await recordings.search(TRACK, NOW - timedelta(hours=1), NOW)
    assert len(device.searches) == 5


async def test_one_search_learns_the_clock_for_all(clock: Clock) -> None:
    """A search that comes while the clock is being learned waits for it instead of learning again."""
    device = _Device(clock, held=asyncio.Event())
    held = device.held
    assert held is not None
    recordings = _recordings(device)
    first = asyncio.create_task(recordings.search(TRACK, NOW - timedelta(hours=1), NOW))
    await device.asked.wait()
    second = asyncio.create_task(recordings.search(TRACK, NOW - timedelta(hours=2), NOW))
    await asyncio.sleep(0)  # the second reaches the search that learns, and waits for it
    held.set()
    assert await first == await second == ()
    assert len(device.searches) == 3  # one to learn, then each its own


async def test_a_clock_set_by_hand(clock: Clock) -> None:
    """A clock set by hand is used as it is, without learning; None resumes learning."""
    device = _Device(clock)
    recordings = _recordings(device)
    recordings.fix_basis(utc=True)
    await recordings.search(TRACK, NOW - timedelta(hours=1), NOW)
    recordings.fix_basis(utc=False)
    await recordings.search(TRACK, NOW - timedelta(hours=1), NOW)
    assert device.searches == [
        (isapi_time(NOW - timedelta(hours=1), timedelta(0)), isapi_time(NOW, timedelta(0))),
        (isapi_time(NOW - timedelta(hours=1), WALL), isapi_time(NOW, WALL)),
    ]
    recordings.fix_basis(utc=None)
    await recordings.search(TRACK, NOW - timedelta(hours=1), NOW)
    assert len(device.searches) == 4  # learned first


async def test_a_device_known_to_search_in_utc_reads_no_clock(clock: Clock) -> None:
    device = _Device(clock)
    recordings = _recordings(device, SearchClock.UTC)
    assert await recordings._clock() == timedelta(0)
    assert await recordings.wall_offset() == timedelta(0)
    assert device.time_reads == 0


def _file(start: datetime, minutes: int, name: str) -> tuple[str, str, str]:
    """A file of a device on UTC."""
    return _written(start), _written(start + timedelta(minutes=minutes)), name


async def test_a_recent_search_is_shared(clock: Clock) -> None:
    """A search that reached the present is shared for a while, then searched again."""
    device = _Device(clock, wall=None, files=[_file(NOW - timedelta(minutes=30), 10, "a")])
    recordings = _recordings(device)
    span = (NOW - timedelta(hours=1), NOW)
    found = await recordings.recent_search(TRACK, *span)
    assert [item.name for item in found] == ["a"]
    clock.advance(RECENT_SEARCH_SECONDS - 1)
    # Shared for a later end, too: what was recorded since is told by its age
    assert await recordings.recent_search(TRACK, span[0], span[1] + timedelta(minutes=1)) == found
    assert len(device.searches) == 1
    # Another track is not covered
    assert await recordings.recent_search("201", *span) == found
    assert len(device.searches) == 2
    clock.advance(2)
    await recordings.recent_search(TRACK, *span)
    assert len(device.searches) == 3


async def test_a_search_of_the_past_is_shared_longer(clock: Clock) -> None:
    """A search of the past is shared within its span until it is too old to be kept."""
    device = _Device(clock, wall=None, files=[_file(NOW - timedelta(hours=3), 10, "a")])
    recordings = _recordings(device)
    span = (NOW - timedelta(hours=4), NOW - timedelta(hours=2))
    found = await recordings.recent_search(TRACK, *span)
    clock.advance(RECENT_SEARCH_SECONDS + 1)
    assert await recordings.recent_search(TRACK, span[0] + timedelta(minutes=1), span[1]) == found
    assert len(device.searches) == 1
    await recordings.recent_search(TRACK, span[0], span[1] + timedelta(minutes=1))  # beyond its end
    await recordings.recent_search(TRACK, span[0] - timedelta(minutes=1), span[1])  # before its start
    assert len(device.searches) == 3
    clock.advance(PAST_SEARCH_SECONDS)
    await recordings.recent_search(TRACK, *span)
    assert len(device.searches) == 4


async def test_a_running_search_is_shared_even_fresh(clock: Clock) -> None:
    device = _Device(
        clock, wall=None, held=asyncio.Event(), files=[_file(NOW - timedelta(minutes=30), 10, "a")]
    )
    held = device.held
    assert held is not None
    recordings = _recordings(device)
    span = (NOW - timedelta(hours=1), NOW)
    first = asyncio.create_task(recordings.recent_search(TRACK, *span, fresh=True))
    await device.asked.wait()
    second = asyncio.create_task(recordings.recent_search(TRACK, *span, fresh=True))
    await asyncio.sleep(0)
    held.set()
    assert await first == await second
    assert len(device.searches) == 1


async def test_a_fresh_search_adds_what_was_recorded_since(clock: Clock) -> None:
    """A fresh search of the same span searches only the newest minutes, until a full one is due."""
    start = NOW - timedelta(hours=1)
    device = _Device(
        clock,
        wall=None,
        files=[_file(start - timedelta(minutes=20), 10, "old"), _file(NOW - timedelta(minutes=30), 10, "a")],
    )
    recordings = _recordings(device)
    assert [item.name for item in await recordings.recent_search(TRACK, start, NOW)] == ["a"]
    clock.advance(60)
    # "a" grew, "b" is new
    device.files = [_file(NOW - timedelta(minutes=30), 28, "a"), _file(NOW - timedelta(minutes=6), 5, "b")]
    found = await recordings.recent_search(TRACK, start, NOW, fresh=True)
    # Searched from a little before the search it builds on ran
    assert device.searches[-1] == (
        isapi_time(NOW - NOW_TOLERANCE, timedelta(0)),
        isapi_time(NOW, timedelta(0)),
    )
    assert [(item.name, item.end - item.start) for item in found] == [
        ("a", timedelta(minutes=28)),
        ("b", timedelta(minutes=5)),
    ]
    # A full search is due once the span was last searched in full long enough ago
    clock.advance(60)
    await recordings.recent_search(TRACK, start, NOW, fresh=True, full_search_seconds=60)
    assert device.searches[-1][0] == isapi_time(start, timedelta(0))


async def test_a_searcher_of_the_caller(clock: Clock) -> None:
    """A caller that searches its own way is called for the span, then for what was recorded since."""
    asked: list[tuple[str, datetime, datetime]] = []
    old = Recording(
        TRACK, NOW - timedelta(minutes=30), NOW - timedelta(minutes=20), "rtsp://192.0.2.10/a", name="a"
    )
    new = Recording(TRACK, NOW - timedelta(minutes=5), NOW, "rtsp://192.0.2.10/b", name="b")

    async def searcher(track: str, start: datetime, end: datetime) -> tuple[Recording, ...]:
        asked.append((track, start, end))
        return (old,) if len(asked) == 1 else (new,)

    device = _Device(clock, wall=None)
    recordings = _recordings(device)
    start = NOW - timedelta(hours=1)
    assert await recordings.recent_search(TRACK, start, NOW, searcher=searcher) == (old,)
    clock.advance(10)
    assert await recordings.recent_search(TRACK, start, NOW, fresh=True, searcher=searcher) == (old, new)
    assert asked == [(TRACK, start, NOW), (TRACK, NOW - NOW_TOLERANCE, NOW)]
    assert device.searches == []


async def test_a_failed_search_is_not_shared(clock: Clock) -> None:
    device = _Device(clock, wall=None, failures=1)
    recordings = _recordings(device)
    span = (NOW - timedelta(hours=1), NOW)
    with pytest.raises(DeviceRejected):
        await recordings.recent_search(TRACK, *span)
    assert await recordings.recent_search(TRACK, *span) == ()
    assert len(device.searches) == 2


async def test_the_clock_is_read_again_after_a_while(clock: Clock) -> None:
    device = _Device(clock)
    recordings = _recordings(device)
    recordings.fix_basis(utc=False)
    await recordings.wall_offset()
    await recordings.wall_offset()
    assert device.time_reads == 1
    clock.advance(OFFSET_TTL)
    await recordings.wall_offset()
    assert device.time_reads == 2
