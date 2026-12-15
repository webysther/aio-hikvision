"""People counting, queues and heat maps: their documents, and the alerts of the event stream.

Pure. The counting and the heat map are XML, the queues JSON. The functions that read an alert
take the document of a frame of the event stream, an ``XmlNode`` or parsed JSON, and return
None for the alert of another event.

Every date goes to the device as its wall clock: it is asked for a day of its own calendar.
"""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import date, datetime, time, timedelta
from typing import TYPE_CHECKING, Any, Final

from aiohikvision.isapi.wire.xmlview import XmlNode
from aiohikvision.models.counting import (
    CountingAlert,
    CountingMethod,
    CountingSettings,
    CountingState,
    CountingStatus,
    CountInterval,
    CountRow,
    HeatMapAlert,
    HeatMapBy,
    HeatMapSettings,
    HeatRow,
    HeatValues,
    QueueAlert,
    QueueAlertKind,
    QueueRow,
    QueueRule,
    QueueSettings,
    QueueTrigger,
    ReportPeriod,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

VIDEO_INPUTS: Final = "/ISAPI/System/Video/inputs/channels"
INTELLIGENT: Final = "/ISAPI/Intelligent/channels"

QUEUE_ROOT: Final = "PersonQueueDetectionInfo"
"""What the document of a channel's queues holds everything under."""
QUEUE_SWITCHES: Final = {"lengths": "countingEnabled", "waits": "queueTimeEnabled", "live": "realTimeEnabled"}
"""Where each switch of the queues is in their document."""

COUNTING_ELEMENTS: Final = {
    "enabled": "enabled",
    "upload_every": "dataUploadCycle",
    "every_second": "SECUploadEnabled",
    "children": "ChildFilter/enabled",
}
"""Where each setting of the counting that can be changed is in its document."""
HEAT_MAP_ELEMENTS: Final = {
    "enabled": "enabled",
    "sensitivity": "sensitivityLevel",
    "background_update": "backgroundUpdateRate",
    "scene_change": "sceneChangeLevel",
    "min_object_size": "minObjectSize",
    "target_tracking": "targetTracking",
}
"""Where each setting of the heat map that can be changed is in its document."""

STATISTIC_COUNTS: Final = {
    "all": ("entered", "left"),
    "enternum": ("entered",),
    "exitnum": ("left",),
    "peoplepassing": ("passed",),
}
"""The counts each statistic of a report brings, by its name in lower case."""
DEFAULT_STATISTICS: Final = ("enternum", "exitnum")
"""What a device that does not say what it offers is asked: ``all`` came later than these."""

_REPORT_TYPES: Final = {
    ReportPeriod.DAY: "daily",
    ReportPeriod.WEEK: "weekly",
    ReportPeriod.MONTH: "monthly",
    ReportPeriod.YEAR: "yearly",
}
_INTERVALS: Final = {
    CountInterval.QUARTER_HOUR: "quarter",
    CountInterval.HALF_HOUR: "half",
    CountInterval.HOUR: "hour",
    CountInterval.DAY: "day",
    CountInterval.WEEK: "week",
    CountInterval.MONTH: "month",
}
_STATES: Final = {
    "counting": CountingState.COUNTING,
    "stopped": CountingState.STOPPED,
    "paused": CountingState.PAUSED,
}
_METHODS: Final = {
    "realtime": CountingMethod.REAL_TIME,
    "timerange": CountingMethod.TIME_RANGE,
    "signaltrigger": CountingMethod.SIGNAL,
}
_DOOR: Final = {"open": True, "close": False}
_TRIGGERS: Final = {trigger.value: trigger for trigger in QueueTrigger}
_JOINED: Final = {"enter": True, "leave": False}
_HEAT_MODELS: Final = {HeatMapBy.DURATION: "duration", HeatMapBy.PEOPLE: "PDC"}
_HEAT_BY: Final = {
    "duration": HeatMapBy.DURATION,
    "pdc": HeatMapBy.PEOPLE,
    "intersection": HeatMapBy.INTERSECTION,
}
_MORE: Final = "MORE"
"""``responseStatusStrg`` of an answer that leaves rows out."""

_XML: Final = '<?xml version="1.0" encoding="UTF-8"?>'
_ISAPI: Final = 'version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema"'

# The ranges of a queue's statistics and their rows: devices name them after what they measure,
# and some name the ranges of the waits after the lengths.
_RANGES: Final = ("CountRangeList", "WaitTimeRangeList", "CountList", "WaitTimeList")
_RANGE_ROWS: Final = ("CountingInfoList", "TimeInfoList")


def period_span(period: ReportPeriod, day: date) -> tuple[datetime, datetime]:
    """Return the first and last second of the period a day is in, without an offset."""
    if period is ReportPeriod.WEEK:
        first = date(day.year, day.month, day.day) - timedelta(days=day.weekday())
        after = first + timedelta(days=7)
    elif period is ReportPeriod.MONTH:
        first = date(day.year, day.month, 1)
        # 31 days after the first of a month is always in the next one
        after = (first + timedelta(days=31)).replace(day=1)
    elif period is ReportPeriod.YEAR:
        first, after = date(day.year, 1, 1), date(day.year + 1, 1, 1)
    else:
        first = date(day.year, day.month, day.day)
        after = first + timedelta(days=1)
    return datetime.combine(first, time()), datetime.combine(after, time()) - timedelta(seconds=1)


def device_day(document: XmlNode | None) -> date | None:
    """Return the day it is on the device's clock, from ``/ISAPI/System/time``; None when it does not say."""
    now = _moment(document.text("localTime")) if document is not None else None
    return now.date() if now is not None else None


def edits(elements: Mapping[str, str], values: Mapping[str, bool | int | None]) -> dict[str, str]:
    """Return the text of each element to change, by its path, for the settings given (not None)."""
    return {
        elements[name]: ("true" if value else "false") if isinstance(value, bool) else str(value)
        for name, value in values.items()
        if value is not None
    }


# ------------------------------------------------------------------ counting


def parse_counting(document: XmlNode | None) -> CountingSettings | None:
    """Return how a channel counts (``Counting``); None when it does not say whether it does."""
    if document is None or (enabled := document.flag("enabled")) is None:
        return None
    return CountingSettings(
        enabled,
        upload_every=document.numeric("dataUploadCycle"),
        every_second=document.flag("SECUploadEnabled"),
        children=document.flag("ChildFilter/enabled"),
        child_height=document.numeric("ChildFilter/heightThreshold"),
        daily_reset=_time_of_day(document.text("dailyResetTime")),
        trigger=document.text("countingType"),
    )


def parse_counting_status(document: XmlNode | None) -> CountingStatus | None:
    """Return what the counting of a channel is doing (``CountingStatus``)."""
    if document is None:
        return None
    return CountingStatus(
        _STATES.get((document.text("status") or "").lower(), CountingState.OTHER),
        _time_of_day(document.text("time")),
        _DOOR.get((document.text("doorStatus") or "").lower()),
    )


def statistics_asked(document: XmlNode | None) -> tuple[str, ...]:
    """Return the statistics to ask for a whole report, as ``CountingSearchCap`` spells them.

    Entered and left at once where the device offers it (``all``), else one after the other.
    """
    offered = {name.lower(): name for name in document.options("statisticType")} if document else {}
    each = ("all",) if "all" in offered else DEFAULT_STATISTICS
    asked = tuple(offered[name] for name in (*each, "peoplepassing") if name in offered)
    return asked or DEFAULT_STATISTICS


def count_search(
    statistic: str,
    period: ReportPeriod,
    day: date,
    *,
    interval: CountInterval | None = None,
    children: bool = False,
) -> str:
    """Return the ``CountingStatisticsDescription`` of one statistic of a report."""
    return (
        f"{_XML}<CountingStatisticsDescription {_ISAPI}>"
        f"<statisticType>{statistic}</statisticType>"
        f"{_period_elements(period, day)}"
        + (f"<MinTimeInterval>{_INTERVALS[interval]}</MinTimeInterval>" if interval else "")
        + ("<child>true</child>" if children else "")
        + "</CountingStatisticsDescription>"
    )


def parse_count_rows(document: XmlNode) -> tuple[CountRow, ...]:
    """Return the rows of a ``CountingStatisticsResult``."""
    return tuple(
        CountRow(
            *_time_span(node),
            entered=node.numeric("enterCount"),
            left=node.numeric("exitCount"),
            passed=node.numeric("peoplePassingCount"),
        )
        for node in document.all("matchList/matchElement")
    )


def has_statistic(rows: Iterable[CountRow], statistic: str) -> bool:
    """Return whether rows already say every count of a statistic."""
    said = {name for row in rows for name in ("entered", "left", "passed") if getattr(row, name) is not None}
    return said.issuperset(STATISTIC_COUNTS[statistic.lower()])


def merged_rows(rows: Sequence[CountRow], more: Sequence[CountRow]) -> tuple[CountRow, ...]:
    """Return the rows of two statistics of one report as one: a row per stretch of time."""
    # Rows without a time are matched by their place
    merged = {(row.start or place, row.end): row for place, row in enumerate(rows)}
    for place, row in enumerate(more):
        key = (row.start or place, row.end)
        known = merged.get(key)
        merged[key] = row if known is None else _with_counts(known, row)
    return tuple(merged.values())


def _with_counts(row: CountRow, other: CountRow) -> CountRow:
    """Return a row with the counts of another where it has none."""
    return replace(
        row,
        entered=other.entered if row.entered is None else row.entered,
        left=other.left if row.left is None else row.left,
        passed=other.passed if row.passed is None else row.passed,
    )


def is_complete(document: XmlNode) -> bool:
    """Return whether the answer to a search holds every row."""
    return (document.text("responseStatusStrg") or "").upper() != _MORE


def parse_reverse_alarms(document: object) -> dict[int, bool]:
    """Return whether each region raises an alert when someone goes the wrong way (``reverseAlarm``)."""
    return {
        region: enabled
        for entry in _objects(document, "reverseAlarm")
        if (region := _integer(_get(entry, "id"))) is not None
        and (enabled := _flag(_get(entry, "enabled"))) is not None
    }


def reverse_alarm_switched(document: object, region: int, *, on: bool) -> str | None:
    """Return the ``reverseAlarm`` document with a region switched, the rest as read; None without it."""
    changed = json.loads(json.dumps(document))
    for entry in _objects(changed, "reverseAlarm"):
        if _integer(_get(entry, "id")) == region and (key := _key(entry, "enabled")) is not None:
            entry[key] = written_like(entry[key], on=on)
            return json.dumps(changed)
    return None


def parse_counting_alert(document: object) -> CountingAlert | None:
    """Return what a counting alert says (``PeopleCounting``, XML); None for another event."""
    if not isinstance(document, XmlNode):
        return None
    people = document.first("peopleCounting")
    children = document.first("childCounting")
    counted = children if people is None else people
    if counted is None:
        return None
    start, end = _time_span(counted, "TimeRange")
    return CountingAlert(
        _METHODS.get((counted.text("statisticalMethods") or "").lower(), CountingMethod.OTHER),
        start=start,
        end=end or _moment(counted.text("RealTime/time")),
        entered=document.numeric("peopleCounting/enter"),
        left=document.numeric("peopleCounting/exit"),
        passed=document.numeric("peopleCounting/pass"),
        repeated=document.numeric("peopleCounting/duplicatePeople"),
        children_entered=document.numeric("childCounting/enter"),
        children_left=document.numeric("childCounting/exit"),
        resent=document.flag("isDataRetransmission") is True,
    )


# -------------------------------------------------------------------- queues


def parse_queues(document: object) -> QueueSettings | None:
    """Return how a channel watches its queues (``PersonQueueDetectionInfo``); None without it."""
    info = _get(document, QUEUE_ROOT)
    if not isinstance(info, dict):
        return None
    switches = {name: _flag(_get(info, key)) for name, key in QUEUE_SWITCHES.items()}
    return QueueSettings(
        **switches,
        rules=tuple(
            _queue_rule(number, entry)
            for entry in _objects(info, "RuleInfo")
            if (number := _integer(_get(entry, "ruleID"))) is not None
        ),
    )


def _queue_rule(number: int, entry: dict[str, Any]) -> QueueRule:
    """Return a rule of the queues."""
    length, waiting = _get(entry, "PersonQueueCounting"), _get(entry, "PersonQueueTime")
    return QueueRule(
        number,
        _text(_get(entry, "ruleName")),
        people=_integer(_get(length, "alarmCount")),
        people_max=_integer(_get(length, "maxAlarmCount")),
        people_trigger=_trigger(_get(length, "countTriggerType")),
        people_for=_integer(_get(length, "durationTime")),
        wait=_integer(_get(waiting, "alarmTime")),
        wait_trigger=_trigger(_get(waiting, "timeTriggerType")),
        repeat_after=_integer(_get(entry, "alarmIntervalTime")),
    )


def queue_edits(document: object, switches: Mapping[str, bool | None]) -> dict[str, bool | str]:
    """Return the keys to change in the queues' document for the switches given (not None).

    Each is spelled, and its value typed, as the device wrote it (``queuetimeEnabled``, ``"true"``).
    """
    info = _get(document, QUEUE_ROOT)
    return {
        _key(info, key) or key: written_like(_get(info, key), on=on)
        for name, key in QUEUE_SWITCHES.items()
        if (on := switches.get(name)) is not None
    }


def queue_search(
    period: ReportPeriod,
    day: date,
    rules: Iterable[int],
    ranges: Iterable[tuple[int | None, int | None]],
    *,
    waits: bool,
) -> dict[str, Any]:
    """Return what asks for the statistics of the queues: of their lengths, or of the ``waits``.

    Devices have no report of a year for them: it is asked as a custom one, by days. The times
    end in "Z", as devices take them here, and are its wall clock all the same.
    """
    start, end = period_span(period, day)
    low, high = ("minWaitTime", "maxWaitTime") if waits else ("minCount", "maxCount")
    description: dict[str, Any] = {
        "reportType": "custom" if period is ReportPeriod.YEAR else _REPORT_TYPES[period],
        "startTime": f"{start.isoformat()}Z",
        "RuleList": [{"ruleID": rule} for rule in rules],
        "WaitTimeRangeList" if waits else "CountRangeList": [
            {key: limit for key, limit in ((low, least), (high, most)) if limit is not None}
            for least, most in ranges
        ],
    }
    if period is ReportPeriod.YEAR:
        description |= {"endTime": f"{end.isoformat()}Z", "customReportAccuracy": "day"}
    return {"PersonQueueTimeDescription" if waits else "PersonQueueCountingDescription": description}


def parse_queue_rows(document: object) -> tuple[QueueRow, ...]:
    """Return the rows of ``PersonQueueCountingResult`` or ``PersonQueueTimeResult``."""
    result = _first(document, ("PersonQueueCountingResult", "PersonQueueTimeResult"))
    return tuple(
        QueueRow(
            rule,
            _integer(_first(span, ("minCount", "minWaitTime"))),
            _integer(_first(span, ("maxCount", "maxWaitTime"))),
            _moment(_get(row, "startTime")),
            _moment(_get(row, "endTime")),
            _integer(_first(row, ("count", "time"))),
        )
        for entry in _objects(result, "RuleList")
        if (rule := _integer(_get(entry, "ruleID"))) is not None
        for span in _objects(entry, *_RANGES)
        for row in _objects(span, *_RANGE_ROWS)
    )


def parse_queue_alert(document: object) -> QueueAlert | None:
    """Return what a queue alert says, JSON; None for another event.

    The events are ``personQueueCounting`` (its length), ``personQueueTime`` (a wait) and
    ``personQueueRealTime`` (someone joins or leaves).
    """
    event = (_text(_get(document, "eventType")) or "").lower()
    if event == "personqueuecounting":
        capture = _get(document, "RegionCapture")
        rule = _get(capture, "rule")
        return QueueAlert(
            QueueAlertKind.LENGTH,
            rule=_integer(_get(rule, "ruleID")),
            people=_integer(_get(_get(capture, "humanCounting"), "count")),
            limit=_integer(_get(rule, "alarmCount")),
            trigger=_trigger(_get(rule, "countTriggerType")),
        )
    if event == "personqueuetime":
        capture = _get(document, "humanCapture")
        rule, person = _get(capture, "rule"), _get(capture, "human")
        return QueueAlert(
            QueueAlertKind.WAIT,
            rule=_integer(_get(rule, "ruleID")),
            wait=_integer(_get(person, "waitTime")),
            limit=_integer(_get(rule, "alarmTime")),
            trigger=_trigger(_get(rule, "timeTriggerType")),
            person=_integer(_get(person, "targetID")),
        )
    if event == "personqueuerealtime":
        live = _get(document, "PersonQueueRealTimeData")
        return QueueAlert(
            QueueAlertKind.LIVE,
            rule=_integer(_get(live, "ruleID")),
            people=_integer(_get(live, "peopleNum")),
            wait=_integer(_get(live, "waitTime")),
            person=_integer(_get(live, "targetID")),
            joined=_JOINED.get((_text(_get(live, "personState")) or "").lower()),
            since=_moment(_get(live, "enterTime")),
        )
    return None


# ------------------------------------------------------------------ heat map


def parse_heat_map(document: XmlNode | None) -> HeatMapSettings | None:
    """Return how a channel makes its heat map (``HeatMap``); None when it does not say whether it does."""
    if document is None or (enabled := document.flag("enabled")) is None:
        return None
    return HeatMapSettings(
        enabled,
        sensitivity=document.numeric("sensitivityLevel"),
        background_update=document.numeric("backgroundUpdateRate"),
        scene_change=document.numeric("sceneChangeLevel"),
        min_object_size=document.numeric("minObjectSize"),
        target_tracking=document.flag("targetTracking"),
        regions=tuple(
            number
            for node in document.all("HeatMapRegionList/HeatMapRegion")
            if (number := node.numeric("id")) is not None
        ),
    )


def heat_search(period: ReportPeriod, day: date, by: HeatMapBy) -> str:
    """Return the ``HeatMapDataDescription`` of a report."""
    return (
        f"{_XML}<HeatMapDataDescription {_ISAPI}>"
        f"{_period_elements(period, day)}"
        f"<statisticalModel>{heat_model(by)}</statisticalModel></HeatMapDataDescription>"
    )


def heat_model(by: HeatMapBy) -> str:
    """Return how devices name what a heat map measures; ``ValueError`` for one only alerts have."""
    if by not in _HEAT_MODELS:
        msg = f"a heat map is by duration or people, not {by}"
        raise ValueError(msg)
    return _HEAT_MODELS[by]


def heat_picture_query(start: datetime, end: datetime, by: HeatMapBy) -> str:
    """Return the query of a heat map's picture: its times as given, their offset too when they have one."""
    return (
        f"starttime={start.isoformat(timespec='seconds')}&endtime={end.isoformat(timespec='seconds')}"
        f"&statisticalModel={heat_model(by)}"
    )


def parse_heat_rows(document: XmlNode) -> tuple[HeatRow, ...]:
    """Return the rows of a ``HeatMapDataResult``."""
    return tuple(
        HeatRow(*_time_span(node), node.numeric("value")) for node in document.all("matchList/matchElement")
    )


def parse_heat_map_alert(document: object) -> HeatMapAlert | None:
    """Return what a heat map alert says (``heatmap``, JSON); None for another event."""
    statistics = _get(document, "HeatMapValueStatistics")
    if not isinstance(statistics, dict):
        return None
    return HeatMapAlert(
        _HEAT_BY.get((_text(_get(statistics, "statisticsType")) or "").lower(), HeatMapBy.OTHER),
        _moment(_get(statistics, "startTime")),
        _moment(_get(statistics, "endTime")),
        tuple(
            HeatValues(
                _text(_get(entry, "heatmapDataType")),
                highest=_integer(_get(entry, "maxHeatMapValue")),
                lowest=_integer(_get(entry, "minHeatMapValue")),
                average=_integer(_get(entry, "timeHeatMapValue")),
                people=_integer(_get(entry, "curNumber")),
                left=_integer(_get(entry, "leaveNumber")),
                seconds=_integer(_get(entry, "totalTime")),
            )
            for entry in _objects(statistics, "HeatMapValue")
        ),
    )


# ------------------------------------------------------------------- helpers


def _period_elements(period: ReportPeriod, day: date) -> str:
    """Return what a search says of its period: no offset, so the device takes its own clock."""
    start, end = period_span(period, day)
    return (
        f"<reportType>{_REPORT_TYPES[period]}</reportType><timeSpanList><timeSpan>"
        f"<startTime>{start.isoformat()}</startTime><endTime>{end.isoformat()}</endTime>"
        "</timeSpan></timeSpanList>"
    )


def _time_span(node: XmlNode, name: str = "timeSpan") -> tuple[datetime | None, datetime | None]:
    """Return the start and end an element holds."""
    return _moment(node.text(f"{name}/startTime")), _moment(node.text(f"{name}/endTime"))


def _moment(written: object) -> datetime | None:
    """Read an ISO 8601 time as written: aware with an offset, naive without; None for another text."""
    try:
        return datetime.fromisoformat(written.strip()) if isinstance(written, str) else None
    except ValueError:
        return None


def _time_of_day(written: str | None) -> time | None:
    """Read a time of day (``22:00:00+08:00``); None for another text."""
    try:
        return time.fromisoformat(written) if written else None
    except ValueError:
        return None


def written_like(found: object, *, on: bool) -> bool | str:
    """Return a switch typed as the device wrote it: some write it as text."""
    return ("true" if on else "false") if isinstance(found, str) else on


def _key(document: object, name: str) -> str | None:
    """Return a key of an object as it is spelled there, whatever its case; None without it."""
    if not isinstance(document, dict):
        return None
    return next((key for key in document if key.lower() == name.lower()), None)


def _get(document: object, name: str) -> Any:  # noqa: ANN401  # what JSON holds
    """Return what an object holds under a key, whatever its case; None without it."""
    key = _key(document, name)
    return document[key] if key is not None and isinstance(document, dict) else None


def _first(document: object, names: Iterable[str]) -> Any:  # noqa: ANN401  # what JSON holds
    """Return what an object holds under the first of these keys it has; None without any."""
    return next((found for name in names if (found := _get(document, name)) is not None), None)


def _objects(document: object, *names: str) -> list[dict[str, Any]]:
    """Return the objects of the list an object holds under the first of these keys it has."""
    found = _first(document, names)
    return [entry for entry in found if isinstance(entry, dict)] if isinstance(found, list) else []


def _integer(value: object) -> int | None:
    """Return a number written as one or as text, truncated; None for anything else (a flag too)."""
    if isinstance(value, bool) or not isinstance(value, int | float | str):
        return None
    try:
        return int(float(value))
    except (ValueError, OverflowError):
        return None


def _flag(value: object) -> bool | None:
    """Return a flag written as one or as text; None for anything else."""
    if isinstance(value, str):
        return {"true": True, "false": False}.get(value.strip().lower())
    return value if isinstance(value, bool) else None


def _text(value: object) -> str | None:
    """Return a text; None for anything else, or an empty one."""
    return value if isinstance(value, str) and value else None


def _trigger(value: object) -> QueueTrigger | None:
    """Return how a queue compares with its limit; None when the device does not say."""
    written = _text(value)
    return _TRIGGERS.get(written.lower(), QueueTrigger.OTHER) if written else None
