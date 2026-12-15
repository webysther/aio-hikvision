"""The log of a device: searched page by page, with the alarms of a video intercom. Made-up answers."""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import aiohttp
import pytest
from aiohttp import web

from aiohikvision.isapi.wire.faults import DeviceRejected, NotIsapi, Unsupported
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.models.logs import DoorOpening, IntercomAlarm, LogCategory, LogEntry, LogServer
from aiohikvision.parsers.logs import PAGE, device_offset, parse_log_page
from aiohikvision.services.logs import Logs
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]

SEARCH = "/ISAPI/ContentMgmt/logSearch"
SECURITY_SEARCH = "/ISAPI/ContentMgmt/security/logSearch"
SERVER = "/ISAPI/System/logServer"
START = datetime(2026, 1, 1, tzinfo=UTC)
END = datetime(2026, 1, 2, tzinfo=UTC)


def item(kind: str, when: str = "2026-01-01T12:00:00+01:00", more: str = "") -> str:
    """Return a match of a search: an entry of a type, at a time, with more elements."""
    return (
        f"<searchMatchItem><logDescriptor><metaId>log.std-cgi.com/{kind}</metaId>"
        f"<StartDateTime>{when}</StartDateTime>{more}</logDescriptor></searchMatchItem>"
    )


def answer(status: str, *items: str) -> web.Response:
    """Return the answer of a search."""
    return web.Response(
        text='<CMSearchResult version="2.0" xmlns="http://www.isapi.com/ver20/XMLSchema">'
        f"<searchID>x</searchID><responseStatusStrg>{status}</responseStatusStrg>"
        f"<numOfMatches>{len(items)}</numOfMatches><matchList>{''.join(items)}</matchList></CMSearchResult>",
        content_type="application/xml",
    )


def refusal(sub_status: str) -> web.Response:
    """Return the refusal of a search."""
    return web.Response(
        status=400,
        text=f"<ResponseStatus><statusCode>6</statusCode><subStatusCode>{sub_status}</subStatusCode></ResponseStatus>",
        content_type="application/xml",
    )


@pytest.fixture
async def session() -> AsyncIterator[aiohttp.ClientSession]:
    async with aiohttp.ClientSession() as client:
        yield client


async def logs_of(serve: Serve, session: aiohttp.ClientSession, fake: FakeIsapiDevice) -> Logs:
    server = await serve(fake)
    return Logs(IsapiLink(session, Endpoint("127.0.0.1", server.port), fake.username, fake.password))


def values(body: str, element: str) -> str:
    """Return the text of an element of a question."""
    found = re.search(rf"<{element}>(.*?)</{element}>", body)
    assert found is not None
    return found[1]


async def test_the_log_page_after_page(serve, session) -> None:
    fake = FakeIsapiDevice("door_station")  # an hour ahead of UTC
    pages = iter(
        [
            answer("MORE", item("Operation/localLogin"), item("Operation/localLogin")),
            answer("OK", item("Alarm/motionStart", "2026-01-01T12:00:05Z")),
        ]
    )
    fake.responders[SEARCH] = lambda _method, _body: next(pages)
    logs = await logs_of(serve, session, fake)
    entries = [entry async for entry in logs.entries(START, END)]
    assert [(entry.category, entry.major, entry.minor) for entry in entries] == [
        (LogCategory.OPERATION, "Operation", "localLogin"),
        (LogCategory.OPERATION, "Operation", "localLogin"),
        (LogCategory.ALARM, "Alarm", "motionStart"),
    ]
    # A time with its offset is exact; one with a Z is the device's clock
    assert [entry.time for entry in entries] == [
        datetime(2026, 1, 1, 11, tzinfo=UTC),
        datetime(2026, 1, 1, 11, tzinfo=UTC),
        datetime(2026, 1, 1, 11, 0, 5, tzinfo=UTC),
    ]
    questions = [body for _, path, body in fake.writes if path == SEARCH]
    assert [values(body, "searchResultPostion") for body in questions] == ["0", "2"]
    assert len({values(body, "searchID") for body in questions}) == 1
    assert values(questions[0], "metaId") == "log.std-cgi.com"
    assert values(questions[0], "maxResults") == str(PAGE)
    assert values(questions[0], "startTime") == "2026-01-01T01:00:00+01:00"
    assert values(questions[0], "endTime") == "2026-01-02T01:00:00+01:00"


