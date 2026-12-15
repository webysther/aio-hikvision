"""People counting, queues and heat maps: settings, statistics, and the alerts of the stream.

No device was measured: the answers below are made up, with the fields devices may send, the
loose types they use (numbers and flags as text), and the ones they leave out.
"""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, time, timedelta, timezone
from typing import TYPE_CHECKING, Any

import aiohttp
import pytest
from aiohttp import web

from aiohikvision.isapi.wire.faults import DeviceRejected, NotIsapi, Unsupported
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import XmlNode, parse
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
from aiohikvision.parsers import counting as parser
from aiohikvision.services.counting import Counting, HeatMap, Queues
from aiohikvision.services.write import VerifyMismatch
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

    from aiohikvision.models._coded import CodedEnum

type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]

INPUT = "/ISAPI/System/Video/inputs/channels/1"
COUNTING = f"{INPUT}/counting"
SEARCH = f"{COUNTING}/search"
REVERSE = f"{COUNTING}/reverseAlarm?format=json"
HEAT_MAP = f"{INPUT}/heatMap"
QUEUES = "/ISAPI/Intelligent/channels/1/personQueueDetection"
TIME = "/ISAPI/System/time"
DAY = date(2026, 3, 18)  # a Wednesday
EAST = timezone(timedelta(hours=8))

COUNTING_DOCUMENT = (
    '<Counting version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">'
    "<enabled>true</enabled>"
    "<OverlayConfiguration><enabled>false</enabled></OverlayConfiguration>"
    "<dataUploadCycle>15</dataUploadCycle><SECUploadEnabled>false</SECUploadEnabled>"
    "<countingType>none</countingType><dailyResetTime>22:00:00+08:00</dailyResetTime>"
    "<ChildFilter><enabled>false</enabled><heightThreshold>120</heightThreshold></ChildFilter>"
    "</Counting>"
)
HEAT_MAP_DOCUMENT = (
    '<HeatMap version="2.0" xmlns="http://www.hikvision.com/ver20/XMLSchema">'
    '<enabled opt="true,false">false</enabled><sensitivityLevel>50</sensitivityLevel>'
    "<backgroundUpdateRate>40</backgroundUpdateRate><sceneChangeLevel>30</sceneChangeLevel>"
    "<targetTracking>true</targetTracking><minObjectSize>20</minObjectSize>"
    "<HeatMapRegionList><HeatMapRegion><id>1</id></HeatMapRegion><HeatMapRegion/>"
    "<HeatMapRegion><id>2</id></HeatMapRegion></HeatMapRegionList></HeatMap>"
)
QUEUES_DOCUMENT: dict[str, Any] = {
    "PersonQueueDetectionInfo": {
        "countingEnabled": False,
        "queuetimeEnabled": "true",
        "RuleInfo": [
            {
                "ruleID": 1,
                "ruleName": "REDACTED",
                "alarmIntervalTime": 300,
                "PersonQueueCounting": {
                    "alarmCount": "5",
                    "countTriggerType": "range",
                    "maxAlarmCount": 9,
                    "durationTime": 60,
                },
                "PersonQueueTime": {"alarmTime": 600, "timeTriggerType": "sometimes"},
            },
            {"ruleID": "2", "ruleName": ""},
            {"ruleName": "no number"},
            "not a rule",
        ],
        "realTimeEnabled": True,
    }
}


def result(*rows: tuple[str, dict[str, object]], said: str = "OK", root: str = "Counting") -> str:
    """Return a search's answer with a row for each start hour and its counts."""
    elements = "".join(
        f"<matchElement><timeSpan><startTime>2026-03-18T{hour}:00:00</startTime>"
        f"<endTime>2026-03-18T{hour}:59:59</endTime></timeSpan>"
        + "".join(f"<{name}>{count}</{name}>" for name, count in counts.items())
        + "</matchElement>"
        for hour, counts in rows
    )
    return (
        f'<{root}StatisticsResult version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">'
        f"<responseStatus>true</responseStatus><responseStatusStrg>{said}</responseStatusStrg>"
        f"<numOfMatches>{len(rows)}</numOfMatches><matchList>{elements}</matchList></{root}StatisticsResult>"
    )


