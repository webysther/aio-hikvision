"""People counted by a camera: in and out, in queues, and where they stay (the heat map).

:class:`Counting`, :class:`Queues` and :class:`HeatMap`, each about one channel at a time. A
channel without the function answers None, or nothing, to what is read, and raises
``Unsupported`` to what is written.

A report is asked for a day, a week, a month or a year of the device's own calendar. Its rows
keep the times the device wrote: aware when it writes their offset, else naive and on its wall
clock (:mod:`aiohikvision.models.counting`).
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any, Final

from aiohikvision.isapi.wire.faults import DeviceRejected, NotIsapi, Unsupported
from aiohikvision.isapi.wire.xmlview import XmlError
from aiohikvision.models.counting import CountReport, HeatMapBy, HeatReport, ReportPeriod
from aiohikvision.parsers.counting import (
    COUNTING_ELEMENTS,
    HEAT_MAP_ELEMENTS,
    INTELLIGENT,
    QUEUE_ROOT,
    VIDEO_INPUTS,
    count_search,
    device_day,
    edits,
    has_statistic,
    heat_picture_query,
    heat_search,
    is_complete,
    merged_rows,
    parse_count_rows,
    parse_counting,
    parse_counting_status,
    parse_heat_map,
    parse_heat_rows,
    parse_queue_rows,
    parse_queues,
    parse_reverse_alarms,
    period_span,
    queue_edits,
    queue_search,
    reverse_alarm_switched,
    statistics_asked,
)
from aiohikvision.parsers.ids import seg
from aiohikvision.parsers.system import TIME
from aiohikvision.services._untried import untried
from aiohikvision.services.write import VerifyMismatch, patch_and_verify, patch_json_and_verify

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence
    from datetime import date, datetime

    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.isapi.wire.xmlview import XmlNode
    from aiohikvision.models.counting import (
        CountingSettings,
        CountingStatus,
        CountInterval,
        CountRow,
        HeatMapSettings,
        QueueRow,
        QueueSettings,
    )

JSON_TYPE: Final = "application/json"
HTTP_OK: Final = 200
"""The status of a write the device took, kept by the error when it reads back otherwise."""
DOCUMENT_STARTS: Final = (b"<", b"{")
"""How XML and JSON begin: a device may answer 200 with a document where a picture is asked."""
EVERYTHING: Final = ((0, None),)
"""The one range of a queue's statistics that leaves nothing out: from zero up."""


class Counting:
    """The people a camera counts as they enter, leave or pass by."""

    def __init__(self, link: IsapiLink) -> None:
        """Talk to the device through its link."""
        self.link = link
        self._statistics: dict[int, tuple[str, ...]] = {}

    async def settings(self, channel: int = 1) -> CountingSettings | None:
        """Return whether a channel counts people, and how; None when it cannot."""
        return parse_counting(await self.link.read_xml(_counting(channel), optional=True))

    async def status(self, channel: int = 1) -> CountingStatus | None:
        """Return whether the count is running, stopped or paused; None when the device does not tell."""
        return parse_counting_status(await self.link.read_xml(f"{_counting(channel)}/status", optional=True))

    @untried
    async def switch(self, channel: int = 1, *, on: bool) -> None:
        """Count the people of a channel, or stop, and check that it took."""
        await _change(self.link, _counting(channel), edits(COUNTING_ELEMENTS, {"enabled": on}))

    @untried
    async def change(
        self,
        channel: int = 1,
        *,
        upload_every: int | None = None,
        every_second: bool | None = None,
        children: bool | None = None,
    ) -> None:
        """Change how a channel counts, only what is given, and check that it took.

        ``upload_every``: minutes between two alerts with the count of the time that ended (1,
        5, 10, 15, 20, 30 or 60 on the devices that list them). ``every_second``: alerts with
        the count as it stands too. ``children``: count them apart. One the device does not
        have raises ``Unsupported``, and nothing is written.
        """
        values = {"upload_every": upload_every, "every_second": every_second, "children": children}
        await _change(self.link, _counting(channel), edits(COUNTING_ELEMENTS, values))

    @untried
    async def reset(self, channel: int = 1) -> None:
        """Set the count of a channel back to zero now, as the device can do each day by itself.

        It cannot be undone: the count there was is lost. Read it first if it matters.
        """
        await self.link.call("PUT", f"{_counting(channel)}/resetCount")

    async def today(self, channel: int = 1) -> CountReport | None:
        """Return the people counted since midnight on the device's clock, by the hour.

        Its ``entered``, ``left`` and ``passed`` are the counts so far. They are of the
        calendar day: the running count the device shows and sends in its alerts may have
        started over at another hour (``daily_reset``). None when the channel does not count
        or the device does not tell its time.
        """
        day = device_day(await self.link.read_xml(TIME, optional=True))
        return await self.report(day, channel=channel) if day is not None else None

    async def report(
        self,
        day: date,
        period: ReportPeriod = ReportPeriod.DAY,
        *,
        channel: int = 1,
        interval: CountInterval | None = None,
        children: bool = False,
    ) -> CountReport | None:
        """Return the people counted over the day, week (from Monday), month or year ``day`` is in.

        ``interval`` asks for rows of another length than the period's own, and ``children``
        for the children alone, on a device that offers them. None when it keeps no counts.
        """
        rows: tuple[CountRow, ...] = ()
        complete = True
        answered = False
        for statistic in await self._asked(channel):
            if has_statistic(rows, statistic):
                continue
            answer = await _search(
                self.link,
                f"{_counting(channel)}/search",
                count_search(statistic, period, day, interval=interval, children=children),
            )
            if answer is None:
                break
            answered = True
            rows = merged_rows(rows, parse_count_rows(answer))
            complete = complete and is_complete(answer)
        if not answered:
            return None
        return CountReport(period, period_span(period, day)[0].date(), rows, complete)

    async def _asked(self, channel: int) -> tuple[str, ...]:
        """Return the statistics that make a whole report of a channel, asked of the device once."""
        if channel not in self._statistics:
            self._statistics[channel] = statistics_asked(
                await self.link.read_xml(f"{_counting(channel)}/search/capabilities", optional=True)
            )
        return self._statistics[channel]

    async def reverse_alarms(self, channel: int = 1) -> dict[int, bool]:
        """Return whether each region of a channel raises an alert when someone goes the wrong way.

        By the number of the region; empty when the channel cannot.
        """
        return parse_reverse_alarms(await self.link.read_json(_reverse_alarm(channel), optional=True))

    @untried
    async def switch_reverse_alarm(self, region: int, channel: int = 1, *, on: bool) -> None:
        """Raise an alert when someone goes the wrong way in a region, or stop, and check that it took."""
        path = _reverse_alarm(channel)
        document = reverse_alarm_switched(await self.link.read_json(path), region, on=on)
        if document is None:
            msg = f"channel {channel} has no region {region} with an alert of the wrong way"
            raise Unsupported(msg)
        await self.link.call("PUT", path, body=document, content_type=JSON_TYPE)
        if parse_reverse_alarms(await self.link.read_json(path)).get(region) is not on:
            msg = f"the alert of region {region} did not stick"
            raise VerifyMismatch(msg, HTTP_OK, "verify", element="enabled")


