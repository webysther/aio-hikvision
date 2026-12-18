"""The services on a camera of before ISAPI: each asks it by CGI, and gives what it gives with ISAPI.

No such camera was captured: the documents are made up, with the documented elements.
"""

from __future__ import annotations

import asyncio
from calendar import Day
from datetime import UTC, datetime, time, timedelta
from typing import TYPE_CHECKING

import aiohttp
import pytest

import aiohikvision
from aiohikvision.cgi.documents import CgiDialect
from aiohikvision.cgi.resources import parse_log
from aiohikvision.errors import CONFIRM_URL
from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.models.areas import PictureRegion
from aiohikvision.models.detections import Detection
from aiohikvision.models.logs import LogCategory
from aiohikvision.models.ptz import AuxiliaryKind, PatrolState
from aiohikvision.models.recording import MIDNIGHT, RecordingMode, RecordingPeriod
from aiohikvision.models.schedules import Analytic
from aiohikvision.models.streaming import StreamId
from aiohikvision.models.week import TimeBlock, Weekday, WeekSchedule
from aiohikvision.services import linkage
from aiohikvision.services.areas import Areas
from aiohikvision.services.intercom import talk
from aiohikvision.services.intercom.talk import TalkEnd, TwoWayAudio
from aiohikvision.services.logs import Logs
from aiohikvision.services.media import Image
from aiohikvision.services.network import Network
from aiohikvision.services.overlays import Overlays
from aiohikvision.services.ptz import Ptz
from aiohikvision.services.recording import Recorder
from aiohikvision.services.schedules import Schedules
from aiohikvision.services.settings import Settings
from aiohikvision.services.storage import Storage
from aiohikvision.services.streaming import Streaming
from aiohikvision.services.system import System
from aiohikvision.services.write import VerifyMismatch
from tests.fakes import FakeIsapiDevice, FakeTalkDevice

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from aiohttp.test_utils import TestServer

VIDEO = "/Video/inputs/channels/1"


def _stream(stream_id: str, *, video: str = "", more: str = "") -> str:
    return (
        f"<StreamingChannel><id>{stream_id}</id><enabled>true</enabled>"
        f"<Transport><rtspPortNo>10554</rtspPortNo></Transport>"
        f"<Video><enabled>true</enabled><videoCodecType>H.264</videoCodecType>"
        f"<videoResolutionWidth>1280</videoResolutionWidth>"
        f"<videoResolutionHeight>720</videoResolutionHeight>"
        f"<videoQualityControlType>VBR</videoQualityControlType>"
        f"<constantBitRate>2048</constantBitRate><maxFrameRate>2500</maxFrameRate>"
        f"<keyFrameInterval>50</keyFrameInterval>{video}</Video>{more}</StreamingChannel>"
    )


def _list(*streams: str) -> str:
    return f"<StreamingChannelList>{''.join(streams)}</StreamingChannelList>"


def _written(fake: FakeIsapiDevice) -> list[str]:
    return [path for _, path, _ in fake.writes]


# ------------------------------------------------------------------ the streams


async def test_the_streams_of_a_camera_that_numbers_them_by_their_place(
    fake: FakeIsapiDevice, link: IsapiLink
) -> None:
    """``1`` and ``2`` are ``101`` and ``102`` here, in the RTSP address too, which has their own."""
    fake.documents |= {
        "/Streaming/channels": _list(_stream("1"), _stream("2")),
        "/Streaming/channels/2": _stream("2"),
    }
    streaming = Streaming(link)
    main, second = await streaming.streams()
    assert (main.id, second.id) == (StreamId(1, 1), StreamId(1, 2))
    assert main.video is not None
    assert (main.video.gop_frames, main.video.bitrate_kbps) == (50, 2048)  # one element for both rates
    one = await streaming.stream("102")
    assert one is not None
    assert one.id == StreamId(1, 2)
    assert (await streaming.snapshot("102")).startswith(b"\xff\xd8")
    assert ("GET", "/Streaming/channels/2/picture") in fake.requests
    url = await Streaming(link).rtsp_url("102", credentials=False)
    assert url == "rtsp://127.0.0.1:10554/Streaming/Channels/2"


async def test_the_streams_of_a_camera_that_numbers_them_by_their_channel(
    fake: FakeIsapiDevice, link: IsapiLink
) -> None:
    """As ISAPI does: they are named so. A camera without a list too, whose port is RTSP's own."""
    streaming = Streaming(link)
    assert await streaming.rtsp_url(credentials=False) == "rtsp://127.0.0.1:554/Streaming/Channels/101"
    assert await streaming.stream("101") is None
    assert fake.requests.count(("GET", "/Streaming/channels")) <= 2
    fake.documents["/Streaming/channels"] = _list(_stream("101"))
    other = Streaming(link)
    link.unsupported.clear()
    assert [stream.id for stream in await other.streams()] == [StreamId(1, 1)]


