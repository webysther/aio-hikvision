"""The events of a device: which it notifies, its alert stream, and how each one stands."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Final

from aiohikvision.behaviours import AlertStream, TriggerSource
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
from aiohikvision.models.events import EventSource, EventState
from aiohikvision.parsers.events import (
    EVENT_TRIGGERS,
    TRIGGERS_CAP,
    parse_channel_capabilities,
    parse_triggers,
    parse_triggers_cap,
)
from aiohikvision.parsers.system import (
    ALARM_SERVERS,
    DEFAULT_ALARM_PORT,
    alarm_server_document,
    alarm_server_list,
    parse_alarm_servers,
)
from aiohikvision.services.write import SHOWN_ON_MISMATCH, VerifyMismatch, reads_back_as

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping
    from datetime import datetime

    from aiohikvision.behaviours import Behaviours
    from aiohikvision.isapi.wire.feed import StateHandler
    from aiohikvision.isapi.wire.link import IsapiLink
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

    def __init__(self, link: IsapiLink, behaviours: Behaviours) -> None:
        """Talk to the device through its link, the way its behaviours say."""
        self.link = link
        self.behaviours = behaviours

    async def sources(self) -> tuple[EventSource, ...]:
        """Return the events the device notifies, once each, in its order."""
        if self.behaviours.triggers is TriggerSource.TRIGGERS_CAP:
            sources = await self._from_cap()
        else:
            sources = await self._from_triggers()
        _LOGGER.debug("Events of %s: %s", self.link.endpoint.host, describe(sources))
        return sources

    async def channel_capabilities(self) -> dict[int, tuple[str, ...]]:
        """Return event types each video channel advertises, whether or not it notifies them."""
        return parse_channel_capabilities(
            await self.link.read_xml("/ISAPI/Event/channels/capabilities", optional=True)
        )

    async def _from_triggers(self) -> tuple[EventSource, ...]:
        """Return the sources that notify, from the list of event triggers.

        Empty when the device does not serve the list; a server error falls back to the triggers'
        capabilities (:meth:`_from_cap`), which some cameras without storage still answer.
        """
        try:
            triggers = parse_triggers(await self.link.read_xml(EVENT_TRIGGERS))
        except (Unsupported, Forbidden):
            return ()
        except DeviceRejected as err:
            if err.status < SERVER_ERROR:
                return ()
            # Some cameras fail on the list without storage, and still say what they notify
            return await self._from_cap()
        return tuple(dict.fromkeys(trigger.source for trigger in triggers if trigger.methods & NOTIFYING))

    async def _from_cap(self) -> tuple[EventSource, ...]:
        """Return the sources the capabilities of the event triggers list."""
        return parse_triggers_cap(await self.link.read_xml(TRIGGERS_CAP, optional=True))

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

    def feed(self, on_frame: Callable[[Frame], None], on_state: StateHandler) -> AlarmFeed | None:
        """Return the alert stream of the device, to run; None when it has none."""
        if self.behaviours.alert_stream is AlertStream.NONE:
            return None
        return AlarmFeed(self.link, on_frame, on_state)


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
    if content_type.lower().startswith("multipart/"):
        boundary = boundary_of(content_type)
        # The splitter ends a part at the next boundary: the closing one tells it the last ended.
        closing = f"\r\n--{boundary}--\r\n".encode() if boundary else b""
        parts = list(MultipartSplitter(boundary).push(body + closing))
    else:
        parts = [Part({"content-type": content_type}, body)]
    return [frame for part in parts if isinstance(frame := frame_from_part(part), FeedFrame)]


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
        self._states[source] = EventState(
            active=frame.is_active,
            changed=frame.received if turned else before.changed,
            count=frame.extra.get("active_count") or before.count,
            target=frame.targets[0] if frame.targets else before.target,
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
