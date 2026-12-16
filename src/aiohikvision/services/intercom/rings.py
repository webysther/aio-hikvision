"""The rings of a door station, from its call status alone: that it rings, then answered or missed.

A door station that calls an indoor station or a phone does not say whether anybody answered. Its
call status goes from ringing to a call in both cases: nobody answering, the "call" is the
visitor leaving a message. What differs is how long it rang, which is all there is to tell by.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Final

from aiohikvision.models.calls import CallStatus, Ring, RingState

UNANSWERED_AFTER: Final = timedelta(seconds=29)
"""A ring this long was not answered. A DS-KB8113-IME1(B) (V2.2.60) was measured to ring 31.0 to 31.2
seconds by itself, and 4.4 and 13.0 when answered; none of its settings says that time. The two
seconds less are for the time between two reads."""
READ_EVERY: Final = 1.0
"""Seconds between two reads of the call status: short for a ring of half a minute, and one light GET."""
FAILED_READS: Final = 3
"""Reads of the status in a row that fail before the failure is raised."""


class RingTimeline:
    """Tells the rings of a door station from its call status over time. Pure: it reads nothing."""

    def __init__(self, unanswered_after: timedelta = UNANSWERED_AFTER) -> None:
        """Count as missed a ring that lasts ``unanswered_after``."""
        self.unanswered_after = unanswered_after
        self.status: CallStatus | None = None
        """The last status seen; None before the first."""
        self._began: float | None = None

    def follow(self, status: CallStatus, at: float) -> Ring | None:
        """Take the status read ``at`` a time, in seconds of any clock that only goes forward.

        Return what it tells: a ring that starts, or how the one going on ended; None otherwise.
        A ring already going on at the first status is left out: it may be about to end.
        """
        before, self.status = self.status, status
        if status is before:
            return None
        if status is CallStatus.RINGING:
            if before is None:
                return None
            self._began = at
            return Ring(RingState.RINGING)
        began, self._began = self._began, None
        if began is None:
            return None
        lasted = timedelta(seconds=at - began)
        answered = status is CallStatus.ON_CALL and lasted < self.unanswered_after
        return Ring(RingState.ANSWERED if answered else RingState.MISSED, lasted)