async def test_a_stream_of_a_camera_without_a_list(fake: FakeIsapiDevice, link: IsapiLink) -> None:
    """The list is asked for once, and the stream then goes by ISAPI's number."""
    fake.documents["/Streaming/channels/101"] = _stream("101")
    for _ in range(2):
        assert await Streaming(link).stream("101") is not None
    assert fake.requests.count(("GET", "/Streaming/channels")) == 1


async def test_a_stream_is_changed_by_its_own_number(
    fake: FakeIsapiDevice, link: IsapiLink, caplog: pytest.LogCaptureFixture
) -> None:
    """Also before anything asked for the list: the link asks it, once, and says writes are untried."""
    fake.documents |= {
        "/Streaming/channels": _list(_stream("1"), _stream("2")),
        "/Streaming/channels/1": _stream("1"),
        "/Streaming/channels/1/capabilities": (
            "<StreamingChannel><Video>"
            '<videoResolutionWidth opt="640*480,1280*720"/><videoResolutionHeight opt="640*480,1280*720"/>'
            '<constantBitRate min="32" max="8192"/><keyFrameInterval min="1" max="250"/>'
            "</Video></StreamingChannel>"
        ),
    }
    settings = Settings(link)
    offered = {setting.key: setting for setting in await settings.offered({"stream": ("101",)})}
    assert offered["resolution"].capability.options == ("640x480", "1280x720")
    assert offered["max_bitrate"].capability.maximum == 8192
    values = await settings.values(tuple(offered.values()))
    assert values["max_bitrate", "101"].value == "2048"
    for key, value in (("keyframe_interval", 100), ("max_bitrate", 4096), ("resolution", "640x480")):
        await settings.write(offered[key], value, current=values[key, "101"])
    kept = fake.documents["/Streaming/channels/1"]
    for element in (
        "<keyFrameInterval>100</keyFrameInterval>",
        "<constantBitRate>4096</constantBitRate>",
        "<videoResolutionWidth>640</videoResolutionWidth>",
    ):
        assert element in kept
    assert "GovLength" not in kept
    assert set(_written(fake)) == {"/Streaming/channels/1"}
    assert caplog.text.count("was never tried on a real one") == 1
    assert CONFIRM_URL in caplog.text


# ------------------------------------------------------------------ the picture

IMAGE = (
    "<ImageChannel><id>1</id><WDR><enabled>false</enabled></WDR>"
    "<WDRExt><mode>open</mode><WDRLevel>50</WDRLevel></WDRExt>"
    "<WhiteBlance><WhiteBlanceStyle>auto1</WhiteBlanceStyle></WhiteBlance>"
    "<Color><brightnessLevel>50</brightnessLevel></Color></ImageChannel>"
)


async def test_the_settings_of_the_picture(fake: FakeIsapiDevice, link: IsapiLink) -> None:
    """They are read from the section ISAPI took over, and written to it by its own name."""
    fake.documents |= {
        "/Image/channels/1": IMAGE,
        "/Image/channels/1/capabilities": (
            '<ImageChannel><WDRExt><mode opt="open,close,auto"/><WDRLevel min="0" max="100"/></WDRExt>'
            '<WhiteBlance><WhiteBlanceStyle opt="auto1,manual"/></WhiteBlance>'
            '<Color><brightnessLevel min="0" max="100"/></Color></ImageChannel>'
        ),
        "/Image/channels/1/WDRExt": "<WDRExt><mode>open</mode><WDRLevel>50</WDRLevel></WDRExt>",
        "/Image/channels/1/WhiteBlance": (
            "<WhiteBlance><WhiteBlanceStyle>auto1</WhiteBlanceStyle></WhiteBlance>"
        ),
    }
    settings = Settings(link)
    offered = {setting.key: setting for setting in await settings.offered({"image": ("1",)})}
    values = await settings.values(tuple(offered.values()))
    raw = {key: value.value for (key, _), value in values.items()}
    assert (raw["wdr"], raw["white_balance"], raw["brightness"]) == ("open", "auto1", "50")
    await settings.write(offered["wdr"], "close", current=values["wdr", "1"])
    await settings.write(offered["white_balance"], "manual", current=values["white_balance", "1"])
    assert "<WDRExt><mode>close</mode>" in fake.documents["/Image/channels/1/WDRExt"]
    assert "<WhiteBlanceStyle>manual</WhiteBlanceStyle>" in fake.documents["/Image/channels/1/WhiteBlance"]


DATE = (
    "<OsdDatetime><enabled>true</enabled><posX>0</posX><posY>544</posY><type>0</type>"
    "<displayWeek>false</displayWeek></OsdDatetime>"
)
NAME = "<channelNameOverlay><enabled>true</enabled></channelNameOverlay>"