async def test_the_types_searched(serve, session) -> None:
    fake = FakeIsapiDevice("door_station")
    asked: list[str] = []

    def search(_method: str, body: str) -> web.Response:
        asked.append(values(body, "metaId"))
        return answer("NO MATCHES")

    fake.responders[SEARCH] = fake.responders[SECURITY_SEARCH] = search
    logs = await logs_of(serve, session, fake)
    assert [entry async for entry in logs.entries(START, END, category=LogCategory.ALARM)] == []
    assert [entry async for entry in logs.entries(START, END, category="Infomation", minor="visAlarm")] == []
    everything = logs.entries(START, category=LogCategory.INFORMATION, minor="a<b", security=True)
    assert [entry async for entry in everything] == []
    assert asked == [
        "log.std-cgi.com/Alarm",
        "log.std-cgi.com/Infomation/visAlarm",
        "log.std-cgi.com/Information/a&lt;b",
    ]
    assert fake.writes[-1][1] == SECURITY_SEARCH


async def test_a_search_that_cannot_be_asked(serve, session) -> None:
    fake = FakeIsapiDevice("nvr")
    logs = await logs_of(serve, session, fake)
    with pytest.raises(ValueError, match="time zone"):
        await anext(logs.entries(datetime(2026, 1, 1)))  # noqa: DTZ001 - without one, on purpose
    with pytest.raises(ValueError, match="major"):
        await anext(logs.entries(START, END, minor="visAlarm"))
    with pytest.raises(ValueError, match="OTHER"):
        await anext(logs.entries(START, END, category=LogCategory.OTHER))
    assert fake.writes == []
    # A device without the log, and two that answer something else
    fake.responders[SEARCH] = lambda _method, _body: refusal("notSupport")
    with pytest.raises(Unsupported):
        await anext(logs.entries(START, END))
    fake.responders[SEARCH] = lambda _method, _body: web.Response(text="<html/>")
    with pytest.raises(NotIsapi, match="html"):
        await anext(logs.entries(START, END))
    fake.responders[SEARCH] = lambda _method, _body: web.Response(text="Sorry")
    with pytest.raises(NotIsapi):
        await anext(logs.entries(START, END))


async def test_a_device_that_takes_no_offset(serve, session) -> None:
    fake = FakeIsapiDevice("door_station")
    starts: list[str] = []

    def search(_method: str, body: str) -> web.Response:
        starts.append(values(body, "startTime"))
        return answer("OK", item("Alarm")) if starts[-1].endswith("Z") else answer("INVALID TIME")

    fake.responders[SEARCH] = search
    logs = await logs_of(serve, session, fake)
    for _ in range(2):
        (entry,) = [entry async for entry in logs.entries(START, END)]
        assert (entry.major, entry.minor) == ("Alarm", None)
    # Refused once with the offset, it is asked its own way from then on
    assert starts == ["2026-01-01T01:00:00+01:00", "2026-01-01T01:00:00Z", "2026-01-01T01:00:00Z"]


async def test_a_search_that_fails(serve, session) -> None:
    fake = FakeIsapiDevice("door_station")
    replies: list[web.Response] = []
    fake.responders[SEARCH] = lambda _method, _body: replies.pop(0)
    logs = await logs_of(serve, session, fake)

    async def fails() -> list[LogEntry]:
        seen: list[LogEntry] = []

        async def read() -> None:
            async for entry in logs.entries(START, END):
                seen.append(entry)  # noqa: PERF401 - those read before the fault are kept

        with pytest.raises(DeviceRejected):
            await read()
        assert replies == []
        return seen

    # Busy: not asked another way, nothing learnt
    replies = [refusal("deviceBusy")]
    assert await fails() == []
    # Refused both ways
    replies = [refusal("badParameters"), answer("PARM ERROR")]
    assert await fails() == []
    # It took the times once: a later refusal is about something else, here on the second page
    replies = [answer("MORE", item("Alarm/motionStart")), answer("TIMEOUT")]
    assert len(await fails()) == 1
    replies = [refusal("badParameters")]
    assert await fails() == []


async def test_a_device_that_repeats_its_last_page(serve, session) -> None:
    fake = FakeIsapiDevice("door_station")
    fake.responders[SEARCH] = lambda _method, _body: answer("MORE", item("Alarm/motionStart"))
    logs = await logs_of(serve, session, fake)
    assert len([entry async for entry in logs.entries(START, END)]) == 1


async def test_a_last_page_without_entries(serve, session) -> None:
    fake = FakeIsapiDevice("nvr")  # it does not tell its time: its clock is taken for UTC
    pages = iter([answer("MORE", item("Alarm/motionStart", "2026-01-01T12:00:00")), answer("MORE")])
    fake.responders[SEARCH] = lambda _method, _body: next(pages)
    logs = await logs_of(serve, session, fake)
    (entry,) = [entry async for entry in logs.entries(START, END)]
    assert entry.time == datetime(2026, 1, 1, 12, tzinfo=UTC)


