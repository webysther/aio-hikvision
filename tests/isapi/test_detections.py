"""Motion-detection writes retain regions that polygon-capable cameras report as grids."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

from aiohikvision.errors import HikvisionError
from aiohikvision.isapi.wire.faults import DeviceRejected, Unreachable, Unsupported
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.models.capabilities import Capabilities
from aiohikvision.models.detections import Analysis, Detection, DetectionExclusion, DetectionState
from aiohikvision.parsers.capabilities import parse_capabilities
from aiohikvision.parsers.detections import parse_exclusions, paths
from aiohikvision.services.detections import DetectionExcluded, Detections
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
        # As recorders write a line nobody drew: both ends in one corner
        (Detection.LINE_CROSSING, LINE, _points("Coordinates", (0, 1000), (0, 1000)), False),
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


@pytest.mark.parametrize("detection", [Detection.MOTION, Detection.TAMPER, Detection.VIDEO_LOSS])
async def test_a_recorder_switches_the_detection_of_its_camera(detection: Detection) -> None:
    folder = "/ISAPI/ContentMgmt/InputProxy/channels/3/video"
    path = f"{folder}/{paths(detection, 3)[1].rpartition('/')[2]}"
    device = _TextDevice({path: "<Detection><enabled>false</enabled></Detection>"})
    await Detections(cast("IsapiLink", device)).switch(detection, 3, on=True)
    assert device.writes == [(path, "<Detection><enabled>true</enabled></Detection>")]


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


EXCLUSIONS = "/ISAPI/System/mutexFunction?format=json"
LINE_OFF = "<LineDetection><enabled>false</enabled></LineDetection>"


class _ExcludingDevice(_TextDevice):
    """Also answers what excludes a detection, a POST of JSON, with ``answer`` (raised when an error)."""

    def __init__(self, documents: dict[str, str], answer: object) -> None:
        super().__init__(documents)
        self.answer = answer
        self.asked: list[object] = []

    async def call(self, method: str, path: str, **kwargs: object) -> SimpleNamespace:
        if method == "GET":
            return await super().call(method, path)
        assert (method, path, kwargs["content_type"]) == ("POST", EXCLUSIONS, "application/json")
        self.asked.append(json.loads(str(kwargs["body"])))
        if isinstance(self.answer, Exception):
            raise self.answer
        answer = self.answer

        def decode() -> object:
            return json.loads(answer) if isinstance(answer, str) else answer

        return SimpleNamespace(json=decode)


def _telling(flag: str = "true") -> Capabilities:
    return parse_capabilities(
        parse(
            f"<DeviceCap><SysCap/><isSupportGetmutexFuncErrMsg>{flag}</isSupportGetmutexFuncErrMsg></DeviceCap>"
        )
    )


async def test_a_detection_excluded_by_others_is_not_switched_on() -> None:
    """The device names what is in the way: nothing is written, and the error names it too."""
    answer = {
        "MutexFunctionList": [
            {"mutexFunction": "vmd", "channelID": [1, "2"]},
            {"mutexFunction": "someFutureDetection", "channelID": 3},
        ]
    }
    device = _ExcludingDevice({LINE: LINE_OFF}, answer)
    detections = Detections(cast("IsapiLink", device), _telling())
    with pytest.raises(
        DetectionExcluded, match="line_crossing on channel 1 cannot run with motion, someFutureDetection"
    ) as caught:
        await detections.switch(Detection.LINE_CROSSING, on=True)
    assert caught.value.exclusions == (
        DetectionExclusion("vmd", Detection.MOTION, (1, 2)),
        DetectionExclusion("someFutureDetection", None, (3,)),
    )
    assert (caught.value.detection, caught.value.channel) == (Detection.LINE_CROSSING, 1)
    assert device.asked == [{"function": "linedetection", "channelID": 1}]
    assert device.writes == []


@pytest.mark.parametrize(
    "answer",
    [{"MutexFunctionList": []}, {}, "not json", Unsupported("no"), DeviceRejected("no", 400)],
    ids=["none_in_the_way", "no_list", "not_json", "unsupported", "rejected"],
)
async def test_a_detection_nothing_excludes_is_switched_on(answer: object) -> None:
    """Without anything in the way, or without an answer to tell, the switch is written."""
    device = _ExcludingDevice({LINE: LINE_OFF}, answer)
    await Detections(cast("IsapiLink", device), _telling()).switch(Detection.LINE_CROSSING, on=True)
    assert len(device.asked) == 1
    assert device.documents[LINE] == LINE_OFF.replace("false", "true")


@pytest.mark.parametrize(
    ("capabilities", "detection", "path", "on", "enabled"),
    [
        (None, Detection.LINE_CROSSING, LINE, True, "false"),  # no capabilities to tell
        (_telling("false"), Detection.LINE_CROSSING, LINE, True, "false"),
        (_telling(), Detection.LINE_CROSSING, LINE, False, "false"),  # switched off
        (_telling(), Detection.LINE_CROSSING, LINE, True, "true"),  # already on
        (_telling(), Detection.TAMPER, TAMPER, True, "false"),  # never excluded
    ],
    ids=["no_capabilities", "says_false", "switched_off", "already_on", "tamper"],
)
async def test_when_the_device_is_not_asked_what_excludes_a_detection(
    capabilities: Capabilities | None, detection: Detection, path: str, *, on: bool, enabled: str
) -> None:
    device = _ExcludingDevice({path: f"<Detection><enabled>{enabled}</enabled></Detection>"}, {})
    await Detections(cast("IsapiLink", device), capabilities).switch(detection, on=on)
    assert device.asked == []
    assert device.writes  # written all the same


async def test_what_excludes_a_detection_on_its_own() -> None:
    """Motion is asked by its human and vehicle filter's name; channel 0 and tamper are not asked."""
    answer = {"mutexFunctionList": [{"mutexFunction": "fieldDetection", "channelID": ["x", 2]}]}
    device = _ExcludingDevice({}, answer)
    detections = Detections(cast("IsapiLink", device), _telling())
    assert await detections.exclusions(Detection.MOTION, 2) == (
        DetectionExclusion("fieldDetection", Detection.INTRUSION, (2,)),
    )
    assert await detections.exclusions(Detection.MOTION, 0) == ()
    assert await detections.exclusions(Detection.TAMPER) == ()
    assert device.asked == [{"function": "VMDHumanVehicle", "channelID": 2}]


