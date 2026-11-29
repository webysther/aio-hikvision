"""Motion-detection writes retain regions that polygon-capable cameras report as grids."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.models.detections import Detection, DetectionState
from aiohikvision.services.detections import Detections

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
