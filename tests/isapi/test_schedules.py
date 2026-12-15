"""When each detection is armed, and a week of time blocks.

No schedule of a device was captured: the answers below are made up, with the documented fields,
the id forms devices use and the loose types they send.
"""

from __future__ import annotations

from datetime import time
from typing import TYPE_CHECKING

import aiohttp
import pytest
from aiohttp import web

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.models.detections import Detection
from aiohikvision.models.schedules import Analytic
from aiohikvision.models.week import TimeBlock, Weekday, WeekSchedule
from aiohikvision.parsers.schedules import ADDRESSES, SCHEDULES, parse_schedules, parse_week, with_week
from aiohikvision.services.schedules import Schedules
from aiohikvision.services.write import VerifyMismatch
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]

OFFICE = WeekSchedule(
    (TimeBlock(Weekday.MONDAY, time(8), time(18, 30)), TimeBlock(Weekday.SUNDAY, time(20))),
)


def _block(begin: str, end: str, day: str = "") -> str:
    written = f"<dayOfWeek>{day}</dayOfWeek>" if day else ""
    return (
        f"<TimeBlock>{written}<TimeRange><beginTime>{begin}</beginTime><endTime>{end}</endTime>"
        "</TimeRange></TimeBlock>"
    )


def _schedule(schedule_id: str, blocks: str, *, channel: str = "", more: str = "") -> str:
    watched = f"<videoInputChannelID>{channel}</videoInputChannelID>" if channel else ""
    return (
        f"<Schedule><id>{schedule_id}</id>{watched}"
        f'<TimeBlockList size="8">{blocks}</TimeBlockList>{more}</Schedule>'
    )


ALL_DAY = "".join(_block("00:00:00", "24:00:00", str(day)) for day in range(1, 8))


@pytest.fixture
async def fake() -> FakeIsapiDevice:
    return FakeIsapiDevice("camera_g3")


@pytest.fixture
async def schedules(fake: FakeIsapiDevice, serve: Serve) -> AsyncIterator[Schedules]:
    server = await serve(fake)
    async with aiohttp.ClientSession() as session:
        yield Schedules(IsapiLink(session, Endpoint("127.0.0.1", server.port), fake.username, fake.password))


def test_a_week_tells_when_it_is_on() -> None:
    week = WeekSchedule((*OFFICE.blocks, TimeBlock(None, time(1), time(2))))
    assert week.on(Weekday.MONDAY) == (week.blocks[2], week.blocks[0])
    assert week.covers(Weekday.MONDAY, time(8))
    assert not week.covers(Weekday.MONDAY, time(18, 30))
    assert week.covers(Weekday.SUNDAY, time(23, 59, 59))
    assert week.covers(Weekday.TUESDAY, time(1, 30))
    assert not week.covers(Weekday.TUESDAY, time(12))
    assert WeekSchedule.always().covers(Weekday.FRIDAY, time(0))
    assert len(WeekSchedule.always().blocks) == 7
    assert not WeekSchedule().covers(Weekday.FRIDAY, time(0))
    assert Weekday.MONDAY.code == 1
    assert Weekday.SUNDAY.code == 7


def test_the_order_of_the_blocks_does_not_count() -> None:
    blocks = (TimeBlock(Weekday.MONDAY), TimeBlock(None, time(5), time(6)))
    assert WeekSchedule(blocks, blocks).sorted() == WeekSchedule(blocks[::-1], blocks[::-1]).sorted()


def test_a_block_over_midnight_is_two() -> None:
    with pytest.raises(ValueError, match="each day"):
        TimeBlock(Weekday.MONDAY, time(22), time(6))


