"""The alarm channel of port 8000: what a device reports, as it happens.

::

    async with AlarmChannel(link) as alarms:
        async for alarm in alarms:  # raises the fault of the library when the channel breaks
            match alarm:
                case IntercomNotice(code=NoticeCode.RINGING):
                    ...  # somebody is at the door
                case DeviceAlarm():
                    ...  # motion, an alarm input: alarm.sources
                case IntercomRecord(code=RecordCode.UNLOCKED):
                    ...  # alarm.door, alarm.access
                case AccessRecord(access=AccessKind.FACE):
                    ...  # an access controller let someone through: alarm.door

The client answers no alarm: Hikvision's SDK acknowledges none of these. Opening again is the caller's: what
happens while the channel is closed is not told later.
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Final, Self

from aiohikvision.errors import HikvisionError
from aiohikvision.isapi.wire.faults import DeviceRejected, Unreachable, Unsupported, detail
from aiohikvision.isapi.wire.scrub import scrubbed_logger
from aiohikvision.sdk.alarm_frames import (
    OPEN_REQUEST,
    PLAIN_OPEN_REQUEST,
    AccessRecord,
    AlarmCommand,
    DeviceAlarm,
    DocumentAlarm,
    IntercomNotice,
    IntercomRecord,
    NoticeCode,
    PortAlarm,
    RawAlarm,
    RecordCode,
    read_alarm,
)
from aiohikvision.sdk.statuses import fault_of

if TYPE_CHECKING:
    from types import TracebackType

    from aiohikvision.sdk.link import SdkLink
    from aiohikvision.sdk.session import Channel

_LOGGER = scrubbed_logger(__name__)

SILENT_FOR: Final = 35.0
"""Seconds without a frame after which the device is gone, as for the SDK. Any frame counts: a device with
nothing to report must send one, and the client sends none."""
EXCHANGE_EVERY: Final = 120.0
"""Seconds between two exchanges, which tell the device that the session is still in use, as the SDK's."""


def _takes_no_choices(fault: HikvisionError) -> bool:
    """Tell whether a refusal may be about the choices in the request, not the channel itself."""
    return isinstance(fault, Unsupported) or (isinstance(fault, DeviceRejected) and not fault.retryable)


class AlarmChannel:
    """The alarms of a device, for as long as it is open; use it in ``async with`` and iterate over it.

    The iteration ends with :class:`~aiohikvision.isapi.wire.faults.Unreachable` when the device closes
    the channel or falls silent, and without an error once it is closed here. One channel is opened once:
    make another to listen again.
    """

    def __init__(self, link: SdkLink) -> None:
        """Prepare a channel; nothing is asked of the device yet (:meth:`open`)."""
        self._link = link
        self._opened = False
        self._closed = False
        self._channel: Channel | None = None
        self._exchanging: asyncio.Task[None] | None = None
        self._fault: HikvisionError | None = None

    async def open(self) -> None:
        """Ask the device for its alarms; raise the fault of one that refuses."""
        if self._opened:
            msg = "this channel was opened already: make another"
            raise RuntimeError(msg)
        self._opened = True
        channel, fault = await self._ask(OPEN_REQUEST)
        if fault is not None and _takes_no_choices(fault):
            _LOGGER.debug("The alarm channel was refused, asking without choices: %s", detail(fault))
            channel, fault = await self._ask(PLAIN_OPEN_REQUEST)
        if fault is not None:
            raise fault
        self._channel = channel
        self._exchanging = asyncio.create_task(self._exchange())

    async def _ask(self, request: bytes) -> tuple[Channel, HikvisionError | None]:
        """Send a request for the channel; return it, closed when the device refused, and why it did."""
        status, _, channel = await self._link.open_channel(AlarmCommand.OPEN, request)
        fault = fault_of(status)
        if fault is not None:
            channel.close()
        return channel, fault

    def close(self) -> None:
        """Stop listening: closing the connection is all it takes, as the SDK does."""
        self._closed = True
        self._stop_exchanging()
        if self._channel is not None:
            self._channel.close()

    async def __aenter__(self) -> Self:
        """Open the channel."""
        await self.open()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Close it."""
        self.close()

    def __aiter__(self) -> Self:
        """Iterate over the alarms."""
        return self

    async def __anext__(self) -> PortAlarm:
        """Wait for the next alarm."""
        if self._channel is None and not self._closed:
            msg = "the channel is not open: use it in async with"
            raise RuntimeError(msg)
        while self._channel is not None and not self._closed:
            if self._fault is not None:
                raise self._fault
            if (alarm := await self._next(self._channel)) is not None:
                return alarm
        raise StopAsyncIteration

    async def _next(self, channel: Channel) -> PortAlarm | None:
        """Read a frame; None for one without an alarm, and when the channel broke (``_fault``)."""
        fault: HikvisionError
        try:
            return read_alarm(await channel.receive(SILENT_FOR))
        except HikvisionError as err:
            fault = err
        except TimeoutError:
            fault = Unreachable(f"the device sent nothing on its alarm channel for {SILENT_FOR:.0f} seconds")
        if not self._closed:
            self._fault = fault
            # Whoever iterates may keep the object: the device must not keep the connection
            channel.close()
            self._stop_exchanging()
        return None

    def _stop_exchanging(self) -> None:
        """End the exchanges."""
        if self._exchanging is not None:
            self._exchanging.cancel()

    async def _exchange(self) -> None:
        """Tell the device now and then that the session is in use, whoever reads the alarms.

        One that fails is no reason to stop: a channel that broke says so by itself.
        """
        failing = False
        while True:
            await asyncio.sleep(EXCHANGE_EVERY)
            try:
                status, _ = await self._link.command(AlarmCommand.EXCHANGE)
                fault = fault_of(status)
            except HikvisionError as err:
                fault = err
            if fault is not None and not failing:
                _LOGGER.debug("The device did not take the exchange of the session: %s", detail(fault))
            failing = fault is not None


__all__ = [
    "EXCHANGE_EVERY",
    "SILENT_FOR",
    "AccessRecord",
    "AlarmChannel",
    "DeviceAlarm",
    "DocumentAlarm",
    "IntercomNotice",
    "IntercomRecord",
    "NoticeCode",
    "PortAlarm",
    "RawAlarm",
    "RecordCode",
]
