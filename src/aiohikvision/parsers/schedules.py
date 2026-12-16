"""Where the arming schedule of each detection is, and a week of time blocks as ISAPI writes it."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import time
from typing import TYPE_CHECKING, Final

from aiohikvision.models.detections import Detection
from aiohikvision.models.schedules import Analytic, ArmingSchedule
from aiohikvision.models.week import MIDNIGHT, TimeBlock, Weekday, WeekSchedule
from aiohikvision.parsers._lists import refill
from aiohikvision.parsers.ids import seg, token_id

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping

    from aiohikvision.isapi.wire.xmlview import XmlNode

SCHEDULES: Final = "/ISAPI/Event/schedules"
DAY_SECONDS: Final = 24 * 60 * 60
_TIME: Final = re.compile(r"(\d{1,2}):(\d{2})(:\d{2})?")
"""A time of the day; what may follow (a fraction, a time zone) does not count."""
_TRAILING_NUMBER: Final = re.compile(r"\d+$")


@dataclass(frozen=True, slots=True)
class ScheduleAddress:
    """Where the schedules of a detection are, one per channel."""

    folder: str
    """The list of every channel's, under :data:`SCHEDULES`."""
    prefix: str | None = None
    """What the id of a channel's starts with (``VMD`` in ``VMD-1``); None when it is the channel
    alone. The ids a list holds come first: devices do not all write them this way."""
    item_folder: str | None = None
    """Where one schedule is, when it is not in ``folder``."""
    listed: bool = True
    """Whether the device has a list of them; without one, a schedule is asked for by its id."""

    @property
    def list_path(self) -> str:
        """Return the path of the list."""
        return f"{SCHEDULES}/{self.folder}"

    def path(self, schedule_id: str) -> str:
        """Return the path of one schedule."""
        return f"{SCHEDULES}/{self.item_folder or self.folder}/{seg(schedule_id)}"

    def ids(self, channel: int) -> tuple[str, ...]:
        """Return the ids a channel's schedule may have, the likeliest first."""
        plain = str(channel)
        return (f"{self.prefix}-{plain}", plain) if self.prefix else (plain,)


ADDRESSES: Final[Mapping[Detection | Analytic, ScheduleAddress]] = {
    Detection.MOTION: ScheduleAddress("motionDetections", "VMD"),
    Detection.INTRUSION: ScheduleAddress("fieldDetections"),
    Detection.LINE_CROSSING: ScheduleAddress("lineDetections"),
    Detection.REGION_ENTRANCE: ScheduleAddress("regionEntrances"),
    Detection.REGION_EXITING: ScheduleAddress("regionExitings"),
    Detection.THERMOMETRY: ScheduleAddress("Thermometry", "thermometry", item_folder="thermometry"),
    Analytic.LOITERING: ScheduleAddress("loiterings", "loitering"),
    Analytic.PEOPLE_COUNTING: ScheduleAddress("countings"),
    Analytic.REVERSE_ENTRANCE: ScheduleAddress("reverseEntrance", "reverseEntrance", listed=False),
    Analytic.QUEUE: ScheduleAddress("personQueueDetection", "personQueueDetection"),
    Analytic.FACE_CAPTURE: ScheduleAddress("faceSnap", "faceSnap"),
    Analytic.FACE_COMPARISON: ScheduleAddress("faceContrast", "faceContrast"),
    Analytic.STRANGER: ScheduleAddress("whiteListFaceContrast", "whiteListFaceContrast"),
    Analytic.FREQUENT_PERSON: ScheduleAddress("HFPD"),
    Analytic.FACE_TEMPERATURE: ScheduleAddress("faceThermometrys", "faceThermometry"),
    Analytic.MIXED_TARGET: ScheduleAddress("mixedTargetDetection"),
    Analytic.SAFETY_HELMET: ScheduleAddress("safetyHelmetDetection"),
    Analytic.HEAT_MAP: ScheduleAddress("heatMaps", listed=False),
    Analytic.INTERSECTION: ScheduleAddress("intersectionAnalysis"),
    Analytic.VEHICLE: ScheduleAddress("vehicledetects", "vehicledetection"),
    Analytic.PLATE_BLOCK_LIST: ScheduleAddress("blackList", "blacklist"),
    Analytic.PLATE_ALLOW_LIST: ScheduleAddress("whiteList", "whitelist"),
    Analytic.VIBRATION: ScheduleAddress("vibrationDetection", "vibrationDetection", listed=False),
    Analytic.TEMPERATURE_PRE_ALARM: ScheduleAddress("TMPA", "TMPA"),
    Analytic.RADAR_INTRUSION: ScheduleAddress("radarFieldDetections", "radarFieldChannel"),
    Analytic.RADAR_LINE_CROSSING: ScheduleAddress("radarLineDetections", "radarLineChannel"),
}
"""The schedules of each detection. Those missing here have no path known."""


