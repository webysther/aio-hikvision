# Copyright (c) 2026 yannik2480, MIT License
"""Multipart splitting, frame parsing, heartbeat and backlog handling."""

import asyncio
import json
from datetime import UTC, datetime, timedelta, timezone

import aiohttp
import pytest
from aiohttp.test_utils import TestServer

from aiohikvision.isapi.wire.feed import (
    AlarmFeed,
    MultipartSplitter,
    boundary_of,
    frame_from_part,
)
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.parsers.vocabulary import Kind, canonical
from tests.fakes.isapi import FakeIsapiDevice, event_xml, xml_part


def _now_iso(offset_s: float = 0) -> str:
    return (datetime.now(UTC) + timedelta(seconds=offset_s)).isoformat()


def test_splitter_handles_arbitrary_chunking() -> None:
    stream = b"".join(
        [
            xml_part(event_xml("VMD")),
            xml_part(
                event_xml(
                    "videoloss",
                    "inactive",
                    channel=None,
                    namespace="http://www.isapi.org/ver20/XMLSchema",
                )
            ),
            b"--boundary\r\nContent-Type: image/jpeg\r\nContent-Length: 4\r\n\r\n\xff\xd8\xff\xd9\r\n",
        ]
    )
    for size in (1, 7, 64, len(stream)):
        splitter = MultipartSplitter("boundary")
        parts = [p for i in range(0, len(stream), size) for p in splitter.push(stream[i : i + size])]
        assert [p.content_type for p in parts] == [
            "application/xml",
            "application/xml",
            "image/jpeg",
        ]
        assert parts[2].body == b"\xff\xd8\xff\xd9"


@pytest.mark.parametrize(
    ("content_type", "boundary"),
    [
        ("multipart/mixed; boundary=boundary", "boundary"),
        ('multipart/mixed; boundary="boundary"', "boundary"),
        # A space after it, as a DS-2CD2132F-IS on V5.2.5 writes its header values (hikvision_next #159)
        ("multipart/mixed; boundary=boundary ; charset=UTF-8", "boundary"),
        ("multipart/mixed", None),
    ],
)
def test_the_boundary_a_content_type_names(content_type: str, boundary: str | None) -> None:
    assert boundary_of(content_type) == boundary


def test_splitter_without_content_length_uses_boundary() -> None:
    body = event_xml("fielddetection").encode()
    stream = b"--boundary\r\nContent-Type: application/xml\r\n\r\n" + body + b"\r\n--boundary\r\n"
    parts = list(MultipartSplitter("boundary").push(stream))
    assert len(parts) == 1
    assert parts[0].body.strip().endswith(b"</EventNotificationAlert>")


def test_frame_parsing_targets_regions_and_heartbeat() -> None:
    splitter = MultipartSplitter("boundary")
    smart = event_xml(
        "linedetection",
        extra="<DetectionRegionList><DetectionRegionEntry><regionID>2</regionID>"
        "<detectionTarget>human</detectionTarget></DetectionRegionEntry></DetectionRegionList>",
    )
    heartbeat = event_xml(
        "videoloss", "inactive", channel=None, namespace="http://www.isapi.org/ver20/XMLSchema"
    )
    frames = [frame_from_part(p) for p in splitter.push(xml_part(smart) + xml_part(heartbeat))]
    assert frames[0].raw_type == "linedetection"
    assert frames[0].targets == ("human",)
    assert frames[0].region_id == "2"
    assert frames[0].channel_id == "1"
    assert frames[1].heartbeat
    assert frames[1].channel_id is None


def test_json_frame() -> None:
    splitter = MultipartSplitter("boundary")
    body = '{"eventType":"regionEntrance","eventState":"active","channelID":3,"targetType":"vehicle","dateTime":"2026-10-21T10:00:00Z"}'
    (part,) = list(splitter.push(xml_part(body, "application/json")))
    frame = frame_from_part(part)
    assert frame.channel_id == "3"
    assert frame.targets == ("vehicle",)


