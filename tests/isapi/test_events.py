"""The events of a device: its sources, their state, and the alert stream (levels 2 and 3)."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import re
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import pytest

import aiohikvision
from aiohikvision import (
    BehaviourPatch,
    EventMonitor,
    EventSource,
    EventState,
    Kind,
    Match,
    Rule,
    Trigger,
    TriggerSource,
)
from aiohikvision.behaviours import AlertStream
from aiohikvision.isapi.wire import faults
from aiohikvision.isapi.wire.feed import FeedFrame
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.parsers.events import parse_triggers, parse_triggers_cap
from aiohikvision.services.events import OFF_AFTER, EventStates, describe, off_after_of, source_of
from tests.fakes import FakeIsapiDevice
from tests.fakes.isapi import CGI_TRIGGERS, event_xml, xml_part

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from aiohttp.test_utils import TestServer

type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]

T0 = datetime(2026, 11, 27, 12, 0, tzinfo=UTC)
VMD = EventSource("vmd")
NOT_SUPPORTED = (
    "<ResponseStatus><statusCode>4</statusCode><subStatusCode>notSupport</subStatusCode></ResponseStatus>"
)
SERVER_ERROR = (
    "<ResponseStatus><statusCode>6</statusCode><subStatusCode>deviceError</subStatusCode></ResponseStatus>"
)
TRIGGERS_CAP = """<EventTriggerCapType xmlns="http://www.hikvision.com/ver20/XMLSchema">
<isSupportCenter>true</isSupportCenter>
<VMDTriggerCap><isSupportCenter>true</isSupportCenter></VMDTriggerCap>
<motionDetectionTriggerCap/>
<tamperDetectionTriggerCap/>
<illAccesTriggerCap/>
</EventTriggerCapType>"""


def _now(offset: float = 0) -> str:
    return (datetime.now(UTC) + timedelta(seconds=offset)).isoformat()


def _frame(state: str = "active", at: float = 0, **fields: object) -> FeedFrame:
    return FeedFrame(raw_type="VMD", state=state, received=T0 + timedelta(seconds=at), **fields)


# Level 1 → models: the parsers


def test_triggers_name_their_channel_and_how_they_notify() -> None:
    document = parse("""<EventTriggerList>
    <EventTrigger><id>VMD-2</id><eventType>VMD</eventType>
      <videoInputChannelID>34</videoInputChannelID><dynVideoInputChannelID>2</dynVideoInputChannelID>
      <EventTriggerNotificationList><EventTriggerNotification>
        <notificationMethod>center</notificationMethod></EventTriggerNotification>
      <EventTriggerNotification><notificationMethod>HTTP</notificationMethod></EventTriggerNotification>
      </EventTriggerNotificationList></EventTrigger>
    <EventTrigger><id>diskfull</id><eventType>diskfull</eventType><videoInputChannelID>0</videoInputChannelID>
      <EventTriggerNotificationList/></EventTrigger>
    <EventTrigger><id>empty</id><eventType/></EventTrigger>
    </EventTriggerList>""")
    assert parse_triggers(document) == (
        Trigger(EventSource("vmd", 2), frozenset({"center", "http"})),
        Trigger(EventSource("diskfull", 1), frozenset()),
    )
    assert parse_triggers(None) == ()


def test_a_trigger_that_names_no_channel_has_the_one_of_its_id() -> None:
    document = parse("""<EventTriggerList>
    <EventTrigger><id>VMD-2</id><eventType>VMD</eventType></EventTrigger>
    <EventTrigger><id>VMD-0</id><eventType>VMD</eventType></EventTrigger>
    <EventTrigger><id>tamper-1</id><eventType>tamperdetection</eventType></EventTrigger>
    <EventTrigger><eventType>diskfull</eventType></EventTrigger>
    </EventTriggerList>""")
    assert [trigger.source for trigger in parse_triggers(document)] == [
        EventSource("vmd", 2),
        EventSource("vmd", 1),
        EventSource("tamperdetection", 1),
        EventSource("diskfull", 1),
    ]


def test_triggers_cap_names_events_on_channel_one() -> None:
    assert parse_triggers_cap(parse(TRIGGERS_CAP)) == (
        EventSource("vmd"),
        EventSource("tamperdetection"),
        EventSource("illaccess"),
    )
    assert parse_triggers_cap(None) == ()


def test_where_a_frame_comes_from() -> None:
    assert source_of(_frame(channel_id="3")) == EventSource("vmd", 3)
    assert source_of(FeedFrame("IO", "active", port_id="2")) == EventSource("io", 2)
    assert source_of(_frame(channel_id="0")) == VMD
    assert source_of(FeedFrame("videoloss", "inactive")) is None  # a heartbeat
    assert str(EventSource("vmd", 2)) == "vmd 2"


def test_event_states_turn_on_off_and_expire() -> None:
    states = EventStates([VMD], timedelta(seconds=5))
    assert states[VMD] == EventState()
    assert states.next_expiry() is None
    assert states.apply(_frame(targets=("human",), extra={"active_count": 1})) == VMD
    assert states[VMD] == EventState(active=True, changed=T0, count=1, target="human")
    assert states.apply(_frame(at=2, extra={"active_count": 2})) is None  # still on, posted again
    assert states[VMD] == EventState(active=True, changed=T0, count=2, target="human")
    assert states.next_expiry() == T0 + timedelta(seconds=7)
    assert states.expire(T0 + timedelta(seconds=6)) == []
    assert states.expire(T0 + timedelta(seconds=7)) == [VMD]
    assert states[VMD] == EventState(active=False, changed=T0 + timedelta(seconds=7), count=2, target="human")
    assert states.apply(_frame(at=8)) == VMD
    assert states.apply(_frame("inactive", at=9)) == VMD  # a device that says when it ends
    assert states.next_expiry() is None
    assert states.apply(FeedFrame("videoloss", "inactive")) is None
    assert states[EventSource("io", 4)] == EventState()


def test_a_detection_without_a_target() -> None:
    """It does not keep the target of the detection before."""
    states = EventStates([VMD])
    states.apply(_frame(targets=("human",)))
    states.apply(_frame("inactive"))
    states.apply(_frame())
    assert states[VMD].active
    assert states[VMD].target is None


def test_each_event_may_turn_off_after_its_own_time() -> None:
    line = EventSource("linedetection", 2)
    by_event = {
        EventSource("vmd", 2): timedelta(seconds=1),
        "vmd": timedelta(seconds=2),
        "line_crossing": timedelta(seconds=3),
    }
    assert off_after_of(EventSource("vmd", 2), by_event) == timedelta(seconds=1)  # its own key
    assert off_after_of(VMD, by_event) == timedelta(seconds=2)  # its type
    assert off_after_of(line, by_event) == timedelta(seconds=3)  # its kind
    assert off_after_of(EventSource("io"), by_event) == OFF_AFTER  # the rest
    assert off_after_of(EventSource("io"), timedelta(seconds=9)) == timedelta(seconds=9)

    states = EventStates([VMD, line], by_event)
    assert states.off_after is by_event
    states.apply(_frame())
    states.apply(FeedFrame("linedetection", "active", channel_id="2", received=T0))
    assert states.next_expiry() == T0 + timedelta(seconds=2)
    assert states.expire(T0 + timedelta(seconds=2)) == [VMD]
    assert states.next_expiry() == T0 + timedelta(seconds=3)
    states.off_after = timedelta(seconds=10)  # changed while the line crossing is on
    assert states.delay(line) == timedelta(seconds=10)
    assert states.expire(T0 + timedelta(seconds=3)) == []
    assert states.expire(T0 + timedelta(seconds=10)) == [line]


def test_events_in_a_few_words() -> None:
    sources = [EventSource("vmd", n) for n in (3, 1, 2, 5)] + [EventSource("io"), EventSource("vmd", 2)]
    assert describe(sources) == "vmd 1-3,5, io 1"
    assert describe([]) == "none"


# Level 2: the events service


async def test_the_events_a_camera_notifies(serve: Serve) -> None:
    fake = FakeIsapiDevice("camera_g3")
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.events is not None
        assert hik.events.sources[:3] == (EventSource("io"), VMD, EventSource("tamperdetection"))
        assert len(hik.events.sources) == 14
        assert hik.events.events is hik.device.events


async def test_a_recorder_lists_the_events_of_each_channel_once(serve: Serve) -> None:
    fake = FakeIsapiDevice("nvr")
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.events is not None
        sources = hik.events.sources
        assert sources[:2] == (EventSource("vmd", 1), EventSource("vmd", 2))
        assert len(sources) == len(set(sources)) == 93
        assert EventSource("io", 1) not in sources  # its trigger notifies nobody


@pytest.mark.parametrize(
    ("status", "body", "expected"),
    [
        (500, SERVER_ERROR, (VMD, EventSource("tamperdetection"), EventSource("illaccess"))),
        (404, NOT_SUPPORTED, ()),
        (
            400,
            "<ResponseStatus><statusCode>4</statusCode><subStatusCode>badParameters</subStatusCode></ResponseStatus>",
            (),
        ),
    ],
)
async def test_a_device_that_fails_on_its_triggers(
    serve: Serve, status: int, body: str, expected: tuple[EventSource, ...]
) -> None:
    """A server error means events it cannot list: triggersCap says which; others mean none."""
    fake = FakeIsapiDevice("camera_g3")
    fake.overrides["/ISAPI/Event/triggers"] = (status, body)
    fake.overrides["/ISAPI/Event/triggersCap"] = (200, TRIGGERS_CAP)
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.events is not None
        assert hik.events.sources == expected


async def test_every_trigger_of_the_list(serve: Serve) -> None:
    """Also one that does not notify; None for a device that does not serve the list."""
    fake = FakeIsapiDevice("camera_g3")
    fake.overrides["/ISAPI/Event/triggers"] = (
        200,
        """<EventTriggerList><EventTrigger><id>IO-2</id><eventType>IO</eventType><inputIOPortID>2</inputIOPortID>
        <EventTriggerNotificationList/></EventTrigger></EventTriggerList>""",
    )
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.events is not None
        assert hik.events.sources == ()
        assert await hik.events.events.triggers() == (Trigger(EventSource("io", 2), frozenset()),)
        for status in (404, 403, 500):
            fake.overrides["/ISAPI/Event/triggers"] = (status, "")
            assert await hik.events.events.triggers() is None


async def test_a_rule_reads_triggers_cap_first(serve: Serve) -> None:
    fake = FakeIsapiDevice("camera_g3")
    fake.overrides["/ISAPI/Event/triggersCap"] = (200, TRIGGERS_CAP)
    server = await serve(fake)
    rule = Rule(Match(model="*"), BehaviourPatch(triggers=TriggerSource.TRIGGERS_CAP))
    async with aiohikvision.connect(
        "127.0.0.1", fake.username, fake.password, port=server.port, rules=[rule]
    ) as hik:
        assert hik.events is not None
        assert hik.events.sources[0] == VMD
        assert ("GET", "/ISAPI/Event/triggers") not in fake.requests


# Level 3: the monitor


async def test_events_turn_on_tell_their_subscribers_and_turn_off(serve: Serve) -> None:
    fake = FakeIsapiDevice("camera_g3")
    fake.stream_parts = [
        xml_part(event_xml("VMD", when=_now(), extra="<targetType>human</targetType>")),
        xml_part(event_xml("VMD", when=_now())),  # posted again: no change
    ]
    fake.stream_hold = 5
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.events is not None
        events = EventMonitor(hik.events.events, hik.events.sources, off_after=timedelta(milliseconds=200))
        changed = asyncio.Event()
        seen: list[tuple[bool, bool]] = []

        def on_change() -> None:
            seen.append((events.connected, events.state(VMD).active))
            changed.set()

        events.subscribe(on_change, VMD)
        stop = events.subscribe(on_change, EventSource("io"))
        stop()
        stop()  # twice is fine
        runner = asyncio.create_task(events.run())
        async with asyncio.timeout(30):
            while (True, False) not in seen[1:]:
                changed.clear()
                await changed.wait()
        assert seen[:2] == [(True, False), (True, True)]  # connected, then the motion
        assert events.state(VMD).target == "human"
        runner.cancel()
        with pytest.raises(asyncio.CancelledError):
            await runner
        assert seen[-1] == (False, False)
        assert not events.connected


async def test_the_monitor_turns_events_off_after_the_time_set_for_them(serve: Serve) -> None:
    fake = FakeIsapiDevice("camera_g3")
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        events = hik.events
        assert events is not None
        assert events.off_after == OFF_AFTER  # the default, as before
        events.off_after = {"motion": timedelta(minutes=10)}  # nothing on: no timer to move
        off = asyncio.Event()
        events.subscribe(lambda: off.set() if not events.state(VMD).active else None, VMD)
        events.push(xml_part(event_xml("VMD", when=_now())), "multipart/mixed; boundary=boundary")
        assert events.state(VMD).active
        events.off_after = {"motion": timedelta(milliseconds=50)}  # moves the timer of the motion on
        async with asyncio.timeout(30):
            await off.wait()


async def test_watch_runs_the_stream_and_yields_each_change(serve: Serve) -> None:
    fake = FakeIsapiDevice("camera_g3")
    fake.stream_parts = [
        xml_part(event_xml("VMD", when=_now())),
        xml_part(event_xml("VMD", "inactive", when=_now())),
    ]
    fake.stream_hold = 5
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.events is not None
        changes = []
        async with asyncio.timeout(30), contextlib.aclosing(hik.events.watch()) as watching:
            async for source, state in watching:
                changes.append((source, state.active))
                if len(changes) == 2:
                    break
        assert changes == [(VMD, True), (VMD, False)]
        assert not hik.events.connected


async def test_watch_listens_to_a_stream_already_running(serve: Serve) -> None:
    fake = FakeIsapiDevice("camera_g3")
    fake.stream_parts = [
        lambda: xml_part(event_xml("videoloss", "inactive", when=_now())),  # a heartbeat first
        lambda: xml_part(event_xml("VMD", when=_now())),
    ]
    fake.stream_gap = 0.3
    fake.stream_hold = 5
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        events = hik.events
        assert events is not None
        runner = asyncio.create_task(events.run())
        await asyncio.sleep(0.1)
        async with asyncio.timeout(30):
            source, state = await anext(aiter(events.watch()))
        assert (source, state.active) == (VMD, True)
        assert not runner.done()  # watch only listened
        runner.cancel()


async def test_a_posted_notification_is_taken_as_the_stream_s(serve: Serve) -> None:
    """What the device posts to a notification host: multipart or bare, pictures left out."""
    fake = FakeIsapiDevice("camera_g3")
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.events is not None
        events = EventMonitor(hik.events.events, hik.events.sources, off_after=timedelta(milliseconds=100))
        seen: list[bool] = []
        off = asyncio.Event()

        def on_change() -> None:
            seen.append(events.state(VMD).active)
            if not seen[-1]:
                off.set()

        events.subscribe(on_change, VMD)
        assert events.pushed is None
        assert events.push(b"", "application/xml") == 0  # nothing in it
        assert events.pushed is None
        with_length = xml_part(event_xml("VMD", when=_now()))  # parts that give their length
        assert events.push(with_length, "multipart/form-data; boundary=boundary") == 1
        assert seen == [True]
        assert events.pushed is not None
        async with asyncio.timeout(30):
            await off.wait()  # off by itself, as on the stream
        picture = b"--boundary\r\nContent-Type: image/jpeg\r\n\r\n\xff\xd8\xff\xd9"
        by_boundary = (  # parts cut by their boundary alone, the last one included
            f"--boundary\r\nContent-Type: application/xml\r\n\r\n{event_xml('VMD', when=_now())}\r\n".encode()
            + picture
        )
        assert events.push(by_boundary, 'multipart/form-data; boundary="boundary"') == 1
        assert events.push(event_xml("VMD", "inactive", when=_now()).encode(), "application/xml") == 1
        assert seen[-2:] == [True, False]
        assert events.push(b"--x\r\n", "multipart/mixed") == 0  # no boundary, no length


async def test_a_posted_notification_whose_headers_end_in_spaces(serve: Serve) -> None:
    """Header values with spaces after them are read as without.

    hikvision_next #159: a DS-2CD2132F-IS on V5.2.5 posts ``Content-Type: application/xml;
    charset="UTF-8" `` and ``Content-Length: 40 ``, each with a space at the end.
    """
    fake = FakeIsapiDevice("camera_g3")
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.events is not None
        events = EventMonitor(hik.events.events, hik.events.sources)
        bare = event_xml("VMD", when=_now()).encode()
        assert events.push(bare, 'application/xml; charset="UTF-8" ') == 1
        part = event_xml("VMD", when=_now()).encode()
        multipart = (
            b'--boundary\r\nContent-Type: application/xml; charset="UTF-8" \r\n'
            + f"Content-Length: {len(part)} \r\n\r\n".encode()
            + part
            + b"\r\n"
        )
        assert events.push(multipart, " multipart/form-data; boundary=boundary ") == 1


async def test_a_device_without_an_alert_stream(serve: Serve) -> None:
    fake = FakeIsapiDevice("camera_g3")
    server = await serve(fake)
    rule = Rule(Match(model="*"), BehaviourPatch(alert_stream=AlertStream.NONE))
    async with aiohikvision.connect(
        "127.0.0.1", fake.username, fake.password, port=server.port, rules=[rule]
    ) as hik:
        assert hik.events is not None
        told: list[bool] = []
        hik.events.subscribe(lambda: told.append(hik.events is not None and hik.events.connected))
        await hik.events.run()  # returns at once, and says why
        assert isinstance(hik.events.fault, faults.Unsupported)
        assert told == [False]
        assert [change async for change in hik.events.watch()] == []
        assert ("GET", "/ISAPI/Event/notification/alertStream") not in fake.requests


async def test_a_failing_callback_is_logged(serve: Serve, caplog: pytest.LogCaptureFixture) -> None:
    fake = FakeIsapiDevice("camera_g3")
    fake.stream_hold = 5
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        events = hik.events
        assert events is not None
        called = asyncio.Event()

        def broken() -> None:
            called.set()
            raise RuntimeError

        events.subscribe(broken)
        runner = asyncio.create_task(events.run())
        with caplog.at_level(logging.ERROR, "aiohikvision.patterns.events"):
            async with asyncio.timeout(30):
                await called.wait()
        assert "An event callback failed" in caplog.text
        runner.cancel()


async def test_a_stream_cancelled_before_it_connects(serve: Serve) -> None:
    fake = FakeIsapiDevice("camera_g3")
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.events is not None
        runner = asyncio.create_task(hik.events.run())
        await asyncio.sleep(0)
        runner.cancel()
        with pytest.raises(asyncio.CancelledError):
            await runner
        assert (hik.events.connected, hik.events.fault) == (False, None)


# The cameras of recorders


async def test_a_recorder_channel_gives_its_relayed_picture(serve: Serve) -> None:
    fake = FakeIsapiDevice("nvr")
    fake.overrides["/ISAPI/Streaming/channels/201/picture"] = (404, NOT_SUPPORTED)
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        camera = hik.cameras[1]
        assert camera.name == "201"
        assert (await camera.snapshot()).startswith(b"\xff\xd8")
        assert fake.requests[-1] == ("GET", "/ISAPI/ContentMgmt/StreamingProxy/channels/201/picture")
        fake.overrides["/ISAPI/ContentMgmt/StreamingProxy/channels/201/picture"] = (404, NOT_SUPPORTED)
        with pytest.raises(faults.Unsupported):
            await camera.snapshot()


def test_the_faults_are_names_of_the_package() -> None:
    assert aiohikvision.BadCredentials is faults.BadCredentials
    assert aiohikvision.Unreachable is faults.Unreachable
    assert aiohikvision.EventMonitor is EventMonitor


def test_what_an_event_is() -> None:
    # Whatever a device calls it
    assert EventSource("vmd").kind == "motion"
    assert EventSource("VMD".lower(), 2).kind == "motion"
    assert EventSource("linedetection").kind == "line_crossing"
    assert EventSource("somethingnew").kind == "other"


# The triggers a device leaves out of its list

CAPABILITIES = "/ISAPI/System/capabilities"
CHANNEL_CAPABILITIES = "/ISAPI/Event/channels/capabilities"
TRIGGERS = "/ISAPI/Event/triggers"


def _trigger(trigger_id: str, event: str, channel: int, method: str | None = "center") -> str:
    """Return an event trigger; one that notifies nobody with ``method`` None."""
    notification = (
        ""
        if method is None
        else f"<EventTriggerNotification><notificationMethod>{method}</notificationMethod></EventTriggerNotification>"
    )
    return (
        f"<EventTrigger><id>{trigger_id}</id><eventType>{event}</eventType>"
        f"<videoInputChannelID>{channel}</videoInputChannelID>"
        f"<EventTriggerNotificationList>{notification}</EventTriggerNotificationList></EventTrigger>"
    )


def _detects_scene_changes(fake: FakeIsapiDevice, says: str) -> None:
    """Have the device's capabilities say whether it detects a scene change."""
    _, capabilities = fake._index[CAPABILITIES]
    flag = r"(<isSupportSceneChangeDetection>)true(</isSupportSceneChangeDetection>)"
    capabilities, found = re.subn(flag, rf"\g<1>{says}\g<2>", capabilities)
    assert found == 1
    fake.overrides[CAPABILITIES] = (200, capabilities)


