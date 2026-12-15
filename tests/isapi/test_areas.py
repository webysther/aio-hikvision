"""Where detections watch: regions, lines, masks, regions of interest and the motion grid.

The documents of the detections, of a mask and of motion are those of real cameras and recorders
(``tests/fakes/fixtures``). Those written here (loitering, regions of interest, capabilities, the
refusals) are made up.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import aiohttp
import pytest
from aiohttp import web

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.models.areas import Area, AreaLimits, CrossingDirection, Levels, PictureRegion
from aiohikvision.models.detections import Detection
from aiohikvision.models.schedules import Analytic
from aiohikvision.parsers.areas import SOURCES, grid_map, parse_areas, parse_cells, parse_limits, with_points
from aiohikvision.services.areas import Areas
from aiohikvision.services.write import VerifyMismatch
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]

FIELD = "/ISAPI/Smart/FieldDetection/1"
LINE = "/ISAPI/Smart/LineDetection/1"
LOITERING = "/ISAPI/Smart/loitering/1"
MASK = "/ISAPI/System/Video/inputs/channels/1/privacyMask"
MOTION = "/ISAPI/System/Video/inputs/channels/1/motionDetection"
REFUSED = (
    "<ResponseStatus><statusCode>4</statusCode><subStatusCode>notSupport</subStatusCode></ResponseStatus>"
)
TRIANGLE = ((100, 100), (900, 100), (500, 800))
SQUARE = ((0, 0), (500, 0), (500, 500), (0, 500))


def _region(area_id: str, more: str = "", tag: str = "LoiteringRegion") -> str:
    return (
        f"<{tag}><id>{area_id}</id><sensitivityLevel>50</sensitivityLevel><timeThreshold>5</timeThreshold>"
        f"{more}</{tag}>"
    )


def _loitering(*regions: str) -> str:
    return (
        "<Loitering><id>1</id><enabled>true</enabled><normalizedScreenSize>"
        "<normalizedScreenWidth>1000</normalizedScreenWidth>"
        "<normalizedScreenHeight>1000</normalizedScreenHeight></normalizedScreenSize>"
        f'<LoiteringRegionList size="4">{"".join(regions)}</LoiteringRegionList></Loitering>'
    )


ROI = (
    "<ROI><id>102</id><enabled>disable</enabled><normalizedScreenSize>"
    "<normalizedScreenWidth>704</normalizedScreenWidth><normalizedScreenHeight>576</normalizedScreenHeight>"
    "</normalizedScreenSize><ROIRegionList><ROIRegion><id>1</id><enabled>false</enabled><name>Gate</name>"
    "<qualityLevelOfROI>3</qualityLevelOfROI><RegionCoordinatesList/></ROIRegion></ROIRegionList></ROI>"
)


def _answering(
    get: Callable[[], str], *, refuse: bool = False, saved: list[str] | None = None
) -> Callable[[str, str], web.Response]:
    """Answer a path with ``get``; a write is kept in ``saved``, or refused."""

    def respond(method: str, body: str) -> web.Response:
        if method == "PUT" and refuse:
            return web.Response(status=403, text=REFUSED, content_type="application/xml")
        if method == "PUT" and saved is not None:
            saved.append(body)
        return web.Response(text=get(), content_type="application/xml")

    return respond


@pytest.fixture
def profile() -> str:
    return "camera_g3"


@pytest.fixture
async def fake(profile: str) -> FakeIsapiDevice:
    return FakeIsapiDevice(profile)


@pytest.fixture
async def areas(fake: FakeIsapiDevice, serve: Serve) -> AsyncIterator[Areas]:
    server = await serve(fake)
    async with aiohttp.ClientSession() as session:
        yield Areas(IsapiLink(session, Endpoint("127.0.0.1", server.port), fake.username, fake.password))


# ------------------------------------------------------------------ reading


async def test_the_regions_of_a_camera(areas: Areas) -> None:
    found = await areas.read(Detection.INTRUSION)
    assert found is not None
    assert (found.enabled, found.screen, len(found.areas)) == (False, (1000, 1000), 4)
    first = found.get("1")
    assert first is not None
    assert first.points == ((50, 750), (50, 0), (949, 0), (949, 750))
    assert (first.drawn, first.enabled, first.sensitivity, first.time_threshold) == (True, False, 50, 0)
    assert (first.direction, first.name, first.quality, first.mask) == (None, None, None, None)
    assert found.get("9") is None
    for detection in (Detection.REGION_ENTRANCE, Detection.REGION_EXITING):
        drawn = await areas.read(detection)
        assert drawn is not None
        assert len(drawn.areas) == 4


async def test_the_mask_of_a_camera(areas: Areas) -> None:
    found = await areas.read(PictureRegion.PRIVACY_MASK)
    assert found is not None
    assert (found.enabled, found.screen) == (False, (704, 576))
    assert found.areas == (Area("1", ((0, 1), (704, 1), (704, 576), (0, 576)), enabled=True),)


@pytest.mark.parametrize("profile", ["nvr"])
async def test_the_lines_of_a_recorder(areas: Areas) -> None:
    found = await areas.read(Detection.LINE_CROSSING)
    assert found is not None
    first, second = found.areas[:2]
    assert first.points == ((485, 394), (672, 453))
    assert (first.direction, first.targets) == (CrossingDirection.ANY, ("human", "vehicle"))
    assert first.drawn
    assert second.points == ((0, 1000), (0, 1000))
    assert not second.drawn


async def test_the_regions_of_interest_are_a_streams(fake: FakeIsapiDevice, areas: Areas) -> None:
    fake.documents["/ISAPI/Smart/ROI/channels/102"] = ROI
    found = await areas.read(PictureRegion.REGION_OF_INTEREST, stream=2)
    assert found is not None
    assert found.enabled is False
    assert found.areas == (Area("1", enabled=False, name="Gate", quality=3),)
    assert await areas.read(PictureRegion.REGION_OF_INTEREST) is None


async def test_what_a_device_does_not_have(areas: Areas) -> None:
    assert await areas.read(Analytic.LOITERING) is None
    assert await areas.read(Detection.TAMPER) is None
    assert await areas.limits(Analytic.LOITERING) is None
    assert await areas.limits(Detection.TAMPER) is None
    assert await areas.motion(9) is None
    with pytest.raises(Unsupported, match="no areas to change"):
        await areas.change(Detection.TAMPER, "1", enabled=True)
    with pytest.raises(Unsupported, match="no motion detection"):
        await areas.change_motion(9, sensitivity=1)


def test_areas_with_little_in_them() -> None:
    document = (
        "<LineDetection><LineItemList><LineItem><id>1</id>"
        "<directionSensitivity>both</directionSensitivity><CoordinatesList>"
        "<Coordinates><positionX>1</positionX></Coordinates>"
        "<Coordinates><positionX>2.0</positionX><positionY>3</positionY></Coordinates>"
        "</CoordinatesList></LineItem><LineItem/></LineItemList></LineDetection>"
    )
    found = parse_areas(parse(document), SOURCES[Detection.LINE_CROSSING])
    assert found.areas == (Area("1", ((2, 3),), direction=CrossingDirection.OTHER),)
    assert (found.screen, found.enabled) == (None, None)


# ------------------------------------------------------------------ limits


async def test_what_the_areas_accept(fake: FakeIsapiDevice, areas: Areas) -> None:
    fake.documents[f"{FIELD}/capabilities"] = (
        '<FieldDetection><FieldDetectionRegionList size="4"><FieldDetectionRegion>'
        "<minRegionCoordinatesNum>3</minRegionCoordinatesNum><maxRegionCoordinatesNum>10</maxRegionCoordinatesNum>"
        '<sensitivityLevel min="1" max="100"/><timeThreshold min="0" max="10" step="2"/>'
        '<objectOccupation min="" max=""/><detectionTarget opt="human,vehicle"/>'
        "</FieldDetectionRegion></FieldDetectionRegionList></FieldDetection>"
    )
    assert await areas.limits(Detection.INTRUSION) == AreaLimits(
        areas=4,
        points=Levels(3, 10),
        sensitivity=Levels(1, 100),
        time_threshold=Levels(0, 10, 2),
        targets=("human", "vehicle"),
    )
    fake.documents[f"{MASK}/privacyMaskCap"] = (
        "<PrivacyMaskCap><maskTypeDscriptor>gray, mosaic</maskTypeDscriptor></PrivacyMaskCap>"
    )
    assert await areas.limits(PictureRegion.PRIVACY_MASK) == AreaLimits(masks=("gray", "mosaic"))
    fake.documents["/ISAPI/Smart/ROI/channels/capabilities"] = '<ROI><qualityLevelOfROI opt="1,2,3"/></ROI>'
    assert await areas.limits(PictureRegion.REGION_OF_INTEREST) == AreaLimits(qualities=("1", "2", "3"))


@pytest.mark.parametrize("profile", ["door_station"])
async def test_what_the_motion_of_a_door_station_accepts(areas: Areas) -> None:
    limits = await areas.limits(Detection.MOTION)
    assert limits == AreaLimits(sensitivity=Levels(1, 6))


def test_limits_the_device_leaves_out() -> None:
    document = '<X><LineItemList/><minRegionCoordinatesNum/><sensitivityLevel min="1" max="9" step="0"/></X>'
    assert parse_limits(parse(document), "LineItem") == AreaLimits(sensitivity=Levels(1, 9))


# ------------------------------------------------------------------ changing


async def test_a_region_is_drawn_and_set(fake: FakeIsapiDevice, areas: Areas) -> None:
    before = await areas.read(Detection.INTRUSION)
    changed = await areas.change(
        Detection.INTRUSION, "2", points=TRIANGLE, enabled=True, sensitivity=80, time_threshold=3
    )
    assert changed == Area(
        "2", TRIANGLE, enabled=True, sensitivity=80, time_threshold=3, targets=("human", "vehicle")
    )
    assert [(method, path) for method, path, _ in fake.writes] == [("PUT", FIELD)]
    after = await areas.read(Detection.INTRUSION)
    assert before is not None
    assert after is not None
    assert after.get("2") == changed
    assert [area for area in after.areas if area.id != "2"] == [
        area for area in before.areas if area.id != "2"
    ]


@pytest.mark.parametrize("profile", ["nvr"])
async def test_a_line_is_turned_round(areas: Areas) -> None:
    changed = await areas.change(
        Detection.LINE_CROSSING,
        "2",
        points=((10, 20), (30, 40)),
        direction=CrossingDirection.LEFT_TO_RIGHT,
        targets=["vehicle", "human"],
    )
    assert changed.points == ((10, 20), (30, 40))
    assert changed.direction is CrossingDirection.LEFT_TO_RIGHT
    assert changed.targets == ("vehicle", "human")


async def test_a_region_of_interest_and_a_mask_are_named(fake: FakeIsapiDevice, areas: Areas) -> None:
    fake.documents["/ISAPI/Smart/ROI/channels/101"] = ROI
    roi = PictureRegion.REGION_OF_INTEREST
    changed = await areas.change(roi, "1", points=SQUARE, name="Door & gate", quality=6)
    assert changed == Area("1", SQUARE, enabled=False, name="Door & gate", quality=6)
    await areas.switch_regions_of_interest(on=True)
    found = await areas.read(roi)
    assert found is not None
    assert found.enabled is True
    assert found.areas[0].enabled is False
    with pytest.raises(Unsupported, match="no element maskType"):
        await areas.change(PictureRegion.PRIVACY_MASK, "1", mask="black")
    fake.documents[MASK] = (
        "<PrivacyMask><PrivacyMaskRegion><id>1</id><privacymaskName/><maskType>gray</maskType>"
        "</PrivacyMaskRegion></PrivacyMask>"
    )
    masked = await areas.change(PictureRegion.PRIVACY_MASK, "1", mask="black", name="Window")
    assert (masked.mask, masked.name) == ("black", "Window")


async def test_points_that_make_no_area(fake: FakeIsapiDevice, areas: Areas) -> None:
    with pytest.raises(ValueError, match="3 points or more"):
        await areas.change(Detection.INTRUSION, "1", points=TRIANGLE[:2])
    with pytest.raises(ValueError, match="a line has 2"):
        await areas.change(Detection.LINE_CROSSING, "1", points=TRIANGLE)
    with pytest.raises(ValueError, match="outside the screen, 1000 by 1000"):
        await areas.change(Detection.INTRUSION, "1", points=(*TRIANGLE, (1001, 0)))
    with pytest.raises(ValueError, match="not a direction"):
        await areas.change(Detection.LINE_CROSSING, "1", direction=CrossingDirection.OTHER)
    assert fake.writes == []


async def test_areas_that_cannot_be_changed(fake: FakeIsapiDevice, areas: Areas) -> None:
    fake.documents[LOITERING] = _loitering(_region("1"), "<LoiteringRegion/>")
    with pytest.raises(Unsupported, match="no LoiteringRegion 4"):
        await areas.change(Analytic.LOITERING, "4", sensitivity=1)
    with pytest.raises(Unsupported, match="no element enabled"):
        await areas.change(Analytic.LOITERING, "1", enabled=True)
    assert fake.writes == []


def test_the_points_of_an_area_not_drawn_are_added_in_their_place() -> None:
    edited = with_points("<h:X><h:id>1</h:id><h:timeThreshold>0</h:timeThreshold><h:b/></h:X>", "P", [(1, 2)])
    assert edited == (
        "<h:X><h:id>1</h:id><h:timeThreshold>0</h:timeThreshold>"
        "<h:PList><h:P><h:positionX>1</h:positionX><h:positionY>2</h:positionY></h:P></h:PList><h:b/></h:X>"
    )


async def test_a_device_that_takes_one_area_at_a_time(fake: FakeIsapiDevice, areas: Areas) -> None:
    alone = [_region("1", "<RegionCoordinatesList/>")]
    fake.responders[LOITERING] = _answering(lambda: _loitering(alone[-1], _region("2")), refuse=True)
    fake.responders[f"{LOITERING}/regions/1"] = _answering(lambda: alone[-1], saved=alone)
    changed = await areas.change(Analytic.LOITERING, "1", sensitivity=70, points=TRIANGLE)
    assert (changed.sensitivity, changed.points) == (70, TRIANGLE)
    assert "<LoiteringRegionList" not in alone[-1]


@pytest.mark.parametrize(
    ("kept", "change", "match"),
    [
        (_region("1"), {"sensitivity": 90}, "sensitivityLevel did not stick"),
        (_region("1", "<RegionCoordinatesList/>"), {"points": TRIANGLE}, "points of LoiteringRegion 1"),
        (_region("2"), {"sensitivity": 90}, "LoiteringRegion 1 is gone"),
    ],
)
async def test_a_change_the_device_does_not_keep(
    fake: FakeIsapiDevice, areas: Areas, kept: str, change: dict[str, Any], match: str
) -> None:
    answers = [_loitering(_region("1", "<RegionCoordinatesList/>")), _loitering(kept)]
    written: list[str] = []
    fake.responders[LOITERING] = _answering(lambda: answers[bool(written)], saved=written)
    with pytest.raises(VerifyMismatch, match=match):
        await areas.change(Analytic.LOITERING, "1", **change)


async def test_points_may_move_by_the_units_of_the_camera(fake: FakeIsapiDevice, areas: Areas) -> None:
    def moved() -> str:
        points = "".join(
            f"<RegionCoordinates><positionX>{x + 1}</positionX><positionY>{y + 1}</positionY></RegionCoordinates>"
            for x, y in TRIANGLE
        )
        return _loitering(_region("1", f"<RegionCoordinatesList>{points}</RegionCoordinatesList>"))

    fake.responders[LOITERING] = _answering(moved)
    changed = await areas.change(Analytic.LOITERING, "1", points=TRIANGLE)
    assert changed.points[0] == (101, 101)


# ------------------------------------------------------------------ motion


async def test_y_grows_upwards_as_the_grid_of_a_camera_shows(areas: Areas) -> None:
    """The polygon is wide at y 0 and narrow at y 1000; the grid, from the top, narrow then wide."""
    motion = await areas.motion()
    assert motion is not None
    assert (len(motion.cells), len(motion.cells[0])) == (18, 22)
    assert [sum(row) for row in (motion.cells[0], motion.cells[-1])] == [12, 18]
    assert motion.areas[0].points[0] == (794, 0)
    assert (539, 980) in motion.areas[0].points
    assert (motion.region_type, motion.sensitivity, motion.targets) == ("grid", 60, ("human", "vehicle"))


def test_a_motion_grid_to_cells_and_back() -> None:
    cells = parse_cells("fffffc800004", 2, 22)
    assert cells == ((True,) * 22, (True, *(False,) * 20, True))
    assert grid_map(cells, 6) == "fffffc800004"
    for grid, rows, columns in (
        ("", 0, 22),
        ("ff", 1, 0),
        ("fff", 2, 4),
        ("ff", 1, 9),
        ("xy", 1, 8),
        ("", 1, 1),
    ):
        assert parse_cells(grid, rows, columns) == ()


@pytest.mark.parametrize("profile", ["door_station"])
async def test_the_grid_of_a_door_station_is_changed(fake: FakeIsapiDevice, areas: Areas) -> None:
    motion = await areas.motion()
    assert motion is not None
    assert motion.areas == ()
    half = tuple(tuple(column < 11 for column in range(22)) for _ in motion.cells)
    changed = await areas.change_motion(cells=half, sensitivity=4)
    assert (changed.cells, changed.sensitivity) == (half, 4)
    assert "<gridMap>ffe000ffe000" in fake.writes[-1][2]
    assert "<regionType>grid</regionType>" in fake.writes[-1][2]
    with pytest.raises(ValueError, match="15 rows of 22"):
        await areas.change_motion(cells=half[1:])
    with pytest.raises(ValueError, match="15 rows of 22"):
        await areas.change_motion(cells=((True,),) * 15)
    with pytest.raises(ValueError, match="not both"):
        await areas.change_motion(cells=half, points=SQUARE)
    with pytest.raises(Unsupported, match="draws no polygons"):
        await areas.change_motion(points=SQUARE)
    with pytest.raises(Unsupported, match="targetType"):
        await areas.change_motion(targets=["human"])


async def test_a_camera_that_calls_its_polygon_a_grid_keeps_it(fake: FakeIsapiDevice, areas: Areas) -> None:
    fake.documents[f"{MOTION}/capabilities"] = (
        '<MotionDetection><regionType opt="grid,region">grid</regionType></MotionDetection>'
    )
    changed = await areas.change_motion(sensitivity=80, targets=["human"])
    assert (changed.sensitivity, changed.targets) == (80, ("human",))
    body = fake.writes[-1][2]
    assert "<regionType>region</regionType>" in body
    assert f"<gridMap>{'0' * 108}</gridMap>" in body
    assert len(changed.areas[0].points) == 5
    # The document now says region: its points are changed as they are
    drawn = await areas.change_motion(points=SQUARE)
    assert drawn.areas[0].points == SQUARE
    # A grid takes the place of the polygon
    gridded = await areas.change_motion(cells=((True,) * 22,) * 18)
    assert gridded.region_type == "grid"
    assert gridded.cells == ((True,) * 22,) * 18


async def test_motion_that_is_not_a_grid(fake: FakeIsapiDevice, areas: Areas) -> None:
    fake.documents[MOTION] = (
        "<MotionDetection><enabled>true</enabled><regionType>none</regionType>"
        "<MotionDetectionLayout><sensitivityLevel>1</sensitivityLevel></MotionDetectionLayout></MotionDetection>"
    )
    with pytest.raises(Unsupported, match="no grid"):
        await areas.change_motion(cells=((True,),))
    kept = fake.documents.pop(MOTION)
    fake.responders[MOTION] = _answering(lambda: kept)
    with pytest.raises(VerifyMismatch, match="sensitivityLevel"):
        await areas.change_motion(sensitivity=5)
