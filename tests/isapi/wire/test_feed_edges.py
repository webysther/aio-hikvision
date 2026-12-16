# Copyright (c) 2026 yannik2480, MIT License
"""Event stream at its edges: events without a type or a time, stray parts, odd handlers."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime
from typing import TYPE_CHECKING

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
    stream_missing,
)
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import parse
from tests.fakes.isapi import FakeIsapiDevice, anpr_xml, event_xml, picture_part, xml_part

if TYPE_CHECKING:
    from aiohikvision.errors import HikvisionError

FEED_LOGGER = "aiohikvision.isapi.wire.feed"


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _alert(body: str) -> str:
    return f'<EventNotificationAlert version="2.0">{body}</EventNotificationAlert>'


# ------------------------------------------------------------------ splitting


def test_garbage_that_outgrows_a_part_is_dropped(monkeypatch) -> None:
    event = xml_part(event_xml("VMD"))
    monkeypatch.setattr(feed, "MAX_PART_BYTES", len(event) + 16)
    splitter = MultipartSplitter("boundary")
    assert list(splitter.push(b"noise without any header " * len(event))) == []
    (part,) = list(splitter.push(event))
    assert frame_from_part(part).raw_type == "VMD"


def test_header_lines_without_a_value_are_skipped() -> None:
    body = event_xml("VMD").encode()
    raw = (
        b"--boundary\r\nContent-Type: application/xml\r\nnoise\r\nContent-Length: %d\r\n\r\n" % len(body)
        + body
    )
    (part,) = list(MultipartSplitter("boundary").push(raw))
    assert part.headers == {"content-type": "application/xml", "content-length": str(len(body))}


# ------------------------------------------------------------------- reading


def test_xml_door_call_without_an_event_type() -> None:
    # A door station's call (major 5, minor 37 or 38) may name no event type
    call = _alert("<majorEventType>5</majorEventType><subEventType>37</subEventType>")
    assert frame_from_xml(parse(call)).raw_type == "doorbell"
    other = _alert("<majorEventType>5</majorEventType><subEventType>1</subEventType>")
    assert frame_from_xml(parse(other)) is None
    assert frame_from_xml(parse(_alert("<eventState>active</eventState>"))) is None


def test_json_door_call_without_an_event_type() -> None:
    assert frame_from_json({"majorEventType": "5", "subEventType": 38}).raw_type == "doorbell"
    assert frame_from_json({"majorEventType": 5, "subEventType": 2}) is None
    assert frame_from_json({"eventState": "active"}) is None
    assert frame_from_json([{"eventType": "VMD"}]) is None


def test_unreadable_time_and_empty_targets() -> None:
    frame = frame_from_xml(
        parse(
            _alert(
                "<eventType>linedetection</eventType><dateTime>yesterday</dateTime>"
                "<detectionTarget></detectionTarget><targetType>human</targetType>"
            )
        )
    )
    assert frame.device_time is None
    assert frame.targets == ("human",)


def test_plate_without_a_list() -> None:
    frame = frame_from_xml(
        parse(_alert("<eventType>ANPR</eventType><ANPR><licensePlate>B AB 1</licensePlate></ANPR>"))
    )
    assert frame.plate.number == "B AB 1"
    assert frame.plate.list_name is None
    assert frame.plate.vehicle_color is None


# ------------------------------------------------------------------- probing


async def test_probe_with_a_refused_account_raises(serve) -> None:
    device = FakeIsapiDevice()
    server = await serve(device)
    async with aiohttp.ClientSession() as session:
        link = IsapiLink(session, Endpoint(server.host, server.port), device.username, "wrong")
        with pytest.raises(faults.BadCredentials):
            await stream_missing(link)


# ------------------------------------------------------------------- running


@pytest.fixture
async def feeds():
    """Feeds on a fake device; stopped, with their sessions and servers, after the test."""
    started: list = []

    async def make(device: FakeIsapiDevice, on_state=None):
        server = TestServer(device.app())
        await server.start_server()
        session = aiohttp.ClientSession()
        link = IsapiLink(session, Endpoint(server.host, server.port), device.username, device.password)
        frames, states = [], []
        alarm = AlarmFeed(link, frames.append, on_state or (lambda up, fault: states.append((up, fault))))
        alarm.start(lambda coro, name: asyncio.get_running_loop().create_task(coro, name=name))
        started.append((alarm, session, server))
        return alarm, frames, states

    yield make
    for alarm, session, server in started:
        await alarm.stop()
        await session.close()
        await server.close()


async def _until(condition, seconds: float = 3.0) -> None:
    async with asyncio.timeout(seconds):
        while not condition():  # noqa: ASYNC110 - the feed has no event of its own to wait on
            await asyncio.sleep(0.01)


async def test_stop_before_start_reports_nothing() -> None:
    states: list = []
    async with aiohttp.ClientSession() as session:
        link = IsapiLink(session, Endpoint("192.0.2.10", 80), "u", "p")
        alarm = AlarmFeed(link, lambda frame: None, lambda up, fault: states.append((up, fault)))
        await alarm.stop()
    assert states == []
    assert not alarm.connected


async def test_state_handler_may_be_a_coroutine(feeds, monkeypatch) -> None:
    monkeypatch.setattr(feed, "BACKOFF_FIRST", 30.0)
    states: list = []

    async def on_state(up: bool, fault: HikvisionError | None) -> None:
        await asyncio.sleep(0)
        states.append((up, fault))

    device = FakeIsapiDevice(stream_parts=[xml_part(event_xml("VMD", when=_now()))], stream_hold=1)
    await feeds(device, on_state)
    await _until(lambda: states)
    assert states[0] == (True, None)


async def test_unexpected_failure_is_logged_and_retried(feeds, monkeypatch, caplog) -> None:
    monkeypatch.setattr(feed, "BACKOFF_FIRST", 30.0)

    def broken(part):
        raise RuntimeError("parser bug")

    monkeypatch.setattr(feed, "frame_from_part", broken)
    device = FakeIsapiDevice(stream_parts=[xml_part(event_xml("VMD", when=_now()))], stream_hold=1)
    alarm, frames, states = await feeds(device)
    await _until(lambda: alarm.stats.last_error == "RuntimeError")
    assert "failed unexpectedly" in caplog.text
    assert states[-1] == (False, None)
    assert frames == []


async def test_event_whose_pictures_never_come_is_delivered_at_close(feeds, monkeypatch) -> None:
    monkeypatch.setattr(feed, "BACKOFF_FIRST", 30.0)
    device = FakeIsapiDevice(stream_parts=[xml_part(anpr_xml(when=_now()))])
    alarm, frames, _ = await feeds(device)
    await _until(lambda: frames)
    assert frames[0].raw_type == "ANPR"
    assert frames[0].pictures_expected == 2
    assert frames[0].pictures_received == 0
    assert alarm.stats.connects == 1


async def test_stray_parts_and_unstamped_events(feeds, monkeypatch) -> None:
    monkeypatch.setattr(feed, "BACKOFF_FIRST", 30.0)
    device = FakeIsapiDevice(
        stream_parts=[
            picture_part(b"\xff\xd8orphan\xff\xd9", "detectionPicture.jpg"),  # no event before it
            xml_part("<broken><"),
            xml_part(_alert("<eventType>videoloss</eventType><eventState>inactive</eventState>")),
            xml_part(_alert("<eventType>VMD</eventType><eventState>active</eventState>")),
        ],
        stream_hold=1,
    )
    alarm, frames, _ = await feeds(device)
    await _until(lambda: frames)
    assert [frame.raw_type for frame in frames] == ["VMD"]
    assert frames[0].device_time is None
    assert frames[0].picture is None
    assert alarm.stats.pictures == 1
    assert alarm.stats.heartbeats == 1
    assert alarm.clock_offset_source is None


async def test_json_part_of_another_kind(feeds, monkeypatch) -> None:
    # A JSON part that is no event object (a list) is skipped like an unparsable one
    monkeypatch.setattr(feed, "BACKOFF_FIRST", 30.0)
    device = FakeIsapiDevice(
        stream_parts=[
            xml_part(json.dumps([1, 2]), "application/json"),
            xml_part(event_xml("VMD", when=_now())),
        ],
        stream_hold=1,
    )
    _, frames, _ = await feeds(device)
    await _until(lambda: frames)
    assert [frame.raw_type for frame in frames] == ["VMD"]


async def test_a_feed_started_twice_runs_once(feeds) -> None:
    alarm, _, _ = await feeds(FakeIsapiDevice(stream_hold=1))
    running = alarm._task
    alarm.start(lambda coro, name: pytest.fail(f"a second task, {name}"))
    assert alarm._task is running