def parse_schedules(document: XmlNode | None, detection: Detection | Analytic) -> tuple[ArmingSchedule, ...]:
    """Return the schedules of a list, or the one of a ``Schedule``.

    One without an id, or with an id unsafe in a path, cannot be changed: left out.
    """
    if document is None:
        return ()
    nodes = [document] if document.name == "Schedule" else document.all("Schedule")
    return tuple(
        ArmingSchedule(detection, schedule_id, _channel(node, schedule_id), parse_week(node))
        for node in nodes
        if (schedule_id := token_id(node.text("id")))
    )


def _channel(node: XmlNode, schedule_id: str) -> int | None:
    """Return the channel of a schedule: the one written, else the number its id ends in."""
    written = node.numeric("videoInputChannelID") or node.numeric("dynVideoInputChannelID")
    if written:
        return written
    number = _TRAILING_NUMBER.search(schedule_id)
    return int(number[0]) if number else None


def parse_week(node: XmlNode) -> WeekSchedule:
    """Return the week of an element that holds a ``TimeBlockList``, its holidays when it has any list."""
    holidays = node.first("HolidayBlockList")
    return WeekSchedule(
        _blocks(node.all("TimeBlockList/TimeBlock")),
        None if holidays is None else _blocks(holidays.all("TimeBlock")),
    )


def _blocks(nodes: Iterable[XmlNode]) -> tuple[TimeBlock, ...]:
    """Return the blocks that last: a device fills its unused ones with 00:00 to 00:00."""
    return tuple(block for node in nodes if (block := parse_block(node)) is not None)


def parse_block(node: XmlNode) -> TimeBlock | None:
    """Return a ``TimeBlock``; None when it lasts nothing or its times cannot be read."""
    begin = _seconds(node.text("TimeRange/beginTime"))
    end = _seconds(node.text("TimeRange/endTime"))
    if begin is None or end is None:
        return None
    if end == 0 < begin:  # the midnight a block of the evening ends at, written 00:00
        end = DAY_SECONDS
    return TimeBlock(_day(node.text("dayOfWeek")), _time(begin), _time(end)) if begin < end else None


def _day(text: str | None) -> Weekday | None:
    """Return the day of an ISO number (``1``) or of a name (``Monday``); None for anything else."""
    written = (text or "").lower()
    if written.isdecimal():
        return Weekday.from_code(int(written))
    return next((day for day in Weekday if day == written), None)


def _seconds(text: str | None) -> int | None:
    """Return a time of the day in seconds, 24:00 included; None when it is none."""
    found = _TIME.match(text or "")
    if found is None:
        return None
    hours, minutes, seconds = found.groups(default=":0")
    total = int(hours) * 3600 + int(minutes) * 60 + int(seconds[1:])
    return total if total <= DAY_SECONDS else None


def _time(seconds: int) -> time:
    """Return the time of the day some seconds after midnight; midnight for its very end."""
    minutes, second = divmod(seconds % DAY_SECONDS, 60)
    return time(minutes // 60, minutes % 60, second)


def with_week(text: str, week: WeekSchedule) -> str | None:
    """Return the document of a ``Schedule`` with its blocks replaced, the rest as it came.

    The holidays are replaced only when the week has some to write. None when the document has no
    list to write them in. The times keep the precision the document writes (``08:00:00``, ``08:00``).
    """
    written = _TIME.search(text)
    seconds = written is None or written[3] is not None

    def entries(blocks: tuple[TimeBlock, ...]) -> Callable[[str], str]:
        return lambda prefix: "".join(block_document(block, prefix, seconds=seconds) for block in blocks)

    edited = refill(text, "TimeBlockList", entries(week.sorted().blocks))
    if edited is None or week.holidays is None:
        return edited
    return refill(edited, "HolidayBlockList", entries(week.holidays))


def block_document(block: TimeBlock, prefix: str, *, seconds: bool) -> str:
    """Return a ``TimeBlock``, its elements in the document's namespace prefix."""
    kept = len("00:00:00") if seconds else len("00:00")
    begin = block.begin.strftime("%H:%M:%S")[:kept]
    end = ("24:00:00" if block.end == MIDNIGHT else block.end.strftime("%H:%M:%S"))[:kept]
    day = f"<{prefix}dayOfWeek>{block.day.code}</{prefix}dayOfWeek>" if block.day else ""
    return (
        f"<{prefix}TimeBlock>{day}<{prefix}TimeRange><{prefix}beginTime>{begin}</{prefix}beginTime>"
        f"<{prefix}endTime>{end}</{prefix}endTime></{prefix}TimeRange></{prefix}TimeBlock>"
    )
