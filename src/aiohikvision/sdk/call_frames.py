"""The bytes of the calls of port 8000: ringing an indoor station, the call's commands, its state.

Numbers are big-endian. The requests are those Hikvision's SDK (6.1) sends on loopback, byte for byte;
the answers are those it reads into the fields of its structures, or hands to its caller's callback.
Nothing here reads or writes a socket.

A ring keeps its connection open, and its frames have a header of their own. Those of the SDK have their
length, then how many signals they carry. Those of the device have their length, then a
:class:`RingStatus`, then how many signals and the signals. Each signal is the same 136 bytes both ways.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from enum import IntEnum
from typing import Final

from aiohikvision.services.intercom.call_signal import CallCommand
from aiohikvision.services.intercom.call_status import CallStatus


class CallPortCommand(IntEnum):
    """The commands of the calls, with the number the SDK's manual gives each."""

    RING = 0x0012601E
    """A call over a connection that stays open (``NET_DVR_StartRemoteConfig`` 16032)."""
    STATUS = 0x00126020
    """Where its call stands (``NET_DVR_GetDeviceStatus`` 16034)."""
    SIGNAL = 0x00126022
    """A command of the call it is in (``NET_DVR_SetDVRConfig`` 16036)."""


# ------------------------------------------------------------------ signals

_SIGNAL: Final = struct.Struct(">HxxIHHHhHHB115x")
"""One signal: its size, its version (0), what it says, then who is called: the project, the building, the
entrance, the floor (the only one that may be below 0), the room, which station and its kind."""
_ITEM_HEAD: Final = struct.Struct(">HxxI")
"""What is read of a signal: its size and what it says."""

_NUMBERS: Final[dict[CallCommand, int]] = {
    CallCommand.REQUEST: 0,
    CallCommand.CANCEL: 1,
    CallCommand.ANSWER: 2,
    CallCommand.REJECT: 3,
    CallCommand.BELL_TIMEOUT: 4,
    CallCommand.HANG_UP: 5,
    CallCommand.DEVICE_ON_CALL: 6,
}
"""The number of each signal (``dwCmdType``), from the SDK's manual."""
_CLIENT_ON_CALL: Final = 7
"""The other number for a side that is busy: the manual tells the device (6) from its client (7)."""
_SIGNALS: Final[dict[int, CallCommand]] = {
    **{number: signal for signal, number in _NUMBERS.items()},
    _CLIENT_ON_CALL: CallCommand.DEVICE_ON_CALL,
}


@dataclass(frozen=True, slots=True)
class Apartment:
    """Who a ring is for, by the numbers of the building's intercom; 0 for those that are not set.

    All of them 0 is what the Hikvision Doorbell add-on sends an indoor station to make it ring itself.
    """

    room: int = 0
    floor: int = 0
    """Below 0 for a basement."""
    entrance: int = 0
    """The unit of the building: one of its entrances."""
    building: int = 0
    project: int = 0
    """The community, from 0 to 9."""
    number: int = 0
    """Which of the stations of the apartment, from 0: the main one."""
    unit: int = 0
    """What the station called is (``byUnitType``), which the SDK's manual does not explain."""


def call_signal(signal: CallCommand, apartment: Apartment | None = None) -> bytes:
    """Build a signal: the body of :attr:`CallPortCommand.SIGNAL`, or what a frame of a ring carries.

    Raise ``ValueError`` for a number of the apartment that its field cannot hold.
    """
    to = apartment or Apartment()
    try:
        return _SIGNAL.pack(
            _SIGNAL.size,
            _NUMBERS[signal],
            to.project,
            to.building,
            to.entrance,
            to.floor,
            to.room,
            to.number,
            to.unit,
        )
    except struct.error as err:
        msg = f"{apartment} has a number the call cannot carry: {err}"
        raise ValueError(msg) from err


# -------------------------------------------------------------------- ring

_CONDITION: Final = struct.Struct(">Hxx128x")
"""What opens a ring: its size and nothing else, as the SDK's structure has only reserved bytes."""
RING_REQUEST: Final = _CONDITION.pack(_CONDITION.size)
"""The body of :attr:`CallPortCommand.RING`. It rings nobody yet: a signal on the connection does."""

