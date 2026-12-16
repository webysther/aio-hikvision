"""Where a door station's call stands: idle, ringing or in a call."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta  # the dataclasses read their annotations

from aiohikvision.models._coded import CodedEnum, coded


@coded(IDLE=1, RINGING=2, ON_CALL=3)
class CallStatus(CodedEnum):
    """Where a door station's call stands: ``/ISAPI/VideoIntercom/callStatus`` says it, and the cloud."""

    IDLE = "idle"
    RINGING = "ringing"
    ON_CALL = "on_call"

    @classmethod
    def of(cls, written: str | None) -> CallStatus | None:
        """Return the status a door station wrote; None for one it did not, or one unknown."""
        return next((status for status in cls if status.value == written), None)


@coded(RINGING=1, ANSWERED=2, MISSED=3)
class RingState(CodedEnum):
    """How a ring of a door station stands, told from its call status alone."""

    RINGING = "ringing"
    """It just started."""
    ANSWERED = "answered"
    """Somebody answered, on an indoor station or a phone: the status does not say which."""
    MISSED = "missed"
    """Nobody did: it rang to the end, or stopped without a call (refused, or the visitor gave up)."""


@dataclass(frozen=True, slots=True)
class Ring:
    """A ring of a door station: that it started, then how it ended."""

    state: RingState
    """How it stands."""
    lasted: timedelta | None = None
    """How long it rang, to about the time between two reads; None while it rings."""
