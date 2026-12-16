"""Where the areas of each detection are, and their documents: regions, lines and grids."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, cast

from aiohikvision.isapi.wire.xmlview import RawDocument, XmlNode
from aiohikvision.models.areas import (
    Area,
    AreaLimits,
    CrossingDirection,
    DrawnAreas,
    Levels,
    MotionArea,
    PictureRegion,
)
from aiohikvision.models.detections import Detection
from aiohikvision.models.schedules import Analytic
from aiohikvision.parsers._lists import refill

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from aiohikvision.models.areas import AreaChange, AreaKind, Cells, Point

_CHANNEL: Final = "/ISAPI/System/Video/inputs/channels/{channel}"
_BITS: Final = 4
"""The cells of a row in each digit of a motion grid, which is hexadecimal."""
LINE_POINTS: Final = 2
REGION_POINTS: Final = 3
"""The fewest points that enclose something."""


@dataclass(frozen=True, slots=True)
class AreaSource:
    """Where the areas of a kind are."""

    path: str
    """The document of a channel (or ``{stream}``, for what belongs to a stream)."""
    item: str
    """The element of one area."""
    folder: str = "regions"
    """Where one area is alone, under ``path``."""
    point: str = "RegionCoordinates"
    """The element of one point; the list of them ends in ``List``."""
    limits: str = "{path}/capabilities"
    """Where the device says what its areas accept."""
    name: str = "name"
    """The element of the area's name."""


SOURCES: Final[Mapping[AreaKind, AreaSource]] = {
    Detection.INTRUSION: AreaSource("/ISAPI/Smart/FieldDetection/{channel}", "FieldDetectionRegion"),
    Detection.LINE_CROSSING: AreaSource(
        "/ISAPI/Smart/LineDetection/{channel}", "LineItem", folder="lineItem", point="Coordinates"
    ),
    Detection.REGION_ENTRANCE: AreaSource("/ISAPI/Smart/regionEntrance/{channel}", "RegionEntranceRegion"),
    Detection.REGION_EXITING: AreaSource("/ISAPI/Smart/regionExiting/{channel}", "RegionExitingRegion"),
    Analytic.LOITERING: AreaSource("/ISAPI/Smart/loitering/{channel}", "LoiteringRegion"),
    PictureRegion.PRIVACY_MASK: AreaSource(
        f"{_CHANNEL}/privacyMask",
        "PrivacyMaskRegion",
        limits="{path}/privacyMaskCap",
        name="privacymaskName",
    ),
    PictureRegion.REGION_OF_INTEREST: AreaSource(
        "/ISAPI/Smart/ROI/channels/{stream}", "ROIRegion", limits="/ISAPI/Smart/ROI/channels/capabilities"
    ),
}
"""The areas of each kind; those of motion are :func:`parse_motion`'s."""

ELEMENTS: Final = {
    "enabled": "enabled",
    "sensitivity": "sensitivityLevel",
    "time_threshold": "timeThreshold",
    "occupation": "objectOccupation",
    "direction": "directionSensitivity",
    "targets": "detectionTarget",
    "quality": "qualityLevelOfROI",
    "mask": "maskType",
}
"""The element of each field of an area; that of its name is its source's."""

DIRECTIONS: Final = {
    CrossingDirection.LEFT_TO_RIGHT: "left-right",
    CrossingDirection.RIGHT_TO_LEFT: "right-left",
    CrossingDirection.ANY: "any",
}


def _names(text: str | None) -> tuple[str, ...]:
    """Return the names of a comma separated text."""
    return tuple(name.strip() for name in (text or "").split(",") if name.strip())


def _direction(text: str | None) -> CrossingDirection | None:
    """Return the direction of a line; None when it has none written."""
    if text is None:
        return None
    return next(
        (way for way, written in DIRECTIONS.items() if written == text.lower()), CrossingDirection.OTHER
    )


def _points(node: XmlNode, element: str) -> tuple[Point, ...]:
    """Return the points of an area; one without both its coordinates is left out."""
    return tuple(
        (x, y)
        for point in node.walk(element)
        if (x := point.numeric("positionX")) is not None and (y := point.numeric("positionY")) is not None
    )


def parse_screen(document: XmlNode) -> tuple[int, int] | None:
    """Return the size of the normalized screen a document counts its points in; None when not given."""
    width = document.numeric("normalizedScreenSize/normalizedScreenWidth")
    height = document.numeric("normalizedScreenSize/normalizedScreenHeight")
    return (width, height) if width and height else None