def xml(text: str) -> web.Response:
    return web.Response(text=text, content_type="application/xml")


def refused() -> web.Response:
    return web.Response(
        status=403,
        text="<ResponseStatus><statusCode>4</statusCode><subStatusCode>notSupport</subStatusCode></ResponseStatus>",
        content_type="application/xml",
    )


def hour(number: int) -> tuple[datetime, datetime]:
    """Return an hour of the day of the tests, as a device without an offset writes it."""
    start = datetime(2026, 3, 18, number)  # noqa: DTZ001  # naive, as devices write it
    return start, start + timedelta(minutes=59, seconds=59)


@pytest.fixture
async def session() -> AsyncIterator[aiohttp.ClientSession]:
    async with aiohttp.ClientSession() as opened:
        yield opened


async def link_to(serve: Serve, session: aiohttp.ClientSession, fake: FakeIsapiDevice) -> IsapiLink:
    server = await serve(fake)
    return IsapiLink(session, Endpoint("127.0.0.1", server.port), fake.username, fake.password)


def device(**documents: str) -> FakeIsapiDevice:
    """Return a fake camera with the documents of this module it is given."""
    paths = {
        "counting": COUNTING,
        "heat_map": HEAT_MAP,
        "queues": f"{QUEUES}?format=json",
        "reverse": REVERSE,
    }
    return FakeIsapiDevice(
        "camera_noio", documents={paths.get(name, name): text for name, text in documents.items()}
    )


# ------------------------------------------------------------------ counting


async def test_how_a_channel_counts(serve: Serve, session: aiohttp.ClientSession) -> None:
    fake = device(counting=COUNTING_DOCUMENT)
    fake.documents[f"{COUNTING}/status"] = (
        "<CountingStatus><status>Paused</status><time>22:00:00+08:00</time>"
        "<doorStatus>open</doorStatus></CountingStatus>"
    )
    counting = Counting(await link_to(serve, session, fake))
    assert await counting.settings() == CountingSettings(
        enabled=True,
        upload_every=15,
        every_second=False,
        children=False,
        child_height=120,
        daily_reset=time(22, tzinfo=EAST),
        trigger="none",
    )
    assert await counting.status() == CountingStatus(
        CountingState.PAUSED, time(22, tzinfo=EAST), door_open=True
    )


async def test_a_device_that_counts_nothing(serve: Serve, session: aiohttp.ClientSession) -> None:
    fake = device()
    fake.responders[SEARCH] = lambda _method, _body: refused()
    link = await link_to(serve, session, fake)
    counting, queues, heat_map = Counting(link), Queues(link), HeatMap(link)
    assert await counting.settings() is None
    assert await counting.status() is None
    assert await counting.report(DAY) is None
    assert await counting.reverse_alarms() == {}
    assert await queues.settings() is None
    assert await queues.lengths(DAY) == ()
    assert await heat_map.settings() is None
    for write in (
        counting.switch(on=True),
        counting.switch_reverse_alarm(1, on=True),
        queues.switch(lengths=True),
        heat_map.switch(on=True),
    ):
        with pytest.raises(Unsupported):
            await write


def test_a_document_that_says_little() -> None:
    assert parser.parse_counting(parse("<Counting/>")) is None
    assert parser.parse_counting(parse("<Counting><enabled>1</enabled></Counting>")) == CountingSettings(
        enabled=True
    )
    odd = parse("<Counting><enabled>0</enabled><dailyResetTime>late</dailyResetTime></Counting>")
    assert parser.parse_counting(odd) == CountingSettings(enabled=False)
    assert parser.parse_counting_status(parse("<CountingStatus/>")) == CountingStatus(CountingState.OTHER)
    assert parser.parse_heat_map(parse("<HeatMap/>")) is None


