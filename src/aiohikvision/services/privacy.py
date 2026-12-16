"""Hiding the whole picture of a camera by the privacy mask, and showing it again.

The masks are drawn by a person, on the camera's web page. One that covers the picture can serve
as a switch of it; the library draws none, and leaves the others alone.
"""

from __future__ import annotations

from dataclasses import dataclass
from http import HTTPStatus
from typing import TYPE_CHECKING, Final

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.isapi.wire.xmlview import RawDocument, parse
from aiohikvision.parsers.areas import REGION_POINTS, parse_screen
from aiohikvision.parsers.media import PRIVACY_MASK
from aiohikvision.services.write import VerifyMismatch

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.isapi.wire.xmlview import XmlNode

_REGION: Final = "PrivacyMaskRegionList/PrivacyMaskRegion"
_POINT: Final = "RegionCoordinatesList/RegionCoordinates"
"""A corner of a region, within it."""
_AXES: Final = ("positionX", "positionY")
"""The coordinates of a point, in the order of the sides of the grid (``parse_screen``)."""
_SLACK: Final = 0.02
"""How far from an edge a region still reaches it, as a part of the side: chosen for corners
dragged by hand, which stop a little before the last line."""
_LEAST_SLACK: Final = 8
"""The least of it, in units of the grid: on a coarse one that part would be a line or two."""


@dataclass(frozen=True, slots=True)
class PrivacyState:
    """How the privacy mask of a camera stands."""

    enabled: bool
    """Whether the masks are on; each region can still be off by itself."""
    full_frame: bool
    """Whether a region covers the whole frame, so that switching the mask hides the picture."""


@dataclass(frozen=True, slots=True)
class _Cover:
    """The region that covers the whole frame."""

    number: int
    """Its place among the regions, from 0."""
    grid: tuple[int, int]
    """The width and height its points are counted in."""


def _reaches_every_edge(region: XmlNode, grid: tuple[int, int]) -> bool:
    """Tell whether a region goes from edge to edge of the grid, across and down."""
    points = region.all(_POINT)
    if len(points) < REGION_POINTS:
        return False
    for axis, side in zip(_AXES, grid, strict=True):
        slack = max(round(side * _SLACK), _LEAST_SLACK)
        places = [point.numeric(axis) or 0 for point in points]
        if min(places) > slack or max(places) < side - slack:
            return False
    return True


def _find_cover(document: XmlNode) -> _Cover | None:
    """Return the first region that covers the whole frame; None when none is known to."""
    grid = parse_screen(document)
    if grid is None:
        return None
    regions = enumerate(document.all(_REGION))
    return next(
        (_Cover(number, grid) for number, region in regions if _reaches_every_edge(region, grid)), None
    )


def interpret(document: XmlNode) -> PrivacyState:
    """Read how the mask stands from its ``PrivacyMask`` document."""
    return PrivacyState(
        enabled=document.flag("enabled") or False, full_frame=_find_cover(document) is not None
    )


def _occurrences(regions: Sequence[XmlNode], number: int, element: str) -> range:
    """Return which of the elements of a path are those of one region, as ``RawDocument`` counts them.

    It counts through all the regions, and one may lack the element: none is then its own.
    """
    before = sum(len(region.all(element)) for region in regions[:number])
    return range(before, before + len(regions[number].all(element)))


def _to_the_corners(document: XmlNode, cover: _Cover) -> Iterator[tuple[str, int, str]]:
    """Yield each coordinate of the covering region to write: its path, occurrence and text.

    Every point goes to the corner nearest to it, so that no strip is left uncovered at an edge.
    """
    regions = document.all(_REGION)
    for axis, side in zip(_AXES, cover.grid, strict=True):
        element = f"{_POINT}/{axis}"
        written = [
            point.numeric(axis) or 0 for point in regions[cover.number].all(_POINT) if point.first(axis)
        ]
        for occurrence, place in zip(_occurrences(regions, cover.number, element), written, strict=True):
            yield f"{_REGION}/{element}", occurrence, str(side if 2 * place > side else 0)


class Privacy:
    """The whole picture of a camera hidden by its privacy mask, or shown."""

    def __init__(self, link: IsapiLink) -> None:
        """Talk to the camera through its link."""
        self.link = link

    async def read(self, channel: int = 1) -> PrivacyState | None:
        """Return how the mask of a channel stands; None for a camera without one."""
        document = await self.link.read_xml(PRIVACY_MASK.format(channel=channel), optional=True)
        return None if document is None else interpret(document)

    async def switch(self, channel: int = 1, *, on: bool) -> PrivacyState:
        """Hide the whole picture of a channel (``on``), or show it; return how the mask then stands.

        ``Unsupported``, and nothing written, when no region a person drew covers the whole frame,
        or the mask has no switch. The region that does is drawn out to the edges and, to hide the
        picture, switched on too; the others stay as they were drawn, on or off.
        ``VerifyMismatch`` when the camera took the change and did not keep it.
        """
        path = PRIVACY_MASK.format(channel=channel)
        raw = RawDocument((await self.link.call("GET", path)).text)
        document = parse(raw.text)
        cover = _find_cover(document)
        if cover is None:
            msg = f"{path} has no mask covering the whole frame: draw one on the camera's web page"
            raise Unsupported(msg)
        if not raw.set("enabled", "true" if on else "false"):
            msg = f"{path} has no element enabled"
            raise Unsupported(msg)
        for element, occurrence, text in _to_the_corners(document, cover):
            raw.set(element, text, occurrence)
        if on:
            for occurrence in _occurrences(document.all(_REGION), cover.number, "enabled"):
                raw.set(f"{_REGION}/enabled", "true", occurrence)
        await self.link.write_xml(path, raw.text)
        return await self._check(channel, on=on)

    async def _check(self, channel: int, *, on: bool) -> PrivacyState:
        """Return how the mask stands after a change; raise ``VerifyMismatch`` unless it took."""
        try:
            state = await self.read(channel)
        except Unsupported:  # what the link raises of a document the camera had a moment ago
            state = None
        if state is None or state.enabled is not on:
            msg = "enabled did not stick"
            raise VerifyMismatch(msg, HTTPStatus.OK, "verify", element="enabled")
        return state


__all__ = ["Privacy", "PrivacyState", "interpret"]