def _read(document: str, content_type: str = "application/xml"):
    """What the feed makes of a notification, as a part of the stream."""
    (part,) = list(MultipartSplitter("boundary").push(xml_part(document, content_type)))
    return frame_from_part(part)


def _read_json(**notification: object):
    return _read(json.dumps(notification), "application/json")


def test_a_json_notification_that_keeps_its_fields_in_a_list() -> None:
    frame = _read_json(eventType="fielddetection", Rules=[{"name": "door"}, {"regionID": 4}])
    assert (frame.raw_type, frame.region_id) == ("fielddetection", "4")


def _untyped(minor: int, major: int = 5) -> str:
    """A door station's access controller event that says only its codes."""
    codes = f"<majorEventType>{major}</majorEventType><subEventType>{minor}</subEventType>"
    event = event_xml("", extra=f"<AccessControllerEvent>{codes}</AccessControllerEvent>")
    return event.replace("<eventType></eventType>\n", "")


@pytest.mark.parametrize("minor", [37, 38])
def test_a_call_button_that_names_no_event_is_a_doorbell(minor: int) -> None:
    frames = [
        _read(_untyped(minor)),
        _read_json(AccessControllerEvent={"majorEventType": 5, "subEventType": minor}),
        _read_json(AccessControllerEvent={"majorEventType": "5", "subEventType": str(minor)}),
    ]
    assert [frame.raw_type for frame in frames] == ["doorbell"] * 3
    assert {canonical(frame.raw_type) for frame in frames} == {Kind.DOORBELL}
    assert all(frame.is_active for frame in frames)


@pytest.mark.parametrize(("major", "minor"), [(5, 36), (5, 39), (1, 37), (3, 38)])
def test_other_codes_without_an_event_are_no_frame(major: int, minor: int) -> None:
    assert _read(_untyped(minor, major)) is None
    assert _read_json(majorEventType=major, subEventType=minor) is None


def test_half_a_code_is_no_doorbell() -> None:
    assert _read(_untyped(37).replace("<majorEventType>5</majorEventType>", "")) is None
    assert _read_json(majorEventType=5) is None
    assert _read_json(majorEventType="five", subEventType=37) is None


def test_an_event_that_has_a_type_keeps_it_whatever_its_codes() -> None:
    typed = _untyped(37).replace("<eventState>", "<eventType>AccessControllerEvent</eventType><eventState>")
    assert _read(typed).raw_type == "AccessControllerEvent"
    named = _read_json(eventType="AccessControllerEvent", majorEventType=5, subEventType=38)
    assert named.raw_type == "AccessControllerEvent"


def _going_on(*events: str, alert: str = "duration") -> str:
    """An XML alert that these events go on."""
    durations = "".join(f"<Duration><relationEvent>{event}</relationEvent></Duration>" for event in events)
    return event_xml(alert, extra=f"<DurationList>{durations}</DurationList>")


@pytest.mark.parametrize("alert", ["duration", "Duration", "DURATION"])
def test_an_alert_that_an_event_goes_on_is_that_event(alert: str) -> None:
    frame = _read(_going_on("linedetection", "fielddetection", alert=alert))
    assert (frame.raw_type, frame.extra["via"]) == ("linedetection", alert)
    assert canonical(frame.raw_type) is Kind.LINE_CROSSING
    assert (frame.channel_id, frame.extra["active_count"]) == ("1", 1)


@pytest.mark.parametrize(
    "durations",
    [
        {"relationEvent": "regionEntrance"},
        [{"relationEvent": "regionEntrance"}, {"relationEvent": "VMD"}],
        [{"relationEvent": ""}, {}, {"relationEvent": " regionEntrance "}],
    ],
)
def test_a_json_alert_that_an_event_goes_on(durations: object) -> None:
    frame = _read_json(eventType=" Duration ", channelID=2, DurationList={"Duration": durations})
    assert (frame.raw_type, frame.channel_id) == ("regionEntrance", "2")
    assert frame.extra == {"via": " Duration "}