async def test_counting_is_switched_alone(serve: Serve, session: aiohttp.ClientSession) -> None:
    fake = device(counting=COUNTING_DOCUMENT)
    counting = Counting(await link_to(serve, session, fake))
    await counting.switch(on=False)
    # The enabled of the overlay and of the children stay as they were
    assert fake.documents[COUNTING] == COUNTING_DOCUMENT.replace(
        "<enabled>true</enabled>", "<enabled>false</enabled>"
    )


async def test_only_what_is_given_changes(serve: Serve, session: aiohttp.ClientSession) -> None:
    fake = device(counting=COUNTING_DOCUMENT)
    counting = Counting(await link_to(serve, session, fake))
    await counting.change()
    assert fake.writes == []
    await counting.change(upload_every=5, children=True)
    settings = await counting.settings()
    assert settings is not None
    assert (settings.enabled, settings.upload_every, settings.every_second, settings.children) == (
        True,
        5,
        False,
        True,
    )
    fake.documents[COUNTING] = "<Counting><enabled>true</enabled></Counting>"
    with pytest.raises(Unsupported, match="dataUploadCycle"):
        await counting.change(upload_every=5)
    assert len(fake.writes) == 1


async def test_the_count_set_back_to_zero(serve: Serve, session: aiohttp.ClientSession) -> None:
    fake = device(counting=COUNTING_DOCUMENT)
    await Counting(await link_to(serve, session, fake)).reset()
    assert fake.writes == [("PUT", f"{COUNTING}/resetCount", "")]


async def test_a_report_in_one_search(serve: Serve, session: aiohttp.ClientSession) -> None:
    fake = device()
    fake.documents[f"{SEARCH}/capabilities"] = (
        '<CountingSearchCap><statisticType opt="enternum,exitnum,peoplePassing,all"/></CountingSearchCap>'
    )
    fake.responders[SEARCH] = lambda _method, _body: xml(
        result(
            ("08", {"enterCount": 12, "exitCount": 3, "peoplePassingCount": 1}),
            ("09", {"enterCount": 5, "exitCount": 9, "peoplePassingCount": 0}),
        )
    )
    counting = Counting(await link_to(serve, session, fake))
    report = await counting.report(DAY)
    assert report is not None
    assert report.rows == (CountRow(*hour(8), 12, 3, 1), CountRow(*hour(9), 5, 9, 0))
    assert (report.entered, report.left, report.passed, report.complete) == (17, 12, 1, True)
    assert (report.period, report.start) == (ReportPeriod.DAY, DAY)
    # The answer held the people passing too: they are not asked for again
    ((method, path, body),) = fake.writes
    assert (method, path) == ("POST", SEARCH)
    query = parse(body)
    assert query.text("statisticType") == "all"
    assert query.text("reportType") == "daily"
    assert query.text("timeSpanList/timeSpan/startTime") == "2026-03-18T00:00:00"
    assert query.text("timeSpanList/timeSpan/endTime") == "2026-03-18T23:59:59"
    assert query.first("MinTimeInterval") is query.first("child") is None
    await counting.report(DAY, interval=CountInterval.QUARTER_HOUR, children=True)
    query = parse(fake.writes[-1][2])
    assert (query.text("MinTimeInterval"), query.flag("child")) == ("quarter", True)
    # What the device offers is asked once
    assert fake.requests.count(("GET", f"{SEARCH}/capabilities")) == 1


async def test_a_report_a_statistic_at_a_time(serve: Serve, session: aiohttp.ClientSession) -> None:
    """An older device: entered, left and passing are three searches, and a row may lack in one."""
    answers = {
        "enternum": result(("08", {"enterCount": 12}), ("09", {"enterCount": 5})),
        "exitnum": result(("09", {"exitCount": 9}), ("10", {"exitCount": 2}), said="MORE"),
    }

    def search(_method: str, body: str) -> web.Response:
        answer = answers.get(parse(body).text("statisticType") or "")
        return xml(answer) if answer else refused()

    fake = device()
    fake.responders[SEARCH] = search
    fake.documents[f"{SEARCH}/capabilities"] = (
        '<CountingSearchCap><statisticType opt="enternum,exitnum,peoplePassing"/></CountingSearchCap>'
    )
    report = await Counting(await link_to(serve, session, fake)).report(DAY)
    assert report is not None
    assert report.rows == (
        CountRow(*hour(8), 12, None),
        CountRow(*hour(9), 5, 9),
        CountRow(*hour(10), None, 2),
    )
    assert (report.entered, report.left, report.passed) == (17, 11, None)
    assert not report.complete
    assert len(fake.writes) == 3