async def test_what_is_written_over_the_picture(fake: FakeIsapiDevice, link: IsapiLink) -> None:
    """The date and the name are each a document, the way to write the date a number."""
    overlays = Overlays(link)
    assert await overlays.read() is None
    assert await overlays.date_styles() == ()
    link.unsupported.clear()
    fake.documents |= {
        f"{VIDEO}/osdDatetime": DATE,
        f"{VIDEO}/osdDatetime/capabilities": '<OsdDatetime><type opt="0,1,4,9"/></OsdDatetime>',
    }
    found = await overlays.read()
    assert found is not None
    assert found.date is not None
    assert (found.date.style, found.date.position, found.name) == ("YYYY-MM-DD", (0, 544), None)
    assert await overlays.date_styles() == ("YYYY-MM-DD", "MM-DD-YYYY", "DD-MM-YYYY", "9")
    await overlays.change_date(style="DD-MM-YYYY", position=(16, 32))
    kept = fake.documents[f"{VIDEO}/osdDatetime"]
    assert "<posX>16</posX><posY>32</posY><type>4</type>" in kept
    with pytest.raises(ValueError, match="writes the date as"):
        await overlays.change_date(style="CHR-YYYY-MM-DD")


async def test_the_name_over_the_picture_alone(fake: FakeIsapiDevice, link: IsapiLink) -> None:
    """A camera may have the name and not the date."""
    fake.documents[f"{VIDEO}/overlays/channelNameOverlay"] = (
        "<channelNameOverlay><enabled>true</enabled><posX>1</posX><posY>2</posY></channelNameOverlay>"
    )
    overlays = Overlays(link)
    found = await overlays.read()
    assert found is not None
    assert found.name is not None
    assert (found.date, found.name.enabled) == (None, True)


async def test_the_overlays_as_settings(fake: FakeIsapiDevice, link: IsapiLink) -> None:
    """Each is offered when the camera has it, and switched in its own document."""
    settings = Settings(link)
    assert await settings.offered({"overlays": ("1",)}) == ()
    link.unsupported.clear()
    fake.documents |= {
        f"{VIDEO}/osdDatetime": DATE,
        f"{VIDEO}/overlays/channelNameOverlay": NAME,
    }
    offered = {setting.key: setting for setting in await settings.offered({"overlays": ("1",)})}
    assert set(offered) == {"date_overlay", "name_overlay"}
    values = await settings.values((offered["name_overlay"],))
    assert values["name_overlay", "1"].value == "true"
    await settings.write(offered["name_overlay"], value=False)
    assert "<enabled>false</enabled>" in fake.documents[f"{VIDEO}/overlays/channelNameOverlay"]
    assert "<enabled>true</enabled>" in fake.documents[f"{VIDEO}/osdDatetime"]


async def test_a_text_over_the_picture(fake: FakeIsapiDevice, link: IsapiLink) -> None:
    """Its text is a ``message`` in CGI."""
    text = "<TextOverlay><id>1</id><enabled>true</enabled><message>Gate</message></TextOverlay>"
    fake.documents |= {
        f"{VIDEO}/overlays/text": f"<TextOverlayList>{text}</TextOverlayList>",
        f"{VIDEO}/overlays/text/1": text,
    }
    image = Image(link)
    assert [overlay.text for overlay in await image.text_overlays()] == ["Gate"]
    await image.set_text_overlay("1", text="Yard")
    assert "<message>Yard</message>" in fake.documents[f"{VIDEO}/overlays/text/1"]


# ------------------------------------------------------------------ what it detects, and when

CORNERS = ((0, 0), (0, 4), (4, 4), (4, 0))


def _region(number: int, corners: tuple[tuple[int, int], ...] = CORNERS, *, masks: bool = False) -> str:
    points = "".join(
        f"<RegionCoordinates><positionX>{x}</positionX><positionY>{y}</positionY></RegionCoordinates>"
        for x, y in corners
    )
    return (
        f"<MotionDetectionRegion><id>{number}</id><enabled>true</enabled>"
        f"<maskEnabled>{'true' if masks else 'false'}</maskEnabled>"
        f"<RegionCoordinatesList>{points}</RegionCoordinatesList></MotionDetectionRegion>"
    )


MOTION = (
    "<MotionDetection><id>1</id><enabled>true</enabled><regionType>grid</regionType>"
    "<Grid><rowGranularity>18</rowGranularity><columnGranularity>22</columnGranularity></Grid>"
    "<MotionDetectionRegionList><sensitivityLevel>2</sensitivityLevel>"
    f"{_region(1)}{_region(2, masks=True)}</MotionDetectionRegionList></MotionDetection>"
)


