"""The events of a device: which it notifies, its alert stream, and how each one stands."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Final

from aiohikvision.behaviours import AlertStream, DoorNumber, TriggerSource
from aiohikvision.isapi.wire.faults import DeviceRejected, Forbidden, Unsupported
from aiohikvision.isapi.wire.feed import (
    AlarmFeed,
    FeedFrame,
    MultipartSplitter,
    Part,
    boundary_of,
    frame_from_part,
)
from aiohikvision.isapi.wire.scrub import scrubbed_logger
from aiohikvision.models.capabilities import Domain, Support
from aiohikvision.models.events import EventSource, EventState, Subscription, Trigger
from aiohikvision.parsers.events import (
    CHANNEL_TRIGGERS,
    EVENT_TRIGGERS,
    LEGACY_TRIGGERS,
    SCENE_CHANGE_CAPABILITY,
    TRIGGERS_CAP,
    parse_channel_capabilities,
    parse_trigger,
    parse_triggers,
    parse_triggers_cap,
    trigger_path,
    unlisted_events,
)
from aiohikvision.parsers.subscriptions import SUBSCRIBE_CAP, parse_subscription_limits
from aiohikvision.parsers.system import (
    ALARM_SERVERS,
    DEFAULT_ALARM_PORT,
    alarm_server_document,
    alarm_server_list,
    parse_alarm_servers,
)
from aiohikvision.parsers.vocabulary import Kind
from aiohikvision.services._port import through_port
from aiohikvision.services.intercom.access_log import AccessLog
from aiohikvision.services.subscription import SubscriptionFeed
from aiohikvision.services.write import SHOWN_ON_MISMATCH, VerifyMismatch, reads_back_as
from aiohikvision.uncovered import not_yet

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping, Sequence
    from datetime import datetime

    from aiohikvision.behaviours import Behaviours
    from aiohikvision.isapi.wire.feed import FrameFixer, StateHandler
    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.models.capabilities import Capabilities
    from aiohikvision.models.events import SubscriptionLimits
    from aiohikvision.models.system import AlarmServer

_LOGGER = scrubbed_logger(__name__)

type Frame = FeedFrame
"""One event as the alert stream delivers it."""

NOTIFYING: Final = frozenset({"center", "http", "record", "email", "beep"})
"""The notification methods that bring a trigger's events to the alert stream, recorders
included (the set pyHik 0.5.0 settled on); a trigger with none of them is not notified."""

OFF_AFTER: Final = timedelta(seconds=5)
"""When an event the device stopped posting turns off: many post "active" and never
"inactive" (pyHik's update_stale waits 5 s too)."""

type OffAfter = timedelta | Mapping[EventSource | str, timedelta]
"""When an event the device stopped posting turns off: one time for every event, or a time by
event. A key of the mapping is an :class:`EventSource` (one event on one channel), an event
type as ISAPI names it (``vmd``, ``linedetection``) or a kind (``motion``, ``line_crossing``:
``EventSource.kind``); the most precise key that matches wins, and an event no key matches
turns off after :data:`OFF_AFTER`."""

HTTP_OK: Final = 200
"""The status of a write the device accepted: a value that did not stick is still a 200."""

SERVER_ERROR: Final = 500
"""The first HTTP status of a server error: a device that has events but fails to list them."""

IDLE: Final = EventState()
"""The state of an event that never happened."""


class Events:
    """The events of a device: which it notifies, and its alert stream."""

    def __init__(
        self, link: IsapiLink, behaviours: Behaviours, capabilities: Capabilities | None = None
    ) -> None:
        """Talk to the device through its link, the way its behaviours say.

        With the device's ``capabilities``, a scene change they show is looked for where the
        list of triggers leaves it out (:meth:`sources`).
        """
        self.link = link
        self.behaviours = behaviours
        self.capabilities = capabilities

    async def sources(self, channels: Iterable[int] = ()) -> tuple[EventSource, ...]:
        """Return the events the device notifies, once each, in its order.

        ``channels`` are the video channels of a camera with more than one (a thermal camera
        has two): its list of triggers may hold those of the first alone, so each event the
        others advertise is then asked for by itself.
        """
        if self.behaviours.triggers is TriggerSource.TRIGGERS_CAP:
            sources = await self._from_cap()
        else:
            sources = await self._from_triggers(tuple(channels))
        _LOGGER.debug("Events of %s: %s", self.link.endpoint.host, describe(sources))
        return sources

    async def triggers(self) -> tuple[Trigger, ...] | None:
        """Return every event trigger the device lists, also those that do not notify.

        None when the device does not serve the list. :meth:`sources` are those that notify, with
        the ones the list leaves out.
        """
        try:
            document = await self.link.read_xml(EVENT_TRIGGERS, needed=True)
        except (Unsupported, Forbidden, DeviceRejected):
            return None
        return parse_triggers(document, numbered=self.link.cgi)

    async def channel_capabilities(self) -> dict[int, tuple[str, ...]]:
        """Return event types each video channel advertises, whether or not it notifies them."""
        return parse_channel_capabilities(
            await self.link.read_xml("/ISAPI/Event/channels/capabilities", optional=True)
        )

    async def _from_triggers(self, channels: tuple[int, ...]) -> tuple[EventSource, ...]:
        """Return the sources that notify, from the list of event triggers.

        Empty when the device does not serve the list; a server error falls back on what the
        device still says (:meth:`_without_list`). So does a device that stays busy.
        """
        try:
            document = await self.link.read_xml(EVENT_TRIGGERS, needed=True)
            triggers = parse_triggers(document, numbered=self.link.cgi)
        except (Unsupported, Forbidden):
            return ()
        except DeviceRejected as err:
            if err.status < SERVER_ERROR:
                return ()
            return await self._without_list(channels)
        return _notifying((*triggers, *await self._unlisted(triggers, channels)))

    async def _without_list(self, channels: tuple[int, ...]) -> tuple[EventSource, ...]:
        """Return the sources of a device that fails on its list of triggers, from what it still says.

        The first of these that names an event: the capabilities of the triggers
        (:meth:`_from_cap`), which some cameras without storage answer; the events each of a
        camera's video ``channels`` advertises, each trigger read alone; the list of before ISAPI
        (:meth:`_from_legacy_list`). Without ``channels`` (a recorder, whose channels may be
        dozens) no trigger is read alone: only cameras are known to fail so and notify what their
        channels advertise.
        """
        if sources := await self._from_cap():
            return sources
        if channels and (wanted := unlisted_events((), await self.channel_capabilities(), channels)):
            return _notifying(await self._read_alone(wanted))
        return await self._from_legacy_list()

    async def _from_legacy_list(self) -> tuple[EventSource, ...]:
        """Return the sources that notify, from the list of triggers of before ISAPI; empty without it."""
        if self.link.cgi:
            return ()  # it is the list the device failed on
        return _notifying(
            parse_triggers(await self.link.read_xml(LEGACY_TRIGGERS, optional=True), numbered=True)
        )

    async def _unlisted(self, triggers: tuple[Trigger, ...], channels: tuple[int, ...]) -> list[Trigger]:
        """Return the triggers the device has and its list leaves out, each asked for alone.

        A scene change, when the capabilities show one, and the events of each channel of a
        camera with several.
        """
        wanted: list[tuple[Kind, int]] = []
        if len(channels) > 1:
            wanted.extend(unlisted_events(triggers, await self.channel_capabilities(), channels))
        alone: list[tuple[Kind, int]] = []
        if (
            self.capabilities is not None
            and self.capabilities.tree.flag(SCENE_CHANGE_CAPABILITY) is Support.PRESENT
            and (Kind.SCENE_CHANGE, 1) not in wanted
            and not any(trigger.source.kind == Kind.SCENE_CHANGE for trigger in triggers)
        ):
            alone.append((Kind.SCENE_CHANGE, 1))
        return await self._read_alone(wanted, alone)

    async def _read_alone(
        self, advertised: Sequence[tuple[Kind, int]], flagged: Sequence[tuple[Kind, int]] = ()
    ) -> list[Trigger]:
        """Read the trigger of each event alone: the answers, then those ``advertised`` and refused.

        An event a channel ``advertised`` counts as notified when its trigger is refused; one the
        capabilities ``flagged`` only when its trigger answers.
        """
        answers = await asyncio.gather(*(self._trigger(*event) for event in (*advertised, *flagged)))
        found = [trigger for trigger in answers if trigger is not None]
        # Cameras refuse the trigger of an event a channel advertises, and still notify it
        found.extend(
            Trigger(EventSource(CHANNEL_TRIGGERS[kind][1], channel), frozenset({"center"}))
            for (kind, channel), trigger in zip(advertised, answers, strict=False)
            if trigger is None
        )
        return found

    async def _trigger(self, kind: Kind, channel: int) -> Trigger | None:
        """Read the trigger of an event of a channel, alone; None when the device does not serve it."""
        return parse_trigger(await self.link.read_xml(trigger_path(kind, channel), optional=True))

    async def _from_cap(self) -> tuple[EventSource, ...]:
        """Return the sources the capabilities of the event triggers list.

        A device that stays busy raises (``DeviceRejected``, ``retryable``), rather than seem to
        notify nothing; unless its capabilities show no events: it may answer so for good.
        """
        try:
            return parse_triggers_cap(await self.link.read_xml(TRIGGERS_CAP, optional=True, needed=True))
        except DeviceRejected as err:
            if (
                not err.retryable
                or self.capabilities is None
                or self.capabilities.support(Domain.EVENTS) is Support.PRESENT
            ):
                raise
            return ()

    async def alarm_servers(self) -> tuple[AlarmServer, ...]:
        """Return where the device posts its events over HTTP."""
        return parse_alarm_servers(await self.link.read_xml(ALARM_SERVERS, optional=True))

    async def set_alarm_server(self, server: AlarmServer) -> None:
        """Point the device's HTTP notifications (the slot of its ``id``) at a server, and check it took.

        The whole list is written, its other slots as they were: a DS-KD8003 given one slot
        alone turns its HTTP into HTTPS and its authentication into digest by itself. A device
        that refuses the list is given the slot alone. Raises :class:`VerifyMismatch` when
        the slot does not read back as written.
        """
        try:
            await self.link.write_xml(
                ALARM_SERVERS,
                alarm_server_list(await self.link.read_text(ALARM_SERVERS, optional=True), server),
            )
        except Unsupported:
            await self.link.write_xml(f"{ALARM_SERVERS}/{server.id}", alarm_server_document(server))
        _check_written(
            server, next((each for each in await self.alarm_servers() if each.id == server.id), None)
        )

    @not_yet("POST", "/ISAPI/Event/notification/httpHosts/<ID>/test")
    async def test_alarm_server(self, server: int) -> None:
        """Not implemented yet: have the device try a server it posts its events to."""

    @not_yet("DELETE", "/ISAPI/Event/notification/httpHosts/<ID>")
    async def remove_alarm_server(self, server: int) -> None:
        """Not implemented yet: remove a server the device posts its events to."""

    async def subscription_limits(self) -> SubscriptionLimits | None:
        """Return what the device lets one subscribe to; None when it has no subscriptions."""
        return parse_subscription_limits(await self.link.read_xml(SUBSCRIBE_CAP, optional=True))

    def subscribe(
        self,
        on_frame: Callable[[Frame], None],
        on_state: StateHandler,
        subscription: Subscription | None = None,
    ) -> SubscriptionFeed:
        """Return a subscription to the events of the device (``subscribeEvent``), to run.

        It delivers what :meth:`feed` does, and what some devices leave out of their alert stream, such
        as the door contacts of a DS-KV6124: ``access_event_of`` and ``door_event_of`` (of
        ``aiohikvision.services.intercom.access_log``) read an access controller event. Every
        event is asked for, unless ``subscription`` names some (:meth:`subscription_limits`).
        ``on_state`` is told each time it ends and each time it is back, three heartbeats later or more:
        what happened meanwhile is not sent, so read again the states you keep.
        Not through port 8000 nor the cloud, which carry no stream: ``Unsupported`` once run.
        """
        return SubscriptionFeed(
            self.link, subscription or Subscription(), on_frame, on_state, fix=self._door_fixer()
        )

    def _door_fixer(self) -> FrameFixer | None:
        """Return what gives an event its door, for a device that names door 1 for every one."""
        if self.behaviours.door_number is DoorNumber.ACCESS_LOG:
            return AccessLog(self.link).with_logged_door
        return None

    @not_yet("POST", "/ISAPI/Event/triggers/notifications/AudioAlarm/customAudio")
    async def add_alarm_sound(self, name: str, sound: bytes) -> None:
        """Not implemented yet: add a sound of your own to those a camera plays at an alarm."""

    def feed(self, on_frame: Callable[[Frame], None], on_state: StateHandler) -> AlarmFeed | None:
        """Return where the device posts its events, to run; None when it posts them nowhere.

        That is its alert stream, or a subscription (:meth:`subscribe`) for a device known to post
        there what its alert stream does not bring. Through port 8000 it is the device's alarm
        channel, which brings the same events.
        """
        port = through_port(self.link)
        if port is not None:
            from aiohikvision.sdk.feed import PortFeed  # noqa: PLC0415  # needs [sdk]

            return PortFeed(port, on_frame, on_state)
        if self.behaviours.alert_stream is AlertStream.NONE:
            return None
        if self.behaviours.alert_stream is AlertStream.SUBSCRIPTION:
            return self.subscribe(on_frame, on_state)
        return AlarmFeed(self.link, on_frame, on_state, fix=self._door_fixer())


def no_alert_stream() -> Unsupported:
    """Return why :meth:`Events.feed` is None: the device is known to post its events nowhere."""
    return Unsupported("the device is known to have no alert stream")


def _check_written(server: AlarmServer, written: AlarmServer | None) -> None:
    """Raise :class:`VerifyMismatch` unless a notification host reads back as the one written.

    An address is never put in the error: only the port and the protocol are shown.
    """
    if written is None:
        message = f"notification host {server.id} did not stick"
        raise VerifyMismatch(message, HTTP_OK, "verify", element="id")
    pairs = {
        "url": (server.path, written.path),
        "protocolType": (server.protocol, written.protocol),
        "portNo": (str(server.port or DEFAULT_ALARM_PORT), str(written.port or "")),
        "host": (server.host or "", written.host or ""),
    }
    for element, (wanted, actual) in pairs.items():
        if reads_back_as(actual, wanted):
            continue
        shown = actual if element.lower() in SHOWN_ON_MISMATCH else None
        message = (
            f"{element} did not stick"
            if shown is None
            else f"{element} reads back as {shown!r}, not {wanted!r}"
        )
        raise VerifyMismatch(message, HTTP_OK, "verify", element=element, actual=shown)


def posted_frames(body: bytes, content_type: str) -> list[Frame]:
    """Return the events of a notification the device posted to a notification host.

    A multipart body or a bare XML or JSON event, as on the alert stream; pictures are left out.
    """
    content_type = content_type.strip()
    if content_type.lower().startswith("multipart/"):
        boundary = boundary_of(content_type)
        # The splitter ends a part at the next boundary: the closing one tells it the last ended.
        closing = f"\r\n--{boundary}--\r\n".encode() if boundary else b""
        parts = list(MultipartSplitter(boundary).push(body + closing))
    else:
        parts = [Part({"content-type": content_type}, body)]
    return [frame for part in parts if isinstance(frame := frame_from_part(part), FeedFrame)]


def _notifying(triggers: Iterable[Trigger]) -> tuple[EventSource, ...]:
    """Return the sources of the triggers that notify (:data:`NOTIFYING`), once each, in their order."""
    return tuple(dict.fromkeys(trigger.source for trigger in triggers if trigger.methods & NOTIFYING))


def describe(sources: Iterable[EventSource]) -> str:
    """Return events in a few words, for a log: "vmd 1-6, io 1,3, diskfull 1"."""
    channels: dict[str, list[int]] = {}
    for source in sources:
        channels.setdefault(source.type, []).append(source.channel)
    return ", ".join(f"{event} {_runs(numbers)}" for event, numbers in channels.items()) or "none"


def _runs(numbers: list[int]) -> str:
    """Write numbers as runs: 1, 2, 3, 5 is "1-3,5"."""
    runs: list[list[int]] = []
    for number in sorted(set(numbers)):
        if runs and number == runs[-1][-1] + 1:
            runs[-1].append(number)
        else:
            runs.append([number])
    return ",".join(f"{run[0]}-{run[-1]}" if len(run) > 1 else str(run[0]) for run in runs)


def off_after_of(source: EventSource, off_after: OffAfter) -> timedelta:
    """Return when ``source`` turns off once the device stops posting it.

    Its own key first, then its type, then its kind, then :data:`OFF_AFTER`.
    """
    if isinstance(off_after, timedelta):
        return off_after
    for key in (source, source.type, source.kind):
        if key in off_after:
            return off_after[key]
    return OFF_AFTER


def source_of(frame: Frame) -> EventSource | None:
    """Return where a frame comes from; None for a heartbeat (an inactive video loss)."""
    if frame.heartbeat:
        return None
    channel = next(
        (int(raw) for raw in (frame.channel_id, frame.port_id) if raw and raw.isdecimal()),
        0,
    )
    return EventSource(frame.raw_type.lower(), channel or 1)


class EventStates:
    """How each event of a device stands: on while the device posts it, off after a while.

    No I/O: each frame carries its time, and :meth:`expire` is given the time.
    """

    def __init__(self, sources: Iterable[EventSource] = (), off_after: OffAfter = OFF_AFTER) -> None:
        """Start with every source off; an event turns off ``off_after`` after its last post.

        ``off_after`` is one time for every event, or a time by event (:data:`OffAfter`).
        """
        self._off_after = off_after
        self._delays: dict[EventSource, timedelta] = {}
        self._states = dict.fromkeys(sources, IDLE)
        self._posted: dict[EventSource, datetime] = {}

    @property
    def off_after(self) -> OffAfter:
        """When an event the device stopped posting turns off: one time, or a time by event."""
        return self._off_after

    @off_after.setter
    def off_after(self, off_after: OffAfter) -> None:
        """Change when events turn off; an event on now turns off by the new time."""
        self._off_after = off_after
        self._delays.clear()

    def delay(self, source: EventSource) -> timedelta:
        """Return how long after its last post ``source`` turns off (:func:`off_after_of`)."""
        if source not in self._delays:
            self._delays[source] = off_after_of(source, self._off_after)
        return self._delays[source]

    def __getitem__(self, source: EventSource) -> EventState:
        """Return how an event stands; off when it never happened."""
        return self._states.get(source, IDLE)

    def apply(self, frame: Frame) -> EventSource | None:
        """Take a frame in; return its source when the frame turned it on or off."""
        source = source_of(frame)
        if source is None:
            return None
        before = self[source]
        if frame.is_active:
            self._posted[source] = frame.received
        else:
            self._posted.pop(source, None)
        turned = frame.is_active != before.active
        # A new detection that names no target does not keep the one of the detection before
        known = None if turned and frame.is_active else before.target
        self._states[source] = EventState(
            active=frame.is_active,
            changed=frame.received if turned else before.changed,
            count=frame.extra.get("active_count") or before.count,
            target=frame.targets[0] if frame.targets else known,
        )
        return source if turned else None

    def expire(self, now: datetime) -> list[EventSource]:
        """Turn off the events not posted for their ``off_after``, and return them."""
        stale = [source for source, posted in self._posted.items() if now - posted >= self.delay(source)]
        for source in stale:
            del self._posted[source]
            self._states[source] = replace(self._states[source], active=False, changed=now)
        return stale

    def next_expiry(self) -> datetime | None:
        """Return when the next event turns off by itself; None when none is on."""
        return min((posted + self.delay(source) for source, posted in self._posted.items()), default=None)