async def test_today_is_the_day_of_the_device(serve: Serve, session: aiohttp.ClientSession) -> None:
    fake = device()
    fake.documents[TIME] = "<Time><localTime>2026-03-18T00:30:00+08:00</localTime></Time>"
    fake.responders[SEARCH] = lambda _method, _body: xml(result(said="NO MATCHES"))
    report = await Counting(await link_to(serve, session, fake)).today()
    assert report is not None
    assert (report.start, report.rows, report.entered) == (DAY, (), None)
    assert [parse(body).text("statisticType") for _, _, body in fake.writes] == ["enternum", "exitnum"]


async def test_a_device_without_a_clock_has_no_today(serve: Serve, session: aiohttp.ClientSession) -> None:
    fake = device()
    fake.documents[TIME] = "<Time><timeMode>NTP</timeMode></Time>"
    assert await Counting(await link_to(serve, session, fake)).today() is None
    assert parser.device_day(None) is None


async def test_an_answer_that_is_no_document(serve: Serve, session: aiohttp.ClientSession) -> None:
    fake = device(queues=json.dumps(QUEUES_DOCUMENT))
    fake.responders[SEARCH] = lambda _method, _body: web.Response(text="<html>not closed")
    fake.responders[f"{QUEUES}/queueCountingResult"] = lambda _method, _body: web.Response(text="none")
    link = await link_to(serve, session, fake)
    with pytest.raises(NotIsapi):
        await Counting(link).report(DAY)
    with pytest.raises(NotIsapi):
        await Queues(link).lengths(DAY)


def test_rows_with_odd_times() -> None:
    document = parse(
        "<R><matchList><matchElement><timeSpan><startTime>2026-03-18T08:00:00+08:00</startTime>"
        "<endTime>2026-03-18T08:59:59Z</endTime></timeSpan><enterCount>2.0</enterCount></matchElement>"
        "<matchElement><enterCount>x</enterCount></matchElement>"
        "<matchElement><timeSpan><startTime>soon</startTime></timeSpan></matchElement></matchList></R>"
    )
    rows = parser.parse_count_rows(document)
    assert rows == (
        CountRow(datetime(2026, 3, 18, 8, tzinfo=EAST), datetime(2026, 3, 18, 8, 59, 59, tzinfo=UTC), 2),
        CountRow(None, None),
        CountRow(None, None),
    )
    # Without a time, rows of two searches are matched by their place
    assert parser.merged_rows(rows, (rows[0], CountRow(None, None, left=4)))[1] == CountRow(
        None, None, left=4
    )
    assert len(parser.merged_rows(rows, rows)) == 3


@pytest.mark.parametrize(
    ("period", "first", "last"),
    [
        (ReportPeriod.DAY, "2026-12-31T00:00:00", "2026-12-31T23:59:59"),
        (ReportPeriod.WEEK, "2026-12-28T00:00:00", "2027-01-03T23:59:59"),
        (ReportPeriod.MONTH, "2026-12-01T00:00:00", "2026-12-31T23:59:59"),
        (ReportPeriod.YEAR, "2026-01-01T00:00:00", "2026-12-31T23:59:59"),
    ],
)
def test_the_period_a_day_is_in(period: ReportPeriod, first: str, last: str) -> None:
    span = parser.period_span(period, date(2026, 12, 31))
    assert tuple(moment.isoformat() for moment in span) == (first, last)
    assert parser.period_span(ReportPeriod.MONTH, date(2028, 2, 29))[1].day == 29


