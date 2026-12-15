"""What a device records: its tracks and their schedule, recording by hand, and locks.

No device was measured: the answers below are made up, with the fields a device may send, loose
types and missing parts.
"""

from __future__ import annotations

import json
from calendar import Day
from contextlib import asynccontextmanager
from datetime import UTC, datetime, time, timedelta
from typing import TYPE_CHECKING

import aiohttp
import pytest
from aiohttp import web

from aiohikvision.isapi.wire.faults import DeviceRejected, Unsupported
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.models.media import Recording
from aiohikvision.models.recording import (
    ChannelRecording,
    RecordingFault,
    RecordingMode,
    RecordingPeriod,
    RecordingTrack,
)
from aiohikvision.parsers.recording import parse_channel_recordings, parse_modes, parse_tracks, with_schedule
from aiohikvision.services.recording import Recorder
from aiohikvision.services.write import VerifyMismatch
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

    from aiohikvision.models._coded import CodedEnum

type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]

TRACKS = "/ISAPI/ContentMgmt/record/tracks"
TRACK = f"{TRACKS}/101"
WORKING = "/ISAPI/System/workingstatus?format=json"
CHANNELS = "/ISAPI/System/workingstatus/chanStatus?format=json"
NS = 'version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema"'
OK = "<ResponseStatus><statusCode>1</statusCode><subStatusCode>ok</subStatusCode></ResponseStatus>"
REFUSED = (
    "<ResponseStatus><statusCode>6</statusCode><subStatusCode>badParameters</subStatusCode></ResponseStatus>"
)


def action(number: int, start: tuple[str, str], end: tuple[str, str], mode: str, extra: str = "") -> str:
    """Return a ``ScheduleAction`` as a device writes it."""
    return (
        f"<ScheduleAction>\n<id>{number}</id>\n"
        f"<ScheduleActionStartTime><DayOfWeek>{start[0]}</DayOfWeek><TimeOfDay>{start[1]}</TimeOfDay></ScheduleActionStartTime>"
        f"<ScheduleActionEndTime><DayOfWeek>{end[0]}</DayOfWeek><TimeOfDay>{end[1]}</TimeOfDay></ScheduleActionEndTime>"
        f"<ScheduleDSTEnable>false</ScheduleDSTEnable><Description>nothing</Description>{extra}"
        f"<Actions><Record>true</Record><Log>false</Log><SaveImg>false</SaveImg>"
        f"<ActionRecordingMode>{mode}</ActionRecordingMode></Actions>\n</ScheduleAction>"
    )


def track(*actions: str, number: int = 101) -> str:
    """Return a ``Track`` with a schedule of some actions."""
    return (
        f"<Track {NS}><id>{number}</id><Channel>{number}</Channel><Enable>true</Enable>"
        "<Duration>P10DT15H</Duration><DefaultRecordingMode>CMR</DefaultRecordingMode><LoopEnable>true</LoopEnable>"
        "<SrcDescriptor><SrcLogin>never-read</SrcLogin></SrcDescriptor>"
        "<TrackSchedule><ScheduleBlockList><ScheduleBlock><ScheduleBlockGUID>{0}</ScheduleBlockGUID>"
        f"{''.join(actions)}</ScheduleBlock></ScheduleBlockList></TrackSchedule>"
        "<CustomExtensionList><CustomExtension><enableSchedule>true</enableSchedule><SaveAudio>false</SaveAudio>"
        "<PreRecordTimeSeconds>5</PreRecordTimeSeconds><PostRecordTimeSeconds>10</PostRecordTimeSeconds>"
        "<HolidaySchedule><ScheduleBlock><ScheduleBlockGUID>{1}</ScheduleBlockGUID></ScheduleBlock></HolidaySchedule>"
        "</CustomExtension></CustomExtensionList></Track>"
    )


ALL_MONDAY = action(1, ("Monday", "00:00:00"), ("Monday", "24:00:00"), "CMR", "<kept>1</kept>")
TUESDAY_ODD = action(2, ("Tuesday", "08:00:00"), ("Tuesday", "18:30:00"), "lunarPhase")
MONDAY = RecordingPeriod(Day.MONDAY, time(0), Day.TUESDAY, time(0))
TUESDAY = RecordingPeriod(Day.TUESDAY, time(8), Day.TUESDAY, time(18, 30), RecordingMode.OTHER)
FOUND = Recording(
    "101",
    datetime(2026, 1, 1, tzinfo=UTC),
    datetime(2026, 1, 1, 1, tzinfo=UTC),
    "rtsp://192.0.2.10/Streaming/tracks/101/",
    name="ch01_0001 & more",
)


