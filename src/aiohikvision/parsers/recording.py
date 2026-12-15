"""The recording tracks of a device and their schedule, what it records now, and locks."""

from __future__ import annotations

import re
from calendar import Day
from datetime import time, timedelta
from typing import TYPE_CHECKING, Any, Final
from xml.sax.saxutils import escape

from aiohikvision.isapi.wire.xmlview import RawDocument, XmlError, parse
from aiohikvision.models.recording import (
    MIDNIGHT,
    ChannelRecording,
    RecordingFault,
    RecordingMode,
    RecordingPeriod,
    RecordingTrack,
)

if TYPE_CHECKING:
    from collections.abc import Iterable

    from aiohikvision.isapi.wire.xmlview import XmlNode

TRACKS: Final = "/ISAPI/ContentMgmt/record/tracks"
"""The tracks of a device (``TrackList``); one of them is at ``<TRACKS>/<id>`` (``Track``)."""
MANUAL: Final = "/ISAPI/ContentMgmt/record/control/manual/{command}/tracks/{track}"
"""Start (``start``) or stop (``stop``) recording a track by hand."""
LOCK: Final = "/ISAPI/ContentMgmt/record/control/locks/name"
CHANNEL_STATUS: Final = "/ISAPI/System/workingstatus/chanStatus?format=json"
"""The channels' part of the working status, for a device that does not answer the whole."""

EXTENSION: Final = "CustomExtensionList/CustomExtension"
"""Where a track keeps its switches: the schedule's, the sound's, the seconds around an event."""
SCHEDULE_SWITCH: Final = f"{EXTENSION}/enableSchedule"
TRACK_SWITCH: Final = "Enable"
AUDIO: Final = f"{EXTENSION}/SaveAudio"
PRE_RECORD: Final = f"{EXTENSION}/PreRecordTimeSeconds"
POST_RECORD: Final = f"{EXTENSION}/PostRecordTimeSeconds"
_ACTION: Final = "TrackSchedule/ScheduleBlockList/ScheduleBlock/ScheduleAction"
_START: Final = "ScheduleActionStartTime"
_END: Final = "ScheduleActionEndTime"
_MODE: Final = "Actions/ActionRecordingMode"

_STREAMS_PER_CHANNEL: Final = 100
"""A track's id is its channel times 100 plus its stream (101: channel 1, main)."""
_END_OF_DAY: Final = "24:00:00"
"""How a device may write midnight at the end of a day."""

_WRITTEN_MODES: Final = {
    RecordingMode.CONTINUOUS: "CMR",
    RecordingMode.MOTION: "MOTION",
    RecordingMode.ALARM: "ALARM",
    RecordingMode.MOTION_OR_ALARM: "EDR",
    RecordingMode.MOTION_AND_ALARM: "ALARMANDMOTION",
    RecordingMode.ANY_EVENT: "AllEvent",
    RecordingMode.SMART: "SMART",
    RecordingMode.COMMAND: "Command",
    RecordingMode.POINT_OF_SALE: "POS",
    RecordingMode.TRAFFIC_VIOLATION: "PECCANCY",
    RecordingMode.TEMPERATURE: "temperatureIntervalMeasurement",
}
_MODES: Final = {written.lower(): mode for mode, written in _WRITTEN_MODES.items()}
_FAULTS: Final = {1: RecordingFault.DISK, 2: RecordingFault.CAMERA_OFFLINE}
_DAYS: Final = {day.name: day for day in Day}

