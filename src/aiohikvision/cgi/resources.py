"""What Hikvision's CGI keeps in a place, or in documents, ISAPI has none of (pure).

The services read and write these by their CGI path when ``link.cgi`` is true. The rest of CGI
they read as ISAPI's: ``aiohikvision.cgi.paths`` and ``aiohikvision.cgi.documents`` see to it.
"""

from __future__ import annotations

import re
from calendar import Day
from collections import Counter
from itertools import pairwise
from typing import TYPE_CHECKING, Final

from aiohikvision.models.detections import Detection
from aiohikvision.models.logs import LogCategory, LogEntry
from aiohikvision.models.ptz import Auxiliary, AuxiliaryKind
from aiohikvision.models.recording import MIDNIGHT, RecordingMode, RecordingPeriod, RecordingTrack
from aiohikvision.models.schedules import Analytic, ArmingSchedule
from aiohikvision.models.system import Disk
from aiohikvision.models.week import TimeBlock, Weekday, WeekSchedule
from aiohikvision.parsers._lists import refill
from aiohikvision.parsers.logs import read_time
from aiohikvision.parsers.schedules import block_document, parse_block, parse_week

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping
    from datetime import datetime, timedelta

    from aiohikvision.isapi.wire.xmlview import XmlNode

# ------------------------------------------------------------------ disks

VOLUMES: Final = "/System/Storage/volumes"
_DISK_STATUSES: Final = {"HD_NORMAL": "ok", "HD_IDLE": "idle", "HD_ERROR": "error"}
"""The statuses of a volume, as ISAPI writes those of a disk."""


def volume_ids(document: XmlNode | None) -> tuple[int, ...]:
    """Return the numbers of the volumes of a ``StorageVolumeList``."""
    if document is None:
        return ()
    return tuple(number for node in document.all("StorageVolume") if (number := node.numeric("id")))


def parse_volumes(document: XmlNode | None, free: Mapping[int, int | None]) -> tuple[Disk, ...]:
    """Return the volumes of a ``StorageVolumeList`` as disks; ``free`` is the free space of each."""
    if document is None:
        return ()
    return tuple(
        Disk(
            number,
            node.text("volumeName"),
            nas=False,
            status=_DISK_STATUSES.get((written := node.text("status") or "").upper(), written.lower())
            or None,
            capacity_mb=node.numeric("capacity"),
            free_mb=free.get(number),
            path=node.text("volumePath"),
        )
        for node in document.all("StorageVolume")
        if (number := node.numeric("id"))
    )


# ------------------------------------------------------------------ the log

LOG: Final = "/System/logging"
_MAJOR_CODES: Final = {
    LogCategory.ALARM: 0x1,
    LogCategory.EXCEPTION: 0x2,
    LogCategory.OPERATION: 0x3,
}
"""The major types a device of before ISAPI has, by the number it knows them by."""
_MAJOR_NAMES: Final = {
    LogCategory.ALARM: "Alarm",
    LogCategory.EXCEPTION: "Exception",
    LogCategory.OPERATION: "Operation",
}
_MINOR_MEANINGS: Final = {
    0x1: "An alarm input triggered",
    0x2: "An alarm output switched",
    0x3: "Motion began",
    0x4: "Motion ended",
    0x5: "The view covered",
    0x6: "The view clear again",
    0x21: "The video signal lost",
    0x22: "A login refused",
    0x23: "The disk full",
    0x24: "A disk failed",
    0x25: "The modem offline",
    0x26: "Another device has the same IP address",
    0x27: "The network not connected",
    0x41: "Started",
    0x42: "Shut down",
    0x43: "Switched off without shutting down",
    0x50: "Logged in at the device",
    0x51: "Logged out at the device",
    0x52: "Settings changed at the device",
    0x53: "A recording played at the device, by its file",
    0x54: "Recordings played at the device, by their time",
    0x55: "Recording started at the device",
    0x56: "Recording stopped at the device",
    0x57: "The camera moved at the device",
    0x58: "The video watched at the device",
    0x59: "The clock set at the device",
    0x5A: "Firmware updated at the device",
    0x70: "Logged in over the network",
    0x71: "Logged out over the network",
    0x72: "Recording started over the network",
    0x73: "Recording stopped over the network",
    0x74: "A transparent serial channel opened",
    0x75: "A transparent serial channel closed",
    0x76: "Settings read over the network",
    0x77: "Settings changed over the network",
    0x78: "Its status read over the network",
    0x79: "Armed over the network",
    0x7A: "Disarmed over the network",
    0x7B: "Restarted over the network",
    0x7C: "A talk began",
    0x7D: "A talk ended",
    0x7E: "Firmware updated over the network",
    0x7F: "A recording played over the network, by its file",
    0x80: "Recordings played over the network, by their time",
    0x81: "The camera moved over the network",
}
"""What each minor type means, by its number: no two major types share one."""


