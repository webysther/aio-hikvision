"""The events of a device by subscription: what is asked, what comes, when it is asked again."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any

import aiohttp
import pytest
from aiohttp import web

from aiohikvision import AlertStream, Behaviours, DoorNumber, SubscribedEvent, Subscription
from aiohikvision.isapi.wire import feed as wire_feed
from aiohikvision.isapi.wire.faults import DeviceRejected, Unsupported
from aiohikvision.isapi.wire.feed import (
    AlarmFeed,
    FeedFrame,
    Reconnects,
    Session,
    SessionEnd,
    StreamBehaviour,
)
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.parsers.subscriptions import (
    SUBSCRIBE,
    SUBSCRIBE_CAP,
    parse_refused_events,
    parse_subscription_limits,
    subscription_document,
)
from aiohikvision.services import subscription as module
from aiohikvision.services.events import Events
from aiohikvision.services.intercom.access_log import (
    SEARCH_PATH,
    AccessKind,
    DoorEvent,
    access_event_of,
    door_event_of,
)
from aiohikvision.services.subscription import SubscriptionFeed
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

    type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]
    type Running = Callable[..., Awaitable[SubscriptionFeed | AlarmFeed]]

ACS_EVENT = SEARCH_PATH.partition("?")[0]
OPENED = (5, 25)
"""The codes of a door whose contact opened."""
DEVICE_ERROR = "<ResponseStatus><statusCode>3</statusCode><statusString>Device Error</statusString>{sub}</ResponseStatus>"
TAKEN = "<SubscribeEventResponse><id>1</id></SubscribeEventResponse>"
HARDWARE_ERROR = DEVICE_ERROR.format(sub="<subStatusCode>deviceError</subStatusCode>")


def stamp(seconds: float = 0) -> str:
    """Return a time by the device's clock, which is right."""
    return (datetime.now(UTC) + timedelta(seconds=seconds)).isoformat(timespec="seconds")


def part(document: dict[str, Any] | str) -> bytes:
    """Return a part of the answer, with no charset named, as the device sends it."""
    body = document if isinstance(document, str) else json.dumps(document)
    kind = "application/xml" if isinstance(document, str) else "application/json"
    return (
        f"--MIME_boundary\r\nContent-Type: {kind}\r\nContent-Length: {len(body)}\r\n\r\n{body}\r\n".encode()
    )


def heartbeat() -> bytes:
    """Return what says the device is there."""
    return part({"dateTime": stamp(), "eventType": "heartBeat", "eventState": "active"})


def access(codes: tuple[int, int] = OPENED, *, current: bool = True, door: int = 1, when: str = "") -> bytes:
    """Return an access controller event."""
    event = {"majorEventType": codes[0], "subEventType": codes[1], "doorNo": door, "currentEvent": current}
    return part(
        {
            "dateTime": when or stamp(),
            "eventType": "AccessControllerEvent",
            "eventState": "active",
            "AccessControllerEvent": event,
        }
    )


class Subscribed:
    """A device that answers each subscription with the next answer it was given, then holds."""

    def __init__(self, *answers: list[bytes] | str) -> None:
        self.answers = list(answers)
        self.asked: list[str] = []
        self.content_type = "multipart/form-data; boundary=MIME_boundary"

    async def __call__(self, _method: str, body: str) -> web.StreamResponse:
        self.asked.append(body)
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(answer, str):
            return web.Response(text=answer, content_type="application/xml")
        return _Streamed(answer, self.content_type)


class _Streamed(web.StreamResponse):
    """An answer that sends its parts, then stays open for a while."""

    def __init__(self, parts: list[bytes], content_type: str) -> None:
        super().__init__(headers={"Content-Type": content_type})
        self.parts = parts

    async def prepare(self, request: web.BaseRequest) -> Any:
        writer = await super().prepare(request)
        for sent in self.parts:
            await self.write(sent)
            await asyncio.sleep(0)
        await asyncio.sleep(0.3)
        return writer


@pytest.fixture(autouse=True)
def soon(monkeypatch: pytest.MonkeyPatch) -> None:
    """Let the device go of a subscription at once, so that a test does not wait 18 seconds."""
    monkeypatch.setattr(module, "HELD_MARGIN", 0.02)
    monkeypatch.setattr(module, "HEARTBEATS_HELD", 0)


