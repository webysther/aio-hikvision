"""The temperatures the colors of a thermal picture are spread over."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TemperatureRange:
    """The range of temperatures a thermal camera draws, in degrees Celsius (``TempRange``).

    The colors of its palette go from the lower limit to the upper one: a narrow range shows
    small differences.
    """

    automatic: bool | None
    """Whether the camera chooses the limits by what it sees; None when it does not say."""
    lower: float | None = None
    """The temperature of the first color; None when the device does not say."""
    upper: float | None = None
    """The temperature of the last color; None when the device does not say."""