class Queues:
    """The queues a camera watches: how many people are in them, and how long they wait.

    How many there are now comes only with the alerts of the event stream
    (:func:`aiohikvision.parsers.counting.parse_queue_alert`), with ``live`` on.
    """

    def __init__(self, link: IsapiLink) -> None:
        """Talk to the device through its link."""
        self.link = link

    async def settings(self, channel: int = 1) -> QueueSettings | None:
        """Return what a channel watches of its queues, and its rules; None when it cannot."""
        return parse_queues(await self.link.read_json(_queues(channel), optional=True))

    @untried
    async def switch(
        self,
        channel: int = 1,
        *,
        lengths: bool | None = None,
        waits: bool | None = None,
        live: bool | None = None,
    ) -> None:
        """Watch how many people queue, how long they wait, or tell each who joins or leaves.

        Only what is given changes, and it is checked that it took. One the device does not
        have raises ``Unsupported``, and nothing is written.
        """
        switches = {"lengths": lengths, "waits": waits, "live": live}
        path = _queues(channel)
        if changed := queue_edits(await self.link.read_json(path), switches):
            await patch_json_and_verify(self.link, path, QUEUE_ROOT, changed)

    async def lengths(
        self,
        day: date,
        period: ReportPeriod = ReportPeriod.DAY,
        *,
        channel: int = 1,
        rules: Sequence[int] | None = None,
        ranges: Iterable[tuple[int | None, int | None]] = EVERYTHING,
    ) -> tuple[QueueRow, ...]:
        """Return how many people queued over the day, week (from Monday), month or year ``day`` is in.

        A row an hour for a day, else a row a day, for each rule (all of them unless ``rules``
        names some) and each range (the least and the most people, None for no limit). Devices
        take up to three of each. Empty when the channel watches no queue.
        """
        return await self._rows(day, period, channel, rules, ranges, waits=False)

    async def waits(
        self,
        day: date,
        period: ReportPeriod = ReportPeriod.DAY,
        *,
        channel: int = 1,
        rules: Sequence[int] | None = None,
        ranges: Iterable[tuple[int | None, int | None]] = EVERYTHING,
    ) -> tuple[QueueRow, ...]:
        """Return how long people waited, as :meth:`lengths`; its values and ``ranges`` are seconds."""
        return await self._rows(day, period, channel, rules, ranges, waits=True)

    async def _rows(
        self,
        day: date,
        period: ReportPeriod,
        channel: int,
        rules: Sequence[int] | None,
        ranges: Iterable[tuple[int | None, int | None]],
        *,
        waits: bool,
    ) -> tuple[QueueRow, ...]:
        """Return the statistics of the lengths of the queues, or of the waits."""
        if rules is None:
            settings = await self.settings(channel)
            rules = [rule.id for rule in settings.rules] if settings is not None else []
        if not rules:
            return ()
        path = _queues(channel, "/queueTimeResult" if waits else "/queueCountingResult")
        query = queue_search(period, day, rules, ranges, waits=waits)
        try:
            reply = await self.link.call("POST", path, body=json.dumps(query), content_type=JSON_TYPE)
            answer: Any = reply.json()
        except Unsupported:
            return ()
        except ValueError as err:
            msg = f"{path}: invalid JSON"
            raise NotIsapi(msg) from err
        return parse_queue_rows(answer)


