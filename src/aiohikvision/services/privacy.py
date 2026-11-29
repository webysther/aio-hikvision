"""Full-frame privacy masks, safe to switch without reshaping a drawn mask."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.isapi.wire.xmlview import RawDocument, XmlNode, parse
from aiohikvision.services._write import VerifyMismatch

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink

_PATH: Final = "/ISAPI/System/Video/inputs/channels/{channel}/privacyMask"
_REGION: Final = "PrivacyMaskRegionList/PrivacyMaskRegion"
_POINT: Final = f"{_REGION}/RegionCoordinatesList/RegionCoordinates"
_MIN_MARGIN: Final = 8
_MARGIN_SHARE: Final = 0.02


@dataclass(frozen=True, slots=True)
class PrivacyState:
    enabled: bool
    full_frame: bool


def _screen(document: XmlNode) -> tuple[int, int] | None:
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
    if len(points) < 3:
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
    screen = _screen(document)
    if screen is None:
        return None
    return next(
        (index for index, points in enumerate(_regions(document)) if _covers_frame(points, *screen)),
        None,
    )


def interpret(document: XmlNode) -> PrivacyState:
    return PrivacyState(bool(document.flag("enabled", False)), _full_frame_region(document) is not None)


class Privacy:
    """Read or switch a mask only when one of its regions covers the whole frame."""

    def __init__(self, link: IsapiLink) -> None:
        self.link = link

    async def read(self, channel: int = 1) -> PrivacyState | None:
        path = _PATH.format(channel=channel)
        document = await self.link.read_xml(path, optional=True)
        return interpret(document) if document is not None else None

    async def switch(self, channel: int = 1, *, on: bool) -> PrivacyState:
        path = _PATH.format(channel=channel)
        raw = RawDocument((await self.link.call("GET", path)).text)
        document = parse(raw.text)
        index = _full_frame_region(document)
        if index is None:
            raise Unsupported(f"{path} has no mask covering the whole frame")
        if not raw.set("enabled", "true" if on else "false"):
            raise Unsupported(f"{path} has no element enabled")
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
            raise VerifyMismatch("enabled did not stick", 200, "verify", element="enabled")
        return result