@pytest.mark.parametrize(
    ("says", "answer", "listed"),
    [
        ("true", (200, _trigger("scenechangedetection-1", "scenechangedetection", 1)), True),
        ("true", (200, _trigger("scenechangedetection-1", "scenechangedetection", 1, None)), False),
        ("true", (403, NOT_SUPPORTED), False),
        ("false", (200, _trigger("scenechangedetection-1", "scenechangedetection", 1)), False),
    ],
    ids=["notified", "notifies_nobody", "refused", "no_such_detection"],
)
async def test_a_scene_change_left_out_of_the_list(
    serve: Serve, says: str, answer: tuple[int, str], listed: bool
) -> None:
    fake = FakeIsapiDevice("camera_g2")
    _detects_scene_changes(fake, says)
    fake.overrides[TRIGGERS] = (200, f"<EventTriggerList>{_trigger('VMD-1', 'VMD', 1)}</EventTriggerList>")
    fake.overrides[f"{TRIGGERS}/scenechangedetection-1"] = answer
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.events is not None
        assert (EventSource("scenechangedetection") in hik.events.sources) is listed
        assert VMD in hik.events.sources
    asked = [path for _, path in fake.requests if path.startswith(f"{TRIGGERS}/")]
    assert bool(asked) is (says == "true")


