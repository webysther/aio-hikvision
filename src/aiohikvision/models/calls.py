"""Where a door station's call stands: idle, ringing or in a call."""

from __future__ import annotations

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
