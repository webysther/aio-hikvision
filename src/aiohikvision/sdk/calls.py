"""The calls of port 8000: ring an indoor station, command the call it is in, read where it stands.

::

    async with Ring(link, Apartment(room=3, floor=2, building=1)) as ring:
        match await ring.wait(within=60):  # TimeoutError: nobody did anything yet
            case CallCommand.ANSWER:
                ...  # talk (VoiceTalk); ring.wait() then tells when they hang up
            case CallCommand.REJECT | CallCommand.BELL_TIMEOUT | CallCommand.DEVICE_ON_CALL:
                ...  # the call is over

The words are those of ISAPI (:class:`CallCommand`, :class:`CallStatus`), whichever way they travel. No
ISAPI request is known to ring an indoor station: this port is the only way. The others have one, for the
devices that take it.
"""

from __future__ import annotations

import asyncio
from http import HTTPStatus
from typing import TYPE_CHECKING, Final, Self

from aiohikvision.errors import HikvisionError
from aiohikvision.isapi.wire.faults import DeviceRejected, Unreachable
from aiohikvision.isapi.wire.scrub import scrubbed_logger
from aiohikvision.sdk.call_frames import (
    END_OF_RING,
    KEEPALIVE_ANSWER,
    RING_REQUEST,
    Apartment,
    CallPortCommand,
    RingStatus,
    call_signal,
    read_call_state,
    read_ring_frame,
    ring_signal,
)
from aiohikvision.sdk.statuses import fault_of
from aiohikvision.services.intercom.call_signal import CallCommand
from aiohikvision.services.intercom.call_status import CallStatus

if TYPE_CHECKING:
    from types import TracebackType

    from aiohikvision.sdk.link import SdkLink
    from aiohikvision.sdk.session import Channel

_LOGGER = scrubbed_logger(__name__)

SILENT_FOR: Final = 60.0
"""Seconds without a frame after which a device that sent keepalives is gone. The SDK reports a failure at
30 and at every 5 more, yet goes on reading: twice as long leaves room for one keepalive lost. One that
never sent any is waited for, since its silence says nothing."""
CLOSE_WITHIN: Final = 0.1
"""Seconds the device has to close the connection once told that the ring ended: what the SDK leaves it."""

_ENDINGS: Final = frozenset(
    {
        CallCommand.CANCEL,
        CallCommand.REJECT,
        CallCommand.BELL_TIMEOUT,
        CallCommand.HANG_UP,
        CallCommand.DEVICE_ON_CALL,
    }
)
"""The signals after which there is no call any more."""