async def test_the_alert_of_the_wrong_way(serve: Serve, session: aiohttp.ClientSession) -> None:
    document = {
        "reverseAlarm": [
            {"id": "1", "enabled": "false"},
            {"id": 2, "enabled": True},
            {"id": 3},
            {"enabled": True},
            4,
        ]
    }
    fake = device(reverse=json.dumps(document))
    counting = Counting(await link_to(serve, session, fake))
    assert await counting.reverse_alarms() == {1: False, 2: True}
    await counting.switch_reverse_alarm(1, on=True)
    written = json.loads(fake.documents[REVERSE])["reverseAlarm"]
    assert written == [{"id": "1", "enabled": "true"}, *document["reverseAlarm"][1:]]
    await counting.switch_reverse_alarm(2, on=False)
    assert await counting.reverse_alarms() == {1: True, 2: False}
    for region in (3, 9):
        with pytest.raises(Unsupported, match=f"region {region}"):
            await counting.switch_reverse_alarm(region, on=True)
    assert len(fake.writes) == 2
    fake.overrides[REVERSE] = (200, json.dumps(document))  # takes the write, and keeps what it had
    with pytest.raises(VerifyMismatch):
        await counting.switch_reverse_alarm(1, on=True)


# -------------------------------------------------------------------- queues


async def test_what_a_channel_watches_of_its_queues(serve: Serve, session: aiohttp.ClientSession) -> None:
    fake = device(queues=json.dumps(QUEUES_DOCUMENT))
    assert await Queues(await link_to(serve, session, fake)).settings() == QueueSettings(
        lengths=False,
        waits=True,
        live=True,
        rules=(
            QueueRule(
                1,
                "REDACTED",
                people=5,
                people_max=9,
                people_trigger=QueueTrigger.RANGE,
                people_for=60,
                wait=600,
                wait_trigger=QueueTrigger.OTHER,
                repeat_after=300,
            ),
            QueueRule(2),
        ),
    )
    assert parser.parse_queues({"PersonQueueDetectionInfo": {"RuleInfo": {}}}) == QueueSettings(None, None)


async def test_queues_are_switched(serve: Serve, session: aiohttp.ClientSession) -> None:
    path = f"{QUEUES}?format=json"
    fake = device(queues=json.dumps(QUEUES_DOCUMENT))
    queues = Queues(await link_to(serve, session, fake))
    await queues.switch()
    assert fake.writes == []
    await queues.switch(lengths=True, waits=False)
    written = json.loads(fake.documents[path])["PersonQueueDetectionInfo"]
    # As the device wrote them: its spelling, and a text where it had one
    assert (written["countingEnabled"], written["queuetimeEnabled"]) == (True, "false")
    assert written["RuleInfo"] == QUEUES_DOCUMENT["PersonQueueDetectionInfo"]["RuleInfo"]
    del written["realTimeEnabled"]
    fake.documents[path] = json.dumps({"PersonQueueDetectionInfo": written})
    with pytest.raises(Unsupported, match="realTimeEnabled"):
        await queues.switch(live=True)
    assert len(fake.writes) == 1


async def test_how_many_people_queued(serve: Serve, session: aiohttp.ClientSession) -> None:
    fake = device(queues=json.dumps(QUEUES_DOCUMENT))
    fake.responders[f"{QUEUES}/queueCountingResult"] = lambda _method, _body: web.json_response(
        {
            "PersonQueueCountingResult": {
                "RuleList": [
                    {
                        "ruleID": 1,
                        "CountRangeList": [
                            {
                                "minCount": 0,
                                "CountingInfoList": [
                                    {
                                        "startTime": "2026-03-18T08:00:00",
                                        "endTime": "2026-03-18T08:59:59",
                                        "count": "7",
                                    },
                                    {"startTime": 8},
                                ],
                            }
                        ],
                    },
                    {"CountRangeList": []},
                ]
            }
        }
    )
    queues = Queues(await link_to(serve, session, fake))
    assert await queues.lengths(DAY, ReportPeriod.WEEK) == (
        QueueRow(1, 0, None, *hour(8), 7),
        QueueRow(1, 0, None, None, None, None),
    )
    assert json.loads(fake.writes[0][2]) == {
        "PersonQueueCountingDescription": {
            "reportType": "weekly",
            "startTime": "2026-03-16T00:00:00Z",
            "RuleList": [{"ruleID": 1}, {"ruleID": 2}],
            "CountRangeList": [{"minCount": 0}],
        }
    }