class HeatMap:
    """Where in its view a camera sees people stay, or most of them."""

    def __init__(self, link: IsapiLink) -> None:
        """Talk to the device through its link."""
        self.link = link

    async def settings(self, channel: int = 1) -> HeatMapSettings | None:
        """Return whether a channel makes a heat map, and how; None when it cannot."""
        return parse_heat_map(await self.link.read_xml(_heat_map(channel), optional=True))

    @untried
    async def switch(self, channel: int = 1, *, on: bool) -> None:
        """Make the heat map of a channel, or stop, and check that it took."""
        await _change(self.link, _heat_map(channel), edits(HEAT_MAP_ELEMENTS, {"enabled": on}))

    @untried
    async def change(
        self,
        channel: int = 1,
        *,
        sensitivity: int | None = None,
        background_update: int | None = None,
        scene_change: int | None = None,
        min_object_size: int | None = None,
        target_tracking: bool | None = None,
    ) -> None:
        """Change how the heat map of a channel is made, only what is given, and check that it took.

        The levels go from 1 to 100. One the device does not have raises ``Unsupported``, and
        nothing is written.
        """
        values = {
            "sensitivity": sensitivity,
            "background_update": background_update,
            "scene_change": scene_change,
            "min_object_size": min_object_size,
            "target_tracking": target_tracking,
        }
        await _change(self.link, _heat_map(channel), edits(HEAT_MAP_ELEMENTS, values))

    async def report(
        self,
        day: date,
        period: ReportPeriod = ReportPeriod.DAY,
        *,
        by: HeatMapBy = HeatMapBy.DURATION,
        channel: int = 1,
    ) -> HeatReport | None:
        """Return how hot the view was over the day, week (from Monday), month or year ``day`` is in.

        ``by`` how long people stayed, or how many they were. None when the channel has no heat map.
        """
        answer = await _search(self.link, f"{_heat_map(channel)}/search", heat_search(period, day, by))
        if answer is None:
            return None
        start = period_span(period, day)[0].date()
        return HeatReport(period, start, by, parse_heat_rows(answer), is_complete(answer))

    async def picture(
        self, start: datetime, end: datetime, *, by: HeatMapBy = HeatMapBy.DURATION, channel: int = 1
    ) -> bytes | None:
        """Return the heat map of a stretch of time as a picture; None when the channel has none.

        A naive time is the device's wall clock; an aware one is sent with its offset.
        """
        path = f"{_heat_map(channel)}/picture?{heat_picture_query(start, end, by)}"
        try:
            reply = await self.link.read_bytes(path)
        except Unsupported:
            return None
        if not reply.body or reply.body.lstrip().startswith(DOCUMENT_STARTS):
            msg = "the device sent no picture"
            raise DeviceRejected(msg, reply.status)
        return reply.body


def _counting(channel: int) -> str:
    """Return where the counting of a channel is."""
    return f"{VIDEO_INPUTS}/{seg(str(channel))}/counting"


def _reverse_alarm(channel: int) -> str:
    """Return where the alerts of the wrong way of a channel are."""
    return f"{_counting(channel)}/reverseAlarm?format=json"


def _heat_map(channel: int) -> str:
    """Return where the heat map of a channel is."""
    return f"{VIDEO_INPUTS}/{seg(str(channel))}/heatMap"


def _queues(channel: int, part: str = "") -> str:
    """Return where the queues of a channel are, or a part of them."""
    return f"{INTELLIGENT}/{seg(str(channel))}/personQueueDetection{part}?format=json"


async def _change(link: IsapiLink, path: str, changed: dict[str, str]) -> None:
    """Write the elements given of an XML document; nothing when there are none."""
    if changed:
        await patch_and_verify(link, path, changed)


async def _search(link: IsapiLink, path: str, query: str) -> XmlNode | None:
    """Ask for the rows of an XML report; None when the device has no such report."""
    try:
        return (await link.write_xml(path, query, "POST")).xml()
    except Unsupported:
        return None
    except XmlError as err:
        msg = f"{path}: {err}"
        raise NotIsapi(msg) from err