def log_queries(
    category: LogCategory | str | None, minor: str | None, start: datetime, end: datetime
) -> tuple[str, ...]:
    """Return the paths that ask for the log between two times of the device's own clock.

    A device of before ISAPI takes one major type at a time: every entry is one path for each.
    ``minor`` is the number of a minor type (``0x3``). Raises ``ValueError`` for a minor type
    without its major one, and for a major type CGI does not have.
    """
    if category is None:
        if minor is not None:
            msg = "a minor type of the log needs its major type"
            raise ValueError(msg)
        majors = [f"{code:#x}" for code in _MAJOR_CODES.values()]
    elif isinstance(category, LogCategory):
        if category not in _MAJOR_CODES:
            msg = f"a camera of before ISAPI has no {category} in its log"
            raise ValueError(msg)
        majors = [f"{_MAJOR_CODES[category]:#x}"]
    else:
        majors = [category]
    span = f"startTime={start:%Y-%m-%dT%H:%M:%S}&stopTime={end:%Y-%m-%dT%H:%M:%S}"
    of_minor = f"minorType={minor}&" if minor else ""
    return tuple(f"{LOG}?majorType={major}&{of_minor}{span}" for major in majors)


def parse_log(document: XmlNode | None, offset: timedelta) -> tuple[LogEntry, ...]:
    """Return the entries of a ``LogList``, of a device whose clock is ``offset`` from UTC."""
    if document is None:
        return ()
    entries = []
    for node in document.all("Log"):
        category = _category(node.text("majorType") or "")
        minor = node.text("minorType")
        entries.append(
            LogEntry(
                category=category,
                major=_MAJOR_NAMES.get(category, node.text("majorType") or ""),
                minor=minor,
                meaning=_MINOR_MEANINGS.get(_code(minor or "") or 0),
                time=read_time(node.text("time"), offset),
                user=node.text("netUser"),
                address=node.text("hostIPAddress"),
                channel=node.text("channel"),
                serial=node.text("id"),
            )
        )
    return tuple(entries)


def _category(written: str) -> LogCategory:
    """Return a major type, written as its number (``0x3``) or as its name."""
    code = _code(written)
    return next(
        (
            category
            for category, number in _MAJOR_CODES.items()
            if number == code or _MAJOR_NAMES[category].lower() == written.lower()
        ),
        LogCategory.OTHER,
    )


def _code(written: str) -> int | None:
    """Return a number written in decimal or, with ``0x``, in hexadecimal; None for a text."""
    try:
        return int(written, 0)
    except ValueError:
        return None


# ------------------------------------------------------------------ the week a detection is armed

EVENT_SCHEDULES: Final = ("/Event/Schedule/{event}", "/Custom/HIKCGI/Event/schedule/{event}")
"""Where the week of an event is: the second on older firmware."""
SCHEDULED_EVENTS: Final[Mapping[Detection | Analytic, str]] = {
    Detection.MOTION: "VMD",
    Detection.TAMPER: "shelteralarm",
    Detection.VIDEO_LOSS: "videoloss",
}
"""The detections with a week of their own, by the name of their event."""


def parse_event_schedule(document: XmlNode | None, detection: Detection | Analytic) -> ArmingSchedule | None:
    """Return the week of an ``EventSchedule``; None without a document.

    It names no channel: the cameras of before ISAPI have one.
    """
    if document is None:
        return None
    return ArmingSchedule(detection, SCHEDULED_EVENTS[detection], 1, parse_week(document))


def check_week(week: WeekSchedule) -> None:
    """Raise ``ValueError`` for a week CGI cannot hold: it has one block a day, and no holidays."""
    if week.holidays is not None or any(
        count > 1 for count in Counter(block.day for block in week.blocks).values()
    ):
        msg = "a camera of before ISAPI takes one block a day, and no holidays"
        raise ValueError(msg)


# ------------------------------------------------------------------ the recording schedule

RECORD_SCHEDULE: Final = "/Record/schedule"
RECORD_TRACK: Final = "101"
"""The one thing recorded, by the id ISAPI gives it: the main stream of the first channel."""
PRE_RECORD: Final = "PreRecordTime"
POST_RECORD: Final = "RecordDelayTime"
RECORD_SWITCHES: Final = ("enalbled", "enabled")
"""What switches the schedule: the first is how the cameras are said to spell it."""
_RECORD_MODES: Final = {
    RecordingMode.CONTINUOUS: "Timing",
    RecordingMode.MOTION: "Motion",
    RecordingMode.ALARM: "Alarm",
}
RECORD_MODES: Final = tuple(_RECORD_MODES)
"""What a period can record on."""
_WEEK: Final = tuple(Day)
_WEEKDAYS: Final = tuple(Weekday)
"""The same days, Monday first in both: a period's, and a block's."""


