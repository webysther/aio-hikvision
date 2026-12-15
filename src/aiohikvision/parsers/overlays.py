"""The date and channel name overlays, as ISAPI writes them (``VideoOverlay``)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from aiohikvision.models.overlays import DateOverlay, NameOverlay, PictureOverlays
from aiohikvision.parsers.areas import parse_screen

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.xmlview import XmlNode

OVERLAYS: Final = "/ISAPI/System/Video/inputs/channels/{channel}/overlays"
DATE: Final = "DateTimeOverlay"
NAME: Final = "channelNameOverlay"
TWELVE_HOURS: Final = "12hour"
TWENTY_FOUR_HOURS: Final = "24hour"


def parse_overlays(document: XmlNode) -> PictureOverlays:
    """Return the date and name overlays of a channel."""
    date, name = document.first(DATE), document.first(NAME)
    return PictureOverlays(
        _date(date) if date is not None else None,
        NameOverlay(name.flag("enabled"), _position(name), name.text("name")) if name is not None else None,
        parse_screen(document),
    )


def _date(node: XmlNode) -> DateOverlay:
    """Return the overlay of the date and time."""
    hours = node.text("timeStyle")
    return DateOverlay(
        node.flag("enabled"),
        _position(node),
        node.text("dateStyle"),
        None if hours is None else hours.lower() == TWELVE_HOURS,
        node.flag("displayWeek"),
    )


def _position(node: XmlNode) -> tuple[int, int] | None:
    """Return where an overlay is written; None without both its coordinates."""
    x, y = node.numeric("positionX"), node.numeric("positionY")
    return (x, y) if x is not None and y is not None else None


def position_edits(element: str, position: tuple[int, int] | None) -> dict[str, str]:
    """Return what moves an overlay; nothing without a position."""
    if position is None:
        return {}
    return {f"{element}/positionX": str(position[0]), f"{element}/positionY": str(position[1])}