@pytest.fixture
async def connect(serve: Serve) -> AsyncIterator[Callable[..., Awaitable[Events]]]:
    """Return the events of a device that behaves as told, on a link of its own."""
    sessions: list[aiohttp.ClientSession] = []

    async def start(fake: FakeIsapiDevice, behaviours: Behaviours | None = None) -> Events:
        server = await serve(fake)
        session = aiohttp.ClientSession()
        sessions.append(session)
        link = IsapiLink(session, Endpoint("127.0.0.1", server.port), fake.username, fake.password)
        return Events(link, behaviours or Behaviours())

    yield start
    for session in sessions:
        await session.close()


async def run_until(feed: AlarmFeed, done: Callable[[], object]) -> None:
    """Run a feed until something happened."""
    task = asyncio.create_task(feed.run())
    try:
        async with asyncio.timeout(30):
            while not done():  # noqa: ASYNC110  # the feed has no event of its own to wait on
                await asyncio.sleep(0.01)
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


# ------------------------------------------------------------------- what is asked


def test_everything_is_asked_for_unless_told() -> None:
    """A subscription has every event; a heartbeat of 5 seconds lets a lost one come back soon."""
    document = parse(subscription_document(Subscription()))
    assert document.name == "SubscribeEvent"
    assert document.text("heartbeat") == "5"
    assert document.text("eventMode") == "all"
    assert document.first("EventList") is None


async def test_some_events_alone(connect: Callable[..., Awaitable[Events]]) -> None:
    """What a DS-KD8003 says one may subscribe to, and asking for its access events by their codes."""
    events = await connect(FakeIsapiDevice("door_station"))
    limits = await events.subscription_limits()
    assert limits is not None
    assert (limits.heartbeat_min, limits.heartbeat_max, limits.by_type) == (1, 30, True)
    access_events = limits.event("accesscontrollerevent")
    assert access_events is not None
    assert access_events.exceptions == (0x27,)
    assert access_events.operations == (0x400,)
    assert {0x15, 0x19} <= set(access_events.events)
    assert limits.event("VMD") is None

    chosen = SubscribedEvent("AccessControllerEvent", events=(0x19, 0x1A))
    document = parse(subscription_document(Subscription(10, (chosen, SubscribedEvent("A&B")))))
    assert document.text("heartbeat") == "10"
    assert document.text("eventMode") == "list"
    first, second = document.all("EventList/Event")
    assert first.text("minorEvent") == "0x19,0x1a"
    assert first.first("minorAlarm") is None
    assert second.text("type") == "A&B"


async def test_a_device_without_subscriptions(connect: Callable[..., Awaitable[Events]]) -> None:
    """None says there are none; limits that say nothing leave everything open."""
    events = await connect(FakeIsapiDevice("door_station", overrides={SUBSCRIBE_CAP: (404, "")}))
    assert await events.subscription_limits() is None
    bare = parse_subscription_limits(parse('<SubscribeEventCap><heartbeat min="a"/></SubscribeEventCap>'))
    assert bare is not None
    assert (bare.heartbeat_min, bare.heartbeat_max, bare.by_type, bare.events) == (None, None, False, ())
    assert parse_subscription_limits(parse("<SubscribeEventCap/>")) == bare
    odd = parse(
        "<R><FailedEventList><Event><type>VMD</type><minorEvent>0x1,?</minorEvent></Event></FailedEventList></R>"
    )
    assert parse_refused_events(odd) == ("VMD",)


# ------------------------------------------------------------------- what comes


async def test_the_events_of_now(connect: Callable[..., Awaitable[Events]]) -> None:
    """Heartbeats are counted, what happened before is dropped, and an event of now is delivered."""
    device = Subscribed(
        [heartbeat(), access(current=False), part("not a document"), part(TAKEN), access(door=2)]
    )
    events = await connect(FakeIsapiDevice("door_station", responders={SUBSCRIBE: device}))
    frames: list[FeedFrame] = []
    states: list[bool] = []
    feed = events.subscribe(frames.append, lambda up, _fault: states.append(up))
    await run_until(feed, lambda: frames)

    assert parse(device.asked[0]).text("eventMode") == "all"
    assert states == [True]
    assert feed.stats.heartbeats == 1
    assert feed.clock_offset_source == "heartbeat"
    assert feed.stats.backlog_dropped == 1
    (frame,) = frames
    assert door_event_of(frame) is DoorEvent.OPENED
    assert frame.extra["door"] == 2