def test_an_alert_that_does_not_say_what_goes_on_stays_as_it_came() -> None:
    frames = [
        _read(event_xml("duration")),
        _read(_going_on("")),
        _read_json(eventType="duration"),
        _read_json(eventType="duration", DurationList={"Duration": []}),
        _read_json(eventType="duration", DurationList={"Duration": {"relationEvent": " "}}),
    ]
    assert [frame.raw_type for frame in frames] == ["duration"] * len(frames)
    assert not any("via" in frame.extra for frame in frames)


def test_only_a_duration_alert_takes_the_type_of_a_related_event() -> None:
    related = {"Duration": {"relationEvent": "VMD"}}
    frames = [
        _read(_going_on("VMD", alert="fielddetection")),
        _read_json(eventType="fielddetection", DurationList=related),
    ]
    assert [frame.raw_type for frame in frames] == ["fielddetection"] * 2
    assert not any("via" in frame.extra for frame in frames)


async def test_feed_delivers_live_events_and_drops_backlog() -> None:
    device = FakeIsapiDevice(profile="camera_g2")
    device.stream_parts = [
        xml_part(event_xml("videoloss", "inactive", channel="1", when=_now_iso())),
        xml_part(event_xml("VMD", when=_now_iso(-3600))),  # replayed backlog
        xml_part(event_xml("VMD", when=_now_iso())),
        xml_part(event_xml("fielddetection", when=_now_iso())),
    ]
    device.stream_hold = 0.2
    server = TestServer(device.app())
    await server.start_server()
    received = []
    states = []
    async with aiohttp.ClientSession() as session:
        link = IsapiLink(session, Endpoint(server.host, server.port), device.username, device.password)
        feed = AlarmFeed(link, received.append, lambda c, f: states.append(c))
        feed.start(lambda coro, name: asyncio.get_running_loop().create_task(coro, name=name))
        for _ in range(50):
            if len(received) >= 2:
                break
            await asyncio.sleep(0.02)
        await feed.stop()
    await server.close()
    assert [f.raw_type for f in received] == ["VMD", "fielddetection"]
    assert feed.stats.heartbeats == 1
    assert feed.stats.backlog_dropped == 1
    assert states[0] is True
    assert states[-1] is False


@pytest.mark.parametrize(
    ("when", "offset"),
    [
        # An LTN8716T-HT recorder writes the hour of its offset with one digit (pyHik #3)
        ("2017-03-21T11:51:39-6:00", timedelta(hours=-6)),
        ("2017-03-21T11:51:39+5:30", timedelta(hours=5, minutes=30)),
        ("2017-03-21T11:51:39-06:00", timedelta(hours=-6)),
    ],
)
def test_the_device_clock_of_an_offset_whose_hour_has_one_digit(when: str, offset: timedelta) -> None:
    frame = _read(event_xml("VMD", when=when))
    assert frame.device_time == datetime(2017, 3, 21, 11, 51, 39, tzinfo=timezone(offset))


@pytest.mark.parametrize(("description", "heartbeat"), [("Heartbeat", True), ("Motion alarm", False)])
def test_the_heartbeat_of_a_video_doorbell(description: str, *, heartbeat: bool) -> None:
    """A DS-KB6003-WIP (V1.4.62) says it is there with an inactive event of type ``other`` (pyHik #16)."""
    document = (
        '<EventNotificationAlert version="1.0" xmlns="urn:psialliance-org">'
        "<ipAddress>192.0.2.10</ipAddress><dateTime>2018-01-31T07:21:21-05:00</dateTime>"
        f"<eventType>other</eventType><eventDescription>{description}</eventDescription>"
        "<eventState>inactive</eventState></EventNotificationAlert>"
    )
    assert _read(document).heartbeat is heartbeat