async def test_a_scene_change_in_the_list_is_not_asked_for(serve: Serve) -> None:
    fake = FakeIsapiDevice("camera_g2")
    _detects_scene_changes(fake, "true")
    scene = _trigger("scenechangedetection-1", "scenechangedetection", 1, None)
    fake.overrides[TRIGGERS] = (200, f"<EventTriggerList>{scene}</EventTriggerList>")
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.events is not None
        assert hik.events.sources == ()  # it notifies nobody
    assert not [path for _, path in fake.requests if path.startswith(f"{TRIGGERS}/")]


async def test_the_events_of_each_channel_of_a_camera_with_two(serve: Serve) -> None:
    """Its list has those of channel 1: the others are asked for, and one refused still counts."""
    fake = FakeIsapiDevice("camera_g2")
    _detects_scene_changes(fake, "true")
    fake.overrides["/ISAPI/Streaming/channels"] = (
        200,
        "<StreamingChannelList>"
        + "".join(
            f"<StreamingChannel><id>{channel}01</id><enabled>true</enabled><Video>"
            f"<videoInputChannelID>{channel}</videoInputChannelID></Video></StreamingChannel>"
            for channel in (1, 2)
        )
        + "</StreamingChannelList>",
    )
    fake.overrides[TRIGGERS] = (200, f"<EventTriggerList>{_trigger('VMD-1', 'VMD', 1)}</EventTriggerList>")
    fake.overrides[CHANNEL_CAPABILITIES] = (
        200,
        '<ChannelEventCapList><ChannelEventCap><eventType opt="VMD,motionDetection,ROI"/><channelID>1</channelID>'
        '</ChannelEventCap><ChannelEventCap><eventType opt="VMD,motionDetection,fieldDetection,fielddetection,'
        'linedetection,sceneChangeDetection,IO,diskfull"/><channelID>2</channelID></ChannelEventCap></ChannelEventCapList>',
    )
    fake.overrides[f"{TRIGGERS}/VMD-2"] = (200, _trigger("VMD-2", "VMD", 2))
    fake.overrides[f"{TRIGGERS}/fielddetection-2"] = (
        200,
        _trigger("fielddetection-2", "fielddetection", 2, None),
    )
    fake.overrides[f"{TRIGGERS}/linedetection-2"] = (403, NOT_SUPPORTED)
    fake.overrides[f"{TRIGGERS}/scenechangedetection-2"] = (
        200,
        _trigger("scenechangedetection-2", "scenechangedetection", 2),
    )
    fake.overrides[f"{TRIGGERS}/scenechangedetection-1"] = (403, NOT_SUPPORTED)
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.events is not None
        assert hik.events.sources == (
            VMD,
            EventSource("vmd", 2),
            EventSource("scenechangedetection", 2),
            EventSource("linedetection", 2),
        )