async def test_what_a_device_will_not_send(
    connect: Callable[..., Awaitable[Events]], caplog: pytest.LogCaptureFixture
) -> None:
    """The events it refuses of those asked for are kept, and said in the log."""
    answer = (
        "<SubscribeEventResponse><id>1</id><FailedEventList><Event><type>VMD</type>"
        "<subStatusCode>notSupport</subStatusCode></Event></FailedEventList></SubscribeEventResponse>"
    )
    device = Subscribed([part(answer), access()])
    events = await connect(FakeIsapiDevice("door_station", responders={SUBSCRIBE: device}))
    frames: list[FeedFrame] = []
    feed = events.subscribe(frames.append, lambda *_: None, Subscription(events=(SubscribedEvent("VMD"),)))
    await run_until(feed, lambda: frames)
    assert feed.refused == ("VMD",)
    assert "will not send these events: VMD" in caplog.text


@pytest.mark.parametrize(
    "refusal",
    [
        HARDWARE_ERROR,
        DEVICE_ERROR.format(sub=""),
        "<ResponseStatus/>",
        [part(HARDWARE_ERROR)],
        [part(DEVICE_ERROR.format(sub=""))],
    ],
)
async def test_a_subscription_still_held(
    connect: Callable[..., Awaitable[Events]], refusal: str | list[bytes]
) -> None:
    """The device refuses another while it holds the last one, with a 200: it is asked again."""
    device = Subscribed(refusal, [access()])
    events = await connect(FakeIsapiDevice("door_station", responders={SUBSCRIBE: device}))
    frames: list[FeedFrame] = []
    faults: list[Any] = []
    feed = events.subscribe(frames.append, lambda _up, fault: faults.append(fault))
    await run_until(feed, lambda: frames)
    assert any(isinstance(fault, DeviceRejected) for fault in faults)
    assert len(device.asked) == 2