_LENGTH: Final = 4
_NUMBER: Final = struct.Struct(">I")
_SENT_HEAD: Final = struct.Struct(">II")
"""The header of what is sent: the length, then how many signals, or what the frame is."""
_ONE_SIGNAL: Final = 1
_FIRST_SIGNAL_AT: Final = 12
"""Where the signals of a device's frame start: after the length, the status and how many they are."""
MOST_SIGNALS: Final = 128
"""How many signals the SDK takes in one frame: it stops reading the connection at one with more."""

KEEPALIVE_ANSWER: Final = _SENT_HEAD.pack(_SENT_HEAD.size, 0x2000)
"""What the SDK writes back to every :attr:`RingStatus.WAIT` of the device."""
END_OF_RING: Final = _SENT_HEAD.pack(_SENT_HEAD.size, 0x2001)
"""What the SDK writes before it closes the connection."""


class RingStatus(IntEnum):
    """What a frame of the device says about the ring; any other status is its failure, for the SDK."""

    DONE = 1000
    """What was asked is done. The SDK does not answer it, and goes on reading."""
    WAIT = 1001
    """The ring goes on: alone it is a keepalive, and it carries the signals. The SDK answers it."""


@dataclass(frozen=True, slots=True)
class RingFrame:
    """What a frame of the device says."""

    status: int | None
    """One of :class:`RingStatus`, or a failure; None for a frame too short to say."""
    signals: tuple[CallCommand, ...] = ()
    """What the other side did, in order; those this library does not know are left out."""

    @property
    def failed(self) -> bool:
        """Return whether the device gave the ring up."""
        return self.status is not None and self.status not in RingStatus


def ring_signal(signal: CallCommand, apartment: Apartment | None = None) -> bytes:
    """Build the frame that says a signal to the other side of a ring."""
    item = call_signal(signal, apartment)
    return _SENT_HEAD.pack(_SENT_HEAD.size + len(item), _ONE_SIGNAL) + item


def _read_signal(item: bytes) -> CallCommand | None:
    """Read one signal; None for one unknown, cut short, or of another size, which the SDK drops too."""
    if len(item) < _ITEM_HEAD.size:
        return None
    size, number = _ITEM_HEAD.unpack_from(item)
    return _SIGNALS.get(number) if size == _SIGNAL.size else None


def read_ring_frame(frame: bytes) -> RingFrame:
    """Read a frame of the device, its length included; what it does not say is left out."""
    if len(frame) < _LENGTH + _NUMBER.size:
        return RingFrame(None)
    (status,) = _NUMBER.unpack_from(frame, _LENGTH)
    if status not in RingStatus or len(frame) < _FIRST_SIGNAL_AT:
        return RingFrame(status)
    (count,) = _NUMBER.unpack_from(frame, _LENGTH + _NUMBER.size)
    items = (
        frame[at : at + _SIGNAL.size]
        for at in range(_FIRST_SIGNAL_AT, len(frame), _SIGNAL.size)[: min(count, MOST_SIGNALS)]
    )
    signals = (_read_signal(item) for item in items)
    return RingFrame(status, tuple(signal for signal in signals if signal is not None))


# ------------------------------------------------------------------ status

_STATUS_AT: Final = 4
"""Where the state of the call is in the answer, after its size and version."""
_STATUSES: Final[dict[int, CallStatus]] = {
    1: CallStatus.IDLE,
    2: CallStatus.RINGING,
    3: CallStatus.ON_CALL,
}
"""The states by their number (``byCallStatus``). The SDK hands the byte on as it comes and its manuals do
not list the values: these follow the order in which ISAPI lists them, and no device confirmed them yet."""


def read_call_state(body: bytes) -> CallStatus | None:
    """Read the answer to :attr:`CallPortCommand.STATUS`; None when it says nothing known."""
    return _STATUSES.get(body[_STATUS_AT]) if len(body) > _STATUS_AT else None


__all__ = [
    "END_OF_RING",
    "KEEPALIVE_ANSWER",
    "MOST_SIGNALS",
    "RING_REQUEST",
    "Apartment",
    "CallPortCommand",
    "RingFrame",
    "RingStatus",
    "call_signal",
    "read_call_state",
    "read_ring_frame",
    "ring_signal",
]