def parse_record_schedule(document: XmlNode | None) -> RecordingTrack | None:
    """Return a ``RecordSchedule`` as the schedule of a track; None without a document."""
    if document is None:
        return None
    periods = []
    for node in document.all("TimeBlockList/TimeBlock"):
        block = parse_block(node)
        if block is None:
            continue
        written = (node.text("recordType") or "").lower()
        mode = next(
            (mode for mode, name in _RECORD_MODES.items() if name.lower() == written), RecordingMode.OTHER
        )
        for index in [_WEEKDAYS.index(block.day)] if block.day else range(len(_WEEK)):
            end_day = index + 1 if block.end == MIDNIGHT else index
            periods.append(
                RecordingPeriod(_WEEK[index], block.begin, _WEEK[end_day % len(_WEEK)], block.end, mode)
            )
    return RecordingTrack(
        RECORD_TRACK,
        channel=1,
        scheduled=next((on for name in RECORD_SWITCHES if (on := document.flag(name)) is not None), None),
        periods=tuple(periods),
        pre_record_seconds=document.numeric(PRE_RECORD),
        post_record_seconds=document.numeric(POST_RECORD),
    )


def with_record_periods(text: str, periods: Iterable[RecordingPeriod]) -> str | None:
    """Return a ``RecordSchedule`` with its blocks replaced; None when it has no list of them.

    A period that goes past midnight is written as a block for each day. Raises ``ValueError``
    for a mode CGI does not have.
    """
    blocks = record_blocks(periods)
    for mode, _ in blocks:
        if mode not in _RECORD_MODES:
            msg = f"a camera of before ISAPI does not record on {mode}"
            raise ValueError(msg)

    def entries(prefix: str) -> str:
        opening = f"<{prefix}TimeBlock>"
        return "".join(
            block_document(block, prefix, seconds=True).replace(
                opening, f"{opening}<{prefix}recordType>{_RECORD_MODES[mode]}</{prefix}recordType>", 1
            )
            for mode, block in blocks
        )

    return refill(text, "TimeBlockList", entries)


def record_blocks(periods: Iterable[RecordingPeriod]) -> list[tuple[RecordingMode, TimeBlock]]:
    """Return the blocks of some periods in order, each with what it records on."""
    blocks = [(period.mode, block) for period in periods for block in _days_of(period)]
    return sorted(blocks, key=lambda each: (_WEEKDAYS.index(each[1].day or Weekday.MONDAY), each[1].begin))


def _days_of(period: RecordingPeriod) -> list[TimeBlock]:
    """Return the blocks of a period, one for each day it covers."""
    days = (period.end_day - period.start_day) % len(_WEEK)
    if not days and period.end <= period.start:
        days = len(_WEEK)  # it ends where it starts, a week later
    limits = [period.start, *[MIDNIGHT] * days, period.end]
    blocks = []
    for offset, (begin, end) in enumerate(pairwise(limits)):
        if offset == days and end == MIDNIGHT:
            break  # it ended with the day before
        blocks.append(TimeBlock(_WEEKDAYS[(period.start_day + offset) % len(_WEEK)], begin, end))
    return blocks


# ------------------------------------------------------------------ the date over the picture

DATE_OVERLAY: Final = "/ISAPI/System/Video/inputs/channels/{channel}/overlays/dateTimeOverlay"
NAME_OVERLAY: Final = "/ISAPI/System/Video/inputs/channels/{channel}/overlays/channelNameOverlay"
"""Each overlay alone: CGI has no document of them all."""
DATE_STYLE: Final = "type"
_DATE_STYLES: Final = {"0": "YYYY-MM-DD", "1": "MM-DD-YYYY", "4": "DD-MM-YYYY"}
"""The ways to write the date, by their number, as ISAPI names them."""


def date_style(code: str | None) -> str | None:
    """Return how the date is written; the number itself when it is another one."""
    return None if code is None else _DATE_STYLES.get(code, code)


def date_style_code(style: str) -> str:
    """Return the number of a way to write the date; ``ValueError`` for one CGI does not have."""
    for code, name in _DATE_STYLES.items():
        if name == style:
            return code
    msg = f"a camera of before ISAPI writes the date as {', '.join(_DATE_STYLES.values())}, not {style}"
    raise ValueError(msg)


# ------------------------------------------------------------------ the auxiliaries of a PTZ

AUXILIARY: Final = "auxcontrol?command={auxiliary}_PWRON"
"""The switch of an auxiliary, under its PTZ channel: CGI has no list of them."""
AUXILIARY_IDS: Final = {kind.value.upper(): kind for kind in AuxiliaryKind if kind is not AuxiliaryKind.OTHER}
"""The auxiliaries there are, by the id the library gives each (``WIPER``)."""


def parse_auxiliary(auxiliary_id: str, document: XmlNode) -> Auxiliary:
    """Return an auxiliary from its ``PTZAuxStatus``."""
    return Auxiliary(auxiliary_id, AUXILIARY_IDS[auxiliary_id], document.flag("enabled"))


def auxiliary_document(*, on: bool) -> str:
    """Return the switch of an auxiliary."""
    return f"<PTZAuxStatus><enabled>{'true' if on else 'false'}</enabled></PTZAuxStatus>"


# ------------------------------------------------------------------ what a trigger does

_NOTIFICATION: Final = re.compile(r"<(?:[\w.-]+:)?EventTriggerNotification[\s>]", re.IGNORECASE)


def next_notification_id(text: str) -> str:
    """Return the number of a notification to add to a trigger: CGI numbers them."""
    return str(len(_NOTIFICATION.findall(text)) + 1)
