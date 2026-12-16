"""The rings of a door station, from its call status alone."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from aiohikvision import CallStatus, Intercom, Ring, RingState
from aiohikvision.isapi.wire.faults import BadCredentials, Unreachable, Unsupported
from aiohikvision.services.intercom.rings import RingTimeline

if TYPE_CHECKING:
    from collections.abc import Iterable

IDLE, RINGING, ON_CALL = CallStatus.IDLE, CallStatus.RINGING, CallStatus.ON_CALL


def told(*statuses: tuple[CallStatus, float], timeline: RingTimeline | None = None) -> list[Ring]:
    """Return what a timeline tells of statuses, each with its time."""
    timeline = timeline or RingTimeline()
    return [ring for status, at in statuses if (ring := timeline.follow(status, at)) is not None]


@pytest.mark.parametrize(
    ("rang", "state"), [(4.4, "answered"), (13.0, "answered"), (31.0, "missed"), (31.2, "missed")]
)
def test_the_rings_measured(rang: float, state: str) -> None:
    """Those of a DS-KB8113-IME1(B): the call that follows a ring nobody answers is a message."""
    rings = told((IDLE, 0), (RINGING, 10), (RINGING, 11), (ON_CALL, 10 + rang), (IDLE, 60))
    assert rings == [Ring(RingState.RINGING), Ring(RingState(state), timedelta(seconds=rang))]


def test_a_ring_without_a_call_was_missed() -> None:
    """It was refused, or the visitor gave up."""
    assert [ring.state for ring in told((IDLE, 0), (RINGING, 1), (IDLE, 5))] == [
        RingState.RINGING,
        RingState.MISSED,
    ]


def test_a_ring_already_going_on_is_left_out() -> None:
    """When it began is not known, so neither is how it ended; the next one is told."""
    assert told((RINGING, 0), (ON_CALL, 3), (IDLE, 9)) == []
    assert told((RINGING, 0), (IDLE, 3), (RINGING, 9)) == [Ring(RingState.RINGING)]


def test_another_time_for_another_door_station() -> None:
    """One that rings for a minute, set so."""
    timeline = RingTimeline(timedelta(seconds=58))
    assert told((IDLE, 0), (RINGING, 1), (ON_CALL, 41), timeline=timeline)[-1].state is RingState.ANSWERED


class Door(Intercom):
    """A door station whose call status is read from a list, the last failure kept."""

    def __init__(self, *statuses: CallStatus | Exception | None) -> None:
        self.statuses = list(statuses)

    async def call_status(self) -> CallStatus | None:
        """Return the next status."""
        status = self.statuses.pop(0)
        if isinstance(status, Exception):
            raise status
        return status


async def _states(door: Door, take: int) -> list[RingState]:
    states = []
    rings = door.rings(every=0)
    async for ring in rings:
        states.append(ring.state)
        if len(states) == take:
            break
    await rings.aclose()
    return states


async def test_watching_the_rings() -> None:
    """A read that fails or says nothing now and then is passed over."""
    away = Unreachable("gone")
    door = Door(IDLE, away, away, RINGING, None, away, ON_CALL)
    assert await _states(door, 2) == [RingState.RINGING, RingState.ANSWERED]


@pytest.mark.parametrize(
    ("statuses", "fault"),
    [
        ([None], Unsupported),
        ([IDLE, Unreachable("a"), Unreachable("b"), Unreachable("c")], Unreachable),
        ([IDLE, BadCredentials("refused")], BadCredentials),
    ],
)
async def test_what_ends_the_watch(
    statuses: Iterable[CallStatus | Exception | None], fault: type[Exception]
) -> None:
    """No call status at all, three failures in a row, or a refused account, which is never tried again."""
    door = Door(*statuses)
    with pytest.raises(fault):
        await _states(door, 1)
    assert door.statuses == []
