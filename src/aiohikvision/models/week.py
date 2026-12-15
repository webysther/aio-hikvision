"""A week of time blocks: when something is on, day by day."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import time
from typing import Final, Self

from aiohikvision.models._coded import CodedEnum, coded

MIDNIGHT: Final = time(0)
"""As the start of a block, the first moment of the day; as its end, the last one (24:00), which
:class:`datetime.time` cannot write."""


@coded(MONDAY=1, TUESDAY=2, WEDNESDAY=3, THURSDAY=4, FRIDAY=5, SATURDAY=6, SUNDAY=7)
class Weekday(CodedEnum):
    """A day of the week; its code is its ISO 8601 number, the one devices write (1 is Monday)."""

    MONDAY = "monday"
    TUESDAY = "tuesday"
    WEDNESDAY = "wednesday"
    THURSDAY = "thursday"
    FRIDAY = "friday"
    SATURDAY = "saturday"
    SUNDAY = "sunday"


@dataclass(frozen=True, slots=True)
class TimeBlock:
    """A stretch of one day, in the device's local time."""

    day: Weekday | None
    """The day; None when the device names none: the block then holds on any day, as those of the
    holidays do."""
    begin: time = MIDNIGHT
    """When it starts."""
    end: time = MIDNIGHT
    """When it ends; midnight is the end of the day, so a block from midnight to midnight is the
    whole day."""

    def __post_init__(self) -> None:
        """Refuse a block that ends before it starts: one over midnight is two, a day each."""
        if self.end != MIDNIGHT and self.begin >= self.end:
            msg = f"a block cannot end ({self.end}) before it starts ({self.begin}): write one for each day"
            raise ValueError(msg)

    def covers(self, moment: time) -> bool:
        """Return whether a time of the day falls in the block: its start does, its end does not."""
        return self.begin <= moment and (self.end == MIDNIGHT or moment < self.end)


def _order(block: TimeBlock) -> tuple[int, time, time]:
    """Sort blocks by day (those of any day first), then by time."""
    return (block.day.code if block.day else 0, block.begin, block.end)


@dataclass(frozen=True, slots=True)
class WeekSchedule:
    """When something is on, as blocks of the days of a week; outside them it is off."""

    blocks: tuple[TimeBlock, ...] = ()
    """The blocks of the week; none: never on."""
    holidays: tuple[TimeBlock, ...] | None = None
    """The blocks of the holidays set on the device, which replace those of the day. None when the
    device keeps none apart and, in a week to write, to leave them as they are."""

    @classmethod
    def always(cls) -> Self:
        """Return a week on all day, every day."""
        return cls(tuple(TimeBlock(day) for day in Weekday))

    def on(self, day: Weekday) -> tuple[TimeBlock, ...]:
        """Return the blocks of a day, earliest first."""
        return tuple(sorted((block for block in self.blocks if block.day in (day, None)), key=_order))

    def covers(self, day: Weekday, moment: time) -> bool:
        """Return whether a time of a day, not a holiday, falls in one of its blocks."""
        return any(block.covers(moment) for block in self.on(day))

    def sorted(self) -> Self:
        """Return the same week with its blocks in order: two weeks that mean the same are equal."""
        holidays = None if self.holidays is None else tuple(sorted(self.holidays, key=_order))
        return type(self)(tuple(sorted(self.blocks, key=_order)), holidays)
