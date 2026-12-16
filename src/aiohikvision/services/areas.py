"""Where detections watch: the regions, the lines and the motion grid drawn on the picture."""

from __future__ import annotations

import html
from typing import TYPE_CHECKING, Final, Unpack

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.isapi.wire.xmlview import RawDocument, parse
from aiohikvision.models.areas import PictureRegion
from aiohikvision.models.detections import Detection
from aiohikvision.models.streaming import StreamId
from aiohikvision.parsers.areas import (
    CGI_MOTION_REGION,
    CGI_MOTION_SENSITIVITY,
    GRID,
    MOTION_REGION,
    MOTION_SENSITIVITY,
    MOTION_TARGETS,
    SOURCES,
    area_edits,
    check_points,
    find_area,
    grid_map,
    parse_area,
    parse_areas,
    parse_cgi_motion,
    parse_limits,
    parse_motion,
    parse_screen,
    with_points,
)
from aiohikvision.parsers.detections import paths
from aiohikvision.parsers.ids import seg
from aiohikvision.services._untried import untried

# How a camera that calls its polygons a grid is told, as its motion detection is switched
from aiohikvision.services.detections import draws_polygon
from aiohikvision.services.write import VerifyMismatch, patch_and_verify, reads_back_as
from aiohikvision.uncovered import not_yet

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.models.areas import (
        Area,
        AreaChange,
        AreaKind,
        AreaLimits,
        DrawnAreas,
        MotionArea,
        Point,
    )
    from aiohikvision.parsers.areas import AreaSource

RECTANGLE_POINTS: Final = 4
"""The points of a region of motion of a camera of before ISAPI, which only draws rectangles."""
POINT_TOLERANCE: Final = 0.01
"""How far from where it was written a point may read back, as a share of the screen's side: a
camera keeps points in its own units (a mask drawn over the whole picture reads 1 for 0)."""