@pytest.mark.parametrize(
    "answer",
    [
        [],
        {"MutexFunctionList": "none"},
        {"MutexFunctionList": ["vmd", {"channelID": [1]}, {"mutexFunction": 7}]},
    ],
    ids=["not_an_object", "not_a_list", "items_without_a_name"],
)
def test_answers_that_name_nothing(answer: object) -> None:
    assert parse_exclusions(answer) == ()


def test_an_exclusion_without_channels() -> None:
    assert parse_exclusions({"MutexFunctionList": [{"mutexFunction": "shelteralarm"}]}) == (
        DetectionExclusion("shelteralarm", Detection.TAMPER, ()),
    )


ANALYSIS = "/ISAPI/System/Video/inputs/channels/1/VCAResource"
RUNS_FACES = "<VCAResource><type>facesnap</type></VCAResource>"
OFFERS = '<VCAResource><type opt="smart,facesnap, close"/></VCAResource>'


async def test_the_kind_of_analysis_a_camera_runs() -> None:
    """What it runs, and what it can be changed to; None without the choice."""
    device = _TextDevice({ANALYSIS: RUNS_FACES, f"{ANALYSIS}/capabilities": OFFERS})
    detections = Detections(cast("IsapiLink", device))
    assert await detections.analysis() == Analysis("facesnap", ("smart", "facesnap", "close"))
    assert await detections.analysis(2) is None
    del device.documents[f"{ANALYSIS}/capabilities"]
    assert await detections.analysis() == Analysis("facesnap")
    device.documents[ANALYSIS] = "<VCAResource/>"
    assert await detections.analysis() is None
    assert device.writes == []


async def test_a_missing_detection_says_which_analysis_runs() -> None:
    device = _TextDevice({ANALYSIS: RUNS_FACES, f"{ANALYSIS}/capabilities": OFFERS})
    detections = Detections(cast("IsapiLink", device))
    with pytest.raises(Unsupported) as caught:
        await detections.switch(Detection.LINE_CROSSING, on=True)
    assert str(caught.value) == (
        "channel 1 has no line_crossing detection: the camera runs the analysis facesnap "
        "(it can run smart, close instead)"
    )
    with pytest.raises(Unsupported) as caught:  # tampering is not the analysis's
        await detections.switch(Detection.TAMPER, on=True)
    assert str(caught.value) == "channel 1 has no tamper detection"


class _RefusingDevice(_TextDevice):
    """Refuses every write, and the analysis with an error when ``broken``."""

    broken = False

    async def read_xml(self, path: str, *, optional: bool) -> XmlNode | None:
        if self.broken and path == ANALYSIS:
            message = "gone"
            raise Unreachable(message)
        return await super().read_xml(path, optional=optional)

    async def write_xml(self, path: str, text: str) -> None:
        del path, text
        message = "no"
        raise DeviceRejected(message, 400)


@pytest.mark.parametrize(
    ("documents", "broken", "notes"),
    [
        (
            {ANALYSIS: RUNS_FACES},
            False,
            ["line_crossing was not switched on: the camera runs the analysis facesnap"],
        ),
        ({}, False, []),
        ({}, True, []),
    ],
    ids=["one_kind_at_a_time", "no_choice", "not_answered"],
)
async def test_a_refused_detection_says_which_analysis_runs(
    documents: dict[str, str], notes: list[str], *, broken: bool
) -> None:
    """The device's own refusal is raised, with a note on what may be behind it."""
    device = _RefusingDevice({LINE: LINE_OFF, **documents})
    device.broken = broken
    with pytest.raises(DeviceRejected) as caught:
        await Detections(cast("IsapiLink", device)).switch(Detection.LINE_CROSSING, on=True)
    assert getattr(caught.value, "__notes__", []) == notes
