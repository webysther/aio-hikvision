# Copyright (c) 2026 yannik2480, MIT License
"""Event stream edge cases: pictures, oversized parts, odd framing, reconnects and stops."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta

import aiohttp
import pytest
from aiohttp.test_utils import TestServer

from aiohikvision.isapi.wire import faults, feed
from aiohikvision.isapi.wire.feed import (
    AlarmFeed,
    MultipartSplitter,
    frame_from_json,
    frame_from_part,
    frame_from_xml,
)
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.models.events import EventSource
from aiohikvision.models.thermal import ThermalAlertType
from aiohikvision.parsers.plates import parse_plate_alert
from aiohikvision.parsers.thermal import parse_alert
from aiohikvision.services.events import source_of
from tests.fakes.isapi import FakeIsapiDevice, event_xml, xml_part


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def test_oversized_part_is_skipped_and_stream_continues(monkeypatch) -> None:
    small = xml_part(event_xml("VMD"))
    monkeypatch.setattr(feed, "MAX_PART_BYTES", len(small) + 16)
    size = 4 * len(small)
    head = b"--boundary\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n" % size
    big = head + b"x" * size
    splitter = MultipartSplitter("boundary")
    parts = list(splitter.push(big[:100])) + list(splitter.push(big[100:] + b"\r\n" + small))
    assert parts[0].body == b""
    assert frame_from_part(parts[-1]).raw_type == "VMD"


def test_headers_without_leading_boundary_and_bare_newlines() -> None:
    body = event_xml("tamperdetection").encode()
    raw = b"Content-Type: application/xml\nContent-Length: %d\n\n" % len(body) + body
    (part,) = list(MultipartSplitter("boundary").push(raw))
    assert frame_from_part(part).raw_type == "tamperdetection"


def test_unparsable_and_empty_parts_are_ignored() -> None:
    splitter = MultipartSplitter("boundary")
    parts = list(splitter.push(xml_part("<broken><") + xml_part("   ") + xml_part("{bad json")))
    assert [frame_from_part(p) for p in parts] == [None, None, None]


def test_json_event_with_targets_and_port() -> None:
    payload = {
        "eventType": "linedetection",
        "eventState": "active",
        "dateTime": _now(),
        "inner": {"channelID": 3, "targetType": "human,vehicle", "inputIOPortID": 2},
    }
    (part,) = list(MultipartSplitter("boundary").push(xml_part(json.dumps(payload), "application/json")))
    frame = frame_from_part(part)
    assert frame.channel_id == "3"
    assert frame.port_id == "2"
    assert frame.targets == ("human", "vehicle")


def _access_event_json(major: int, minor: int) -> dict:
    """An access controller event as a DS-KD8003 posts it (anonymised)."""
    return {
        "channelID": 1,
        "ipAddress": "198.51.100.92",
        "portNo": 80,
        "protocol": "HTTP",
        "dateTime": _now(),
        "activePostCount": 1,
        "eventType": "AccessControllerEvent",
        "eventState": "active",
        "eventDescription": "Access Controller Event",
        "AccessControllerEvent": {
            "deviceName": "REDACTED",
            "majorEventType": major,
            "subEventType": minor,
            "serialNo": 1,
            "currentEvent": True,
        },
    }


def test_a_door_stations_motion_comes_as_an_access_event() -> None:
    payload = json.dumps(_access_event_json(1, 3))
    (part,) = list(MultipartSplitter("boundary").push(xml_part(payload, "application/json")))
    frame = frame_from_part(part)
    assert frame.raw_type == "VMD"
    assert source_of(frame) == EventSource("vmd", 1)


def test_other_access_events_keep_their_type() -> None:
    payload = json.dumps(_access_event_json(3, 120))
    (part,) = list(MultipartSplitter("boundary").push(xml_part(payload, "application/json")))
    assert frame_from_part(part).raw_type == "AccessControllerEvent"


def test_a_door_stations_motion_in_xml() -> None:
    access = (
        "<AccessControllerEvent><majorEventType>{}</majorEventType>"
        "<subEventType>{}</subEventType></AccessControllerEvent>\n"
    )
    motion = parse(event_xml("AccessControllerEvent", extra=access.format(1, 3)))
    other = parse(event_xml("AccessControllerEvent", extra=access.format(1, 4)))
    assert frame_from_xml(motion).raw_type == "VMD"
    assert frame_from_xml(other).raw_type == "AccessControllerEvent"
    assert frame_from_xml(parse(event_xml("VMD"))).raw_type == "VMD"


@pytest.fixture
async def run_feed():
    started: list = []

    async def make(device: FakeIsapiDevice, password: str | None = None):
        server = TestServer(device.app())
        await server.start_server()
        session = aiohttp.ClientSession()
        link = IsapiLink(
            session,
            Endpoint(server.host, server.port),
            device.username,
            password or device.password,
        )
        frames, states = [], []
        alarm = AlarmFeed(link, frames.append, lambda up, fault: states.append((up, fault)))
        alarm.start(lambda coro, name: asyncio.get_running_loop().create_task(coro, name=name))
        started.append((alarm, session, server))
        return alarm, frames, states

    yield make
    for alarm, session, server in started:
        await alarm.stop()
        await session.close()
        await server.close()


async def _until(condition, seconds: float = 3.0) -> None:
    for _ in range(int(seconds / 0.02)):
        if condition():
            return
        await asyncio.sleep(0.02)
    raise AssertionError("condition not reached")


async def test_picture_is_attached_to_preceding_event(run_feed) -> None:
    jpeg = b"\xff\xd8picture\xff\xd9"
    picture = (
        b"--boundary\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n" % len(jpeg) + jpeg + b"\r\n"
    )
    device = FakeIsapiDevice(
        stream_parts=[xml_part(event_xml("linedetection", when=_now())), picture], stream_hold=1
    )
    alarm, frames, _ = await run_feed(device)
    await _until(lambda: frames)
    assert frames[0].picture == jpeg
    assert alarm.stats.pictures == 1


async def test_stream_end_reconnects_after_backoff(run_feed, monkeypatch) -> None:
    monkeypatch.setattr(feed, "BACKOFF_FIRST", 0.05)
    device = FakeIsapiDevice(stream_parts=[xml_part(event_xml("VMD", when=_now()))])
    alarm, frames, states = await run_feed(device)
    await _until(lambda: alarm.stats.connects >= 2)
    assert states == [(True, None)]  # a stream that worked: no drop while it is opened again
    assert alarm.connected
    assert frames


async def test_a_stream_that_ends_and_does_not_open_again(run_feed, monkeypatch) -> None:
    """The failed reconnect is the drop."""
    monkeypatch.setattr(feed, "BACKOFF_FIRST", 0.05)
    device = FakeIsapiDevice(stream_parts=[xml_part(event_xml("VMD", when=_now()))])
    alarm, _, states = await run_feed(device)
    await _until(lambda: states)
    device.overrides[feed.STREAM_PATH] = (500, "")
    await _until(lambda: len(states) >= 2)
    assert states[0] == (True, None)
    assert states[1][0] is False
    assert states[1][1] is not None
    assert not alarm.connected


async def test_quiet_stream_reconnects_without_dropping(run_feed, monkeypatch) -> None:
    # Door stations send no heartbeats: a quiet stream is reopened at once, not reported down.
    monkeypatch.setattr(feed, "SILENCE_LIMIT", 0.1)
    monkeypatch.setattr(feed, "BACKOFF_FIRST", 30.0)
    device = FakeIsapiDevice(stream_parts=[xml_part(event_xml("VMD", when=_now()))], stream_hold=0.5)
    alarm, _, states = await run_feed(device)
    await _until(lambda: alarm.stats.connects >= 2)
    assert states == [(True, None)]
    assert alarm.connected


async def test_wrong_password_stops_feed_for_good(run_feed, monkeypatch) -> None:
    monkeypatch.setattr(feed, "BACKOFF_FIRST", 0.01)
    device = FakeIsapiDevice()
    alarm, _, states = await run_feed(device, password="wrong")
    await _until(lambda: states)
    await asyncio.sleep(0.2)
    assert isinstance(states[-1][1], faults.BadCredentials)
    assert device.failed_logins == 1
    assert alarm.stats.connects == 0


async def test_failing_handler_does_not_end_stream(run_feed) -> None:
    device = FakeIsapiDevice(
        stream_parts=[
            xml_part(event_xml("VMD", when=_now())),
            xml_part(event_xml("linedetection", when=_now())),
        ],
        stream_hold=1,
    )
    seen: list[str] = []

    def handler(frame) -> None:
        seen.append(frame.raw_type)
        if frame.raw_type == "VMD":
            raise RuntimeError("handler bug")

    alarm, _, _ = await run_feed(device)
    alarm._on_frame = handler
    await _until(lambda: len(seen) >= 2)
    assert seen[:2] == ["VMD", "linedetection"]


FEED_LOGGER = "aiohikvision.isapi.wire.feed"


async def test_stream_logs_connect_delivery_and_close(run_feed, monkeypatch, caplog) -> None:
    # A door station that closes the stream after an event: each step shows in the debug log.
    monkeypatch.setattr(feed, "BACKOFF_FIRST", 30.0)
    caplog.set_level("DEBUG", logger=FEED_LOGGER)
    device = FakeIsapiDevice(stream_parts=[xml_part(event_xml("tamperdetection", when=_now()))])
    _, frames, _ = await run_feed(device)
    await _until(lambda: "closed by the device" in caplog.text)
    assert "connected (multipart/mixed; boundary=boundary, multipart boundary)" in caplog.text
    assert "delivered tamperdetection (active, channel 1" in caplog.text
    assert "closed by the device after 1 frame(s)" in caplog.text
    assert frames[0].raw_type == "tamperdetection"


async def test_failing_stream_logs_why_and_when_it_retries(run_feed, monkeypatch, caplog) -> None:
    # Without a log line, a stream refused on every try looks like one that never connected.
    monkeypatch.setattr(feed, "BACKOFF_FIRST", 30.0)
    caplog.set_level("DEBUG", logger=FEED_LOGGER)
    device = FakeIsapiDevice()
    device.overrides[feed.STREAM_PATH] = (
        403,
        "<ResponseStatus><statusCode>4</statusCode>"
        "<subStatusCode>notSupport</subStatusCode></ResponseStatus>",
    )
    alarm, frames, states = await run_feed(device)
    await _until(lambda: "failed: Unsupported" in caplog.text)
    assert "retrying in 30 s" in caplog.text
    assert alarm.stats.connects == 0
    assert alarm.stats.last_error == "Unsupported"
    assert frames == []
    # Down, but not reported as an authentication fault (that would ask for new credentials).
    assert states
    assert not any(up for up, _ in states)
    assert not any(isinstance(fault, faults.BadCredentials) for _, fault in states)


async def test_backlog_drop_logs_device_clock_offset(run_feed, monkeypatch, caplog) -> None:
    # Door stations send no heartbeats, so the clock offset stays 0: an event stamped by a device
    # clock behind Home Assistant is taken for a backlog replay. The log says so.
    monkeypatch.setattr(feed, "BACKOFF_FIRST", 30.0)
    caplog.set_level("DEBUG", logger=FEED_LOGGER)
    stamp = (datetime.now(UTC) - timedelta(hours=1)).isoformat(timespec="seconds")
    device = FakeIsapiDevice(stream_parts=[xml_part(event_xml("VMD", when=stamp))])
    alarm, frames, _ = await run_feed(device)
    await _until(lambda: alarm.stats.backlog_dropped == 1)
    assert frames == []
    assert "dropped VMD stamped" in caplog.text
    assert "(clock offset 0 s)" in caplog.text


async def test_door_station_clock_behind_still_delivers_live_events(run_feed, monkeypatch) -> None:
    # No heartbeats and a device clock an hour behind: the replay right after connecting is
    # dropped, a later event is live, teaches the offset, and the next ones pass as well.
    monkeypatch.setattr(feed, "BACKOFF_FIRST", 30.0)
    monkeypatch.setattr(feed, "REPLAY_WINDOW", 0.2)

    def behind(seconds: float = 0.0):
        return lambda: xml_part(
            event_xml(
                "tamperdetection",
                when=(datetime.now(UTC) - timedelta(hours=1, seconds=seconds)).isoformat(timespec="seconds"),
            )
        )

    device = FakeIsapiDevice(stream_parts=[behind(), behind(), behind()])
    device.stream_gap = 0.4
    alarm, frames, _ = await run_feed(device)
    await _until(lambda: len(frames) == 2)
    assert alarm.stats.backlog_dropped == 1
    assert alarm.clock_offset_source == "event"
    assert -3605 < alarm.clock_offset.total_seconds() < -3595


async def test_heartbeat_devices_keep_dropping_old_events_late_in_a_connection(run_feed, monkeypatch) -> None:
    # With a heartbeat the offset is known: a late old event is still a stale replay.
    monkeypatch.setattr(feed, "BACKOFF_FIRST", 30.0)
    monkeypatch.setattr(feed, "REPLAY_WINDOW", 0.2)
    old = (datetime.now(UTC) - timedelta(hours=1)).isoformat(timespec="seconds")
    device = FakeIsapiDevice(
        stream_parts=[
            lambda: xml_part(event_xml("videoloss", "inactive", channel="1", when=_now())),
            xml_part(event_xml("VMD", when=old)),
            lambda: xml_part(event_xml("VMD", when=_now())),
        ]
    )
    device.stream_gap = 0.3
    alarm, frames, _ = await run_feed(device)
    await _until(lambda: len(frames) == 1)
    await _until(lambda: alarm.stats.backlog_dropped == 1)
    assert alarm.clock_offset_source == "heartbeat"


BARE_BODY = '<?xml version="1.0" encoding="UTF-8"?>'


async def test_bare_200_without_multipart_gives_up_after_three_closes(run_feed, monkeypatch, caplog) -> None:
    # Door stations answer 200 with only an XML declaration and close at once (hikvision_bridge #84).
    monkeypatch.setattr(feed, "BACKOFF_FIRST", 0.01)
    monkeypatch.setattr(feed, "UNSUPPORTED_RETRY", 60.0)
    device = FakeIsapiDevice(overrides={feed.STREAM_PATH: (200, BARE_BODY)})
    alarm, frames, states = await run_feed(device)
    await _until(lambda: bool(states) and isinstance(states[-1][1], faults.Unsupported))
    connects = alarm.stats.connects
    await asyncio.sleep(0.2)
    # Three quick connections, then the long retry: no reconnects in a tight loop.
    assert connects == alarm.stats.connects == feed.BARE_LIMIT
    assert alarm.stats.last_error == feed.NO_STREAM
    assert alarm.behaviour is feed.StreamBehaviour.NO_STREAM
    assert not alarm.connected
    assert not frames
    assert "answers the event stream request without events" in caplog.text


async def test_unsupported_stream_is_retried_and_warned_about_once(run_feed, monkeypatch, caplog) -> None:
    monkeypatch.setattr(feed, "BACKOFF_FIRST", 0.01)
    monkeypatch.setattr(feed, "UNSUPPORTED_RETRY", 0.05)
    device = FakeIsapiDevice(overrides={feed.STREAM_PATH: (200, BARE_BODY)})
    alarm, _, states = await run_feed(device)
    await _until(lambda: alarm.stats.connects >= feed.BARE_LIMIT + 2)
    await _until(lambda: isinstance(states[-1][1], faults.Unsupported))
    assert caplog.text.count("answers the event stream request without events") == 1


async def test_stream_that_comes_back_after_being_unsupported(run_feed, monkeypatch) -> None:
    # A firmware update may bring the stream: the slow retry finds it.
    monkeypatch.setattr(feed, "BACKOFF_FIRST", 0.01)
    monkeypatch.setattr(feed, "UNSUPPORTED_RETRY", 0.1)
    device = FakeIsapiDevice(
        overrides={feed.STREAM_PATH: (200, BARE_BODY)},
        stream_parts=[xml_part(event_xml("VMD", when=_now()))],
        stream_hold=1,
    )
    alarm, frames, states = await run_feed(device)
    await _until(lambda: bool(states) and isinstance(states[-1][1], faults.Unsupported))
    del device.overrides[feed.STREAM_PATH]
    await _until(lambda: frames)
    assert alarm.connected
    assert states[-1] == (True, None)
    assert alarm.behaviour is feed.StreamBehaviour.NO_STREAM  # until this connection ends


async def test_quick_closes_back_off_instead_of_retrying_at_the_first_delay(run_feed, monkeypatch) -> None:
    # A multipart stream that closes at once with nothing in it is not "working": the backoff
    # keeps growing (0.2 s, 0.4 s, ...) rather than reconnecting every 0.2 s.
    monkeypatch.setattr(feed, "BACKOFF_FIRST", 0.2)
    device = FakeIsapiDevice()
    alarm, frames, _ = await run_feed(device)
    await _until(lambda: alarm.stats.connects >= 1)
    await asyncio.sleep(0.5)
    assert 1 <= alarm.stats.connects <= 2
    assert alarm.stats.last_error == feed.QUICK_CLOSE_ERROR
    assert alarm.behaviour is feed.StreamBehaviour.QUICK_CLOSE
    assert not frames


async def test_stream_with_events_still_delivers(run_feed) -> None:
    device = FakeIsapiDevice(stream_parts=[xml_part(event_xml("VMD", when=_now()))], stream_hold=1)
    alarm, frames, _ = await run_feed(device)
    await _until(lambda: frames)
    assert frames[0].raw_type == "VMD"
    assert alarm.stats.last_error is None


def test_the_whole_document_of_an_event_is_kept_for_its_parser() -> None:
    """What the fields of a frame leave out is read from its document, which its repr never shows."""
    plate = "REDACTED-PLATE"
    node = parse(
        "<EventNotificationAlert><eventType>ANPR</eventType><channelID>1</channelID>"
        f"<ANPR><licensePlate>{plate}</licensePlate><line>2</line></ANPR></EventNotificationAlert>"
    )
    frame = frame_from_xml(node)
    assert frame is not None
    alert = parse_plate_alert(frame.document)
    assert alert is not None
    assert (alert.plate, alert.lane) == (plate, 2)
    assert "document" not in repr(frame)
    fault = frame_from_json({"eventType": "thermalCalibrationFileException", "channelID": 1})
    assert fault is not None
    assert parse_plate_alert(fault.document) is None
    thermal = parse_alert(fault.document)
    assert thermal is not None
    assert thermal.type is ThermalAlertType.CALIBRATION_FAULT
