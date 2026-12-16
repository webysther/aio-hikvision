"""When each detection is armed: the week in which it raises its events."""

from __future__ import annotations

from typing import TYPE_CHECKING

from aiohikvision.cgi.resources import (
    EVENT_SCHEDULES,
    SCHEDULED_EVENTS,
    check_week,
    parse_event_schedule,
)
from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.parsers.schedules import ADDRESSES, parse_schedules, with_week
from aiohikvision.services._untried import untried
from aiohikvision.services.write import VerifyMismatch

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.models.detections import Detection
    from aiohikvision.models.schedules import Analytic, ArmingSchedule
    from aiohikvision.models.week import WeekSchedule


class Schedules:
    """The arming schedules of the detections of a device."""

    def __init__(self, link: IsapiLink) -> None:
        """Talk to the device through its link."""
        self.link = link

    async def every(self, detection: Detection | Analytic) -> tuple[ArmingSchedule, ...]:
        """Return the schedules of a detection on every channel, in one request.

        Empty when the device has none, and for a detection whose schedules are not listed
        (:data:`~aiohikvision.parsers.schedules.ADDRESSES`).
        """
        if self.link.cgi:
            found = await self._find_by_cgi(detection)
            return (found[1],) if found is not None else ()
        address = ADDRESSES.get(detection)
        if address is None or not address.listed:
            return ()
        return parse_schedules(await self.link.read_xml(address.list_path, optional=True), detection)

    async def read(self, detection: Detection | Analytic, channel: int = 1) -> ArmingSchedule | None:
        """Return the schedule of a detection of a channel; None when it has none."""
        found = await self._find(detection, channel)
        return found[1] if found is not None else None

    @untried
    async def write(self, detection: Detection | Analytic, week: WeekSchedule, channel: int = 1) -> None:
        """Arm a detection of a channel in the blocks of a week only, and read it back.

        ``WeekSchedule.always()`` arms it all the time, ``WeekSchedule()`` never. Nothing is
        written when the device already has that week. Raises ``Unsupported`` when the channel has
        no such schedule, or one whose blocks each hold more than their hours (the scene of a
        vehicle detection), which a week does not tell; ``VerifyMismatch`` when the device kept
        another week. A camera of before ISAPI takes one block a day (``ValueError``).
        """
        if self.link.cgi:
            check_week(week)
        found = await self._find(detection, channel)
        if found is None:
            msg = f"channel {channel} has no arming schedule of {detection}"
            raise Unsupported(msg)
        path, current = found
        if _holds(current, week):
            return
        text = await self.link.read_text(path) or ""
        if any(parse(text).walk("CustomExtension")):
            msg = f"{path} has blocks that hold more than their hours"
            raise Unsupported(msg)
        edited = with_week(text, week)
        if edited is None:
            msg = f"{path} has no list of blocks to write"
            raise Unsupported(msg)
        await self.link.write_xml(path, edited)
        document = await self.link.read_xml(path)
        back = (
            parse_event_schedule(document, detection)
            if self.link.cgi
            else next(iter(parse_schedules(document, detection)), None)
        )
        if back is None or not _holds(back, week):
            msg = f"{path} kept another week"
            raise VerifyMismatch(msg, 200, element="TimeBlockList")

    async def _find(self, detection: Detection | Analytic, channel: int) -> tuple[str, ArmingSchedule] | None:
        """Return where the schedule of a channel is, and the schedule; None when it has none.

        The list names its ids the way the device does; without one, or when it does not hold the
        channel, the ids the channel's may have are tried.
        """
        if self.link.cgi:
            return await self._find_by_cgi(detection) if channel == 1 else None
        address = ADDRESSES.get(detection)
        if address is None:
            return None
        for schedule in await self.every(detection):
            if schedule.channel == channel:
                return address.path(schedule.id), schedule
        for schedule_id in address.ids(channel):
            path = address.path(schedule_id)
            single = parse_schedules(await self.link.read_xml(path, optional=True), detection)
            if single:
                return path, single[0]
        return None

    async def _find_by_cgi(self, detection: Detection | Analytic) -> tuple[str, ArmingSchedule] | None:
        """Return the schedule of a camera of before ISAPI, which has one channel, and where it is."""
        if detection not in SCHEDULED_EVENTS:
            return None
        for path in EVENT_SCHEDULES:
            where = path.format(event=SCHEDULED_EVENTS[detection])
            found = parse_event_schedule(await self.link.read_xml(where, optional=True), detection)
            if found is not None:
                return where, found
        return None


def _holds(schedule: ArmingSchedule, week: WeekSchedule) -> bool:
    """Tell whether a schedule has the blocks of a week, in any order, and its holidays if it has some."""
    kept, wanted = schedule.week.sorted(), week.sorted()
    return kept.blocks == wanted.blocks and wanted.holidays in (None, kept.holidays)