_SCHEDULE: Final = re.compile(r"<TrackSchedule\b[^>]*>.*?</TrackSchedule>", re.DOTALL)
_BLOCK_END: Final = "</ScheduleBlock>"
_ACTIONS: Final = re.compile(r"\s*<ScheduleAction(?:\s[^>]*)?>.*?</ScheduleAction>", re.DOTALL)
_DURATION: Final = re.compile(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?")

_FIRST_ACTION: Final = (
    "<ScheduleAction><id>1</id>"
    f"<{_START}><DayOfWeek>Monday</DayOfWeek><TimeOfDay>00:00:00</TimeOfDay></{_START}>"
    f"<{_END}><DayOfWeek>Tuesday</DayOfWeek><TimeOfDay>00:00:00</TimeOfDay></{_END}>"
    "<ScheduleDSTEnable>false</ScheduleDSTEnable><Description></Description>"
    "<Actions><Record>true</Record><Log>false</Log><SaveImg>false</SaveImg>"
    "<ActionRecordingMode>CMR</ActionRecordingMode></Actions></ScheduleAction>"
)
"""The period a schedule without any is given first; its times and mode are then set."""


def parse_tracks(document: XmlNode | None) -> tuple[RecordingTrack, ...]:
    """Return the tracks of a ``TrackList``, or the one of a ``Track`` document."""
    if document is None:
        return ()
    nodes = [document] if document.name == "Track" else document.all("Track")
    return tuple(track for node in nodes if (track := _track(node)) is not None)


def _track(node: XmlNode) -> RecordingTrack | None:
    """Return one track; None without a number for its id."""
    number = node.numeric("id")
    if not number:
        return None
    default = node.text("DefaultRecordingMode")
    return RecordingTrack(
        id=str(number),
        channel=number // _STREAMS_PER_CHANNEL or number,
        enabled=node.flag(TRACK_SWITCH),
        scheduled=node.flag(SCHEDULE_SWITCH),
        periods=tuple(period for action in node.all(_ACTION) if (period := _period(action)) is not None),
        mode=_mode(default) if default else None,
        audio=node.flag(AUDIO),
        pre_record_seconds=_around_event(node, PRE_RECORD),
        post_record_seconds=_around_event(node, POST_RECORD),
        overwrite=node.flag("LoopEnable"),
        expires_after=_expiry(node),
    )


def _around_event(node: XmlNode, path: str) -> int | None:
    """Return the seconds recorded around an event: the track's, else those of its first period."""
    seconds = node.numeric(path)
    return seconds if seconds is not None else node.numeric(f"{_ACTION}/Actions/{path.rpartition('/')[2]}")


def _expiry(node: XmlNode) -> timedelta | None:
    """Return how long recordings are kept (``Duration``, ``P10DT15H``); None when it is off or zero."""
    written = _DURATION.fullmatch(node.text("Duration") or "")
    if written is None or node.flag("durationEnabled") is False:
        return None
    days, hours, minutes, seconds = (int(part or 0) for part in written.groups())
    return timedelta(days=days, hours=hours, minutes=minutes, seconds=seconds) or None


def _mode(written: str) -> RecordingMode:
    return _MODES.get(written.lower(), RecordingMode.OTHER)


def _period(action: XmlNode) -> RecordingPeriod | None:
    """Return the period of a ``ScheduleAction``; None without a day or a time it can read."""
    start, end = _moment(action, _START), _moment(action, _END)
    if start is None or end is None:
        return None
    return RecordingPeriod(*start, *end, _mode(action.text(_MODE) or ""))


def _moment(action: XmlNode, name: str) -> tuple[Day, time] | None:
    """Return a day and a time of it; the midnight that ends a day is the next day's."""
    day = _DAYS.get((action.text(f"{name}/DayOfWeek") or "").upper())
    written = action.text(f"{name}/TimeOfDay") or ""
    if day is None:
        return None
    if written.startswith("24:00"):
        return _after(day), MIDNIGHT
    try:
        return day, time.fromisoformat(written).replace(tzinfo=None)
    except ValueError:
        return None


def _after(day: Day, days: int = 1) -> Day:
    return Day((day + days) % len(Day))


def parse_modes(capabilities: XmlNode | None) -> tuple[RecordingMode, ...]:
    """Return the modes a track offers, from its capabilities; those unknown to the library left out."""
    if capabilities is None:
        return ()
    offered = capabilities.options(f"{_ACTION}/{_MODE}") or capabilities.options("DefaultRecordingMode")
    return tuple(mode for written in offered if (mode := _mode(written)) is not RecordingMode.OTHER)


def with_schedule(text: str, periods: Iterable[RecordingPeriod]) -> str | None:
    """Return a ``Track`` document with its weekly schedule replaced, the rest as the device wrote it.

    A period the schedule already has keeps everything the device wrote in it; a new one is a
    copy of the first, with its own times and mode, so it keeps what else the device asks for.
    None when the document has no schedule of one block to put them in. A new period of an
    unknown mode (``OTHER``) raises ``ValueError``.
    """
    found = _SCHEDULE.search(text)
    if found is None or found.group().count(_BLOCK_END) != 1:
        return None
    schedule = found.group()
    actions = [match.group().strip() for match in _ACTIONS.finditer(schedule)]
    known = {period: action for action in actions if (period := _period_of(action)) is not None}
    template = actions[0] if actions else _FIRST_ACTION
    ends_days = _END_OF_DAY in schedule
    written = []
    for number, period in enumerate(periods, 1):
        action = RawDocument(known.get(period) or _written(template, period, ends_days=ends_days))
        action.set("id", str(number))
        written.append(action.text)
    replaced = _ACTIONS.sub("", schedule).replace(_BLOCK_END, "".join(written) + _BLOCK_END)
    return text[: found.start()] + replaced + text[found.end() :]


def _period_of(action: str) -> RecordingPeriod | None:
    """Return the period of a ``ScheduleAction`` kept as text; None when it cannot be read."""
    try:
        return _period(parse(action))
    except XmlError:
        return None


def _written(template: str, period: RecordingPeriod, *, ends_days: bool) -> str:
    """Return a copy of a ``ScheduleAction`` with the times and the mode of a period.

    ``ends_days``: the device writes the midnight that ends a day as ``24:00:00`` of that day.
    """
    if period.mode is RecordingMode.OTHER:
        msg = "a recording mode the library does not know cannot be written"
        raise ValueError(msg)
    end_day, end = period.end_day, period.end.isoformat("seconds")
    if ends_days and period.end == MIDNIGHT:
        end_day, end = _after(end_day, -1), _END_OF_DAY
    action = RawDocument(template)
    for path, value in (
        (f"{_START}/DayOfWeek", period.start_day.name.capitalize()),
        (f"{_START}/TimeOfDay", period.start.isoformat("seconds")),
        (f"{_END}/DayOfWeek", end_day.name.capitalize()),
        (f"{_END}/TimeOfDay", end),
        (_MODE, _WRITTEN_MODES[period.mode]),
    ):
        action.set(path, value)
    return action.text


def parse_channel_recordings(document: object) -> tuple[ChannelRecording, ...]:
    """Return what each channel does, from a ``WorkingStatus`` or its ``ChanStatus`` alone."""
    body = document.get("WorkingStatus", document) if isinstance(document, dict) else None
    channels = body.get("ChanStatus") if isinstance(body, dict) else None
    states = []
    for item in channels if isinstance(channels, list) else []:
        # A key may come with a space around it
        entry = {str(key).strip(): value for key, value in item.items()} if isinstance(item, dict) else {}
        number = _integer(entry.get("chanNo"))
        if number is not None:
            recording, status = _integer(entry.get("record")), _integer(entry.get("recordStatus"))
            states.append(
                ChannelRecording(
                    number,
                    None if recording is None else recording == 1,
                    _FAULTS.get(status, RecordingFault.OTHER) if status else None,
                )
            )
    return tuple(states)


def _integer(value: Any) -> int | None:  # noqa: ANN401 - a value of a JSON document
    """Return a whole number, written as one or as text, a flag as 0 or 1; None for anything else."""
    if isinstance(value, str) and value.strip().lower() in {"true", "false"}:
        return int(value.strip().lower() == "true")
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def lock_document(track: str, name: str, *, lock: bool, seconds: int = 0) -> str:
    """Return the request that locks a recording, for a time or for good (0), or unlocks it."""
    duration = f"<duration>{seconds}</duration>" if lock else ""
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<LockByName version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">'
        f"<TrackId>{escape(track)}</TrackId><recordName>{escape(name)}</recordName>"
        f"<command>{'lock' if lock else 'unlock'}</command>{duration}</LockByName>"
    )
