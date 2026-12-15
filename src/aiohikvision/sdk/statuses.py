"""What the status of an answer of port 8000 means: the fault of the library it stands for.

How it was found: a stand-in device answered Hikvision's SDK (6.1) with each status from 0 to 4000,
and ``NET_DVR_GetLastError`` was read after each. The number it gives is the same for every command
tried (a notice, a door, a configuration, an ability), and it is the status itself but for those of
:data:`SDK_ERRORS`.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING, Final

from aiohikvision.isapi.wire.faults import DeviceRejected, Forbidden, LockedOut, Unsupported
from aiohikvision.sdk.frames import Status

if TYPE_CHECKING:
    from aiohikvision.errors import HikvisionError

# fmt: off
SDK_ERRORS: Final[dict[int, int]] = {
    0x00: 9, 0x01: 0, 0x03: 1, 0x04: 2, 0x05: 13, 0x07: 4, 0x08: 15, 0x09: 16, 0x0A: 16, 0x0B: 20,
    0x0C: 19, 0x0D: 23, 0x0E: 11, 0x0F: 18, 0x10: 22, 0x11: 14, 0x12: 5, 0x16: 48, 0x17: 49, 0x1E: 47,
    0x1F: 52, 0x20: 28, 0x21: 29, 0x22: 55, 0x23: 55, 0x24: 56, 0x25: 54, 0x26: 57, 0x27: 0, 0x2A: 90,
    0x2B: 59, 0x2C: 60, 0x2D: 61, 0x2E: 62, 0x2F: 63, 0x30: 78, 0x31: 79, 0x32: 80, 0x33: 81, 0x34: 82,
    0x35: 83, 0x36: 86, 0x39: 91, 0x3C: 92, 0x3D: 93, 0x3E: 94, 0x3F: 95, 0x40: 87, 0x43: 99, 0x47: 1103,
    0x64: 0, 0x3BB: 0,
}
# fmt: on
"""The error number the SDK gives for the statuses that are not their own number. 0 for another status
than 0x01 is the SDK's too: its call fails, and it has no number for why."""

_UNSUPPORTED: Final[dict[int, str]] = {
    0x0D: "the device does not support it",
    0x39: "the channel does not support it",
    0x5B: "the channel does not support it",
    0xE6: "the operation is not supported",
    1906: "the operation is not supported",
    1959: "unlocking from afar is not enabled",
}
_FORBIDDEN: Final[dict[int, str]] = {
    0x02: "the account has no permission for it",
    0x04: "the account has no permission for it",
    0x05: "the account has no permission for this operation",
}
_BUSY: Final[dict[int, str]] = {
    0x12: "too many clients are connected",
    Status.BUSY: "the device is busy",
    Status.ISAPI_BUSY: "the device is busy",
    0x1F: "too many users are logged in",
    0x2A: "the device is backing up",
    0x5A: "the device is backing up",
    780: "the station is busy",
    1224: "the device is in a call",
    1358: "the device is in a broadcast",
    1954: "a call is in progress",
    1958: "the lock is busy",
}
_NO_MEMORY: Final[dict[int, str]] = {
    0x1C: "the device has no resources left for it",
    0x20: "the device has no resources left for it",
    0x29: "the device could not allocate resources for it",
}
_WRONG_PARAMETER: Final[dict[int, str]] = {
    0x06: "the device takes another version of the command",
    0x07: "the device has no such channel",
    0x0E: "the device takes no such data",
    0xE0: "a parameter is wrong",
    1917: "the device has no such door",
}
_FAILED: Final[dict[int, str]] = {
    0x03: "the device refuses the account",
    0x0F: "the channel is in an abnormal state",
    0x11: "the device took too long to do it",
    0x1D: "the device failed to do it",
    Status.NO_SESSION: "the session ended",
    Status.DEVICE_ERROR: "the device failed to do it",
    Status.BAD_CHECKSUM: "the device refuses the checksum of the command",
    0xFA: "the device is not activated",
    1950: "the communication with the door station failed",
    1951: "the room number is not configured",
    1952: "there is no call",
    1956: "the lock did not switch",
    1957: "the lock took too long to switch",
}
"""Every other status with a meaning worth saying: trying again changes nothing."""

_REFUSED: Final[tuple[tuple[dict[int, str], HTTPStatus, str | None], ...]] = (
    (_BUSY, HTTPStatus.SERVICE_UNAVAILABLE, "deviceBusy"),
    (_NO_MEMORY, HTTPStatus.SERVICE_UNAVAILABLE, "noMemory"),
    (_WRONG_PARAMETER, HTTPStatus.BAD_REQUEST, "badParameters"),
    (_FAILED, HTTPStatus.BAD_REQUEST, None),
)
"""The HTTP status and ``subStatusCode`` a device refuses with over ISAPI for the same reason: what
:attr:`~aiohikvision.isapi.wire.faults.DeviceRejected.retryable` is judged by."""


def sdk_error(status: int) -> int:
    """Return the number Hikvision's SDK gives a status: the one its manuals and other projects name."""
    return SDK_ERRORS.get(status, status)


def _said(status: int, why: str) -> str:
    """Word a refusal, with the two numbers to look it up by."""
    return f"{why} (port 8000 answered with status {status:#x}, the SDK's error {sdk_error(status)})"


def fault_of(status: int) -> HikvisionError | None:
    """Return the fault a status stands for; None for a command that was done.

    A status this library knows nothing about is a
    :class:`~aiohikvision.isapi.wire.faults.DeviceRejected` that names its number.
    """
    if status == Status.OK:
        return None
    if status == Status.LOCKED:
        return LockedOut(_said(status, "the account or the address is locked"))
    if why := _UNSUPPORTED.get(status):
        return Unsupported(_said(status, why))
    if why := _FORBIDDEN.get(status):
        return Forbidden(_said(status, why))
    for words, http_status, sub_status in _REFUSED:
        if why := words.get(status):
            return DeviceRejected(_said(status, why), http_status, sub_status)
    return DeviceRejected(_said(status, "the device refused it"), HTTPStatus.BAD_REQUEST)


__all__ = ["SDK_ERRORS", "fault_of", "sdk_error"]
