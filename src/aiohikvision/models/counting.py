"""People counted by a camera: in and out, in queues, and where they stay (the heat map).

The times are those the device wrote. One with an offset is aware; one without is naive, and
is the wall clock of the device. A device writes all of its times the same way, so the rows of
one report compare with each other, whichever they are.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time
from typing import TYPE_CHECKING

from aiohikvision.models._coded import CodedEnum, coded

if TYPE_CHECKING:
    from collections.abc import Iterable


@coded(DAY=1, WEEK=2, MONTH=3, YEAR=4)
class ReportPeriod(CodedEnum):
    """What a report covers: the calendar day, week, month or year a date is in."""

    DAY = "day"
    """Midnight to midnight, a row an hour."""
    WEEK = "week"
    """Monday to Sunday, a row a day."""
    MONTH = "month"
    """A row a day."""
    YEAR = "year"
    """A row a month (a queue's: a row a day)."""


@coded(QUARTER_HOUR=1, HALF_HOUR=2, HOUR=3, DAY=4, WEEK=5, MONTH=6)
class CountInterval(CodedEnum):
    """How long each row of a counting report is, on a device that lets it be chosen."""

    QUARTER_HOUR = "quarter_hour"
    HALF_HOUR = "half_hour"
    HOUR = "hour"
    DAY = "day"
    WEEK = "week"
    MONTH = "month"


@coded(COUNTING=1, STOPPED=2, PAUSED=3, OTHER=4)
class CountingState(CodedEnum):
    """What the counting of a channel is doing."""

    COUNTING = "counting"
    STOPPED = "stopped"
    PAUSED = "paused"
    OTHER = "other"
    """A state this library does not know, or none given."""


@coded(REAL_TIME=1, TIME_RANGE=2, SIGNAL=3, OTHER=4)
class CountingMethod(CodedEnum):
    """Which count a counting alert brings."""

    REAL_TIME = "real_time"
    """The count as it stands, sent as it changes."""
    TIME_RANGE = "time_range"
    """The count of the time that just ended, sent every few minutes."""
    SIGNAL = "signal"
    """The count between two signals of an alarm input (the door of a bus)."""
    OTHER = "other"
    """A method this library does not know, or none given."""


@coded(GREATER=1, LESS=2, EQUAL=3, UNEQUAL=4, RANGE=5, OTHER=6)
class QueueTrigger(CodedEnum):
    """How a queue compares with its limit when it raises an alert."""

    GREATER = "greater"
    LESS = "less"
    EQUAL = "equal"
    UNEQUAL = "unequal"
    RANGE = "range"
    """Between the limit and the upper limit (``people_max``)."""
    OTHER = "other"
    """A comparison this library does not know."""


@coded(LENGTH=1, WAIT=2, LIVE=3)
class QueueAlertKind(CodedEnum):
    """What a queue alert is about."""

    LENGTH = "length"
    """The queue reached its limit of people."""
    WAIT = "wait"
    """Someone waited as long as the limit."""
    LIVE = "live"
    """Someone joined or left the queue."""


@coded(DURATION=1, PEOPLE=2, INTERSECTION=3, OTHER=4)
class HeatMapBy(CodedEnum):
    """What makes a place hot in a heat map."""

    DURATION = "duration"
    """How long people stay there."""
    PEOPLE = "people"
    """How many people are there."""
    INTERSECTION = "intersection"
    """How many people pass an intersection; only in alerts."""
    OTHER = "other"
    """Something this library does not know; only in alerts."""


@dataclass(frozen=True, slots=True)
class CountingSettings:
    """How a channel counts people. None: the device does not say."""

    enabled: bool
    """Whether it counts."""
    upload_every: int | None = None
    """Minutes between two alerts with the count of the time that ended (``dataUploadCycle``)."""
    every_second: bool | None = None
    """Whether it also sends the count as it stands, at most once a second."""
    children: bool | None = None
    """Whether it counts children apart."""
    child_height: int | None = None
    """The height, in centimetres, it tells children by."""
    daily_reset: time | None = None
    """When it sets its running count back to zero each day, on its own clock."""
    trigger: str | None = None
    """What starts and stops the count, as the device writes it: ``none`` (it always counts),
    ``alarmInputTrigger`` or ``videoTrigger``."""


@dataclass(frozen=True, slots=True)
class CountingStatus:
    """What the counting of a channel is doing now."""

    state: CountingState
    at: time | None = None
    """The time of day the device gives with the state."""
    door_open: bool | None = None
    """Whether the door that triggers the count is open; None without one."""


@dataclass(frozen=True, slots=True)
class CountRow:
    """The people counted during one stretch of a report. None: the device does not say."""

    start: datetime | None
    """When it starts, as the device wrote it (see the module about its offset)."""
    end: datetime | None
    """When it ends, usually the last second of it (``00:59:59``)."""
    entered: int | None = None
    left: int | None = None
    passed: int | None = None
    """People who went by without entering."""


@dataclass(frozen=True, slots=True)
class CountReport:
    """The people counted over a period, and their totals."""

    period: ReportPeriod
    start: date
    """The first day of the period."""
    rows: tuple[CountRow, ...]
    """In the order of the device; empty when it has nothing for the period."""
    complete: bool = True
    """False when the device said it had more rows than it sent."""

    @property
    def entered(self) -> int | None:
        """Return how many entered in all; None when no row says."""
        return _total(row.entered for row in self.rows)

    @property
    def left(self) -> int | None:
        """Return how many left in all; None when no row says."""
        return _total(row.left for row in self.rows)

    @property
    def passed(self) -> int | None:
        """Return how many went by in all; None when no row says."""
        return _total(row.passed for row in self.rows)


@dataclass(frozen=True, slots=True)
class CountingAlert:
    """What a counting alert of the event stream says. None: the device does not say."""

    method: CountingMethod
    start: datetime | None = None
    """When the count starts; None for a count as it stands."""
    end: datetime | None = None
    """When the count ends, or when it was taken for a count as it stands."""
    entered: int | None = None
    left: int | None = None
    passed: int | None = None
    """People who went by without entering."""
    repeated: int | None = None
    """People counted more than once."""
    children_entered: int | None = None
    children_left: int | None = None
    resent: bool = False
    """An older count, sent again after the connection was lost."""


@dataclass(frozen=True, slots=True)
class QueueRule:
    """A region where people queue, and when it raises an alert. None: the device does not say."""

    id: int
    """The number of the rule, from 1: the one the statistics and the alerts name."""
    name: str | None = None
    people: int | None = None
    """How many people are the limit of the queue."""
    people_max: int | None = None
    """The upper limit, with :attr:`QueueTrigger.RANGE`."""
    people_trigger: QueueTrigger | None = None
    people_for: int | None = None
    """Seconds the queue keeps that length before its alert."""
    wait: int | None = None
    """Seconds of waiting that are the limit of a person."""
    wait_trigger: QueueTrigger | None = None
    repeat_after: int | None = None
    """Seconds between two alerts of the rule."""


@dataclass(frozen=True, slots=True)
class QueueSettings:
    """How a channel watches its queues. None: the device does not say."""

    lengths: bool | None
    """Whether it watches how many people queue."""
    waits: bool | None
    """Whether it watches how long they wait."""
    live: bool | None = None
    """Whether it tells each person who joins or leaves (:attr:`QueueAlertKind.LIVE`)."""
    rules: tuple[QueueRule, ...] = ()


@dataclass(frozen=True, slots=True)
class QueueRow:
    """One stretch of the statistics of a queue, for one range of them."""

    rule: int
    """The rule (the region) it is about."""
    low: int | None
    """The lower end of the range asked for; None when it has none."""
    high: int | None
    """The upper end of the range asked for; None when it has none."""
    start: datetime | None
    """When it starts, as the device wrote it (see the module about its offset)."""
    end: datetime | None
    value: int | None
    """People queueing, in the statistics of the lengths; seconds, in those of the waits."""


@dataclass(frozen=True, slots=True)
class QueueAlert:
    """What a queue alert of the event stream says. None: not part of its kind, or not said."""

    kind: QueueAlertKind
    rule: int | None = None
    """The rule (the region) it is about."""
    people: int | None = None
    """How many people are in the queue (``LENGTH`` and ``LIVE``)."""
    wait: int | None = None
    """Seconds the person waited (``WAIT``, and ``LIVE`` when they leave)."""
    limit: int | None = None
    """The limit reached: people (``LENGTH``) or seconds (``WAIT``)."""
    trigger: QueueTrigger | None = None
    """How the queue compares with the limit."""
    person: int | None = None
    """The number the camera follows the person by (``WAIT`` and ``LIVE``)."""
    joined: bool | None = None
    """Whether the person joined the queue, rather than left it (``LIVE``)."""
    since: datetime | None = None
    """When the person joined it (``LIVE``, when they leave)."""


@dataclass(frozen=True, slots=True)
class HeatMapSettings:
    """How a channel makes its heat map. The levels go from 1 to 100. None: the device does not say."""

    enabled: bool
    sensitivity: int | None = None
    background_update: int | None = None
    """How fast what stays still becomes background."""
    scene_change: int | None = None
    """How much the view must change to be another scene."""
    min_object_size: int | None = None
    """The smallest target it takes."""
    target_tracking: bool | None = None
    regions: tuple[int, ...] = ()
    """The numbers of the regions it measures."""


@dataclass(frozen=True, slots=True)
class HeatRow:
    """How hot the view was during one stretch of a report."""

    start: datetime | None
    """When it starts, as the device wrote it (see the module about its offset)."""
    end: datetime | None
    value: int | None
    """Seconds of stay, or people, as the report was asked for."""


@dataclass(frozen=True, slots=True)
class HeatReport:
    """How hot the view was over a period."""

    period: ReportPeriod
    start: date
    """The first day of the period."""
    by: HeatMapBy
    """What the values measure."""
    rows: tuple[HeatRow, ...]
    complete: bool = True
    """False when the device said it had more rows than it sent."""


@dataclass(frozen=True, slots=True)
class HeatValues:
    """One map of a heat map alert. None: the device does not say."""

    kind: str | None = None
    """Which map, as the device writes it, when it sends two: ``PDC_stayNum`` (people who stayed)
    or ``PDC_leaveNum`` (people who left)."""
    highest: int | None = None
    lowest: int | None = None
    average: int | None = None
    people: int | None = None
    """How many people are there now."""
    left: int | None = None
    """How many people left."""
    seconds: int | None = None
    """How long people stayed in all."""


@dataclass(frozen=True, slots=True)
class HeatMapAlert:
    """What a heat map alert of the event stream says."""

    by: HeatMapBy
    start: datetime | None
    end: datetime | None
    maps: tuple[HeatValues, ...]


def _total(counts: Iterable[int | None]) -> int | None:
    """Return the sum of the counts given; None when none is."""
    given = [count for count in counts if count is not None]
    return sum(given) if given else None