async def test_where_motion_is_looked_for(fake: FakeIsapiDevice, link: IsapiLink) -> None:
    """In rectangles of the cells of a grid, some taken out of the others."""
    fake.documents["/MotionDetection/1"] = MOTION
    areas = Areas(link)
    found = await areas.motion()
    assert found is not None
    assert [area.excluded for area in found.areas] == [False, True]
    assert (found.screen, found.sensitivity, found.cells) == ((22, 18), 2, ())
    moved = ((8, 8), (8, 12), (12, 12), (12, 8))
    after = await areas.change_motion(area_id="1", points=moved, sensitivity=4)
    assert after.sensitivity == 4
    assert after.areas[0].points == moved
    assert after.areas[1].points == CORNERS
    assert (await areas.change_motion(sensitivity=5)).sensitivity == 5
    with pytest.raises(ValueError, match="4 points, not 3"):
        await areas.change_motion(points=moved[:3])
    with pytest.raises(Unsupported, match="not cells nor targets"):
        await areas.change_motion(targets=("human",))
    with pytest.raises(Unsupported, match="not cells nor targets"):
        await areas.change_motion(cells=((True,),))


async def test_points_in_pixels_and_a_camera_without_motion_detection(
    fake: FakeIsapiDevice, link: IsapiLink
) -> None:
    """The screen is then as far as the points go."""
    fake.documents["/MotionDetection/1"] = MOTION.replace("<positionX>4<", "<positionX>1600<")
    areas = Areas(link)
    found = await areas.motion()
    assert found is not None
    assert found.screen == (1600, 18)
    assert await areas.motion(channel=2) is None
    fake.documents["/MotionDetection/1/capabilities"] = (
        '<MotionDetection><MotionDetectionRegionList size="4">'
        '<sensitivityLevel min="0" max="5"/></MotionDetectionRegionList></MotionDetection>'
    )
    await areas.limits(Detection.MOTION)
    assert ("GET", "/MotionDetection/1/capabilities") in fake.requests


async def test_how_sensitive_motion_is_as_a_setting(fake: FakeIsapiDevice, link: IsapiLink) -> None:
    """The regions share one level, in their list."""
    fake.documents |= {
        "/MotionDetection/1": MOTION,
        "/MotionDetection/1/capabilities": (
            '<MotionDetection><enabled opt="true,false"/><MotionDetectionRegionList>'
            '<sensitivityLevel min="0" max="5"/></MotionDetectionRegionList></MotionDetection>'
        ),
    }
    settings = Settings(link)
    offered = {setting.key: setting for setting in await settings.offered({"motion": ("1",)})}
    level = next(setting for key, setting in offered.items() if key != "motion_detection")
    values = await settings.values((level,))
    await settings.write(level, 5, current=values[level.ref])
    assert "<sensitivityLevel>5</sensitivityLevel>" in fake.documents["/MotionDetection/1"]


async def test_the_privacy_mask(fake: FakeIsapiDevice, link: IsapiLink) -> None:
    """It is read and switched as ISAPI's."""
    fake.documents[f"{VIDEO}/privacyMask"] = "<PrivacyMask><enabled>false</enabled></PrivacyMask>"
    image = Image(link)
    await image.set_privacy_mask(on=True)
    assert await image.privacy_mask() is True
    assert await Areas(link).limits(PictureRegion.PRIVACY_MASK) is None


WEEK = (
    "<EventSchedule><eventType>VMD</eventType><TimeBlockList><TimeBlock><dayOfWeek>1</dayOfWeek>"
    "<TimeRange><beginTime>00:00:00</beginTime><endTime>24:00:00</endTime></TimeRange></TimeBlock>"
    "</TimeBlockList></EventSchedule>"
)
OFFICE = WeekSchedule((TimeBlock(Weekday.MONDAY, time(8), time(18)), TimeBlock(Weekday.SUNDAY)))


@pytest.mark.parametrize("path", ["/Event/Schedule/VMD", "/Custom/HIKCGI/Event/schedule/VMD"])
async def test_the_week_a_detection_is_armed(fake: FakeIsapiDevice, link: IsapiLink, path: str) -> None:
    """It has moved with the firmware: both places are asked."""
    fake.documents[path] = WEEK
    schedules = Schedules(link)
    (found,) = await schedules.every(Detection.MOTION)
    assert found.week == WeekSchedule((TimeBlock(Weekday.MONDAY),))
    await schedules.write(Detection.MOTION, OFFICE)
    assert _written(fake) == [path]
    (found,) = await schedules.every(Detection.MOTION)
    assert found.week.sorted() == OFFICE.sorted()