async def test_an_answer_that_never_comes(
    connect: Callable[..., Awaitable[Events]], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A 200 that is no stream and says nothing is a refusal too."""
    monkeypatch.setattr(module, "ANSWER_WITHIN", 0.05)
    device = Subscribed([])
    device.content_type = "application/xml"
    events = await connect(FakeIsapiDevice("door_station", responders={SUBSCRIBE: device}))
    faults: list[Any] = []
    feed = events.subscribe(lambda _: None, lambda _up, fault: faults.append(fault))
    await run_until(feed, lambda: faults)
    assert "did not take the subscription" in str(faults[0])


async def test_silence_means_the_device_went_away(
    connect: Callable[..., Awaitable[Events]], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Without its heartbeats the device is gone, and the feed says it is not connected."""
    monkeypatch.setattr(module, "SILENCE_MARGIN", 0.05)
    events = await connect(FakeIsapiDevice("door_station", responders={SUBSCRIBE: Subscribed([heartbeat()])}))
    states: list[bool] = []
    feed = events.subscribe(lambda _: None, lambda up, _fault: states.append(up))
    await run_until(feed, lambda: len(states) > 2)
    assert states[:3] == [True, False, True]
    assert feed.behaviour is StreamBehaviour.QUIET


async def test_a_subscription_the_device_ends_is_told(connect: Callable[..., Awaitable[Events]]) -> None:
    """It worked, and the next one is taken: the drop and the return are told all the same.

    The device is asked again only once it let go of the one that ended, and what happens meanwhile
    is never sent: whoever listens reads the states again.
    """
    device = Subscribed([heartbeat(), access()])
    events = await connect(FakeIsapiDevice("door_station", responders={SUBSCRIBE: device}))
    states: list[tuple[bool, object]] = []
    feed = events.subscribe(lambda _: None, lambda up, fault: states.append((up, fault)))
    await run_until(feed, lambda: len(device.asked) > 1 and feed.stats.connects > 1)
    assert feed.behaviour is StreamBehaviour.LIVE
    assert states[:3] == [(True, None), (False, None), (True, None)]


def test_the_delays_of_a_real_subscription(monkeypatch: pytest.MonkeyPatch) -> None:
    """With a heartbeat of 5 seconds: 19 of silence, then 18 before asking again."""
    monkeypatch.setattr(module, "HELD_MARGIN", 3.0)
    monkeypatch.setattr(module, "HEARTBEATS_HELD", 3)
    feed = SubscriptionFeed(None, Subscription(), lambda _: None, lambda *_: None)
    assert feed.silence_limit == 19
    reconnects = feed._reconnects()
    assert reconnects.after(Session(SessionEnd.QUIET, multipart=True, frames=1, seconds=60)).delay == 18
    assert [reconnects.after_failure() for _ in range(2)] == [18, 36]
    assert Reconnects().after_failure() == wire_feed.BACKOFF_FIRST


# ------------------------------------------------------------------- behaviours


async def test_a_device_whose_events_come_by_subscription(connect: Callable[..., Awaitable[Events]]) -> None:
    """``feed`` gives what the device's behaviour says, and the door its access log names."""
    when = "2026-12-10T08:00:00+01:00"
    log = [
        {"major": 5, "minor": 25, "doorNo": 1, "time": "2026-12-10T07:59:00+01:00", "serialNo": 1},
        {"major": 5, "minor": 25, "doorNo": 2, "time": "2026-12-10T08:00:01+01:00", "serialNo": 2},
        {"major": 5, "minor": 21, "doorNo": 1, "time": "2026-12-10T08:00:01+01:00", "serialNo": 3},
    ]
    answer = {"AcsEvent": {"totalMatches": len(log), "InfoList": log[::-1]}}
    fake = FakeIsapiDevice(
        "door_station",
        responders={
            SUBSCRIBE: Subscribed([access(when=when), access((5, 1), when=when)]),
            ACS_EVENT: lambda *_: web.json_response(answer),
        },
    )
    behaviours = Behaviours(alert_stream=AlertStream.SUBSCRIPTION, door_number=DoorNumber.ACCESS_LOG)
    events = await connect(fake, behaviours)
    frames: list[FeedFrame] = []
    feed = events.feed(frames.append, lambda *_: None)
    assert isinstance(feed, SubscriptionFeed)
    # The device's clock is of that day, a while before: an event never counts as one of before the
    # connection, however long a busy machine takes to connect
    feed._clock_offset = datetime.fromisoformat(when) - datetime.now(UTC) - timedelta(minutes=10)
    feed._offset_source = "clock"
    await run_until(feed, lambda: len(frames) >= 2)
    opened, card = frames[:2]  # the double sends them again when the feed subscribes again
    assert opened.extra["door"] == 2  # the log's, and not the 1 the event says
    assert card.extra["door"] == 1  # not in the log: as the event says
    event = access_event_of(card)
    assert event is not None
    assert event.kind is AccessKind.CARD


async def test_an_access_log_that_does_not_answer(connect: Callable[..., Awaitable[Events]]) -> None:
    """The event is delivered as it came."""
    fake = FakeIsapiDevice(
        "door_station",
        responders={
            SUBSCRIBE: Subscribed([access()]),
            ACS_EVENT: lambda *_: web.Response(status=404),
        },
    )
    events = await connect(fake, Behaviours(door_number=DoorNumber.ACCESS_LOG))
    frames: list[FeedFrame] = []
    await run_until(events.subscribe(frames.append, lambda *_: None), lambda: frames)
    assert frames[0].extra["door"] == 1


async def test_the_alert_stream_of_such_a_device(connect: Callable[..., Awaitable[Events]]) -> None:
    """Its doors are looked for in the log too; a device that names them right is not asked."""
    events = await connect(FakeIsapiDevice(), Behaviours(door_number=DoorNumber.ACCESS_LOG))
    feed = events.feed(lambda _: None, lambda *_: None)
    assert feed is not None
    assert feed._fix is not None
    plain = (await connect(FakeIsapiDevice())).feed(lambda _: None, lambda *_: None)
    assert plain is not None
    assert plain._fix is None


async def test_a_device_that_has_none(connect: Callable[..., Awaitable[Events]]) -> None:
    """The feed says it is unsupported, and asks again later, as for an alert stream."""
    fake = FakeIsapiDevice("door_station", responders={SUBSCRIBE: lambda *_: web.Response(status=404)})
    events = await connect(fake)
    faults: list[Any] = []
    feed = events.subscribe(lambda _: None, lambda _up, fault: faults.append(fault))
    await run_until(feed, lambda: faults)
    assert isinstance(faults[0], Unsupported)