@pytest.fixture
def fake() -> FakeIsapiDevice:
    """Return a recorder with one track."""
    device = FakeIsapiDevice("nvr")
    device.documents[TRACK] = track(ALL_MONDAY, TUESDAY_ODD)
    return device


@asynccontextmanager
async def recorder(serve: Serve, fake: FakeIsapiDevice) -> AsyncIterator[Recorder]:
    """Serve the fake device, and give what it records."""
    server = await serve(fake)
    async with aiohttp.ClientSession() as session:
        yield Recorder(IsapiLink(session, Endpoint("127.0.0.1", server.port), fake.username, fake.password))


async def test_the_tracks_and_their_schedule(serve: Serve, fake: FakeIsapiDevice) -> None:
    fake.documents[TRACKS] = (
        f"<TrackList {NS}>{track(ALL_MONDAY, TUESDAY_ODD)}<Track><id>none</id></Track>"
        "<Track><id>2</id><Enable>false</Enable></Track></TrackList>"
    )
    expected = RecordingTrack(
        "101",
        1,
        enabled=True,
        scheduled=True,
        periods=(MONDAY, TUESDAY),
        mode=RecordingMode.CONTINUOUS,
        audio=False,
        pre_record_seconds=5,
        post_record_seconds=10,
        overwrite=True,
        expires_after=timedelta(days=10, hours=15),
    )
    async with recorder(serve, fake) as service:
        first, second = await service.tracks()
        assert first == expected
        assert first.records
        assert second == RecordingTrack("2", 2, enabled=False)
        assert not second.records
        assert await service.track("101") == expected
        assert await service.track("901") is None
    assert "never-read" not in repr(first)


async def test_a_device_that_records_nothing(serve: Serve) -> None:
    async with recorder(serve, FakeIsapiDevice("camera_g3")) as service:
        assert await service.tracks() == ()
        assert await service.modes("101") == ()
        assert await service.states() == ()
        with pytest.raises(Unsupported):
            await service.set_schedule("101", RecordingPeriod.daily())
        with pytest.raises(Unsupported):
            await service.change("101", scheduled=False)


@pytest.mark.parametrize(
    ("written", "expected"),
    [
        ("<Duration>P0DT0H</Duration>", None),
        ("<Duration>PT36H5M1S</Duration>", timedelta(hours=36, minutes=5, seconds=1)),
        ("<Duration>ten days</Duration>", None),
        ("<Duration>P10D</Duration><durationEnabled>false</durationEnabled>", None),
        ("<Duration>P10D</Duration><durationEnabled>true</durationEnabled>", timedelta(days=10)),
        ("", None),
    ],
)
def test_how_long_a_recording_is_kept(written: str, expected: timedelta | None) -> None:
    (only,) = parse_tracks(parse(f"<Track><id>101</id>{written}</Track>"))
    assert only.expires_after == expected


def test_the_periods_a_device_writes_its_own_way() -> None:
    schedule = "".join(
        (
            action(1, ("sunday", "22:00"), ("Sunday", "24:00"), "alarmandmotion"),
            action(2, ("Monday", "08:00:00Z"), ("Monday", "09:00:00Z"), ""),
            action(3, ("Noday", "08:00:00"), ("Monday", "09:00:00"), "CMR"),
            action(4, ("Monday", "08:00:00"), ("Monday", "late"), "CMR"),
        )
    )
    document = (
        "<Track><id>101</id><TrackSchedule><ScheduleBlockList><ScheduleBlock>"
        f"{schedule.replace('</Actions>', '<PreRecordTimeSeconds>3</PreRecordTimeSeconds></Actions>')}"
        "</ScheduleBlock></ScheduleBlockList></TrackSchedule></Track>"
    )
    (only,) = parse_tracks(parse(document))
    assert only.periods == (
        RecordingPeriod(Day.SUNDAY, time(22), Day.MONDAY, time(0), RecordingMode.MOTION_AND_ALARM),
        RecordingPeriod(Day.MONDAY, time(8), Day.MONDAY, time(9), RecordingMode.OTHER),
    )
    assert (only.pre_record_seconds, only.post_record_seconds) == (3, None)
    assert parse_tracks(None) == ()


