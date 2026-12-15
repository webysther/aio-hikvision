"""Motion-detection writes retain regions that polygon-capable cameras report as grids."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

from aiohikvision.errors import HikvisionError
from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.models.capabilities import Capabilities
from aiohikvision.models.detections import Detection, DetectionState
from aiohikvision.parsers.capabilities import parse_capabilities
from aiohikvision.services.detections import Detections
from aiohikvision.services.write import VerifyMismatch

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.isapi.wire.xmlview import XmlNode


MOTION = "/ISAPI/System/Video/inputs/channels/1/motionDetection"
GRID = "fff000"
DOCUMENT = (
    "<MotionDetection><enabled>true</enabled><regionType>grid</regionType>"
    "<RegionCoordinates><positionX>1</positionX><positionY>1</positionY></RegionCoordinates>"
    "<MotionDetectionLayout><targetType>human, vehicle</targetType><layout><gridMap>"
    f"{GRID}</gridMap></layout></MotionDetectionLayout></MotionDetection>"
)
CAPABILITIES = '<MotionDetection><regionType opt="grid,region">grid</regionType></MotionDetection>'


class _Link:
    def __init__(self) -> None:
        self.documents = {MOTION: DOCUMENT, f"{MOTION}/capabilities": CAPABILITIES}

    async def read_xml(self, path: str, *, optional: bool) -> XmlNode | None:
        del optional
        text = self.documents.get(path)
        return parse(text) if text is not None else None

    async def call(self, method: str, path: str) -> SimpleNamespace:
        assert method == "GET"
        return SimpleNamespace(text=self.documents[path])

    async def write_xml(self, path: str, text: str) -> None:
        self.documents[path] = text


async def test_motion_switch_writes_a_polygon_without_erasing_its_area() -> None:
    link = _Link()
    detections = Detections(cast("IsapiLink", link))

    assert await detections.read(Detection.MOTION) == DetectionState(True, None, ("human", "vehicle"))
    assert await detections.states() == {Detection.MOTION: True}
    await detections.switch(Detection.MOTION, on=False)

    assert "<enabled>false</enabled>" in link.documents[MOTION]
    assert "<regionType>region</regionType>" in link.documents[MOTION]
    assert f"<gridMap>{'0' * len(GRID)}</gridMap>" in link.documents[MOTION]


RELAYED_MOTION = "/ISAPI/ContentMgmt/InputProxy/channels/1/video/motionDetection"
LINE = "/ISAPI/Smart/LineDetection/1"
FIELD = "/ISAPI/Smart/FieldDetection/1"
TAMPER = "/ISAPI/System/Video/inputs/channels/1/tamperDetection"


def _points(element: str, *points: tuple[int, int]) -> str:
    return "".join(
        f"<{element}><positionX>{x}</positionX><positionY>{y}</positionY></{element}>" for x, y in points
    )


class _Device:
    """Documents by path; a GET for writing may answer otherwise, and a write may not stick."""

    def __init__(self, documents: dict[str, str], *, sticks: bool = True) -> None:
        self.documents = documents
        self.sticks = sticks
        self.fetched: list[str] = []  # what the next GETs answer before the documents
        self.writes: list[tuple[str, str]] = []

    async def read_xml(self, path: str, *, optional: bool) -> XmlNode | None:
        assert optional
        text = self.documents.get(path)
        if text == "fault":
            raise HikvisionError(path)
        return parse(text) if text is not None else None

    async def call(self, method: str, path: str) -> SimpleNamespace:
        assert method == "GET"
        return SimpleNamespace(text=self.fetched.pop(0) if self.fetched else self.documents[path])

    async def write_xml(self, path: str, text: str) -> None:
        self.writes.append((path, text))
        if self.sticks:
            self.documents[path] = text


async def test_a_recorder_reads_the_detection_of_its_camera() -> None:
    """Without the channel's own document, or one that does not say whether it is on, the relayed one."""
    device = _Device(
        {
            MOTION: "<MotionDetection/>",
            RELAYED_MOTION: "<MotionDetection><enabled>1</enabled></MotionDetection>",
        }
    )
    detections = Detections(cast("IsapiLink", device))
    assert await detections.read(Detection.MOTION) == DetectionState(True, None, ())
    assert await detections.read(Detection.TAMPER) is None


@pytest.mark.parametrize(
    ("detection", "path", "document", "area"),
    [
        (Detection.LINE_CROSSING, LINE, _points("Coordinates", (0, 0), (0, 0)), False),
        (Detection.LINE_CROSSING, LINE, _points("Coordinates", (0, 0), (600, 400)), True),
        (Detection.INTRUSION, FIELD, _points("RegionCoordinates", (10, 0)), True),
        (Detection.INTRUSION, FIELD, "", False),
        (Detection.TAMPER, TAMPER, _points("RegionCoordinates", (10, 0)), None),  # no area it tells
    ],
)
async def test_whether_a_detection_has_an_area(
    detection: Detection, path: str, document: str, area: bool | None
) -> None:
    device = _Device({path: f"<Detection><enabled>false</enabled>{document}</Detection>"})
    assert await Detections(cast("IsapiLink", device)).read(detection) == DetectionState(False, area, ())