async def test_how_long_people_waited(serve: Serve, session: aiohttp.ClientSession) -> None:
    """The ranges of the waits may come named after the lengths."""
    fake = device()
    fake.responders[f"{QUEUES}/queueTimeResult"] = lambda _method, _body: web.json_response(
        {
            "PersonQueueTimeResult": {
                "RuleList": [
                    {
                        "ruleID": 2,
                        "CountRangeList": [
                            {
                                "minCount": 60,
                                "maxCount": 600,
                                "TimeInfoList": [
                                    {
                                        "time": 95,
                                        "startTime": "2026-03-18T08:00:00",
                                        "endTime": "2026-03-18T08:59:59",
                                    }
                                ],
                            }
                        ],
                    }
                ]
            }
        }
    )
    queues = Queues(await link_to(serve, session, fake))
    rows = await queues.waits(DAY, ReportPeriod.YEAR, rules=[2], ranges=[(60, 600), (None, 60)])
    assert rows == (QueueRow(2, 60, 600, *hour(8), 95),)
    assert json.loads(fake.writes[0][2]) == {
        "PersonQueueTimeDescription": {
            "reportType": "custom",
            "startTime": "2026-01-01T00:00:00Z",
            "endTime": "2026-12-31T23:59:59Z",
            "customReportAccuracy": "day",
            "RuleList": [{"ruleID": 2}],
            "WaitTimeRangeList": [{"minWaitTime": 60, "maxWaitTime": 600}, {"maxWaitTime": 60}],
        }
    }
    # No statistics of the lengths on this device
    fake.responders[f"{QUEUES}/queueCountingResult"] = lambda _method, _body: refused()
    assert await queues.lengths(DAY, rules=[2]) == ()


# ------------------------------------------------------------------ heat map


async def test_how_a_heat_map_is_made_and_changed(serve: Serve, session: aiohttp.ClientSession) -> None:
    fake = device(heat_map=HEAT_MAP_DOCUMENT)
    heat_map = HeatMap(await link_to(serve, session, fake))
    assert await heat_map.settings() == HeatMapSettings(
        enabled=False,
        sensitivity=50,
        background_update=40,
        scene_change=30,
        min_object_size=20,
        target_tracking=True,
        regions=(1, 2),
    )
    await heat_map.switch(on=True)
    await heat_map.change(sensitivity=80, target_tracking=False)
    assert await heat_map.settings() == HeatMapSettings(
        enabled=True,
        sensitivity=80,
        background_update=40,
        scene_change=30,
        min_object_size=20,
        target_tracking=False,
        regions=(1, 2),
    )


async def test_how_hot_the_view_was(serve: Serve, session: aiohttp.ClientSession) -> None:
    fake = device()
    fake.responders[f"{HEAT_MAP}/search"] = lambda _method, _body: xml(
        result(("08", {"value": 120}), ("09", {}), said="MORE", root="HeatMap")
    )
    heat_map = HeatMap(await link_to(serve, session, fake))
    report = await heat_map.report(DAY, ReportPeriod.MONTH, by=HeatMapBy.PEOPLE)
    assert report is not None
    assert report.rows == (HeatRow(*hour(8), 120), HeatRow(*hour(9), None))
    assert (report.start, report.by, report.complete) == (date(2026, 3, 1), HeatMapBy.PEOPLE, False)
    query = parse(fake.writes[0][2])
    assert (query.text("reportType"), query.text("statisticalModel")) == ("monthly", "PDC")
    assert query.text("timeSpanList/timeSpan/endTime") == "2026-03-31T23:59:59"
    with pytest.raises(ValueError, match="intersection"):
        await heat_map.report(DAY, by=HeatMapBy.INTERSECTION)
    fake.responders[f"{HEAT_MAP}/search"] = lambda _method, _body: refused()
    assert await heat_map.report(DAY) is None