def test_the_same_period_every_day() -> None:
    whole = RecordingPeriod.daily()
    assert len(whole) == 7
    assert whole[-1] == RecordingPeriod(Day.SUNDAY, time(0), Day.MONDAY, time(0))
    office = RecordingPeriod.daily(RecordingMode.MOTION, time(8), time(18))
    assert office[0] == RecordingPeriod(Day.MONDAY, time(8), Day.MONDAY, time(18), RecordingMode.MOTION)


async def test_the_modes_a_track_offers(serve: Serve, fake: FakeIsapiDevice) -> None:
    fake.documents[f"{TRACK}/capabilities"] = (
        '<Track><DefaultRecordingMode opt="CMR,MOTION,EDR,lunarPhase"/></Track>'
    )
    async with recorder(serve, fake) as service:
        assert await service.modes("101") == (
            RecordingMode.CONTINUOUS,
            RecordingMode.MOTION,
            RecordingMode.MOTION_OR_ALARM,
        )
    own = action(1, ("", ""), ("", ""), "").replace(
        "<ActionRecordingMode>", '<ActionRecordingMode opt="ALARM">'
    )
    assert parse_modes(parse(track(own))) == (RecordingMode.ALARM,)


async def test_a_new_schedule(serve: Serve, fake: FakeIsapiDevice) -> None:
    sunday = RecordingPeriod(Day.SUNDAY, time(12), Day.MONDAY, time(0), RecordingMode.ANY_EVENT)
    async with recorder(serve, fake) as service:
        await service.set_schedule("101", [sunday, TUESDAY])
        method, path, body = fake.writes[-1]
        assert (method, path) == ("PUT", TRACK)
        # The device writes the midnight that ends a day as 24:00:00, and what it holds of its own stays
        assert "<DayOfWeek>Sunday</DayOfWeek><TimeOfDay>24:00:00</TimeOfDay>" in body
        assert "<ActionRecordingMode>AllEvent</ActionRecordingMode>" in body
        assert "<ActionRecordingMode>lunarPhase</ActionRecordingMode>" in body
        assert body.count("<kept>1</kept>") == 1
        assert "<SrcLogin>never-read</SrcLogin>" in body
        assert "<HolidaySchedule><ScheduleBlock><ScheduleBlockGUID>{1}" in body
        actions = parse(body).all("TrackSchedule/ScheduleBlockList/ScheduleBlock/ScheduleAction")
        assert [node.numeric("id") for node in actions] == [1, 2]
        await service.set_schedule("101", ())
        assert "<ScheduleAction>" not in fake.writes[-1][2]
        # Nothing left to copy, nor to tell how the device writes midnight
        await service.set_schedule("101", RecordingPeriod.daily())
        body = fake.writes[-1][2]
        assert "24:00:00" not in body
        saved = await service.track("101")
        assert saved is not None
        assert saved.periods == RecordingPeriod.daily()


async def test_a_schedule_that_cannot_be_written(serve: Serve, fake: FakeIsapiDevice) -> None:
    unknown = RecordingPeriod(Day.FRIDAY, time(8), Day.FRIDAY, time(9), RecordingMode.OTHER)
    async with recorder(serve, fake) as service:
        with pytest.raises(ValueError, match="mode"):
            await service.set_schedule("101", [unknown])
        assert fake.writes == []
        fake.documents[TRACK] = "<Track><id>101</id></Track>"
        with pytest.raises(Unsupported):
            await service.set_schedule("101", RecordingPeriod.daily())
        assert fake.writes == []


def test_a_period_that_cannot_be_read_is_replaced() -> None:
    broken = "<ScheduleAction><id>1</ScheduleAction>"
    text = with_schedule(track(ALL_MONDAY, broken), [MONDAY])
    assert text is not None
    assert "<id>1</ScheduleAction>" not in text
    (only,) = parse_tracks(parse(text))
    assert only.periods == (MONDAY,)
    two_blocks = track(ALL_MONDAY).replace(
        "</ScheduleBlockList>", "<ScheduleBlock></ScheduleBlock></ScheduleBlockList>"
    )
    assert with_schedule(two_blocks, [MONDAY]) is None


@pytest.mark.parametrize("kept", [track(ALL_MONDAY), "<Other/>"])
async def test_a_schedule_the_device_does_not_keep(serve: Serve, fake: FakeIsapiDevice, kept: str) -> None:
    answers = iter([track(ALL_MONDAY), OK, kept])
    fake.responders[TRACK] = lambda _method, _body: web.Response(
        text=next(answers), content_type="application/xml"
    )
    async with recorder(serve, fake) as service:
        with pytest.raises(VerifyMismatch) as raised:
            await service.set_schedule("101", RecordingPeriod.daily(RecordingMode.MOTION))
    assert raised.value.element == "TrackSchedule"


