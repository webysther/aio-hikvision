"""What the statuses of port 8000 mean, against the numbers Hikvision's SDK gives them."""

from __future__ import annotations

import pytest

from aiohikvision.isapi.wire.faults import DeviceRejected, Forbidden, LockedOut, Unsupported
from aiohikvision.sdk.frames import Status
from aiohikvision.sdk.statuses import SDK_ERRORS, fault_of, sdk_error


@pytest.mark.parametrize(
    ("status", "number"),
    [
        (0x02, 2),  # NET_DVR_NOENOUGHPRI
        (0x07, 4),  # NET_DVR_CHANNEL_ERROR
        (0x0D, 23),  # NET_DVR_NOSUPPORT
        (0x18, 24),  # NET_DVR_BUSY
        (0x1E, 47),  # NET_DVR_USERNOTEXIST
        (0x21, 29),  # NET_DVR_DVROPRATEFAILED
        (0x97, 151),
        (0x99, 153),  # NET_DVR_USER_LOCKED
        (1958, 1958),  # NET_DVR_ERR_LOCK_DEVICE_BUSY
    ],
)
def test_the_number_the_sdk_gives(status: int, number: int) -> None:
    """``NET_DVR_GetLastError`` after an answer of that status."""
    assert sdk_error(status) == number


def test_only_the_statuses_that_differ_are_listed() -> None:
    """Every other one is its own number."""
    assert all(status != number for status, number in SDK_ERRORS.items())


def test_a_command_that_was_done() -> None:
    """There is no fault."""
    assert fault_of(Status.OK) is None


@pytest.mark.parametrize(
    ("status", "fault"),
    [
        (0x0D, Unsupported),
        (0x5B, Unsupported),
        (0x02, Forbidden),
        (0x05, Forbidden),
        (0x99, LockedOut),
        (0x18, DeviceRejected),
        (0x0E, DeviceRejected),
    ],
)
def test_a_refusal_says_why(status: int, fault: type[Exception]) -> None:
    """As over HTTP, with both numbers to look it up by."""
    err = fault_of(status)
    assert type(err) is fault
    assert f"status {status:#x}, the SDK's error {sdk_error(status)}" in str(err)


@pytest.mark.parametrize(
    ("status", "http_status", "sub_status", "retryable"),
    [
        (0x18, 503, "deviceBusy", True),
        (0x1C, 503, "noMemory", True),
        (0x0E, 400, "badParameters", False),
        (0x21, 400, None, False),
        (0x7777, 400, None, False),  # one nobody knows
    ],
)
def test_whether_to_try_again(status: int, http_status: int, sub_status: str | None, retryable: bool) -> None:
    """Only a device with something else to do may take it later."""
    err = fault_of(status)
    assert isinstance(err, DeviceRejected)
    assert (err.status, err.sub_status, err.retryable) == (http_status, sub_status, retryable)
