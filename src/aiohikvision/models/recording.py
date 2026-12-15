"""What a device records and when: its tracks, their weekly schedule, and what is recorded now."""

from __future__ import annotations

from calendar import Day
from dataclasses import dataclass
from datetime import time, timedelta  # the dataclasses read their annotations
from typing import Final, Self

from aiohikvision.models._coded import CodedEnum, coded

MIDNIGHT: Final = time(0)
"""The start of a day, and the end of the day before it: a period ends just before its end."""


@coded(
    CONTINUOUS=1,
    MOTION=2,
    ALARM=3,
    MOTION_OR_ALARM=4,
    MOTION_AND_ALARM=5,
    ANY_EVENT=6,
    SMART=7,
    COMMAND=8,
    POINT_OF_SALE=9,
    TRAFFIC_VIOLATION=10,
    TEMPERATURE=11,
    OTHER=12,
)
class RecordingMode(CodedEnum):
    """What makes a device record during a period of its schedule."""

    CONTINUOUS = "continuous"
    """All the time (``CMR``)."""
    MOTION = "motion"
    """When something moves (``MOTION``)."""
    ALARM = "alarm"
    """When an alarm input triggers (``ALARM``)."""
    MOTION_OR_ALARM = "motion_or_alarm"
    """On either of the two (``EDR``)."""
    MOTION_AND_ALARM = "motion_and_alarm"
    """Only when both happen (``ALARMANDMOTION``)."""
    ANY_EVENT = "any_event"
    """On any event (``AllEvent``)."""
    SMART = "smart"
    """On a smart detection (``SMART``)."""
    COMMAND = "command"
    """When told to (``Command``)."""
    POINT_OF_SALE = "point_of_sale"
    """On the transactions of a till (``POS``)."""
    TRAFFIC_VIOLATION = "traffic_violation"
    """On a traffic violation (``PECCANCY``)."""
    TEMPERATURE = "temperature"
    """On a temperature measured at intervals (``temperatureIntervalMeasurement``)."""
    OTHER = "other"
    """A mode this library does not know."""


@dataclass(frozen=True, slots=True)
class RecordingPeriod:
    """A stretch of the week during which a track records, and on what."""

    start_day: Day
    """The day it starts."""
    start: time
    """When it starts, on the device's clock."""
    end_day: Day
    """The day it ends: the next one for a period that lasts until midnight."""
    end: time
    """When it ends, on the device's clock; the period stops just before it."""
    mode: RecordingMode = RecordingMode.CONTINUOUS
    """What makes the device record during it."""

    @classmethod
    def daily(
        cls,
        mode: RecordingMode = RecordingMode.CONTINUOUS,
        start: time = MIDNIGHT,
        end: time = MIDNIGHT,
    ) -> tuple[Self, ...]:
        """Return the same period for each day of the week; the whole days by default.

        A period that ends at its start or earlier ends on the next day.
        """
        return tuple(
            cls(day, start, day if end > start else Day((day + 1) % len(Day)), end, mode) for day in Day
        )


@dataclass(frozen=True, slots=True)
class RecordingTrack:
    """What a device records of a stream, and its schedule (``/ISAPI/ContentMgmt/record/tracks``)."""

    id: str
    """The track, as ISAPI numbers it: its channel and stream (``101``)."""
    channel: int
    """The channel it records, from 1."""
    enabled: bool | None = None
    """Whether the track is in use (``Enable``); None when the device does not say."""
    scheduled: bool | None = None
    """Whether its schedule is followed (``enableSchedule``); None when the device has no such switch."""
    periods: tuple[RecordingPeriod, ...] = ()
    """Its weekly schedule; empty when it has none."""
    mode: RecordingMode | None = None
    """The mode it records in by default; None when the device does not say."""
    audio: bool | None = None
    """Whether the sound is recorded too; None when the device does not say."""
    pre_record_seconds: int | None = None
    """Seconds kept from before an event; None when the device does not say."""
    post_record_seconds: int | None = None
    """Seconds recorded after an event; None when the device does not say."""
    overwrite: bool | None = None
    """Whether new recordings replace the oldest once the disk is full; None when it does not say."""
    expires_after: timedelta | None = None
    """How long a recording is kept; None for no limit, or when the device does not say."""

    @property
    def records(self) -> bool:
        """Tell whether the track records by its schedule: switched on, with a period at least."""
        return self.enabled is not False and self.scheduled is not False and bool(self.periods)


@coded(DISK=1, CAMERA_OFFLINE=2, OTHER=3)
class RecordingFault(CodedEnum):
    """Why a channel that should record does not."""

    DISK = "disk"
    """The disk fails."""
    CAMERA_OFFLINE = "camera_offline"
    """The recorder does not reach the camera."""
    OTHER = "other"
    """Another reason, or one this library does not know."""


@dataclass(frozen=True, slots=True)
class ChannelRecording:
    """Whether a channel is recorded now (``ChanStatus`` of the working status)."""

    channel: int
    """The channel, from 1."""
    recording: bool | None
    """Whether it is recorded now; None when the device does not say."""
    fault: RecordingFault | None = None
    """What prevents the recording; None when nothing does, or the device does not say."""


__all__ = [
    "MIDNIGHT",
    "ChannelRecording",
    "RecordingFault",
    "RecordingMode",
    "RecordingPeriod",
    "RecordingTrack",
]
