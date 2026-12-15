"""The events of a device through port 8000, as ``hik.events`` reads them over HTTP.

The port has no alert stream: its alarm channel (:mod:`aiohikvision.sdk.alarms`) takes its place, kept open
and opened again as the stream is. What it says of a video intercom beyond a ring is read on the channel
itself.
"""

from __future__ import annotations

import time
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Final

from aiohikvision.errors import HikvisionError
from aiohikvision.isapi.wire.faults import detail
from aiohikvision.isapi.wire.feed import (
    AlarmFeed,
    FeedFrame,
    Session,
    SessionEnd,
    frame_from_json,
)
from aiohikvision.isapi.wire.scrub import scrubbed_logger
from aiohikvision.parsers.system import TIME, parse_clock
from aiohikvision.sdk.alarms import (
    AccessRecord,
    AlarmChannel,
    DeviceAlarm,
    DocumentAlarm,
    IntercomNotice,
    NoticeCode,
)

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.feed import FrameHandler, StateHandler
    from aiohikvision.sdk.alarms import PortAlarm
    from aiohikvision.sdk.link import SdkLink

_LOGGER = scrubbed_logger(__name__)

_RING: Final = "doorbell"
"""The event of a pressed call button, as the alert stream names it."""
_IO: Final = "io"
_ACCESS: Final = "AccessControllerEvent"
"""The event of an access controller, as the alert stream names it."""


def _frame_of_access(alarm: AccessRecord, ahead: timedelta) -> FeedFrame | None:
    """Return the event the alert stream would have for an access controller's, without who it was."""
    frame = frame_from_json(
        {
            "eventType": _ACCESS,
            "majorEventType": alarm.major,
            "subEventType": alarm.minor,
            "doorNo": alarm.door,
        }
    )
    if frame is None or alarm.time is None:
        return frame
    return replace(frame, device_time=alarm.time + ahead if alarm.utc else alarm.time)


def frames_of(alarm: PortAlarm, ahead: timedelta = timedelta(0)) -> list[FeedFrame]:
    """Return the events of an alarm: one for each channel or input; none for what is no event.

    A ring, an access controller's event and a document carry their time, by the device's clock read as
    UTC; a device's alarm has none. ``ahead`` is how far that clock, read so, is from UTC.
    """
    if isinstance(alarm, AccessRecord):
        frame = _frame_of_access(alarm, ahead)
        return [] if frame is None else [frame]
    if isinstance(alarm, DocumentAlarm):
        event = alarm.event
        if event.heartbeat:
            return []
        stamp = event.device_time
        # What the device's clock shows, as in the other alarms: its zone would make it look hours old
        return [event if stamp is None else replace(event, device_time=stamp.replace(tzinfo=UTC))]
    if isinstance(alarm, DeviceAlarm):
        return [
            FeedFrame(source.type, "active", port_id=str(source.channel))
            if source.type == _IO
            else FeedFrame(source.type, "active", channel_id=str(source.channel))
            for source in alarm.sources
        ]
    if isinstance(alarm, IntercomNotice) and alarm.code == NoticeCode.RINGING:
        return [FeedFrame(_RING, "active", device_time=alarm.time)]
    return []


class PortFeed(AlarmFeed):
    """Keeps the alarm channel of a device open, and delivers its events as the alert stream's."""

    def __init__(self, link: SdkLink, on_frame: FrameHandler, on_state: StateHandler) -> None:
        """Read the alarms of a device through its port 8000; see :class:`AlarmFeed`."""
        super().__init__(link, on_frame, on_state)
        self._port = link

    async def _learn_clock(self) -> None:
        """Ask the device for its time: a DS-KD8003 sends alarms of hours ago among the new ones.

        Without it, a ring the device kept could not be told from one now.
        """
        clock = parse_clock(await self._port.read_xml(TIME, optional=True))
        if clock is not None and clock.local_time is not None:
            # The alarms have no time zone, and are read as UTC: so is the clock they are compared with
            self._clock_offset = clock.local_time.replace(tzinfo=UTC) - datetime.now(UTC)
            self._offset_source = "clock"

    async def _session(self) -> Session:
        """Open the channel once, and say what it did; a device that refuses it raises its fault."""
        await self._learn_clock()
        async with AlarmChannel(self._port) as alarms:
            connected_at = datetime.now(UTC)
            self.stats.connects += 1
            self.stats.connected_since = connected_at
            await self._set_state(connected=True, fault=None)
            started, before = time.monotonic(), self.stats.frames
            try:
                async for alarm in alarms:  # pragma: no branch  # only a fault ends it
                    self.stats.last_frame = time.monotonic()
                    for frame in frames_of(alarm, self.clock_offset):
                        self._deliver(frame, connected_at)
            except HikvisionError as err:
                # It worked until now: opened again after the first delay, not after a longer one
                _LOGGER.debug("The alarm channel of %s ended: %s", self._port.endpoint.host, detail(err))
        frames = self.stats.frames - before
        return Session(SessionEnd.CLOSED, multipart=True, frames=frames, seconds=time.monotonic() - started)


__all__ = ["PortFeed", "frames_of"]
