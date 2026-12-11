"""Full-frame privacy masks, safe to switch without reshaping a drawn mask."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.isapi.wire.xmlview import RawDocument, XmlNode, parse
from aiohikvision.services.write import VerifyMismatch

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink

_PATH: Final = "/ISAPI/System/Video/inputs/channels/{channel}/privacyMask"
_REGION: Final = "PrivacyMaskRegionList/PrivacyMaskRegion"
_POINT: Final = f"{_REGION}/RegionCoordinatesList/RegionCoordinates"
_MIN_MARGIN: Final = 8
_MARGIN_SHARE: Final = 0.02
_MIN_REGION_POINTS: Final = 3


@dataclass(frozen=True, slots=True)
class PrivacyState:
    """Whether privacy masking is enabled and covers the full frame."""

    enabled: bool
    """Whether privacy masking is on."""
    full_frame: bool
    """Whether one of its regions covers the whole frame (so switching it hides the picture)."""


def _screen(document: XmlNode) -> tuple[int, int] | None:
    """Return the size of the normalized screen the regions are drawn on; None when not given."""
    width = document.numeric("normalizedScreenSize/normalizedScreenWidth")
    height = document.numeric("normalizedScreenSize/normalizedScreenHeight")
    return (width, height) if width and height else None


def _regions(document: XmlNode) -> list[list[tuple[int, int]]]:
    return [
        [
            (point.numeric("positionX", 0) or 0, point.numeric("positionY", 0) or 0)
            for point in region.walk("RegionCoordinates")
        ]
        for region in document.walk("PrivacyMaskRegion")
    ]


def _covers_frame(points: list[tuple[int, int]], width: int, height: int) -> bool:
    """Tell whether a region reaches every edge of the screen, within a margin of 2% of each side.

    The margin is at least 8 units of the normalized screen; a region of fewer than 3 points
    covers nothing.
    """
    if len(points) < _MIN_REGION_POINTS:
        return False
    margin_x = max(_MIN_MARGIN, round(width * _MARGIN_SHARE))
    margin_y = max(_MIN_MARGIN, round(height * _MARGIN_SHARE))
    xs, ys = [x for x, _ in points], [y for _, y in points]
    return (
        min(xs) <= margin_x
        and min(ys) <= margin_y
        and max(xs) >= width - margin_x
        and max(ys) >= height - margin_y
    )


def _full_frame_region(document: XmlNode) -> int | None:
    """Return the index of the first region that covers the whole frame; None when none does."""
    screen = _screen(document)
    if screen is None:
        return None
    return next(
        (index for index, points in enumerate(_regions(document)) if _covers_frame(points, *screen)),
        None,
    )


def interpret(document: XmlNode) -> PrivacyState:
    """Interpret the enabled state and full-frame coverage in a privacy-mask document."""
    return PrivacyState(
        enabled=bool(document.flag("enabled", default=False)),
        full_frame=_full_frame_region(document) is not None,
    )


class Privacy:
    """Read or switch a mask only when one of its regions covers the whole frame."""

    def __init__(self, link: IsapiLink) -> None:
        """Read and write privacy masks through the device link."""
        self.link = link

    async def read(self, channel: int = 1) -> PrivacyState | None:
        """Read the privacy mask of a channel, if the device exposes it."""
        path = _PATH.format(channel=channel)
        document = await self.link.read_xml(path, optional=True)
        return interpret(document) if document is not None else None

    async def switch(self, channel: int = 1, *, on: bool) -> PrivacyState:
        """Switch the full-frame mask, preserving its shape and other masks."""
        path = _PATH.format(channel=channel)
        raw = RawDocument((await self.link.call("GET", path)).text)
        document = parse(raw.text)
        index = _full_frame_region(document)
        if index is None:
            message = f"{path} has no mask covering the whole frame"
            raise Unsupported(message)
        if not raw.set("enabled", "true" if on else "false"):
            message = f"{path} has no element enabled"
            raise Unsupported(message)
        width, height = _screen(document) or (0, 0)
        first = sum(len(points) for points in _regions(document)[:index])
        for offset, (x, y) in enumerate(_regions(document)[index]):
            raw.set(f"{_POINT}/positionX", str(width if x * 2 > width else 0), first + offset)
            raw.set(f"{_POINT}/positionY", str(height if y * 2 > height else 0), first + offset)
        if on:
            raw.set(f"{_REGION}/enabled", "true", index)
        await self.link.write_xml(path, raw.text)
        result = await self.read(channel)
        if result is None or result.enabled != on:
            message = "enabled did not stick"
            raise VerifyMismatch(message, 200, "verify", element="enabled")
        return result