async def test_a_week_a_camera_of_before_isapi_does_not_take(fake: FakeIsapiDevice, link: IsapiLink) -> None:
    """One block a day, no holidays, one channel, and three detections."""
    fake.documents["/Event/Schedule/VMD"] = WEEK
    schedules = Schedules(link)
    twice = WeekSchedule((TimeBlock(Weekday.MONDAY, time(8), time(9)), TimeBlock(Weekday.MONDAY, time(10))))
    for week in (twice, WeekSchedule((), holidays=())):
        with pytest.raises(ValueError, match="one block a day"):
            await schedules.write(Detection.MOTION, week)
    with pytest.raises(Unsupported):
        await schedules.write(Detection.MOTION, OFFICE, channel=2)
    assert await schedules.every(Detection.TAMPER) == ()
    assert await schedules.every(Analytic.LOITERING) == ()
    assert fake.writes == []


async def test_a_trigger_is_made_to_reach_the_alert_stream(fake: FakeIsapiDevice, link: IsapiLink) -> None:
    """The notification is called ``HTTP`` and has a number of its own."""
    fake.documents["/Event/triggers/VMD-1"] = (
        "<EventTrigger><id>VMD-1</id><eventType>VMD</eventType><EventTriggerNotificationList>"
        "<EventTriggerNotification><id>1</id><notificationMethod>email</notificationMethod>"
        "</EventTriggerNotification></EventTriggerNotificationList></EventTrigger>"
    )
    assert await linkage.ensure_center(link, "VMD-1", dry_run=False) is True
    kept = fake.documents["/Event/triggers/VMD-1"]
    assert "<id>2</id><notificationMethod>HTTP</notificationMethod>" in kept
    assert await linkage.ensure_center(link, "VMD-1", dry_run=False) is False


# ------------------------------------------------------------------ what it keeps

RECORDS = (
    "<RecordSchedule><enalbled>true</enalbled><PreRecordTime>5</PreRecordTime>"
    "<RecordDelayTime>10</RecordDelayTime><TimeBlockList>"
    "<TimeBlock><dayOfWeek>1</dayOfWeek><recordType>Timing</recordType><TimeRange>"
    "<beginTime>00:00:00</beginTime><endTime>24:00:00</endTime></TimeRange></TimeBlock>"
    "<TimeBlock><dayOfWeek>2</dayOfWeek><recordType>Psychic</recordType><TimeRange>"
    "<beginTime>08:00:00</beginTime><endTime>09:00:00</endTime></TimeRange></TimeBlock>"
    "<TimeBlock><dayOfWeek>3</dayOfWeek><recordType>Motion</recordType><TimeRange>"
    "<beginTime>00:00:00</beginTime><endTime>00:00:00</endTime></TimeRange></TimeBlock>"
    "</TimeBlockList></RecordSchedule>"
)


async def test_the_recording_schedule(fake: FakeIsapiDevice, link: IsapiLink) -> None:
    """The one schedule there is, is that of the track 101."""
    recorder = Recorder(link)
    assert await recorder.tracks() == ()
    assert await recorder.modes("101") == ()
    link.unsupported.clear()
    fake.documents["/Record/schedule"] = RECORDS
    (track,) = await recorder.tracks()
    assert (track.id, track.scheduled, track.pre_record_seconds, track.post_record_seconds) == (
        "101",
        True,
        5,
        10,
    )
    assert track.periods == (
        RecordingPeriod(Day.MONDAY, MIDNIGHT, Day.TUESDAY, MIDNIGHT),
        RecordingPeriod(Day.TUESDAY, time(8), Day.TUESDAY, time(9), RecordingMode.OTHER),
    )
    assert await recorder.track("201") is None
    assert await recorder.modes("101") == (
        RecordingMode.CONTINUOUS,
        RecordingMode.MOTION,
        RecordingMode.ALARM,
    )


async def test_the_recording_schedule_is_replaced(fake: FakeIsapiDevice, link: IsapiLink) -> None:
    """A period past midnight is kept as a block a day, and reads back as asked."""
    fake.documents["/Record/schedule"] = RECORDS
    recorder = Recorder(link)
    nights = RecordingPeriod(Day.SUNDAY, time(22), Day.MONDAY, time(6), RecordingMode.MOTION)
    whole_week = RecordingPeriod(Day.MONDAY, MIDNIGHT, Day.MONDAY, MIDNIGHT)
    await recorder.set_schedule("101", (nights, RecordingPeriod(Day.FRIDAY, time(8), Day.FRIDAY, time(9))))
    kept = fake.documents["/Record/schedule"]
    assert kept.count("<TimeBlock>") == 3
    assert kept.index("06:00:00") < kept.index("08:00:00") < kept.index("22:00:00")
    assert "<PreRecordTime>5</PreRecordTime>" in kept
    await recorder.set_schedule("101", (whole_week,))
    assert fake.documents["/Record/schedule"].count("<recordType>Timing</recordType>") == 7
    (track,) = await recorder.tracks()
    assert len(track.periods) == 7
    with pytest.raises(ValueError, match="does not record on smart"):
        await recorder.set_schedule("101", RecordingPeriod.daily(RecordingMode.SMART))
    with pytest.raises(Unsupported, match="the track 101 only"):
        await recorder.set_schedule("102", (nights,))