async def test_a_grid_stays_a_grid_when_the_capabilities_fail() -> None:
    """Without the capabilities to tell that the camera draws polygons, the grid is kept as it is."""
    device = _Device({MOTION: DOCUMENT, f"{MOTION}/capabilities": "fault"})
    await Detections(cast("IsapiLink", device)).switch(Detection.MOTION, on=False)
    assert "<regionType>grid</regionType>" in device.documents[MOTION]
    assert f"<gridMap>{GRID}</gridMap>" in device.documents[MOTION]
    assert "<enabled>false</enabled>" in device.documents[MOTION]


async def test_a_motion_document_without_its_switch() -> None:
    """A document that lost its enabled by the time it is read for writing is not written."""
    device = _Device({MOTION: DOCUMENT})
    device.fetched.append("<MotionDetection><regionType>grid</regionType></MotionDetection>")
    with pytest.raises(Unsupported, match="no element enabled"):
        await Detections(cast("IsapiLink", device)).switch(Detection.MOTION, on=False)
    assert device.writes == []


async def test_a_motion_switch_that_does_not_stick() -> None:
    device = _Device({MOTION: DOCUMENT}, sticks=False)
    with pytest.raises(VerifyMismatch, match="did not stick"):
        await Detections(cast("IsapiLink", device)).switch(Detection.MOTION, on=False)
    assert len(device.writes) == 1


class _TextDevice(_Device):
    """Also reads a document as text, as the switch of the other detections does."""

    async def read_text(self, path: str) -> str | None:
        return self.documents.get(path)


async def test_the_other_detections_switch_their_document() -> None:
    device = _TextDevice({TAMPER: "<TamperDetection><enabled>false</enabled></TamperDetection>"})
    detections = Detections(cast("IsapiLink", device))
    await detections.switch(Detection.TAMPER, on=True)
    assert device.documents[TAMPER] == "<TamperDetection><enabled>true</enabled></TamperDetection>"
    with pytest.raises(Unsupported, match="no line_crossing detection"):
        await detections.switch(Detection.LINE_CROSSING, on=True)


@pytest.mark.parametrize(
    "document",
    [
        DOCUMENT.replace("<regionType>grid</regionType>", "<regionType>region</regionType>"),
        DOCUMENT.replace(
            "<positionX>1</positionX><positionY>1</positionY>",
            "<positionX>0</positionX><positionY>0</positionY>",
        ),
    ],
    ids=["drawn_as_region", "grid_without_points"],
)
async def test_a_motion_switch_keeps_what_is_no_polygon_in_a_grid(document: str) -> None:
    """A region drawn as such, or a grid with no points, is written back with only enabled changed."""
    device = _Device({MOTION: document, f"{MOTION}/capabilities": CAPABILITIES})
    await Detections(cast("IsapiLink", device)).switch(Detection.MOTION, on=False)
    assert device.documents[MOTION] == document.replace("<enabled>true</enabled>", "<enabled>false</enabled>")


THERMOMETRY = "/ISAPI/Thermal/channels/2/thermometry/basicParam"
THERMOMETRY_DOCUMENT = "<ThermometryBasicParam><id>2</id><enabled>false</enabled></ThermometryBasicParam>"


class _CountingDevice(_TextDevice):
    """Also counts the paths it is asked for."""

    def __init__(self, documents: dict[str, str]) -> None:
        super().__init__(documents)
        self.asked: list[str] = []

    async def read_xml(self, path: str, *, optional: bool) -> XmlNode | None:
        self.asked.append(path)
        return await super().read_xml(path, optional=optional)


def _capabilities(thermal: str) -> Capabilities:
    return parse_capabilities(
        parse(f"<DeviceCap><SysCap><isSupportSnapshot>true</isSupportSnapshot></SysCap>{thermal}</DeviceCap>")
    )


@pytest.mark.parametrize(
    "capabilities",
    [
        None,
        Capabilities(),
        _capabilities("<ThermalCap><isSupportThermometry>true</isSupportThermometry></ThermalCap>"),
    ],
    ids=["none_given", "none_sent", "thermal"],
)
async def test_thermometry_where_the_capabilities_allow_it(capabilities: Capabilities | None) -> None:
    """Without capabilities to tell, or with a thermal camera's, the thermometry is asked for and switched."""
    device = _CountingDevice({THERMOMETRY: THERMOMETRY_DOCUMENT})
    detections = Detections(cast("IsapiLink", device), capabilities)
    assert await detections.states(2) == {Detection.THERMOMETRY: False}
    assert await detections.read(Detection.THERMOMETRY, 2) == DetectionState(False, None, ())
    await detections.switch(Detection.THERMOMETRY, 2, on=True)
    assert device.documents[THERMOMETRY] == THERMOMETRY_DOCUMENT.replace("false", "true")


@pytest.mark.parametrize(
    "thermal",
    ["", "<ThermalCap><isSupportThermometry>false</isSupportThermometry></ThermalCap>", "<ThermalCap/>"],
    ids=["no_thermal", "says_false", "thermal_without_thermometry"],
)
async def test_no_thermometry_where_the_capabilities_rule_it_out(thermal: str) -> None:
    """A device whose capabilities do not say it measures temperature is never asked for it."""
    device = _CountingDevice({THERMOMETRY: THERMOMETRY_DOCUMENT})
    detections = Detections(cast("IsapiLink", device), _capabilities(thermal))
    assert Detection.THERMOMETRY not in await detections.states(2)
    assert await detections.read(Detection.THERMOMETRY, 2) is None
    with pytest.raises(Unsupported, match="no thermometry detection"):
        await detections.switch(Detection.THERMOMETRY, 2, on=True)
    assert THERMOMETRY not in device.asked
    assert device.writes == []