def parse_area(node: XmlNode, source: AreaSource) -> Area:
    """Return one area."""
    return Area(
        node.text("id") or "",
        _points(node, source.point),
        enabled=node.flag(ELEMENTS["enabled"]),
        sensitivity=node.numeric(ELEMENTS["sensitivity"]),
        time_threshold=node.numeric(ELEMENTS["time_threshold"]),
        occupation=node.numeric(ELEMENTS["occupation"]),
        direction=_direction(node.text(ELEMENTS["direction"])),
        targets=_names(node.text(ELEMENTS["targets"])),
        name=node.text(source.name),
        quality=node.numeric(ELEMENTS["quality"]),
        mask=node.text(ELEMENTS["mask"]),
        excluded=node.flag("maskEnabled"),
    )


def parse_areas(document: XmlNode, source: AreaSource) -> DrawnAreas:
    """Return the areas of a channel; one without an id cannot be changed: left out."""
    areas = (parse_area(node, source) for node in document.walk(source.item))
    return DrawnAreas(
        tuple(area for area in areas if area.id), parse_screen(document), document.flag("enabled")
    )


def _levels(document: XmlNode, element: str) -> Levels | None:
    """Return the ``min``, ``max`` and ``step`` of the first element named so; None without both ends."""
    node = next(document.walk(element), None)
    if node is None:
        return None
    ends = [node.attrs.get(name, "").strip() for name in ("min", "max")]
    if not all(end.isdecimal() for end in ends):
        return None
    step = node.attrs.get("step", "").strip()
    return Levels(int(ends[0]), int(ends[1]), int(step) if step.isdecimal() and int(step) else 1)


def _choices(document: XmlNode, element: str) -> tuple[str, ...]:
    """Return the choices of the first element named so: its ``opt``, else the names it holds."""
    node = next(document.walk(element), None)
    if node is None:
        return ()
    return tuple(node.options("")) or _names(node.value)


def _number_in(document: XmlNode, element: str) -> int | None:
    """Return the number in the first element named so."""
    text = next((node.value or "" for node in document.walk(element)), "")
    return int(text) if text.isdecimal() else None


def parse_limits(document: XmlNode, item: str) -> AreaLimits:
    """Return what the areas of a capabilities document accept."""
    sizes = [node.attrs.get("size", "") for node in document.walk(f"{item}List")]
    fewest = _number_in(document, "minRegionCoordinatesNum")
    most = _number_in(document, "maxRegionCoordinatesNum")
    return AreaLimits(
        areas=next((int(size) for size in sizes if size.isdecimal()), None),
        points=Levels(fewest, most) if fewest is not None and most is not None else None,
        sensitivity=_levels(document, ELEMENTS["sensitivity"]),
        time_threshold=_levels(document, ELEMENTS["time_threshold"]),
        occupation=_levels(document, ELEMENTS["occupation"]),
        targets=_choices(document, ELEMENTS["targets"]) or _choices(document, "targetType"),
        qualities=_choices(document, ELEMENTS["quality"]),
        masks=_choices(document, "maskTypeDscriptor"),  # spelled so by the devices
    )


# ------------------------------------------------------------------ changing one area


def area_edits(change: AreaChange, source: AreaSource) -> dict[str, str]:
    """Return the text of each element a change writes, its points apart (:func:`with_points`).

    Raises ``ValueError`` for a direction that cannot be written.
    """
    edits = {}
    for field, value in change.items():
        if field == "points":
            continue
        if isinstance(value, bool):
            text = "true" if value else "false"
        elif isinstance(value, CrossingDirection):
            if value not in DIRECTIONS:
                msg = f"{value} is not a direction to write"
                raise ValueError(msg)
            text = DIRECTIONS[value]
        elif isinstance(value, str | int):
            text = str(value)
        else:
            text = ",".join(cast("Sequence[str]", value))
        edits[source.name if field == "name" else ELEMENTS[field]] = text
    return edits


def check_points(points: Sequence[Point], screen: tuple[int, int] | None, *, line: bool) -> None:
    """Raise ``ValueError`` for points that make no line or region, or are outside the screen."""
    if len(points) != LINE_POINTS if line else len(points) < REGION_POINTS:
        msg = f"a line has {LINE_POINTS} points" if line else f"a region has {REGION_POINTS} points or more"
        raise ValueError(msg)
    if screen and not all(0 <= x <= screen[0] and 0 <= y <= screen[1] for x, y in points):
        msg = f"a point is outside the screen, {screen[0]} by {screen[1]}"
        raise ValueError(msg)