class Areas:
    """The areas of the channels of a device: each detection's, the privacy masks, the regions of interest.

    Switching a detection itself on or off is :class:`~aiohikvision.services.detections.Detections`'.
    """

    def __init__(self, link: IsapiLink) -> None:
        """Talk to the device through its link."""
        self.link = link

    async def read(self, kind: AreaKind, channel: int = 1, *, stream: int = 1) -> DrawnAreas | None:
        """Return the areas of a kind on a channel; None when the channel has none of that kind.

        ``stream`` counts only for the regions of interest, each stream has its own: 1 is the main
        one. The area of motion is :meth:`motion`'s.
        """
        source = SOURCES.get(kind)
        if source is None:
            return None
        document = await self.link.read_xml(_path(source, channel, stream), optional=True)
        return parse_areas(document, source) if document is not None else None

    async def limits(self, kind: AreaKind, channel: int = 1) -> AreaLimits | None:
        """Return what the areas of a kind accept, motion's too; None when the device does not say."""
        if kind is Detection.MOTION:
            region = CGI_MOTION_REGION if self.link.cgi else MOTION_REGION
            item, tried = region.item, [f"{path}/capabilities" for path in paths(kind, channel)]
        elif (source := SOURCES.get(kind)) is not None:
            item, tried = source.item, [source.limits.format(path=_path(source, channel, 1))]
        else:
            return None
        for path in tried:
            document = await self.link.read_xml(path, optional=True)
            if document is not None:
                return parse_limits(document, item)
        return None

    @untried
    async def change(
        self,
        kind: AreaKind,
        area_id: str,
        channel: int = 1,
        *,
        stream: int = 1,
        **change: Unpack[AreaChange],
    ) -> Area:
        """Change what is given of an area, and return it as it reads back; the rest stays as it was.

        Drawing a place that had no shape is giving it points. Raises ``ValueError`` for points
        that make no area or are outside the screen, ``Unsupported`` when the channel has no such
        area or its area no such setting, and ``VerifyMismatch`` when the device kept another value.
        """
        source = SOURCES.get(kind)
        if source is None:
            msg = f"{kind} has no areas to change"
            raise Unsupported(msg)
        path = _path(source, channel, stream)
        text = await self.link.read_text(path) or ""
        edits = area_edits(change, source)
        points = change.get("points")
        if points is not None:
            check_points(points, parse_screen(parse(text)), line=kind is Detection.LINE_CROSSING)
        edited = _edited(text, source, area_id, edits, points)
        try:
            await self.link.write_xml(path, edited)
        except Unsupported:
            # Some devices take only the document of one area
            alone = f"{path}/{source.folder}/{seg(area_id)}"
            text = await self.link.read_text(alone) or ""
            await self.link.write_xml(alone, _edited(text, source, area_id, edits, points))
        return _check(await self.link.read_text(path) or "", source, area_id, edits, points)

    @not_yet("POST", "/ISAPI/Smart/FieldDetection/<ID>/regions")
    async def add_intrusion_area(self, points: Sequence[Point], channel: int = 1) -> None:
        """Not implemented yet: add an area to the intrusion detection."""

    @not_yet("DELETE", "/ISAPI/Smart/FieldDetection/<ID>/regions/<ID>")
    async def remove_intrusion_area(self, area_id: str, channel: int = 1) -> None:
        """Not implemented yet: remove an area of the intrusion detection."""

    @not_yet("POST", "/ISAPI/Smart/LineDetection/<ID>/lineItem")
    async def add_line(self, points: Sequence[Point], channel: int = 1) -> None:
        """Not implemented yet: add a line to the line crossing detection."""

    @not_yet("DELETE", "/ISAPI/Smart/LineDetection/<ID>/lineItem/<ID>")
    async def remove_line(self, area_id: str, channel: int = 1) -> None:
        """Not implemented yet: remove a line of the line crossing detection."""

    @not_yet("POST", "/ISAPI/System/Video/inputs/channels/<ID>/privacyMask/regions")
    async def add_privacy_mask(self, points: Sequence[Point], channel: int = 1) -> None:
        """Not implemented yet: hide one more part of the picture."""

    @not_yet("DELETE", "/ISAPI/System/Video/inputs/channels/<ID>/privacyMask/regions/<ID>")
    async def remove_privacy_mask(self, area_id: str, channel: int = 1) -> None:
        """Not implemented yet: remove one privacy mask; :meth:`change` switches it off."""

    @untried
    async def switch_regions_of_interest(self, channel: int = 1, *, stream: int = 1, on: bool) -> None:
        """Switch all the regions of interest of a stream on or off; each also has its own ``enabled``.

        That of all the privacy masks is :meth:`~aiohikvision.services.media.Image.set_privacy_mask`.
        """
        path = _path(SOURCES[PictureRegion.REGION_OF_INTEREST], channel, stream)
        await patch_and_verify(self.link, path, {"enabled": "true" if on else "false"})

    # ---------------------------------------------------------------- motion

    async def motion(self, channel: int = 1) -> MotionArea | None:
        """Return where a channel looks for motion; None when it does not."""
        if self.link.cgi:
            document = await self.link.read_xml(paths(Detection.MOTION, channel)[0], optional=True)
            return parse_cgi_motion(document) if document is not None else None
        for path in paths(Detection.MOTION, channel):
            document = await self.link.read_xml(path, optional=True)
            if document is not None and document.first("MotionDetectionLayout") is not None:
                return parse_motion(document)
        return None

    @untried
    async def change_motion(
        self,
        channel: int = 1,
        *,
        cells: Sequence[Sequence[bool]] | None = None,
        points: Sequence[Point] | None = None,
        area_id: str = "1",
        sensitivity: int | None = None,
        targets: Sequence[str] | None = None,
    ) -> MotionArea:
        """Change where a channel looks for motion or how, and return it as it reads back.

        ``cells`` replaces the grid, as many as :meth:`motion` returns; ``points`` the polygon
        ``area_id``, on a camera that draws polygons. One or the other (``ValueError``). A grid
        written to a camera that draws polygons takes their place; changing the rest keeps them.
        Raises ``Unsupported`` when the channel has no such setting, and ``VerifyMismatch`` when
        the device kept another value. A camera of before ISAPI has regions and no map of cells,
        each of them a rectangle of four points.
        """
        if cells is not None and points is not None:
            msg = "motion takes cells or points, not both"
            raise ValueError(msg)
        if self.link.cgi:
            refused = cells is not None or targets is not None
            return await self._change_cgi_motion(channel, area_id, points, sensitivity, refused=refused)
        path, text = await self._motion_text(channel)
        document = parse(text)
        area = parse_motion(document)
        wanted = _motion_edits(sensitivity, targets)
        if cells is not None:
            wanted[GRID] = _grid(cells, area, document.text(GRID) or "", path)
        edits = dict(wanted)
        polygons = area.region_type == "region"
        mislabelled = not polygons and await draws_polygon(self.link, path, document)
        if cells is not None and polygons:
            edits["regionType"] = "grid"
        elif cells is None and mislabelled:
            # Written back as the grid it claims to be, its polygon would be lost
            edits |= {"regionType": "region", GRID: "0" * len(document.text(GRID) or "")}
        if points is not None:
            if not (polygons or mislabelled):
                msg = f"{path} draws no polygons: change its cells"
                raise Unsupported(msg)
            check_points(points, area.screen, line=False)
            text = _edited(text, MOTION_REGION, area_id, {}, points)
        raw = RawDocument(text)
        _apply(raw, edits, path)
        await self.link.write_xml(path, raw.text)
        back = await self.link.read_text(path) or ""
        _check_elements(RawDocument(back), wanted)
        if points is not None:
            _check(back, MOTION_REGION, area_id, {}, points, screen=area.screen)
        return parse_motion(parse(back))

    async def _change_cgi_motion(
        self,
        channel: int,
        area_id: str,
        points: Sequence[Point] | None,
        sensitivity: int | None,
        *,
        refused: bool,
    ) -> MotionArea:
        """Change a region, or how sensitive they all are, on a camera of before ISAPI.

        ``refused``: what it does not have was asked for too.
        """
        if refused:
            msg = "a camera of before ISAPI takes the points of its regions, not cells nor targets"
            raise Unsupported(msg)
        path = paths(Detection.MOTION, channel)[0]
        text = await self.link.read_text(path) or ""
        screen = parse_cgi_motion(parse(text)).screen
        wanted = {} if sensitivity is None else {CGI_MOTION_SENSITIVITY: str(sensitivity)}
        if points is not None:
            if len(points) != RECTANGLE_POINTS:
                msg = f"a region of motion has {RECTANGLE_POINTS} points, not {len(points)}"
                raise ValueError(msg)
            text = _edited(text, CGI_MOTION_REGION, area_id, {}, points)
        raw = RawDocument(text)
        _apply(raw, wanted, path)
        await self.link.write_xml(path, raw.text)
        back = await self.link.read_text(path) or ""
        _check_elements(RawDocument(back), wanted)
        if points is not None:
            _check(back, CGI_MOTION_REGION, area_id, {}, points, screen=screen)
        return parse_cgi_motion(parse(back))

    async def _motion_text(self, channel: int) -> tuple[str, str]:
        """Return where the motion detection of a channel is, and its document."""
        for path in paths(Detection.MOTION, channel):
            text = await self.link.read_text(path, optional=True)
            if text and RawDocument(text).has("MotionDetectionLayout"):
                return path, text
        msg = f"channel {channel} has no motion detection"
        raise Unsupported(msg)