# A camera that fails on its list of triggers (HTTP 500) and has no triggersCap

LEGACY_TRIGGERS = "/Event/triggers"


def _fails_on_its_triggers(fake: FakeIsapiDevice, *, advertises: str | None) -> None:
    """Have the camera fail on its list and its triggersCap; its channel advertise ``advertises``."""
    fake.overrides[TRIGGERS] = (500, SERVER_ERROR)
    fake.overrides["/ISAPI/Event/triggersCap"] = (404, NOT_SUPPORTED)
    fake.overrides[CHANNEL_CAPABILITIES] = (
        (404, NOT_SUPPORTED)
        if advertises is None
        else (
            200,
            f'<ChannelEventCapList><ChannelEventCap><eventType opt="{advertises}"/>'
            "<channelID>1</channelID></ChannelEventCap></ChannelEventCapList>",
        )
    )


async def test_a_camera_that_fails_on_its_triggers_says_its_events_by_channel(serve: Serve) -> None:
    """Each event its channel advertises is read alone: one refused still counts, one notifying nobody not.

    As hikvision_next #290 shows of a DS-2CD2347G3-LIY (V5.8.13).
    """
    fake = FakeIsapiDevice("camera_g3")
    _fails_on_its_triggers(
        fake, advertises="motionDetection,VMD,tamperDetection,fieldDetection,linedetection,nicbroken"
    )
    fake.overrides[f"{TRIGGERS}/VMD-1"] = (403, NOT_SUPPORTED)
    fake.overrides[f"{TRIGGERS}/tamper-1"] = (200, _trigger("tamper-1", "tamperdetection", 1))
    fake.overrides[f"{TRIGGERS}/fielddetection-1"] = (
        200,
        _trigger("fielddetection-1", "fielddetection", 1, None),
    )
    fake.overrides[f"{TRIGGERS}/linedetection-1"] = (403, NOT_SUPPORTED)
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.events is not None
        assert hik.events.sources == (EventSource("tamperdetection"), VMD, EventSource("linedetection"))
    assert ("GET", LEGACY_TRIGGERS) not in fake.requests
    assert all(method == "GET" for method, _ in fake.requests)