async def test_a_recording_schedule_the_camera_changes(fake: FakeIsapiDevice, link: IsapiLink) -> None:
    """One it keeps otherwise is told, and one without a list of blocks is not written."""
    fake.documents["/Record/schedule"] = "<RecordSchedule/>"
    recorder = Recorder(link)
    with pytest.raises(Unsupported, match="no schedule to change"):
        await recorder.set_schedule("101", RecordingPeriod.daily())
    fake.overrides["/Record/schedule"] = (200, RECORDS)
    with pytest.raises(VerifyMismatch, match="kept another schedule"):
        await recorder.set_schedule("101", RecordingPeriod.daily())


@pytest.mark.parametrize("switch", ["enalbled", "enabled"])
async def test_how_a_camera_of_before_isapi_records(
    fake: FakeIsapiDevice, link: IsapiLink, switch: str
) -> None:
    """Its switch is found under either spelling."""
    fake.documents["/Record/schedule"] = RECORDS.replace("enalbled", switch)
    await Recorder(link).change("101", scheduled=False, pre_record_seconds=8, post_record_seconds=20)
    kept = fake.documents["/Record/schedule"]
    assert f"<{switch}>false</{switch}><PreRecordTime>8</PreRecordTime>" in kept
    assert "<RecordDelayTime>20</RecordDelayTime>" in kept
    with pytest.raises(Unsupported):
        await Recorder(link).change("101", audio=True)


SINCE, UNTIL = datetime(2026, 12, 1, tzinfo=UTC), datetime(2026, 12, 2, tzinfo=UTC)
SPAN = "startTime=2026-12-01T01:00:00&stopTime=2026-12-02T01:00:00"
CLOCK = (
    "<Time><timeMode>manual</timeMode><localTime>2026-12-01T10:00:00+01:00</localTime>"
    "<timeZone>CST-1:00:00</timeZone></Time>"
)


def _log(*entries: tuple[str, str, str]) -> str:
    listed = "".join(
        f"<Log><id>{number}</id><time>{when}</time><majorType>{major}</majorType><minorType>{minor}</minorType>"
        "<netUser>REDACTED</netUser><hostIPAddress>192.0.2.5</hostIPAddress></Log>"
        for number, (when, major, minor) in enumerate(entries, start=1)
    )
    return f"<LogList>{listed}</LogList>"


async def test_the_log(fake: FakeIsapiDevice, link: IsapiLink) -> None:
    """Each type is asked apart, on the camera's own clock, and the three come in order."""
    fake.documents |= {
        "/System/time": CLOCK,
        f"/System/logging?majorType=0x1&{SPAN}": _log(("2026-12-01T05:00:00", "Alarm", "0x3")),
        f"/System/logging?majorType=0x2&{SPAN}": _log(),
        f"/System/logging?majorType=0x3&{SPAN}": _log(
            ("2026-12-01T04:00:00", "0x3", "0x70"), ("2026-12-01T06:00:00", "9", "odd")
        ),
    }
    found = [entry async for entry in Logs(link).entries(SINCE, UNTIL)]
    assert [(entry.category, entry.major, entry.meaning) for entry in found] == [
        (LogCategory.OPERATION, "Operation", "Logged in over the network"),
        (LogCategory.ALARM, "Alarm", "Motion began"),
        (LogCategory.OTHER, "9", None),
    ]
    assert found[0].time == datetime(2026, 12, 1, 3, tzinfo=UTC)
    assert (found[0].user, found[0].address) == ("REDACTED", "192.0.2.5")


def test_an_empty_answer_holds_no_log() -> None:
    """An answer without a document is no entry."""
    assert parse_log(None, timedelta()) == ()


async def test_one_type_of_the_log(fake: FakeIsapiDevice, link: IsapiLink) -> None:
    """By its name or its number, and what this log cannot be asked."""
    fake.documents |= {
        "/System/time": CLOCK,
        f"/System/logging?majorType=0x1&minorType=0x3&{SPAN}": _log(("2026-12-01T05:00:00", "0x1", "0x3")),
    }
    logs = Logs(link)
    for category in (LogCategory.ALARM, "0x1"):
        found = [entry async for entry in logs.entries(SINCE, UNTIL, category=category, minor="0x3")]
        assert [entry.meaning for entry in found] == ["Motion began"]
    with pytest.raises(ValueError, match="needs its major type"):
        _ = [entry async for entry in logs.entries(SINCE, UNTIL, minor="0x3")]
    with pytest.raises(ValueError, match="has no other in its log"):
        _ = [entry async for entry in logs.entries(SINCE, UNTIL, category=LogCategory.OTHER)]
    with pytest.raises(Unsupported, match="no security log"):
        _ = [entry async for entry in logs.entries(SINCE, UNTIL, security=True)]