BEFORE_POINTS: Final = (
    "id",
    "enabled",
    "sensitivityLevel",
    "timeThreshold",
    "objectOccupation",
    "directionSensitivity",
)
"""What comes before the points of an area, in order; every area has the first."""


def find_area(text: str, item: str, area_id: str) -> tuple[int, int] | None:
    """Return where the element of an area starts and ends in a document; None when it has none."""
    element = rf"<(?:[\w.-]+:)?{item}(?:\s[^<>]*)?(?<!/)>.*?</(?:[\w.-]+:)?{item}\s*>"
    return next(
        (
            found.span()
            for found in re.finditer(element, text, re.DOTALL | re.IGNORECASE)
            if RawDocument(found[0]).get("id") == area_id
        ),
        None,
    )


def with_points(text: str, element: str, points: Sequence[Point]) -> str:
    """Return an area's element with its points replaced.

    A camera leaves the list of points out of an area not drawn yet: it is then added where the
    areas drawn have it.
    """
    name = f"{element}List"
    raw = RawDocument(text)
    if not raw.has(name):
        prefix = re.match(r"<([\w.-]+:)?", text)
        before = [sibling for sibling in BEFORE_POINTS if raw.has(sibling)]
        raw.insert_after(before[-1], f"{(prefix and prefix[1]) or ''}{name}", "")
    filled = refill(
        raw.text,
        name,
        lambda p: "".join(
            f"<{p}{element}><{p}positionX>{x}</{p}positionX><{p}positionY>{y}</{p}positionY></{p}{element}>"
            for x, y in points
        ),
    )
    return filled or raw.text


# ------------------------------------------------------------------ motion

MOTION_REGION: Final = AreaSource("", "Region")
"""A polygon of the motion detection, in its ``RegionList``."""
GRID: Final = "MotionDetectionLayout/layout/gridMap"
MOTION_SENSITIVITY: Final = "MotionDetectionLayout/sensitivityLevel"
MOTION_TARGETS: Final = "MotionDetectionLayout/targetType"


CGI_MOTION_REGION: Final = AreaSource("", "MotionDetectionRegion")
"""A region of the motion detection of a camera of before ISAPI: a rectangle."""
CGI_MOTION_SENSITIVITY: Final = "MotionDetectionRegionList/sensitivityLevel"


def parse_cgi_motion(document: XmlNode) -> MotionArea:
    """Return where a camera of before ISAPI looks for motion: in regions, with no map of the grid.

    Their points count in cells of the grid; in pixels of the picture on a camera whose points go
    past it, whose ``screen`` is then as far as they go.
    """
    areas = parse_areas(document, CGI_MOTION_REGION).areas
    points = [point for area in areas for point in area.points]
    columns = document.numeric("Grid/columnGranularity", 0) or 0
    rows = document.numeric("Grid/rowGranularity", 0) or 0
    return MotionArea(
        areas=areas,
        region_type="region",
        sensitivity=document.numeric(CGI_MOTION_SENSITIVITY),
        screen=(max([columns, *(x for x, _ in points)]), max([rows, *(y for _, y in points)])),
    )


def parse_motion(document: XmlNode) -> MotionArea:
    """Return where a ``MotionDetection`` document looks for motion."""
    return MotionArea(
        parse_cells(
            document.text(GRID) or "",
            document.numeric("Grid/rowGranularity", 0) or 0,
            document.numeric("Grid/columnGranularity", 0) or 0,
        ),
        parse_areas(document, MOTION_REGION).areas,
        (document.text("regionType") or "").lower(),
        document.numeric(MOTION_SENSITIVITY),
        _names(document.text(MOTION_TARGETS)),
    )


def parse_cells(grid: str, rows: int, columns: int) -> Cells:
    """Return the cells of a motion grid: none when its digits do not make that many.

    Each row is a whole number of hexadecimal digits, its first cell the highest bit of the first:
    22 columns take 6 digits, the last 2 bits unused.
    """
    if rows < 1 or columns < 1 or len(grid) % rows:
        return ()
    digits = len(grid) // rows
    width = digits * _BITS
    if width < columns:
        return ()
    try:
        lines = [int(grid[start : start + digits], 16) for start in range(0, len(grid), digits)]
    except ValueError:
        return ()
    return tuple(tuple(bool(line >> (width - 1 - column) & 1) for column in range(columns)) for line in lines)


def grid_map(cells: Sequence[Sequence[bool]], digits: int) -> str:
    """Return the motion grid of some cells, ``digits`` for each row."""
    width = digits * _BITS
    return "".join(
        f"{sum(1 << (width - 1 - column) for column, watched in enumerate(row) if watched):0{digits}x}"
        for row in cells
    )
