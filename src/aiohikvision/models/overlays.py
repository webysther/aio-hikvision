"""The date and the channel name a camera writes over its picture."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DateOverlay:
    """The date and time over the picture (``DateTimeOverlay``)."""

    enabled: bool | None = None
    """Whether they show."""
    position: tuple[int, int] | None = None
    """Where they are written, x and y, in the units of :attr:`PictureOverlays.screen`."""
    style: str | None = None
    """How the date is written, as the device names it: ``YYYY-MM-DD``, ``DD-MM-YYYY``, or with
    ``CHR-`` before it for the names in Chinese."""
    twelve_hours: bool | None = None
    """Whether the hours go to 12 (and not to 24)."""
    weekday: bool | None = None
    """Whether the day of the week is written too."""


@dataclass(frozen=True, slots=True)
class NameOverlay:
    """The name of the channel over the picture (``channelNameOverlay``)."""

    enabled: bool | None = None
    """Whether it shows."""
    position: tuple[int, int] | None = None
    """Where it is written, as that of the date."""
    name: str | None = None
    """The name; None when the document of the overlays does not hold it."""


@dataclass(frozen=True, slots=True)
class PictureOverlays:
    """What a channel writes over its picture besides the texts (:class:`~aiohikvision.TextOverlay`)."""

    date: DateOverlay | None = None
    """The date and time; None when the channel cannot write them."""
    name: NameOverlay | None = None
    """The channel's name; None when the channel cannot write it."""
    screen: tuple[int, int] | None = None
    """The width and height the positions count in (such as 704 by 480), whatever the resolution;
    None when the device does not say."""
