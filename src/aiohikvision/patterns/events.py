"""The events of a device as an integration sees them: which, how each stands, and when they change.

::

    async for source, state in hik.events.watch():
        print(source, "on" if state.active else "off")

An event the device stopped posting turns off after 5 seconds; :attr:`EventMonitor.off_after`
changes it, for every event or by event::

    hik.events.off_after = {"motion": timedelta(seconds=30), EventSource("io", 2): timedelta(minutes=1)}

An integration runs :meth:`EventMonitor.run` as a task of its own and subscribes its entities:
each reads :meth:`EventMonitor.state` and :attr:`EventMonitor.connected` when called. A device
that also posts its events to a notification host (``httpHosts``, pointed with
:meth:`~aiohikvision.services.events.Events.set_alarm_server`) has each post handed to
:meth:`EventMonitor.push`: the same states and subscribers, with or without the stream.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.services.events import OFF_AFTER, EventStates, posted_frames

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, Callable

    from aiohikvision.errors import HikvisionError
    from aiohikvision.models.events import EventSource, EventState
    from aiohikvision.services.events import Events, Frame, OffAfter

_LOGGER = logging.getLogger(__name__)

NO_ALERT_STREAM = "the device is known to have no alert stream"


class EventMonitor:
    """The events of a device: its sources, how each stands, and who to tell when one changes."""

    def __init__(
        self, events: Events, sources: tuple[EventSource, ...], *, off_after: OffAfter = OFF_AFTER
    ) -> None:
        """Watch the events of a device (level 2); an event turns off ``off_after`` after its last post.

        ``off_after`` is one time for every event, or a time by event: see :attr:`off_after`.
        """
        self.events = events
        self.sources = sources
        """The events the device notifies, read when it connected."""
        self.connected = False
        """Whether the alert stream is open."""
        self.fault: HikvisionError | None = None
        """Why the alert stream last dropped; None while it is fine."""
        self._states = EventStates(sources, off_after)
        self._callbacks: dict[EventSource | None, list[Callable[[], object]]] = {}
        self._listeners: list[Callable[[tuple[EventSource, EventState]], object]] = []
        self.pushed: datetime | None = None
        """When the device last posted a notification that held an event (:meth:`push`)."""
        self._timer: asyncio.TimerHandle | None = None
        self._running = False

    @property
    def off_after(self) -> OffAfter:
        """When an event the device stopped posting turns off (5 seconds unless changed).

        Many devices post "active" while an event lasts and never "inactive". Set a
        ``timedelta`` for every event, or a mapping for some: its keys an ``EventSource`` (one
        event on one channel), an event type (``vmd``) or a kind (``motion``), the most precise
        winning; the events no key matches keep 5 seconds. An event on now turns off by the
        new time.
        """
        return self._states.off_after

    @off_after.setter
    def off_after(self, off_after: OffAfter) -> None:
        self._states.off_after = off_after
        if self._timer is not None:
            self._arm()

    def state(self, source: EventSource) -> EventState:
        """Return how an event stands; off when it never happened."""
        return self._states[source]

    def subscribe(
        self, callback: Callable[[], object], source: EventSource | None = None
    ) -> Callable[[], None]:
        """Call ``callback`` when ``source`` (any, if None) turns on or off, or the stream connects or drops.

        Return the function that stops it.
        """
        callbacks = self._callbacks.setdefault(source, [])
        callbacks.append(callback)

        def unsubscribe() -> None:
            """Stop calling ``callback``; a second call does nothing."""
            with contextlib.suppress(ValueError):
                callbacks.remove(callback)

        return unsubscribe

    async def run(self) -> None:
        """Keep the alert stream open, until cancelled.

        It returns at once for a device without an alert stream, and when the device refuses
        the account: :attr:`fault` then says why.
        """
        feed = self.events.feed(self._on_frame, self._on_state)
        if feed is None:
            self._on_state(connected=False, fault=Unsupported(NO_ALERT_STREAM))
            return
        self._running = True
        try:
            await feed.run()
        finally:
            self._running = False
            self._stop_timer()
            self._drop()

    def push(self, body: bytes, content_type: str) -> int:
        """Take a notification the device posted to a notification host; return how many events it held.

        A post is a multipart body or a bare XML or JSON event, as on the alert stream; its
        events change the states and tell the subscribers as the stream's do, and its pictures
        are left out. Call it in the event loop, as the stream's frames are.
        """
        frames = posted_frames(body, content_type)
        for frame in frames:
            self._on_frame(frame)
        if frames:
            self.pushed = datetime.now(UTC)
        return len(frames)

    async def watch(self) -> AsyncGenerator[tuple[EventSource, EventState]]:
        """Yield each event that turns on or off, with its state, running the alert stream meanwhile.

        Unless :meth:`run` already runs: then it only listens.
        """
        changes: asyncio.Queue[tuple[EventSource, EventState]] = asyncio.Queue()
        self._listeners.append(changes.put_nowait)
        runner = None if self._running else asyncio.create_task(self.run())
        try:
            while True:
                change = asyncio.ensure_future(changes.get())
                waiting: set[asyncio.Future[Any]] = {change} if runner is None else {change, runner}
                done, _ = await asyncio.wait(waiting, return_when=asyncio.FIRST_COMPLETED)
                if change not in done and runner is not None:
                    change.cancel()
                    runner.result()  # what stopped the stream
                    return
                yield change.result()  # the state the change brought, not a later one
        finally:
            self._listeners.remove(changes.put_nowait)
            if runner is not None:
                runner.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await runner

    def _on_frame(self, frame: Frame) -> None:
        """Apply a frame of the stream or of a post, and tell whoever its change concerns."""
        source = self._states.apply(frame)
        if source is not None:
            self._changed(source)
        self._arm()

    def _on_state(self, connected: bool, fault: HikvisionError | None) -> None:  # noqa: FBT001  # the feed's handler
        """Record whether the stream is open, and call every subscriber, whatever its source."""
        self.connected, self.fault = connected, fault
        for callbacks in list(self._callbacks.values()):
            for callback in list(callbacks):
                _call(callback)

    def _drop(self) -> None:
        """Tell the subscribers the stream is closed, unless they know."""
        if self.connected:
            self._on_state(connected=False, fault=None)

    def _changed(self, source: EventSource) -> None:
        """Tell the subscribers of ``source``, those of every source, and :meth:`watch`'s listeners."""
        for callback in [*self._callbacks.get(source, ()), *self._callbacks.get(None, ())]:
            _call(callback)
        for listener in list(self._listeners):
            listener((source, self._states[source]))

    def _arm(self) -> None:
        """Wake when the next event turns off by itself."""
        self._stop_timer()
        expiry = self._states.next_expiry()
        if expiry is not None:
            delay = (expiry - datetime.now(UTC)).total_seconds()
            self._timer = asyncio.get_running_loop().call_later(max(delay, 0), self._expire)

    def _expire(self) -> None:
        """Turn off the events whose last post is as old as their ``off_after``, and wait for the next."""
        self._timer = None
        for source in self._states.expire(datetime.now(UTC)):
            self._changed(source)
        self._arm()

    def _stop_timer(self) -> None:
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None


def _call(callback: Callable[[], object]) -> None:
    """Call a subscriber, logging what it raises so that one failing does not stop the others."""
    try:
        callback()
    except Exception:
        _LOGGER.exception("An event callback failed")