class Ring:
    """A call to an indoor station, from its first ring to its end; use it in ``async with``.

    Leaving it ends the call, whatever its stage and however it is left: it cancels the ring nobody
    answered yet and hangs up the one somebody did. One ring is one call: make another to ring again.
    """

    def __init__(self, link: SdkLink, apartment: Apartment | None = None) -> None:
        """Prepare a call to an apartment; nothing rings yet (:meth:`open`).

        Without one all its numbers are 0: the indoor station the link is connected to. Raise
        ``ValueError`` for a number the call cannot carry.
        """
        self._link = link
        self._apartment = apartment
        self._request = ring_signal(CallCommand.REQUEST, apartment)
        self._opened = False
        self._channel: Channel | None = None
        self._listening: asyncio.Task[None] | None = None
        # What the other side did, in order; the last one, which ends the call, stays for who asks again
        self._signals: asyncio.Queue[CallCommand | HikvisionError] = asyncio.Queue()
        self._answered = False
        self._over = False

    @property
    def answered(self) -> bool:
        """Return whether somebody answered, even if the call is over since."""
        return self._answered

    @property
    def over(self) -> bool:
        """Return whether the call ended, on either side, or was lost."""
        return self._over

    async def open(self) -> None:
        """Make the indoor station ring (a write); raise the fault of a device that refuses."""
        if self._opened:
            msg = "this ring was opened already: make another"
            raise RuntimeError(msg)
        self._opened = True
        status, _, channel = await self._link.open_channel(CallPortCommand.RING, RING_REQUEST, changes=True)
        if (fault := fault_of(status)) is not None:
            self._over = True
            channel.close()
            raise fault
        self._channel = channel
        self._listening = asyncio.create_task(self._listen(channel))
        try:
            await channel.send(self._request)
        except BaseException:
            # It may have left already: the indoor station must not ring for nobody
            await self.close()
            raise

    async def wait(self, within: float | None = None) -> CallCommand:
        """Wait for the next thing the other side does, and return it.

        ``ANSWER``: the call began, and the next signal is its end. ``REJECT``, ``BELL_TIMEOUT`` (nobody
        answered), ``DEVICE_ON_CALL`` (busy), ``HANG_UP`` and ``CANCEL``: it is over, and asking again
        returns the same. ``within``: seconds to wait, after which :class:`TimeoutError` says that nothing
        happened and the call goes on. A call lost with its connection, or that the device gives up,
        raises its fault.
        """
        async with asyncio.timeout(within):
            signal = await self._signals.get()
        if isinstance(signal, HikvisionError) or signal in _ENDINGS:
            self._signals.put_nowait(signal)
        if isinstance(signal, HikvisionError):
            raise signal
        return signal

    async def close(self) -> None:
        """End the call, if it goes on, and the connection: cancel the ring, or hang up once answered.

        It never raises for a connection that is already gone: there is nothing left to end.
        """
        channel, listening = self._channel, self._listening
        if channel is None or listening is None:
            return
        self._listening = None
        goodbye = b"" if self._over else self._goodbye()
        self._finish(CallCommand.HANG_UP if self._answered else CallCommand.CANCEL)
        try:
            await channel.send(goodbye + END_OF_RING)
            await asyncio.wait({listening}, timeout=CLOSE_WITHIN)
        except HikvisionError as err:
            _LOGGER.debug("The ring was lost before it was closed: %r", err)
        finally:
            listening.cancel()
            channel.close()

    async def __aenter__(self) -> Self:
        """Make it ring."""
        await self.open()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """End the call."""
        await self.close()

    def _goodbye(self) -> bytes:
        """Build what ends the call at its stage: a ring can be cancelled only before its answer."""
        return ring_signal(CallCommand.HANG_UP if self._answered else CallCommand.CANCEL, self._apartment)

    def _finish(self, ending: CallCommand | HikvisionError) -> None:
        """Note how the call ended, for whoever waits; only the first ending counts."""
        if not self._over:
            self._over = True
            self._signals.put_nowait(ending)

    async def _listen(self, channel: Channel) -> None:
        """Note what the other side does and answer the keepalives, whoever waits, until the call ends."""
        try:
            await self._follow(channel)
        except HikvisionError as err:
            self._finish(err)
        except TimeoutError:
            self._finish(Unreachable(f"the device said nothing for {SILENT_FOR:.0f} seconds during the call"))

    async def _follow(self, channel: Channel) -> None:
        """Read the frames of the device until one ends the call."""
        keeps_alive = False
        while True:
            frame = read_ring_frame(await channel.receive(SILENT_FOR if keeps_alive else None))
            if frame.failed:
                msg = f"the device gave the call up (status {frame.status})"
                raise DeviceRejected(msg, HTTPStatus.BAD_REQUEST)
            if frame.status == RingStatus.WAIT:
                keeps_alive = keeps_alive or not frame.signals
                await channel.send(KEEPALIVE_ANSWER)
            for signal in frame.signals:
                _LOGGER.debug("The other side of the ring: %s", signal)
                if signal in _ENDINGS:
                    self._finish(signal)
                    return
                self._answered = self._answered or signal is CallCommand.ANSWER
                self._signals.put_nowait(signal)


async def send_call_signal(link: SdkLink, command: CallCommand) -> None:
    """Send the call the device is in a command (a write): ``ANSWER``, ``REJECT`` or ``HANG_UP``.

    What :func:`aiohikvision.services.intercom.call_signal.send_call_signal` does over ISAPI; the
    device's refusal is raised as its fault.
    """
    status, _ = await link.command(CallPortCommand.SIGNAL, call_signal(command), changes=True)
    if (fault := fault_of(status)) is not None:
        raise fault


async def read_call_status(link: SdkLink) -> CallStatus | None:
    """Read whether the device is idle, ringing or in a call; None when it says nothing known.

    The device's refusal is raised as its fault.
    """
    status, body = await link.command(CallPortCommand.STATUS)
    if (fault := fault_of(status)) is not None:
        raise fault
    return read_call_state(body)


__all__ = [
    "CLOSE_WITHIN",
    "SILENT_FOR",
    "Apartment",
    "CallCommand",
    "CallStatus",
    "Ring",
    "read_call_status",
    "send_call_signal",
]