def test_the_fields_of_an_entry() -> None:
    full = item(
        "Operation/remote/arm",
        "soon",
        "<localID>3</localID><paraType>alarm</paraType><userName>REDACTED</userName>"
        "<logInfo>Zone armed</logInfo><ipAddress>192.0.2.20</ipAddress><object>keypad</object>"
        "<params>2</params><seq>17</seq><additionInformation>more</additionInformation>",
    )
    named = parse_log_page(
        parse(f"<CMSearchResult><matchList>{item('Alarm/deviceMoveAlarm')}</matchList></CMSearchResult>"),
        timedelta(0),
    )
    assert named.entries[0].meaning == "The device moved"
    bare = "<searchMatchItem><logDescriptor/></searchMatchItem>"
    text = f"<CMSearchResult><matchList>{full}{item('Weather/rain')}{bare}</matchList></CMSearchResult>"
    page = parse_log_page(parse(text), timedelta(0))
    assert (page.status, page.more) == ("", False)
    assert page.entries[0] == LogEntry(
        LogCategory.OPERATION,
        "Operation",
        "remote/arm",
        user="REDACTED",
        address="192.0.2.20",
        channel="3",
        module="alarm",
        medium="keypad",
        parameters="2",
        serial="17",
        note="more",
        info="Zone armed",
    )
    assert (page.entries[1].category, page.entries[1].major) == (LogCategory.OTHER, "Weather")
    assert page.entries[2] == LogEntry(LogCategory.OTHER, "")


@pytest.mark.parametrize(
    ("record", "kind", "alarm", "opening"),
    [
        ("VisAlarmRecord", "SOS", IntercomAlarm.SOS, None),
        ("VisAlarmRecord", "smartLockLowBattery", IntercomAlarm.LOCK_LOW_BATTERY, None),
        ("VisAlarmRecord", "dismantle", IntercomAlarm.TAMPER, None),
        ("VisAlarmRecord", "flood", IntercomAlarm.OTHER, None),
        ("OpenDoorRecord", "center", None, DoorOpening.MANAGEMENT_CENTER),
        ("OpenDoorRecord", "wink", None, DoorOpening.OTHER),
        ("LiftRecord", "card", None, None),
    ],
)
def test_the_records_of_a_video_intercom(record, kind, alarm, opening) -> None:
    details = f"<logInfo><{record}><type>\n{kind}\n</type></{record}></logInfo>"
    text = item("Infomation/visAlarm", more=details)
    page = parse_log_page(
        parse(f"<CMSearchResult><matchList>{text}</matchList></CMSearchResult>"), timedelta(0)
    )
    (entry,) = page.entries
    assert entry.category is LogCategory.INFORMATION
    assert (entry.record, entry.record_type, entry.alarm, entry.opening) == (record, kind, alarm, opening)


def test_the_clock_of_a_device() -> None:
    now = datetime(2026, 1, 1, 12, tzinfo=UTC)
    assert device_offset("2026-01-01T10:00:00+02:00", now) == timedelta(hours=2)  # however wrong
    assert device_offset("2026-01-01T17:30:10", now) == timedelta(hours=5, minutes=30)
    assert device_offset(None, now) == timedelta(0)


async def test_the_server_the_log_is_sent_to(serve, session) -> None:
    fake = FakeIsapiDevice("camera_g2")
    logs = await logs_of(serve, session, fake)
    assert await logs.server() is None
    with pytest.raises(ValueError, match="nothing"):
        await logs.set_server()
    with pytest.raises(Unsupported):
        await logs.set_server(enabled=True)
    fake = FakeIsapiDevice("camera_g2")
    fake.documents[SERVER] = (
        "<LogServer><enabled>false</enabled><addressingFormatType>ipaddress</addressingFormatType>"
        "<ipAddress>0.0.0.0</ipAddress><portNo>514</portNo><transmissionEncryption>false</transmissionEncryption>"
        "<uploadInterval>1</uploadInterval></LogServer>"
    )
    logs = await logs_of(serve, session, fake)
    assert await logs.server() == LogServer(
        enabled=False, host=None, port=514, encrypted=False, interval_hours=1
    )
    await logs.set_server("192.0.2.50", port=6514, enabled=True)
    assert await logs.server() == LogServer(
        enabled=True, host="192.0.2.50", port=6514, encrypted=False, interval_hours=1
    )
    await logs.set_server(enabled=False)
    server = await logs.server()
    assert server is not None
    assert (server.enabled, server.host) == (False, "192.0.2.50")
