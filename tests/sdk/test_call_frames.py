"""The bytes of the calls of port 8000: those Hikvision's SDK sent and took on loopback."""

from __future__ import annotations

import pytest

from aiohikvision.sdk.call_frames import (
    END_OF_RING,
    KEEPALIVE_ANSWER,
    MOST_SIGNALS,
    RING_REQUEST,
    Apartment,
    RingFrame,
    RingStatus,
    call_signal,
    read_call_state,
    read_ring_frame,
    ring_signal,
)
from aiohikvision.services.intercom.call_signal import CallCommand
from aiohikvision.services.intercom.call_status import CallStatus

APARTMENT = Apartment(
    project=0x0101, building=0x0102, entrance=0x0103, floor=-2, room=0x0104, number=0x0105, unit=0x66
)
NUMBERED = bytes.fromhex("010101020103fffe0104010566")
"""The numbers of that apartment, as the SDK wrote them."""


def item(number: int, rest: bytes = b"", size: int = 136) -> bytes:
    """Build a signal as a device sends it."""
    return (size.to_bytes(2, "big") + bytes(2) + number.to_bytes(4, "big") + rest).ljust(136, b"\0")


def frame(status: int, content: bytes = b"") -> bytes:
    """Build a frame of a device."""
    return (8 + len(content)).to_bytes(4, "big") + status.to_bytes(4, "big") + content


def signals(*items: bytes, count: int | None = None) -> bytes:
    """Build a frame of a device that carries signals."""
    return frame(1001, (len(items) if count is None else count).to_bytes(4, "big") + b"".join(items))


# --------------------------------------------------------------- what is sent


def test_what_opens_a_ring() -> None:
    """The size of a structure with nothing in it."""
    assert bytes.fromhex("00840000") + bytes(128) == RING_REQUEST


def test_a_ring_of_an_apartment() -> None:
    """The frame the SDK writes for the same call."""
    sent = bytes.fromhex("00000090000000010088000000000000") + NUMBERED + bytes(115)
    assert ring_signal(CallCommand.REQUEST, APARTMENT) == sent


def test_a_ring_is_cancelled() -> None:
    """The frame the SDK writes for a signal without numbers."""
    sent = bytes.fromhex("00000090000000010088000000000001") + bytes(128)
    assert ring_signal(CallCommand.CANCEL) == sent


def test_the_frames_without_signals() -> None:
    """What the SDK answers a keepalive, and writes last."""
    assert KEEPALIVE_ANSWER.hex() == "0000000800002000"
    assert END_OF_RING.hex() == "0000000800002001"


@pytest.mark.parametrize(
    ("command", "number"),
    [(CallCommand.ANSWER, 2), (CallCommand.REJECT, 3), (CallCommand.HANG_UP, 5)],
)
def test_a_command_of_the_call(command: CallCommand, number: int) -> None:
    """The body the SDK sends, whatever size of buffer it is given and whatever else that holds."""
    assert call_signal(command) == bytes((0, 0x88, 0, 0, 0, 0, 0, number)) + bytes(128)


@pytest.mark.parametrize("wrong", [Apartment(room=-1), Apartment(floor=40000), Apartment(unit=256)])
def test_a_number_that_does_not_fit(wrong: Apartment) -> None:
    """It is refused before anything is sent, with its name."""
    with pytest.raises(ValueError, match="cannot carry"):
        ring_signal(CallCommand.REQUEST, wrong)


# --------------------------------------------------------- what a device sends


@pytest.mark.parametrize(
    ("number", "signal"),
    [
        (0, CallCommand.REQUEST),
        (1, CallCommand.CANCEL),
        (2, CallCommand.ANSWER),
        (3, CallCommand.REJECT),
        (4, CallCommand.BELL_TIMEOUT),
        (5, CallCommand.HANG_UP),
        (6, CallCommand.DEVICE_ON_CALL),
        (7, CallCommand.DEVICE_ON_CALL),
    ],
)
def test_a_signal(number: int, signal: CallCommand) -> None:
    """The frame from which the SDK's callback got this ``dwCmdType``."""
    assert read_ring_frame(signals(item(number, NUMBERED))) == RingFrame(RingStatus.WAIT, (signal,))


def test_several_signals_in_a_frame() -> None:
    """Each was a call of the SDK's callback, as many as the frame counts."""
    both = (item(2), item(5))
    assert read_ring_frame(signals(*both)).signals == (CallCommand.ANSWER, CallCommand.HANG_UP)
    assert read_ring_frame(signals(*both, count=1)).signals == (CallCommand.ANSWER,)
    many = signals(*[item(2)] * (MOST_SIGNALS + 1))
    assert len(read_ring_frame(many).signals) == MOST_SIGNALS


@pytest.mark.parametrize(
    "nothing",
    [
        item(99),  # a signal unknown
        item(2, size=132),  # another size: the SDK hands nothing to its callback
        item(2)[:7],  # cut short
    ],
)
def test_a_signal_that_says_nothing(nothing: bytes) -> None:
    """It is left out, and the ring goes on."""
    assert read_ring_frame(signals(nothing)) == RingFrame(RingStatus.WAIT)


def test_a_signal_cut_after_what_it_says() -> None:
    """The SDK takes one without its last bytes."""
    assert read_ring_frame(signals(item(2)[:8])).signals == (CallCommand.ANSWER,)


def test_the_statuses() -> None:
    """The ring goes on for two of them; any other is the failure the SDK's callback told."""
    assert read_ring_frame(frame(1001)) == RingFrame(RingStatus.WAIT)
    assert read_ring_frame(frame(1000)) == RingFrame(RingStatus.DONE)
    assert not read_ring_frame(frame(1000)).failed
    for status in (0, 1, 1002, 1003):
        assert read_ring_frame(frame(status, bytes(140))) == RingFrame(status)
        assert read_ring_frame(frame(status)).failed


def test_a_frame_too_short() -> None:
    """It says nothing, and is no failure."""
    assert read_ring_frame(bytes.fromhex("00000006ffff")) == RingFrame(None)
    assert not RingFrame(None).failed


@pytest.mark.parametrize(
    ("number", "status"),
    [(0, None), (1, CallStatus.IDLE), (2, CallStatus.RINGING), (3, CallStatus.ON_CALL), (4, None)],
)
def test_where_the_call_stands(number: int, status: CallStatus | None) -> None:
    """The byte the SDK hands on as ``byCallStatus``."""
    assert read_call_state(bytes((0, 0x84, 0, 0, number)) + bytes(127)) is status


def test_an_answer_without_a_state() -> None:
    """It says nothing."""
    assert read_call_state(b"") is None
    assert read_call_state(bytes(4)) is None