async def test_the_picture_of_a_heat_map(serve: Serve, session: aiohttp.ClientSession) -> None:
    fake = device()
    heat_map = HeatMap(await link_to(serve, session, fake))
    picture = await heat_map.picture(datetime(2026, 3, 18, 8, tzinfo=EAST), hour(9)[0])
    assert picture is not None
    assert picture.startswith(b"\xff\xd8")
    assert fake.requests[-1] == (
        "GET",
        f"{HEAT_MAP}/picture?starttime=2026-03-18T08:00:00+08:00&endtime=2026-03-18T09:00:00"
        "&statisticalModel=duration",
    )
    said = [web.Response(text=""), web.Response(text="<ResponseStatus/>")]
    fake.responders[f"{HEAT_MAP}/picture"] = lambda _method, _body: said.pop()
    while said:
        with pytest.raises(DeviceRejected, match="no picture"):
            await heat_map.picture(*hour(8))
    fake.responders[f"{HEAT_MAP}/picture"] = lambda _method, _body: refused()
    assert await heat_map.picture(*hour(8)) is None


# -------------------------------------------------------------------- alerts


def alert(inside: str, event: str = "PeopleCounting") -> XmlNode:
    """Return an XML alert of the event stream."""
    return parse(
        '<EventNotificationAlert version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">'
        f"<channelID>1</channelID><eventType>{event}</eventType><eventState>active</eventState>"
        f"{inside}</EventNotificationAlert>"
    )


def test_a_count_as_it_stands() -> None:
    document = alert(
        "<peopleCounting><statisticalMethods>realTime</statisticalMethods>"
        "<RealTime><time>2026-03-18T11:34:59+08:00</time></RealTime>"
        "<enter>34</enter><exit>39</exit><pass>0</pass></peopleCounting>"
    )
    assert parser.parse_counting_alert(document) == CountingAlert(
        CountingMethod.REAL_TIME,
        end=datetime(2026, 3, 18, 11, 34, 59, tzinfo=EAST),
        entered=34,
        left=39,
        passed=0,
    )


def test_a_count_of_the_time_that_ended() -> None:
    document = alert(
        "<peopleCounting><statisticalMethods>timeRange</statisticalMethods><TimeRange>"
        "<startTime>2026-03-18T08:00:00</startTime><endTime>2026-03-18T08:59:59</endTime></TimeRange>"
        "<enter>4</enter><duplicatePeople>1</duplicatePeople></peopleCounting>"
        "<childCounting><enter>2</enter><exit>1</exit></childCounting>"
        "<isDataRetransmission>true</isDataRetransmission>"
    )
    assert parser.parse_counting_alert(document) == CountingAlert(
        CountingMethod.TIME_RANGE,
        *hour(8),
        entered=4,
        repeated=1,
        children_entered=2,
        children_left=1,
        resent=True,
    )


def test_only_children_counted() -> None:
    document = alert("<childCounting><enter>2</enter></childCounting>")
    assert parser.parse_counting_alert(document) == CountingAlert(CountingMethod.OTHER, children_entered=2)


@pytest.mark.parametrize("document", [alert("", "VMD"), {"eventType": "PeopleCounting"}, None])
def test_an_alert_that_counts_nobody(document: object) -> None:
    assert parser.parse_counting_alert(document) is None


def test_a_queue_too_long() -> None:
    document = {
        "eventType": "personQueueCounting",
        "RegionCapture": {
            "humanCounting": {"count": 12},
            "rule": {"ruleID": 1, "alarmCount": "10", "countTriggerType": "greater"},
        },
    }
    assert parser.parse_queue_alert(document) == QueueAlert(
        QueueAlertKind.LENGTH, rule=1, people=12, limit=10, trigger=QueueTrigger.GREATER
    )