def test_the_blocks_of_a_week_as_devices_write_them() -> None:
    week = parse_week(
        parse(
            _schedule(
                "VMD-1",
                _block("00:00:00", "24:00:00", "1")  # the whole day
                + _block("22:00", "00:00", "2")  # ends at midnight, written as the start of a day
                + _block("8:30:00.000", "09:00:00+02:00", "Wednesday")  # a name, a fraction, a zone
                + _block("10:00:00", "11:00:00")  # any day
                + _block("12:00:00", "13:00:00", "9")  # no such day
                + _block("00:00:00", "00:00:00", "4")  # unused
                + _block("09:00:00", "08:00:00", "4")
                + _block("soon", "08:00:00", "4")
                + _block("08:00:00", "25:00:00", "4")
                + "<TimeBlock><dayOfWeek>5</dayOfWeek></TimeBlock>",
                more=f"<HolidayBlockList>{_block('09:00:00', '10:00:00')}</HolidayBlockList>",
            )
        )
    )
    assert week == WeekSchedule(
        (
            TimeBlock(Weekday.MONDAY),
            TimeBlock(Weekday.TUESDAY, time(22)),
            TimeBlock(Weekday.WEDNESDAY, time(8, 30), time(9)),
            TimeBlock(None, time(10), time(11)),
            TimeBlock(None, time(12), time(13)),
        ),
        (TimeBlock(None, time(9), time(10)),),
    )


def test_the_channel_of_a_schedule() -> None:
    listed = (
        "<ScheduleList>"
        + _schedule("VMD_video3", "")
        + _schedule("first", "", channel="4")
        + _schedule("nothing", "")
        + _schedule("../1", "")
        + "<Schedule/></ScheduleList>"
    )
    found = parse_schedules(parse(listed), Detection.MOTION)
    assert [(item.id, item.channel) for item in found] == [("VMD_video3", 3), ("first", 4), ("nothing", None)]
    assert parse_schedules(None, Detection.MOTION) == ()


def test_a_week_keeps_the_rest_of_the_document() -> None:
    text = (
        '<?xml version="1.0"?><hik:Schedule xmlns:hik="urn:x"><hik:id>1</hik:id>'
        '<hik:TimeBlockList size="8" /><hik:odd>kept</hik:odd>'
        "<hik:HolidayBlockList></hik:HolidayBlockList></hik:Schedule>"
    )
    edited = with_week(text, WeekSchedule(OFFICE.blocks, (TimeBlock(None),)))
    assert edited is not None
    assert "<hik:odd>kept</hik:odd>" in edited
    assert '<hik:TimeBlockList size="8"><hik:TimeBlock><hik:dayOfWeek>1</hik:dayOfWeek>' in edited
    assert "<hik:endTime>24:00:00</hik:endTime>" in edited
    assert parse_week(parse(edited)) == WeekSchedule(OFFICE.blocks, (TimeBlock(None),))


def test_a_week_is_written_with_the_precision_of_the_device() -> None:
    edited = with_week(_schedule("1", _block("00:00", "24:00", "1")), OFFICE)
    assert edited is not None
    assert "<beginTime>08:00</beginTime><endTime>18:30</endTime>" in edited
    assert "<beginTime>20:00</beginTime><endTime>24:00</endTime>" in edited


def test_a_document_without_the_lists() -> None:
    assert with_week("<Schedule><id>1</id></Schedule>", OFFICE) is None
    assert with_week(_schedule("1", ""), WeekSchedule((), ())) is None


async def test_every_detection_is_read_where_it_is(fake: FakeIsapiDevice, schedules: Schedules) -> None:
    for detection, address in ADDRESSES.items():
        # The id that names the detection, and the channel alone
        for channel, schedule_id in ((2, address.ids(2)[0]), (3, address.ids(3)[-1])):
            fake.documents[address.path(schedule_id)] = _schedule(
                schedule_id, _block("01:00:00", "02:00:00", "6")
            )
            found = await schedules.read(detection, channel)
            assert found is not None
            assert (found.detection, found.id, found.channel) == (detection, schedule_id, channel)
            assert found.week.blocks == (TimeBlock(Weekday.SATURDAY, time(1), time(2)),)
        assert await schedules.every(detection) == ()
    assert ADDRESSES[Detection.THERMOMETRY].path("thermometry-1") == f"{SCHEDULES}/thermometry/thermometry-1"
    assert ADDRESSES[Detection.MOTION].ids(1) == ("VMD-1", "1")