@pytest.mark.parametrize(
    "advertises", [None, "nicbroken,ipconflict"], ids=["no_capabilities", "no_channel_event"]
)
async def test_a_camera_that_fails_on_its_triggers_answers_the_list_of_before_isapi(
    serve: Serve, advertises: str | None
) -> None:
    """Its triggers numbered by their place, as pyHik #62 shows of a DS-2CD2386G2-I."""
    fake = FakeIsapiDevice("camera_g3")
    _fails_on_its_triggers(fake, advertises=advertises)
    fake.documents[LEGACY_TRIGGERS] = CGI_TRIGGERS
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.events is not None
        assert hik.events.sources == (EventSource("io"), VMD)  # the third only drives an output


async def test_a_camera_that_says_nothing_of_its_events(serve: Serve) -> None:
    fake = FakeIsapiDevice("camera_g3")
    _fails_on_its_triggers(fake, advertises=None)
    fake.overrides[LEGACY_TRIGGERS] = (404, NOT_SUPPORTED)
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.events is not None
        assert hik.events.sources == ()
    assert ("GET", LEGACY_TRIGGERS) in fake.requests


async def test_a_recorder_that_fails_on_its_triggers_reads_none_alone(serve: Serve) -> None:
    """Its channels advertise their events, and none is asked for by itself: they may be dozens."""
    fake = FakeIsapiDevice("nvr")
    fake.overrides[TRIGGERS] = (500, SERVER_ERROR)
    fake.overrides["/ISAPI/Event/triggersCap"] = (404, NOT_SUPPORTED)
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.kind is Kind.RECORDER
        assert hik.events is not None
        assert hik.events.sources == ()
    assert not [path for _, path in fake.requests if path.startswith(f"{TRIGGERS}/")]
    assert ("GET", LEGACY_TRIGGERS) in fake.requests