def _path(source: AreaSource, channel: int, stream: int) -> str:
    """Return the document of the areas of a channel, or of one of its streams."""
    return source.path.format(channel=channel, stream=StreamId(channel, stream).isapi)


def _motion_edits(sensitivity: int | None, targets: Sequence[str] | None) -> dict[str, str]:
    """Return what changes how motion is looked for; what is None stays as it is."""
    edits: dict[str, str] = {}
    if sensitivity is not None:
        edits[MOTION_SENSITIVITY] = str(sensitivity)
    if targets is not None:
        edits[MOTION_TARGETS] = ",".join(targets)
    return edits


def _grid(cells: Sequence[Sequence[bool]], area: MotionArea, written: str, path: str) -> str:
    """Return the grid to write, the size of the device's."""
    if not area.cells:
        msg = f"{path} has no grid of cells"
        raise Unsupported(msg)
    rows, columns = len(area.cells), len(area.cells[0])
    if len(cells) != rows or any(len(row) != columns for row in cells):
        msg = f"the grid has {rows} rows of {columns} cells"
        raise ValueError(msg)
    return grid_map(cells, len(written) // rows)


def _apply(raw: RawDocument, edits: Mapping[str, str], where: str) -> None:
    """Write elements of a document; ``Unsupported`` when it lacks one."""
    for element, value in edits.items():
        if not raw.set(element, value):
            msg = f"{where} has no element {element}"
            raise Unsupported(msg)


def _edited(
    text: str,
    source: AreaSource,
    area_id: str,
    edits: Mapping[str, str],
    points: Sequence[Point] | None,
) -> str:
    """Return a document with one of its areas changed; ``Unsupported`` when it cannot be."""
    where = f"{source.item} {area_id}"
    span = find_area(text, source.item, area_id)
    if span is None:
        msg = f"the channel has no {where}"
        raise Unsupported(msg)
    raw = RawDocument(text[slice(*span)])
    _apply(raw, edits, where)
    edited = raw.text if points is None else with_points(raw.text, source.point, points)
    return text[: span[0]] + edited + text[span[1] :]


def _check_elements(raw: RawDocument, wanted: Mapping[str, str]) -> None:
    """Raise ``VerifyMismatch`` for an element that did not stick; the order of a list does not count."""
    for element, value in wanted.items():
        actual = html.unescape(raw.get(element) or "")
        if not reads_back_as(_in_order(actual), _in_order(value)):
            msg = f"{element} did not stick"
            raise VerifyMismatch(msg, 200, element=element)


def _in_order(text: str) -> str:
    """Return a comma separated text in alphabetical order."""
    return ",".join(sorted(part.strip() for part in text.lower().split(",")))


def _check(
    text: str,
    source: AreaSource,
    area_id: str,
    edits: Mapping[str, str],
    points: Sequence[Point] | None,
    *,
    screen: tuple[int, int] | None = None,
) -> Area:
    """Return an area as it reads back; ``VerifyMismatch`` when it is not as it was written."""
    span = find_area(text, source.item, area_id)
    if span is None:
        msg = f"{source.item} {area_id} is gone"
        raise VerifyMismatch(msg, 200, element=source.item)
    document = parse(text)
    _check_elements(RawDocument(text[slice(*span)]), edits)
    area = next(
        area for node in document.walk(source.item) if (area := parse_area(node, source)).id == area_id
    )
    if points is not None and not _same_shape(area.points, points, screen or parse_screen(document)):
        msg = f"the points of {source.item} {area_id} did not stick"
        raise VerifyMismatch(msg, 200, element=source.point)
    return area


def _same_shape(actual: Sequence[Point], wanted: Sequence[Point], screen: tuple[int, int] | None) -> bool:
    """Tell whether points are where they were written, within :data:`POINT_TOLERANCE`."""
    width, height = screen or (0, 0)
    return len(actual) == len(wanted) and all(
        abs(x - to_x) <= width * POINT_TOLERANCE and abs(y - to_y) <= height * POINT_TOLERANCE
        for (x, y), (to_x, to_y) in zip(actual, wanted, strict=True)
    )