async def test_the_disks(fake: FakeIsapiDevice, link: IsapiLink) -> None:
    """The free space of each is in its status; a camera without storage has none."""
    storage = Storage(link)
    assert await storage.disks() == ()
    link.unsupported.clear()
    fake.documents |= {
        "/System/Storage/volumes": (
            "<StorageVolumeList><StorageVolume><id>1</id><volumeName>sd</volumeName>"
            "<volumePath>/mnt</volumePath><status>HD_NORMAL</status><capacity>30000</capacity>"
            "</StorageVolume><StorageVolume><id>2</id><status>Formating</status></StorageVolume>"
            "<StorageVolume/></StorageVolumeList>"
        ),
        "/System/Storage/volumes/1/status": (
            "<StorageVolumeStatus><freeSpace>12000</freeSpace></StorageVolumeStatus>"
        ),
    }
    card, other = await storage.disks()
    assert (card.status, card.capacity_mb, card.free_mb, card.path) == ("ok", 30000, 12000, "/mnt")
    assert (other.status, other.free_mb) == ("formating", None)


# ------------------------------------------------------------------ moving, talking


async def test_what_a_ptz_can_do(fake: FakeIsapiDevice, link: IsapiLink) -> None:
    """The camera says only that it moves; its presets count also without that."""
    ptz = Ptz(link)
    assert await ptz.capabilities() is None
    link.unsupported.clear()
    fake.documents["/Image/channels/1/PTZ"] = "<PTZ><enabled>true</enabled></PTZ>"
    found = await ptz.capabilities()
    assert found is not None
    assert found.pan_tilt
    assert found.zoom


async def test_the_auxiliaries_of_a_ptz(fake: FakeIsapiDevice, link: IsapiLink) -> None:
    """There is no list: each known one is asked."""
    wiper = "/PTZCtrl/channels/1/auxcontrol?command=WIPER_PWRON"
    fake.documents[wiper] = "<PTZAuxStatus><enabled>false</enabled></PTZAuxStatus>"
    ptz = Ptz(link)
    (found,) = await ptz.auxiliaries()
    assert (found.id, found.kind, found.on) == ("WIPER", AuxiliaryKind.WIPER, False)
    await ptz.switch_auxiliary("WIPER", on=True)
    (found,) = await ptz.auxiliaries()
    assert found.on is True


async def test_the_focus_and_a_patrol(fake: FakeIsapiDevice, link: IsapiLink) -> None:
    """The focus has a document of other names; a patrol's state may be one level down."""
    fake.documents["/PTZCtrl/channels/1/patrols/2/status"] = (
        "<PTZPatrol><PTZPatrolStatus><patrolStatus>running</patrolStatus></PTZPatrolStatus></PTZPatrol>"
    )
    ptz = Ptz(link)
    await ptz.focus(30)
    assert fake.documents["/Image/channels/1/Focus"].endswith("<Focus><focusSpeed>30</focusSpeed></Focus>")
    assert await ptz.patrol_state(2) is PatrolState.RUNNING


async def test_the_channel_to_talk_through(fake: FakeIsapiDevice, link: IsapiLink) -> None:
    """A camera with sound has one, of mu-law."""
    assert await talk.read(link) is None
    link.unsupported.clear()
    fake.documents["/Audio/channels"] = (
        "<AudioChannelList><AudioChannel><id>1</id></AudioChannel></AudioChannelList>"
    )
    channel = await talk.read(link)
    assert channel is not None
    assert channel.codec == "G.711ulaw"


async def test_talking_to_a_camera_of_before_isapi() -> None:
    """The sound goes to a path of its own, as ``audio/basic``."""
    device = FakeTalkDevice()
    host, port = await device.start()
    async with aiohttp.ClientSession() as session:
        link = IsapiLink(session, Endpoint(host, port), device.username, device.password)
        link._cgi = CgiDialect()
        spoken = TwoWayAudio(link, talk.TalkChannel("1", "G.711ulaw"), lambda _: None)
        await spoken.open()
        spoken.send(b"\xff" * 160)
        await asyncio.sleep(0.05)
        await spoken.close(TalkEnd.STOPPED)
        await asyncio.wait_for(device.uploads_closed.wait(), 30)
    await device.close()
    assert bytes(device.audio) == b"\xff" * 160
    assert ("PUT", "/TwowayAudio/open") in device.requests
    assert ("PUT", "/TwowayAudio/sendData") in device.requests
    assert device.upload_type == "audio/basic"


# ------------------------------------------------------------------ the network, the system