async def test_how_a_track_records(serve: Serve, fake: FakeIsapiDevice) -> None:
    async with recorder(serve, fake) as service:
        await service.change("101")
        assert fake.requests == []
        await service.change("101", scheduled=False, audio=True, pre_record_seconds=0, post_record_seconds=20)
        changed = await service.track("101")
        assert changed is not None
        assert (changed.enabled, changed.scheduled, changed.audio) == (True, False, True)
        assert (changed.pre_record_seconds, changed.post_record_seconds) == (0, 20)
        assert changed.periods == (MONDAY, TUESDAY)
        assert not changed.records
        # A device without a switch for the schedule: the track's own
        fake.documents[TRACK] = "<Track><id>101</id><Enable>true</Enable></Track>"
        await service.change("101", scheduled=False)
        assert "<Enable>false</Enable>" in fake.documents[TRACK]
        with pytest.raises(Unsupported):
            await service.change("101", audio=True)


async def test_what_is_recorded_now(serve: Serve, fake: FakeIsapiDevice) -> None:
    async with recorder(serve, fake) as service:
        states = await service.states()
        assert states[0] == ChannelRecording(1, recording=True)
        assert len(states) == 6
    fake = FakeIsapiDevice("nvr")
    fake.overrides[WORKING] = (
        403,
        "<ResponseStatus><subStatusCode>notSupport</subStatusCode></ResponseStatus>",
    )
    channels = [
        {"chanNo": "1", "record": "true", "recordStatus ": "0"},
        {"chanNo": 2, "record": 0, "recordStatus ": 1},
        {"chanNo": 3, "record": False, "recordStatus": "2"},
        {"chanNo": 4, "recordStatus": 9},
        {"record": 1},
        "not a channel",
    ]
    fake.documents[CHANNELS] = json.dumps({"ChanStatus": channels})
    async with recorder(serve, fake) as service:
        assert await service.states() == (
            ChannelRecording(1, recording=True),
            ChannelRecording(2, recording=False, fault=RecordingFault.DISK),
            ChannelRecording(3, recording=False, fault=RecordingFault.CAMERA_OFFLINE),
            ChannelRecording(4, recording=None, fault=RecordingFault.OTHER),
        )


@pytest.mark.parametrize("document", [None, [], {}, {"WorkingStatus": []}, {"ChanStatus": {}}])
def test_a_status_without_channels(document: object) -> None:
    assert parse_channel_recordings(document) == ()


async def test_recording_by_hand(serve: Serve, fake: FakeIsapiDevice) -> None:
    async with recorder(serve, fake) as service:
        await service.start("101")
        await service.stop("101")
        refused = "/ISAPI/ContentMgmt/record/control/manual/start/tracks/901"
        fake.responders[refused] = lambda _method, _body: web.Response(
            status=400, text=REFUSED, content_type="application/xml"
        )
        with pytest.raises(DeviceRejected):
            await service.start("901")
    assert [write[:2] for write in fake.writes[:2]] == [
        ("POST", "/ISAPI/ContentMgmt/record/control/manual/start/tracks/101"),
        ("POST", "/ISAPI/ContentMgmt/record/control/manual/stop/tracks/101"),
    ]


async def test_a_recording_locked_and_unlocked(serve: Serve, fake: FakeIsapiDevice) -> None:
    async with recorder(serve, fake) as service:
        await service.lock(FOUND)
        await service.lock(FOUND, seconds=3600)
        await service.unlock(FOUND)
        nameless = Recording("101", FOUND.start, FOUND.end, FOUND.uri)
        with pytest.raises(Unsupported):
            await service.lock(nameless)
    locked, for_an_hour, unlocked = fake.writes
    assert locked[:2] == ("PUT", "/ISAPI/ContentMgmt/record/control/locks/name")
    document = parse(locked[2])
    assert (document.name, document.text("TrackId")) == ("LockByName", "101")
    assert document.text("recordName") == "ch01_0001 & more"
    assert (document.text("command"), document.text("duration")) == ("lock", "0")
    assert parse(for_an_hour[2]).text("duration") == "3600"
    assert "<command>unlock</command></LockByName>" in unlocked[2]


@pytest.mark.parametrize("values", [RecordingMode, RecordingFault])
def test_every_value_has_its_code(values: type[CodedEnum]) -> None:
    assert [member.code for member in values] == list(range(1, len(values) + 1))