def test_a_wait_too_long() -> None:
    document = {
        "eventType": "personQueueTime",
        "humanCapture": {"human": {"targetID": 7, "waitTime": 640}, "rule": {"ruleID": 2, "alarmTime": 600}},
    }
    assert parser.parse_queue_alert(document) == QueueAlert(
        QueueAlertKind.WAIT, rule=2, wait=640, limit=600, person=7
    )


def test_someone_leaves_a_queue() -> None:
    document = {
        "eventType": "personQueueRealTime",
        "PersonQueueRealTimeData": {
            "targetID": 7,
            "ruleID": 1,
            "personState": "leave",
            "waitTime": 95,
            "peopleNum": 3,
            "enterTime": "2026-03-18T08:00:00+08:00",
        },
    }
    assert parser.parse_queue_alert(document) == QueueAlert(
        QueueAlertKind.LIVE,
        rule=1,
        people=3,
        wait=95,
        person=7,
        joined=False,
        since=datetime(2026, 3, 18, 8, tzinfo=EAST),
    )


@pytest.mark.parametrize("kind", ["personQueueCounting", "personQueueTime", "personQueueRealTime"])
def test_a_queue_alert_without_its_details(kind: str) -> None:
    said = parser.parse_queue_alert({"eventType": kind, "RegionCapture": [], "humanCapture": "x"})
    assert said is not None
    assert (said.rule, said.people, said.wait, said.joined) == (None, None, None, None)


@pytest.mark.parametrize("document", [{"eventType": "heatmap"}, {}, [], None, alert("")])
def test_an_alert_of_no_queue_and_no_heat_map(document: object) -> None:
    assert parser.parse_queue_alert(document) is None
    assert parser.parse_heat_map_alert(document) is None


def test_a_heat_map_alert() -> None:
    document = {
        "eventType": "heatmap",
        "HeatMapValueStatistics": {
            "startTime": "2026-03-18T08:00:00.000+08:00",
            "endTime": "2026-03-18T09:00:00.000+08:00",
            "statisticsType": "PDC",
            "HeatMapValue": [
                {
                    "heatmapDataType": "PDC_stayNum",
                    "maxHeatMapValue": 90,
                    "minHeatMapValue": "1",
                    "timeHeatMapValue": 12.5,
                    "curNumber": 4,
                },
                {"leaveNumber": float("inf"), "totalTime": True, "maxHeatMapValue": "many"},
            ],
        },
    }
    assert parser.parse_heat_map_alert(document) == HeatMapAlert(
        HeatMapBy.PEOPLE,
        datetime(2026, 3, 18, 8, tzinfo=EAST),
        datetime(2026, 3, 18, 9, tzinfo=EAST),
        (HeatValues("PDC_stayNum", highest=90, lowest=1, average=12, people=4), HeatValues()),
    )
    assert parser.parse_heat_map_alert({"HeatMapValueStatistics": {}}) == HeatMapAlert(
        HeatMapBy.OTHER, None, None, ()
    )


@pytest.mark.parametrize(
    ("values", "names"),
    [
        (ReportPeriod, "DAY WEEK MONTH YEAR"),
        (CountInterval, "QUARTER_HOUR HALF_HOUR HOUR DAY WEEK MONTH"),
        (CountingState, "COUNTING STOPPED PAUSED OTHER"),
        (CountingMethod, "REAL_TIME TIME_RANGE SIGNAL OTHER"),
        (QueueTrigger, "GREATER LESS EQUAL UNEQUAL RANGE OTHER"),
        (QueueAlertKind, "LENGTH WAIT LIVE"),
        (HeatMapBy, "DURATION PEOPLE INTERSECTION OTHER"),
    ],
)
def test_the_codes_follow_the_names(values: type[CodedEnum], names: str) -> None:
    assert {member.name: member.code for member in values} == {
        name: code for code, name in enumerate(names.split(), 1)
    }