@pytest.fixture
def interfaces(fake: FakeIsapiDevice) -> None:
    """Give the camera two interfaces."""
    fake.documents["/Network/interfaces"] = (
        "<NetworkInterfaceList><NetworkInterface><id>1</id></NetworkInterface>"
        "<NetworkInterface><id>2</id></NetworkInterface></NetworkInterfaceList>"
    )


@pytest.mark.usefixtures("interfaces")
async def test_the_dynamic_dns_of_each_interface(fake: FakeIsapiDevice, link: IsapiLink) -> None:
    """Only those that have it."""
    fake.documents["/Network/interfaces/1/ddns"] = (
        "<DDNS><enabled>true</enabled><provider>DynDNS</provider>"
        "<serverIPAddress>192.0.2.9</serverIPAddress><portNo>0</portNo>"
        "<domainName>REDACTED</domainName></DDNS>"
    )
    (found,) = await Network(link).ddns()
    assert (found.id, found.provider, found.server, found.port) == (1, "DynDNS", "192.0.2.9", None)


async def test_the_networks_in_reach(fake: FakeIsapiDevice, link: IsapiLink) -> None:
    """The list has other names."""
    fake.documents["/Network/interfaces/2/detectedWirelessList"] = (
        "<DetectedWirelessList><DetectedWireless><id>1</id><ssid>REDACTED</ssid>"
        "<signalStrength>70</signalStrength></DetectedWireless></DetectedWirelessList>"
    )
    (found,) = await Network(link).access_points(2)
    assert (found.ssid, found.signal) == ("REDACTED", 70)


@pytest.mark.parametrize("folder", ["EmailFormat", "EmailFormatExt"])
async def test_the_mail(fake: FakeIsapiDevice, link: IsapiLink, folder: str) -> None:
    """Its addresses are in a part of their own, in two shapes."""
    receivers = (
        "<receiverEmailAddressList><receiverEmailAddress><EmailAddress>a@example.org</EmailAddress>"
        "</receiverEmailAddress></receiverEmailAddressList>"
        if folder == "EmailFormatExt"
        else "<receiverEmailAddress>a@example.org</receiverEmailAddress><receiverEmailAddress/>"
    )
    fake.documents["/Event/notification/mailing"] = (
        "<MailingNotificationList><MailingNotification><id>1</id><hostName>mail.example.org</hostName>"
        "<portNo>25</portNo><sslEnable>false</sslEnable><accountName>REDACTED</accountName>"
        f"<{folder}><senderEmailAddress>door@example.org</senderEmailAddress>{receivers}</{folder}>"
        "</MailingNotification></MailingNotificationList>"
    )
    (found,) = await Network(link).mail()
    assert (found.server, found.port, found.sender) == ("mail.example.org", 25, "door@example.org")
    assert found.recipients == ("a@example.org",)


async def test_the_protocols(fake: FakeIsapiDevice, link: IsapiLink) -> None:
    """The document may hold one, without a list."""
    fake.documents["/Security/adminAccess"] = (
        "<AdminAccessProtocol><id>1</id><enabled>true</enabled><protocol>HTTP</protocol>"
        "<portNo>80</portNo></AdminAccessProtocol>"
    )
    (found,) = await System(link).protocols()
    assert (found.name, found.port) == ("http", 80)


# ------------------------------------------------------------------ all of it, through connect()


async def test_a_camera_of_before_isapi_from_the_first_level(
    fake: FakeIsapiDevice, serve: Callable[[FakeIsapiDevice], Awaitable[TestServer]]
) -> None:
    """``hik`` gives its picture, its presets, its outputs and its tampering as on any other camera."""
    fake.documents |= {
        "/Streaming/channels": _list(_stream("1"), _stream("2")),
        "/PTZCtrl/channels/1/presets": (
            "<PTZPresetList><PTZPreset><id>1</id><presetName>Gate</presetName></PTZPreset></PTZPresetList>"
        ),
        f"{VIDEO}/shelterAlarm": "<ShelterAlarm><id>1</id><enabled>false</enabled></ShelterAlarm>",
        "/IO/outputs": "<IOOutputPortList><IOOutputPort><id>1</id></IOOutputPort></IOOutputPortList>",
    }
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.camera is not None
        assert [stream.id for stream in hik.camera.streams] == [StreamId(1, 1), StreamId(1, 2)]
        assert (await hik.camera.snapshot()).startswith(b"\xff\xd8")
        assert (await hik.camera.stream_url()).endswith(":10554/Streaming/Channels/1")
        assert [preset.name for preset in await hik.camera.presets()] == ["Gate"]
        (output,) = hik.ports
        await hik.set_output(output, on=True)
        await hik.camera.switch(Detection.TAMPER, on=True)
        await hik.reboot()
    assert _written(fake) == ["/IO/outputs/1/trigger", f"{VIDEO}/shelterAlarm", "/System/reboot"]