async def test_the_list_names_the_ids(fake: FakeIsapiDevice, schedules: Schedules) -> None:
    folder = f"{SCHEDULES}/motionDetections"
    fake.documents[folder] = (
        "<MotionDetectionScheduleList>"
        + _schedule("VMD_video1", ALL_DAY)
        + _schedule("VMD_video2", "")
        + "</MotionDetectionScheduleList>"
    )
    fake.documents[f"{folder}/VMD_video2"] = _schedule("VMD_video2", "")
    assert [item.week for item in await schedules.every(Detection.MOTION)] == [
        WeekSchedule.always(),
        WeekSchedule(),
    ]
    await schedules.write(Detection.MOTION, OFFICE, 2)
    method, path, body = fake.writes[-1]
    assert (method, path) == ("PUT", f"{folder}/VMD_video2")
    assert parse_week(parse(body)) == OFFICE
    # A channel the list does not hold is asked for by its id
    fake.documents[f"{folder}/VMD-3"] = _schedule("VMD-3", "")
    found = await schedules.read(Detection.MOTION, 3)
    assert found is not None
    assert found.id == "VMD-3"


async def test_a_week_the_device_already_has_is_not_written(
    fake: FakeIsapiDevice, schedules: Schedules
) -> None:
    holidays = f"<HolidayBlockList>{_block('09:00:00', '10:00:00')}</HolidayBlockList>"
    path = f"{SCHEDULES}/loiterings/loitering-1"
    fake.documents[path] = _schedule("loitering-1", ALL_DAY, more=holidays)
    always = WeekSchedule.always()
    await schedules.write(Analytic.LOITERING, always)
    await schedules.write(Analytic.LOITERING, WeekSchedule(always.blocks[::-1]))
    assert fake.writes == []
    await schedules.write(Analytic.LOITERING, WeekSchedule(always.blocks, ()))
    assert len(fake.writes) == 1
    found = await schedules.read(Analytic.LOITERING)
    assert found is not None
    assert found.week == WeekSchedule(always.blocks, ())


async def test_what_cannot_be_written(fake: FakeIsapiDevice, schedules: Schedules) -> None:
    assert await schedules.read(Detection.TAMPER) is None  # no path known
    assert await schedules.every(Detection.TAMPER) == ()
    assert await schedules.read(Detection.INTRUSION) is None
    with pytest.raises(Unsupported, match="no arming schedule of intrusion"):
        await schedules.write(Detection.INTRUSION, OFFICE)
    scene = "<CustomExtension><vehicleDetectSceneID>2</vehicleDetectSceneID></CustomExtension>"
    vehicle = f"{SCHEDULES}/vehicledetects/vehicledetection-1"
    fake.documents[vehicle] = _schedule(
        "vehicledetection-1", ALL_DAY.replace("</TimeRange>", f"</TimeRange>{scene}")
    )
    with pytest.raises(Unsupported, match="more than their hours"):
        await schedules.write(Analytic.VEHICLE, OFFICE)
    fake.documents[f"{SCHEDULES}/countings/1"] = "<Schedule><id>1</id></Schedule>"
    with pytest.raises(Unsupported, match="no list of blocks"):
        await schedules.write(Analytic.PEOPLE_COUNTING, OFFICE)
    assert fake.writes == []


@pytest.mark.parametrize("kept", [_schedule("1", ALL_DAY), "<Schedule/>"])
async def test_a_week_the_device_does_not_keep(
    fake: FakeIsapiDevice, schedules: Schedules, kept: str
) -> None:
    written = False

    def ignores_writes(method: str, body: str) -> web.Response:
        nonlocal written
        written = written or method == "PUT"
        return web.Response(text=kept if written else _schedule("1", ALL_DAY), content_type="application/xml")

    fake.responders[f"{SCHEDULES}/fieldDetections/1"] = ignores_writes
    with pytest.raises(VerifyMismatch, match="kept another week"):
        await schedules.write(Detection.INTRUSION, OFFICE)
