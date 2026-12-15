"""What a thermal camera measures, its rules and settings, and its alerts.

The documents come in XML or in JSON, a few in either: each is first read as plain values (an
element of XML as a member of JSON) with its names in lower case, so one parser reads both.
Numbers and flags may come as text. A temperature is returned as the camera wrote it, never
converted.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Mapping  # the dataclasses read their annotations
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Any, Final

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.isapi.wire.xmlview import RawDocument, XmlNode, parse
from aiohikvision.models.thermal import (
    AlarmCondition,
    AlarmRule,
    AlertRegion,
    Area,
    DifferenceAlarm,
    DistanceUnit,
    Limit,
    Measurement,
    MeasuringMode,
    MeasuringPreset,
    MeasuringRule,
    PastTemperature,
    PixelTemperatures,
    Position,
    RuleKind,
    ScreeningResult,
    ScreeningRule,
    Ship,
    ShipCount,
    ShipScene,
    TemperatureUnit,
    ThermalAlert,
    ThermalAlertType,
    ThermalFeature,
    ThermalFunction,
)

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.feed import Part

THERMAL_CAPABILITIES: Final = "/ISAPI/Thermal/capabilities"
_CHANNEL: Final = "/ISAPI/Thermal/channels/{channel}"
MODE_PATH: Final = f"{_CHANNEL}/thermometryMode"
FUNCTION_PATH: Final = f"{_CHANNEL}/thermIntell"
LIVE_PATH: Final = f"{_CHANNEL}/thermometry/realTimethermometry/rules?format=json"
LIVE_RULE_PATH: Final = f"{_CHANNEL}/thermometry/realTimethermometry/rules/{{rule}}?format=json"
PIXELS_PATH: Final = f"{_CHANNEL}/thermometry/jpegPicWithAppendData?format=json"
HISTORY_PATH: Final = f"{_CHANNEL}/historyTemperature"
PRESET_PATH: Final = f"{_CHANNEL}/thermometry/{{preset}}"
RULE_PATH: Final = f"{PRESET_PATH}/regions/{{rule}}"
ALARM_RULES_PATH: Final = f"{PRESET_PATH}/alarmRules"
PRESET_TEMPERATURES_PATH: Final = f"{PRESET_PATH}/rulesTemperatureInfo?format=json"
SCREENING_RULES_PATH: Final = f"{_CHANNEL}/faceThermometry/regions"
SCREENING_RULE_PATH: Final = f"{SCREENING_RULES_PATH}/{{rule}}"
SCREENING_RESULT_PATH: Final = f"{SCREENING_RULE_PATH}/detectionInfo"
SHIP_BASIC_PATH: Final = f"{_CHANNEL}/shipsDetection/basicParam?format=json"
SHIP_ADVANCED_PATH: Final = f"{_CHANNEL}/shipsDetection/advanceParam?format=json"
SHIP_SCENES_PATH: Final = f"{_CHANNEL}/shipsDetection?format=json"
SHIP_COUNT_PATH: Final = f"{_CHANNEL}/shipsDetection/{{scene}}/shipsDetectionCount?format=json"

ALARM_ITEMS: Final = "ThermometryAlarmModeList/ThermometryAlarmMode"
DIFFERENCE_ITEMS: Final = "TemperatureDifferenceComparisonList/TemperatureDifferenceComparison"

FEATURE_FLAGS: Final = {
    ThermalFeature.THERMOMETRY: "isSupportThermometry",
    ThermalFeature.MEASURING_MODE: "isSupportThermometryMode",
    ThermalFeature.LIVE_MEASUREMENTS: "isSupportRealTimethermometryForHTTP",
    ThermalFeature.PIXEL_TEMPERATURES: "isSupportJpegPicWithAppendData",
    ThermalFeature.HISTORY: "isSupportThermometryHistorySearch",
    ThermalFeature.FIRE_DETECTION: "isSupportFireDetection",
    ThermalFeature.SHIP_DETECTION: "isSupportShipsDetectionWithScene",
    ThermalFeature.BURN_PREVENTION: "isSupportBurningPrevention",
    ThermalFeature.PICTURE_IN_PICTURE: "isSupportThermalPip",
    ThermalFeature.SCREENING: "isSupportFaceThermometry",
    ThermalFeature.COMPENSATION: "isSupportBodyTemperatureCompensation",
    ThermalFeature.BLACK_BODY: "isSupportThermalBlackBody",
}
"""The element of ``ThermalCap`` that says the camera has each feature."""

_UNITS: Final = {
    # As alerts and histories, the settings, and the live measurements write them
    "celsius": TemperatureUnit.CELSIUS,
    "fahrenheit": TemperatureUnit.FAHRENHEIT,
    "kelvin": TemperatureUnit.KELVIN,
    "degreecentigrade": TemperatureUnit.CELSIUS,
    "degreefahrenheit": TemperatureUnit.FAHRENHEIT,
    "degreekelvin": TemperatureUnit.KELVIN,
    "0": TemperatureUnit.CELSIUS,
    "1": TemperatureUnit.FAHRENHEIT,
    "2": TemperatureUnit.KELVIN,
}
_KINDS: Final = {
    "point": RuleKind.POINT,
    "line": RuleKind.LINE,
    "region": RuleKind.AREA,
    "0": RuleKind.POINT,
    "1": RuleKind.AREA,
    "2": RuleKind.LINE,
}
_CONDITION_SPELLINGS: Final = {
    AlarmCondition.HIGHEST_ABOVE: "highestGreater",
    AlarmCondition.HIGHEST_BELOW: "highestLess",
    AlarmCondition.LOWEST_ABOVE: "lowestGreater",
    AlarmCondition.LOWEST_BELOW: "lowestLess",
    AlarmCondition.AVERAGE_ABOVE: "averageGreater",
    AlarmCondition.AVERAGE_BELOW: "averageLess",
    AlarmCondition.DIFFERENCE_ABOVE: "diffTempGreater",
    AlarmCondition.DIFFERENCE_BELOW: "diffTempLess",
}
_CONDITIONS: Final = {
    **{spelling.lower(): condition for condition, spelling in _CONDITION_SPELLINGS.items()},
    # As the pre-alarm's alert says it
    "highest temp is higher than": AlarmCondition.HIGHEST_ABOVE,
    "highest temp is lower than": AlarmCondition.HIGHEST_BELOW,
    "lowest temp is higher than": AlarmCondition.LOWEST_ABOVE,
    "lowest temp is lower than": AlarmCondition.LOWEST_BELOW,
    "average temp is higher than": AlarmCondition.AVERAGE_ABOVE,
    "average temp is lower than": AlarmCondition.AVERAGE_BELOW,
    "temp diff is higher than": AlarmCondition.DIFFERENCE_ABOVE,
    "temp diff is lower than": AlarmCondition.DIFFERENCE_BELOW,
    # The two fields of the difference alarm's alert: alarmType, then alarmRule
    "maxtemperature greater": AlarmCondition.HIGHEST_ABOVE,
    "maxtemperature less": AlarmCondition.HIGHEST_BELOW,
    "mintemperature greater": AlarmCondition.LOWEST_ABOVE,
    "mintemperature less": AlarmCondition.LOWEST_BELOW,
    "averagetemperature greater": AlarmCondition.AVERAGE_ABOVE,
    "averagetemperature less": AlarmCondition.AVERAGE_BELOW,
}
_FUNCTIONS: Final = {
    "thermometryandsmart": ThermalFunction.THERMOMETRY_AND_SMART,
    "shipsdetection": ThermalFunction.SHIP_DETECTION,
    "firedetection": ThermalFunction.FIRE_DETECTION,
    "pip": ThermalFunction.PICTURE_IN_PICTURE,
    "facethermometry": ThermalFunction.SCREENING,
    "thermometryandsmokefiredetection": ThermalFunction.THERMOMETRY_AND_SMOKE_FIRE,
    "thermometryandfiredetection": ThermalFunction.THERMOMETRY_AND_FIRE,
    "basicbehavior": ThermalFunction.SMART,
    "thermometry": ThermalFunction.THERMOMETRY,
}
ALERT_TYPES: Final = {
    "tma": ThermalAlertType.ALARM,
    "tmpa": ThermalAlertType.PRE_ALARM,
    "tda": ThermalAlertType.DIFFERENCE,
    "temperatureintervalmeasurement": ThermalAlertType.INTERVAL,
    "firedetection": ThermalAlertType.FIRE,
    "shipsdetection": ThermalAlertType.SHIP,
    "dredgerdetection": ThermalAlertType.DREDGER,
    "thermalcalibrationfileexception": ThermalAlertType.CALIBRATION_FAULT,
}
"""What each event type of a thermal camera (``eventType``, in lower case) alerts of."""

_CALIBRATING_POINT: Final = "Point/CalibratingCoordinates"
_POINTS_OF: Final = {RuleKind.POINT: (1, 1), RuleKind.LINE: (2, 2), RuleKind.AREA: (3, None)}
"""How many points each kind of rule is drawn with, at least and at most."""

_BLOCK: Final = "@aiohikvision-block@"
"""What stands for a block of XML until it is put in: ``RawDocument`` sets texts, and escapes them."""


# ---------------------------------------------------------------- plain values


def _plain(document: object) -> Any:  # noqa: ANN401  # a document of any shape
    """Return a document (XML or JSON) as plain values, its names in lower case.

    An element with elements in it is an object, another its text; one that repeats is a list.
    """
    if isinstance(document, XmlNode):
        members: dict[str, Any] = {}
        for child in document.children():
            name, value = child.name.lower(), _plain(child)
            if name not in members:
                members[name] = value
            elif isinstance(members[name], list):
                members[name].append(value)
            else:
                members[name] = [members[name], value]
        return members or document.value
    if isinstance(document, dict):
        return {str(key).strip().lower(): _plain(value) for key, value in document.items()}
    if isinstance(document, list):
        return [_plain(item) for item in document]
    return document


def _at(section: object, path: str) -> Any:  # noqa: ANN401  # a value of any type
    """Return what is at a path of names below a section; None when something on the way is missing."""
    for name in path.lower().split("/"):
        section = section.get(name) if isinstance(section, dict) else None
    return section


def _items(section: object, holder: str, name: str) -> list[dict[str, Any]]:
    """Return the objects of a list, however it is wrapped.

    ``{"List": [{"Item": {}}]}``, ``{"List": {"Item": [{}]}}``, and a list of the items themselves.
    """
    held = _at(section, holder)
    found: list[Any] = []
    for entry in held if isinstance(held, list) else [held]:
        inner = _at(entry, name)
        if inner is None:
            inner = entry
        found.extend(inner if isinstance(inner, list) else [inner])
    return [item for item in found if isinstance(item, dict) and item]


def _text(value: object) -> str | None:
    """Return a value as text; None for an empty one, and for a section."""
    if value is None or isinstance(value, dict | list):
        return None
    return str(value).strip() or None


def _flag(value: object) -> bool | None:
    """Return a flag, written as such or as text; None for anything else."""
    return {"true": True, "1": True, "false": False, "0": False}.get((_text(value) or "").lower())


def _number(value: object) -> float | None:
    """Return a number, written as such or as text; None for anything else."""
    try:
        number = float(_text(value) or "")
    except ValueError:
        return None
    return number if math.isfinite(number) else None


def _integer(value: object) -> int | None:
    """Return a whole number (a decimal is truncated); None for anything else."""
    number = _number(value)
    return None if number is None else int(number)


def _time(value: object) -> datetime | None:
    """Return an ISO 8601 time, with its offset when it has one; None for anything else."""
    try:
        return datetime.fromisoformat(_text(value) or "")
    except ValueError:
        return None


def _lookup[E](table: Mapping[str, E], value: object, other: E) -> E | None:
    """Return the member a spelling names; ``other`` for an unknown one, None for none."""
    text = _text(value)
    return None if text is None else table.get(text.lower(), other)


def _unit(value: object) -> TemperatureUnit | None:
    return _lookup(_UNITS, value, TemperatureUnit.OTHER)


def _kind(value: object) -> RuleKind | None:
    return _lookup(_KINDS, value, RuleKind.OTHER)


def _condition(value: object) -> AlarmCondition | None:
    return _lookup(_CONDITIONS, value, AlarmCondition.OTHER)


def _position(section: object) -> Position | None:
    """Return a point (``positionX`` and ``positionY``, or ``x`` and ``y``); None without both."""
    for across, down in (("positionX", "positionY"), ("x", "y")):
        x, y = _number(_at(section, across)), _number(_at(section, down))
        if x is not None and y is not None:
            return Position(x, y)
    return None


def _points(section: object, holder: str, name: str = "RegionCoordinates") -> tuple[Position, ...]:
    """Return the points of a list of them."""
    return tuple(
        position for item in _items(section, holder, name) if (position := _position(item)) is not None
    )


# -------------------------------------------------------------------- settings


@dataclass(frozen=True, slots=True)
class Field:
    """Where a setting is in its document, and how it is read and written."""

    element: str
    """Its element (or member of JSON), by its path below the root."""
    read: Callable[[object], Any]
    """Read what the camera wrote as the value of the model."""
    spellings: Mapping[Any, str] | None = None
    """How the camera writes each value, when it is an enum."""

    def write(self, value: object) -> str:
        """Return a value as the camera writes it; raise ``ValueError`` for one it has no word for."""
        if self.spellings is not None:
            if (spelling := self.spellings.get(value)) is None:
                message = f"{value!r} cannot be written to {self.element}"
                raise ValueError(message)
            return spelling
        return str(value).lower() if isinstance(value, bool) else str(value)


_UNIT_SPELLINGS: Final = {
    TemperatureUnit.CELSIUS: "degreeCentigrade",
    TemperatureUnit.FAHRENHEIT: "degreeFahrenheit",
    TemperatureUnit.KELVIN: "degreeKelvin",
}
# The camera writes these as the models name them
_DISTANCE_UNITS: Final[Mapping[str, DistanceUnit]] = {
    unit.value: unit for unit in DistanceUnit if unit is not DistanceUnit.OTHER
}
_MODES: Final[Mapping[str, MeasuringMode]] = {
    mode.value: mode for mode in MeasuringMode if mode is not MeasuringMode.OTHER
}


def _distance_unit(value: object) -> DistanceUnit | None:
    return _lookup(_DISTANCE_UNITS, value, DistanceUnit.OTHER)


def _mode(value: object) -> MeasuringMode | None:
    return _lookup(_MODES, value, MeasuringMode.OTHER)


# What a rule and the settings of a channel both say of their target
_TARGET_FIELDS: Final[Mapping[str, Field]] = {
    "enabled": Field("enabled", _flag),
    "emissivity": Field("emissivity", _number),
    "emissivity_mode": Field("emissivityMode", _text),
    "distance": Field("distance", _integer),
    "distance_unit": Field(
        "distanceUnit", _distance_unit, {unit: spelling for spelling, unit in _DISTANCE_UNITS.items()}
    ),
    "reflection": Field("reflectiveEnable", _flag),
    "reflected_temperature": Field("reflectiveTemperature", _number),
}

MODE_FIELDS: Final[Mapping[str, Field]] = {
    "mode": Field("mode", _mode, {mode: spelling for spelling, mode in _MODES.items()})
}
RULE_FIELDS: Final[Mapping[str, Field]] = {**_TARGET_FIELDS, "name": Field("name", _text)}
ALARM_FIELDS: Final[Mapping[str, Field]] = {
    "enabled": Field("enabled", _flag),
    "condition": Field("rule", _condition, _CONDITION_SPELLINGS),
    "pre_alarm": Field("alert", _number),
    "alarm": Field("alarm", _number),
    "threshold": Field("threshold", _number),
    "pre_alarm_delay": Field("alertFilteringTime", _integer),
    "alarm_delay": Field("alarmFilteringTime", _integer),
}
DIFFERENCE_FIELDS: Final[Mapping[str, Field]] = {
    "enabled": Field("enabled", _flag),
    "condition": Field("rule", _condition, _CONDITION_SPELLINGS),
    "difference": Field("temperatureDifference", _number),
}
SCREENING_RULE_FIELDS: Final[Mapping[str, Field]] = {
    "name": Field("name", _text),
    "enabled": Field("enabled", _flag),
    "sensitivity": Field("sensitivity", _integer),
    "target_speed": Field("targetSpeed", _integer),
    "alarm_temperature": Field("alarmTemperature", _number),
    "pre_alarm": Field("alert", _number),
    "condition": Field("alarmRule", _condition, _CONDITION_SPELLINGS),
}
SHIP_BASIC_FIELDS: Final[Mapping[str, Field]] = {
    "enabled": Field("enabled", _flag),
    "overlay": Field("displayShipInfoOnStreamEnabled", _flag),
    "camera_height": Field("horizontalHeight", _number),
    "return_after": Field("backToSceneTime", _integer),
}
SHIP_ADVANCED_FIELDS: Final[Mapping[str, Field]] = {
    "sensitivity": Field("targetDetectionThreshold", _integer),
    "generation_speed": Field("targetGenerationSpeed", _integer),
}


@dataclass(frozen=True, slots=True)
class Section:
    """The settings of a feature, one XML document for each channel."""

    path: str
    """Where the document is; what its settings take is at ``capabilities`` below it."""
    fields: Mapping[str, Field]
    """Each setting, by its name in the model."""


SECTIONS: Final[Mapping[ThermalFeature, Section]] = {
    ThermalFeature.THERMOMETRY: Section(
        f"{_CHANNEL}/thermometry/basicParam",
        {
            **_TARGET_FIELDS,
            "unit": Field("temperatureUnit", _unit, _UNIT_SPELLINGS),
            "temperature_range": Field("temperatureRange", _text),
            "environment_temperature": Field("enviroTemperature", _integer),
            "humidity": Field("enviroHumidity", _integer),
            "transmittance": Field("thermalOpticalTransmittance", _number),
            "window_temperature": Field("externalOpticsWindowCorrection", _number),
            "pre_alarm": Field("alert", _number),
            "alarm": Field("alarm", _number),
            "tolerance": Field("toleranceTemperature", _number),
            "pre_alarm_delay": Field("alertFilteringTime", _integer),
            "alarm_delay": Field("alarmFilteringTime", _integer),
            "stream_overlay": Field("streamOverlay", _flag),
            "picture_overlay": Field("pictureOverlay", _flag),
        },
    ),
    ThermalFeature.FIRE_DETECTION: Section(
        f"{_CHANNEL}/fireDetection",
        {
            "enabled": Field("enabled", _flag),
            "sensitivity": Field("sensitivity", _integer),
            "confirm_time": Field("fireComfirmTime", _integer),  # spelled so by the cameras
            "mode": Field("detectionMode", _text),
            "strategy": Field("AlarmStrategy/strategyType", _text),
            "smoke": Field("SmokeDetection/enabled", _flag),
            "smoke_sensitivity": Field("SmokeDetection/sensitivity", _integer),
            "overlay": Field("fireRegionOverlay", _flag),
        },
    ),
    ThermalFeature.BURN_PREVENTION: Section(
        f"{_CHANNEL}/burningPrevention",
        {
            "enabled": Field("enabled", _flag),
            "mode": Field("mode", _text),
            "protection": Field("protectionMode", _text),
            "closed_for": Field("closedDuration", _integer),
            "shutter": Field("shutterStatus", _text),
            "recovery": Field("burningRecoveryEnabled", _flag),
            "movement_for": Field("movementDuration", _integer),
        },
    ),
    ThermalFeature.PICTURE_IN_PICTURE: Section(
        f"{_CHANNEL}/pip",
        {
            "enabled": Field("enabled", _flag),
            "mode": Field("pipMode", _text),
            "overlap": Field("overlapType", _text),
            "transparency": Field("transparency", _integer),
            "image_fusion": Field("imageFusionRatio", _integer),
            "border_fusion": Field("borderFusionRatio", _integer),
            "distance": Field("distance", _number),
        },
    ),
    ThermalFeature.SCREENING: Section(
        f"{_CHANNEL}/faceThermometry",
        {
            "enabled": Field("faceThermometryEnabled", _flag),
            "mode": Field("mode", _text),
            "alarm": Field("alarmEnabled", _flag),
            "alarm_interval": Field("alarmIntervalTime", _number),
            "temperature_overlay": Field("thermometrShowEnabled", _flag),  # spelled so by the cameras
            "face_pictures": Field("faceSnapUploadEnabled", _flag),
        },
    ),
    ThermalFeature.COMPENSATION: Section(
        f"{_CHANNEL}/bodyTemperatureCompensation",
        {
            "mode": Field("type", _text),
            "manual_enabled": Field("ManualParam/temperatureCompensation", _flag),
            "manual_value": Field("ManualParam/compensationValue", _number),
            "manual_environment": Field("ManualParam/environmentalTemperature", _number),
            "automatic_enabled": Field("AutoParam/temperatureCompensation", _flag),
            "automatic_value": Field("AutoParam/compensationValue", _number),
            "automatic_correction": Field("AutoParam/smartCorrection", _number),
            "automatic_environment": Field("AutoParam/environmentalTemperature", _number),
        },
    ),
    ThermalFeature.BLACK_BODY: Section(
        f"{_CHANNEL}/blackBody",
        {
            "enabled": Field("enabled", _flag),
            "temperature": Field("temperature", _number),
            "emissivity": Field("emissivity", _number),
            "distance": Field("distance", _number),
            "center": Field("CentrePoint/CalibratingCoordinates", _position),
        },
    ),
}
"""The features whose settings are one document for each channel."""


def read_fields(document: object, fields: Mapping[str, Field]) -> dict[str, Any]:
    """Return each setting of a document, by its name in the model; None for one it does not have."""
    section = _plain(document)
    return {name: field.read(_at(section, field.element)) for name, field in fields.items()}


def parse_limits(document: XmlNode | None, fields: Mapping[str, Field]) -> dict[str, Limit]:
    """Return what each setting takes, from the capabilities beside its document.

    Only the settings whose choices or range the camera gives are there.
    """
    limits = {}
    for name, field in fields.items():
        node = document.first(field.element) if document is not None else None
        if node is None:
            continue
        limit = Limit(
            tuple(
                str(field.read(option)) if field.spellings is not None else option
                for option in node.options("")
            ),
            _number(node.attrs.get("min")),
            _number(node.attrs.get("max")),
        )
        if limit != Limit():
            limits[name] = limit
    return limits


def edit(text: str, texts: Mapping[str, str], blocks: Mapping[str, str] | None = None) -> str:
    """Return a document with the text of some elements replaced, the rest as the camera wrote it.

    ``texts`` has the new text of each element, ``blocks`` the XML to put in each, by their paths.
    ``Unsupported`` for an element the document does not have.
    """
    raw = RawDocument(text)
    for element, value in texts.items():
        if not raw.set(element, value):
            message = f"the document has no element {element}"
            raise Unsupported(message)
    for element, block in (blocks or {}).items():
        if not raw.set(element, _BLOCK):
            message = f"the document has no element {element}"
            raise Unsupported(message)
        raw.text = raw.text.replace(_BLOCK, block)
    return raw.text


def edit_item(text: str, items: str, number: int, texts: Mapping[str, str]) -> str:
    """Return a document with elements of one item of a list replaced, as :func:`edit`.

    ``items`` is the path of the items, ``number`` the id of the one to change.
    """
    nodes = enumerate(parse(text).all(items))
    index = next((index for index, node in nodes if node.numeric("id") == number), None)
    if index is None:
        message = f"the document has no {items} {number}"
        raise Unsupported(message)
    raw = RawDocument(text)
    item = edit(f"<item>{raw.get(items, index)}</item>", texts)
    raw.set(items, _BLOCK, index)
    return raw.text.replace(_BLOCK, item.removeprefix("<item>").removesuffix("</item>"))


def find_item(document: XmlNode, items: str, number: int) -> XmlNode | None:
    """Return the item of a list by its id; None when the list has none of that id."""
    return next((node for node in document.all(items) if node.numeric("id") == number), None)


def drawing(document: XmlNode, points: Iterable[Position]) -> tuple[dict[str, str], dict[str, str]]:
    """Return what draws a rule (``ThermometryRegion``) anew, as the ``texts`` and ``blocks`` of :func:`edit`.

    ``ValueError`` when the rule does not take that many points: one for a point, two for a
    line, three or more for an area. ``Unsupported`` for a rule of an unknown kind.
    """
    drawn = [(f"{point.x:g}", f"{point.y:g}") for point in points]
    rule = _plain(document)
    kind = _kind(_at(rule, "type"))
    if kind not in _POINTS_OF:
        message = f"a rule of kind {kind} cannot be drawn"
        raise Unsupported(message)
    fewest, most = _POINTS_OF[kind]
    if len(drawn) < fewest or (most is not None and len(drawn) > most):
        message = f"{len(drawn)} points do not draw a rule of kind {kind}"
        raise ValueError(message)
    if kind is RuleKind.POINT:
        ((x, y),) = drawn
        return {f"{_CALIBRATING_POINT}/positionX": x, f"{_CALIBRATING_POINT}/positionY": y}, {}
    corners = "".join(
        f"<RegionCoordinates><positionX>{x}</positionX><positionY>{y}</positionY></RegionCoordinates>"
        for x, y in drawn
    )
    return {}, {f"{_shape_name(rule, kind)}/RegionCoordinatesList": corners}


def _shape_name(rule: object, kind: RuleKind | None) -> str:
    """Return the section that holds the points of a rule and what it measured.

    A line has its own (``Line``), or that of the areas on a camera that has no other.
    """
    if kind is RuleKind.POINT:
        return "Point"
    return "Line" if kind is RuleKind.LINE and _at(rule, "Line") else "Region"


# ------------------------------------------------------------ what it is, rules


def parse_features(document: XmlNode | None) -> frozenset[ThermalFeature] | None:
    """Return what a camera says it does, from its ``ThermalCap``; None without one."""
    if document is None:
        return None
    return frozenset(feature for feature, name in FEATURE_FLAGS.items() if document.flag(name))


def parse_function(document: XmlNode | None) -> ThermalFunction | None:
    """Return what a thermal channel runs (``ThermIntell``); None without one."""
    return _lookup(_FUNCTIONS, _at(_plain(document), "intellType"), ThermalFunction.OTHER)


def parse_preset(document: XmlNode | None, number: int) -> MeasuringPreset | None:
    """Return the rules of a preset (``ThermometryScene``); None without one."""
    if document is None:
        return None
    scene = _plain(document)
    screen = _at(scene, "normalizedScreenSize")
    return MeasuringPreset(
        number,
        _integer(_at(screen, "normalizedScreenWidth")),
        _integer(_at(screen, "normalizedScreenHeight")),
        tuple(
            rule
            for item in _items(scene, "ThermometryRegionList", "ThermometryRegion")
            if (rule := _rule(item)) is not None
        ),
    )


def parse_points(document: XmlNode) -> tuple[Position, ...]:
    """Return where a rule (``ThermometryRegion``) is drawn."""
    return _rule_points(_plain(document))


def _rule_points(item: object) -> tuple[Position, ...]:
    kind = _kind(_at(item, "type"))
    if kind is RuleKind.POINT:
        center = _position(_at(item, _CALIBRATING_POINT))
        return (center,) if center else ()
    return _points(_at(item, _shape_name(item, kind)), "RegionCoordinatesList")


def _rule(item: dict[str, Any]) -> MeasuringRule | None:
    number, kind = _integer(_at(item, "id")), _kind(_at(item, "type"))
    if number is None:
        return None
    measured = _at(item, _shape_name(item, kind))
    return MeasuringRule(
        id=number,
        kind=kind,
        points=_rule_points(item),
        temperature=_number(_at(measured, "TempValue")),
        maximum=_number(_at(measured, "highestTempValue")),
        minimum=_number(_at(measured, "lowestTempValue")),
        average=_number(_at(measured, "averageTempValue")),
        difference=_number(_at(measured, "diffTempValue")),
        **read_fields(item, RULE_FIELDS),
    )


def parse_alarm_rules(document: XmlNode | None) -> tuple[AlarmRule, ...]:
    """Return when each rule of a preset raises an alarm (``ThermometryAlarmRule``)."""
    return tuple(
        AlarmRule(id=number, name=_text(_at(item, "name")), **read_fields(item, ALARM_FIELDS))
        for item in _items(_plain(document), *ALARM_ITEMS.split("/"))
        if (number := _integer(_at(item, "id"))) is not None
    )


def parse_difference_alarms(document: XmlNode | None) -> tuple[DifferenceAlarm, ...]:
    """Return when the difference of two rules raises an alarm (``ThermometryAlarmRule``)."""
    return tuple(
        DifferenceAlarm(
            id=number,
            rules=tuple(
                rule for name in ("ruleID1", "ruleID2") if (rule := _integer(_at(item, name))) is not None
            ),
            **read_fields(item, DIFFERENCE_FIELDS),
        )
        for item in _items(_plain(document), *DIFFERENCE_ITEMS.split("/"))
        if (number := _integer(_at(item, "id"))) is not None
    )


# ---------------------------------------------------------------- temperatures


def parse_measurements(document: object) -> tuple[Measurement, ...]:
    """Return what rules measure now, from live JSON (``ThermometryUploadList`` or ``ThermometryUpload``)."""
    plain = _plain(document)
    uploads = _at(plain, "ThermometryUploadList") or plain
    items = _items({"list": uploads}, "list", "ThermometryUpload")
    return tuple(_measurement(item) for item in items if not {"ruleid", "thermometryunit"}.isdisjoint(item))


def _measurement(item: dict[str, Any]) -> Measurement:
    shape = _at(item, "LinePolygonThermCfg")
    return Measurement(
        rule_id=_integer(_at(item, "ruleID")),
        unit=_unit(_at(item, "thermometryUnit")),
        kind=_kind(_at(item, "ruleCalibType")),
        name=_text(_at(item, "ruleName")),
        preset=_integer(_at(item, "presetNo")),
        temperature=_number(_at(item, "PointThermCfg/temperature")),
        maximum=_number(_at(shape, "MaxTemperature")),
        minimum=_number(_at(shape, "MinTemperature")),
        average=_number(_at(shape, "AverageTemperature")),
        difference=_number(_at(shape, "TemperatureDiff")),
        hottest=_position(_at(item, "HighestPoint")),
        coldest=_position(_at(item, "LowestPoint")),
        center_point=_number(_at(item, "centerPointTemperature")),
        highest_point=_number(_at(item, "highestPointTemperature")),
        lowest_point=_number(_at(item, "lowestPointTemperature")),
        frozen=_flag(_at(item, "isFreezedata")),
    )


def parse_preset_measurements(document: object, preset: int) -> tuple[Measurement, ...]:
    """Return what the rules of a preset measure (``ThermometryRulesTemperatureInfoList``), in Celsius."""
    items = _items(_plain(document), "ThermometryRulesTemperatureInfoList", "ThermometryRulesTemperatureInfo")
    return tuple(
        Measurement(
            rule_id=number,
            unit=TemperatureUnit.CELSIUS,  # always, whatever the unit the camera is set to
            preset=preset,
            maximum=_number(_at(item, "maxTemperature")),
            minimum=_number(_at(item, "minTemperature")),
            average=_number(_at(item, "averageTemperature")),
            hottest=_position(_at(item, "MaxTemperaturePoint")),
            coldest=_position(_at(item, "MinTemperaturePoint")),
            frozen=_flag(_at(item, "isFreezedata")),
        )
        for item in items
        if (number := _integer(_at(item, "id"))) is not None
    )


def history_query(preset: int, since: datetime, rules: Iterable[int]) -> str:
    """Return the document that asks what rules of a preset measured since a time."""
    wanted = "".join(f"<ruleId>{rule}</ruleId>" for rule in rules)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<HistoryTemperatureDescription version="2.0" xmlns="http://www.hikvision.com/ver20/XMLSchema">'
        f"<id>{preset}</id><startTime>{since.isoformat(timespec='seconds')}</startTime>"
        f"<RuleIdList>{wanted}</RuleIdList></HistoryTemperatureDescription>"
    )


def parse_history(document: XmlNode) -> tuple[PastTemperature, ...]:
    """Return what rules measured before (``HistoryTemperatureResult``)."""
    result = _plain(document)
    unit = _unit(_at(result, "thermometryUnit"))
    return tuple(
        PastTemperature(number, time, temperature, unit)
        for rule in _items(result, "RuleInfoList", "RuleInfo")
        if (number := _integer(_at(rule, "ruleId"))) is not None
        for item in _items(rule, "TempInfoList", "TempInfo")
        if (time := _time(_at(item, "time"))) is not None
        and (temperature := _number(_at(item, "tempValue"))) is not None
    )


def parse_pixel_temperatures(description: object, parts: Iterable[Part]) -> PixelTemperatures | None:
    """Return a picture with the temperature of its pixels, from its description and the parts after it.

    None when no part holds temperatures.
    """
    sizes = _at(_plain(description), "JpegPictureWithAppendData")
    pictures, data = [], b""
    for part in parts:
        if part.content_type.startswith("image/"):
            pictures.append(part.body)
        else:
            data = data or part.body
    if not data:
        return None
    return PixelTemperatures(
        data=data,
        value_size=_integer(_at(sizes, "temperatureDataLength")),
        data_size=_integer(_at(sizes, "p2pDataLen")),
        scale=_number(_at(sizes, "scale")),
        offset=_number(_at(sizes, "offset")),
        width=_integer(_at(sizes, "jpegPicWidth")),
        height=_integer(_at(sizes, "jpegPicHeight")),
        frozen=_flag(_at(sizes, "isFreezedata")),
        pictures=tuple(pictures),
    )


# ------------------------------------------------------------------- screening


def parse_screening_rules(document: XmlNode | None) -> tuple[ScreeningRule, ...]:
    """Return the areas where people are measured (``FaceThermometryRegionList``)."""
    items = _items({"list": _plain(document)}, "list", "ThermometryRegion")
    return tuple(
        ScreeningRule(
            id=number,
            points=_points(_at(item, "Region"), "RegionCoordinatesList"),
            **read_fields(item, SCREENING_RULE_FIELDS),
        )
        for item in items
        if (number := _integer(_at(item, "id"))) is not None
    )


def parse_screening_result(document: XmlNode) -> ScreeningResult | None:
    """Return what an area measured last (``FaceThermDetectionInfo``), in Celsius; None without an id."""
    result = _plain(document)
    number = _integer(_at(result, "id"))
    if number is None:
        return None
    return ScreeningResult(
        rule_id=number,
        name=_text(_at(result, "name")),
        time=_time(_at(result, "time")),
        face=_flag(_at(result, "faceDetectionState")),
        temperature=_number(_at(result, "alarmTemperature")),
        limit=_number(_at(result, "ruleTemperature")),
        minimum=_number(_at(result, "minTemperature")),
        average=_number(_at(result, "averageTemperature")),
        condition=_condition(_at(result, "alarmRule")),
    )


# ----------------------------------------------------------------------- ships


def parse_ship_scenes(document: object) -> tuple[ShipScene, ...]:
    """Return the views where ships are detected (``ShipsDetectionSceneList``)."""
    return tuple(
        ShipScene(number, _text(_at(item, "sceneName")))
        for item in _items(_plain(document), "ShipsDetectionSceneList", "ShipsDetectionScene")
        if (number := _integer(_at(item, "sid"))) is not None
    )


def parse_ship_count(document: object) -> ShipCount | None:
    """Return how many ships a scene counted (``ShipsDetectionCount``); None without a count."""
    count = _at(_plain(document), "ShipsDetectionCount")
    if not isinstance(count, dict):
        return None
    return ShipCount(
        scene=_integer(_at(count, "sid")),
        total=_integer(_at(count, "totalCount")),
        upstream=_integer(_at(count, "upShipsCount")),
        downstream=_integer(_at(count, "downShipsCount")),
        left=_integer(_at(count, "leftShipsCount")),
        right=_integer(_at(count, "rightShipsCount")),
        since=_time(_at(count, "beginTime")),
    )


# ---------------------------------------------------------------------- alerts


def parse_alert(document: object) -> ThermalAlert | None:
    """Return an alert of a thermal camera, from its XML or its JSON; None for any other event."""
    alert = _plain(document)
    alert_type = ALERT_TYPES.get((_text(_at(alert, "eventType")) or "").lower())
    if alert_type is None:
        return None
    return ThermalAlert(
        type=alert_type,
        active=(_text(_at(alert, "eventState")) or "active").lower() == "active",
        channel=_integer(_text(_at(alert, "channelID")) or _at(alert, "dynChannelID")),
        time=_time(_at(alert, "dateTime")),
        regions=_interval_regions(alert) if alert_type is ThermalAlertType.INTERVAL else _regions(alert),
        scene=_integer(_at(alert, "sid")),
        scene_name=_text(_at(alert, "sceneName")),
    )


def _regions(alert: object) -> tuple[AlertRegion, ...]:
    return tuple(
        _fire_region(entry) if _at(entry, "FireDetection") else _temperature_region(entry)
        for entry in _items(alert, "DetectionRegionList", "DetectionRegionEntry")
    )


def _temperature_region(entry: dict[str, Any]) -> AlertRegion:
    """Read a region of a temperature alarm, a pre-alarm or a difference alarm, or one with ships."""
    measured = _at(entry, "TMA") or _at(entry, "TMPA") or _at(entry, "TDA")
    # A difference alarm names the rule, and its points, one level below
    rule = next(iter(_items(entry, "AlarmRuleList", "AlarmRule")), {})
    said = (_text(_at(measured, "alarmType")), _text(_at(measured, "alarmRule")))
    number = _integer(_at(entry, "regionID"))
    return AlertRegion(
        id=number if number is not None else _integer(_at(rule, "alarmID")),
        kind=_kind(_at(measured, "ruleCalibType")),
        preset=_integer(_at(measured, "presetNo")),
        unit=_unit(_at(measured, "thermometryUnit")),
        temperature=_number(_at(measured, "currTemperature")),
        limit=_number(_at(measured, "ruleTemperature")),
        pre_alarm_limit=_number(_at(measured, "alarmRuleTemperature")),
        difference=_number(_at(measured, "currTemperatureDiff")),
        difference_limit=_number(_at(measured, "ruleTemperatureDiff")),
        condition=_condition(_at(measured, "ruleType") or " ".join(word for word in said if word)),
        points=_points(entry, "RegionCoordinatesList") or _points(rule, "RegionCoordinatesList"),
        hottest=next(iter(_points(measured, "MaximumTemperaturePoint")), None),
        ships=tuple(
            Ship(
                _integer(_at(ship, "id")),
                _number(_at(ship, "shipsLength")),
                _number(_at(ship, "shipsHeight")),
                _number(_at(ship, "shipsWidth")),
            )
            for ship in _items(_at(entry, "ShipsDetection"), "shipsInfoList", "shipsInfo")
        ),
    )


def _fire_region(entry: dict[str, Any]) -> AlertRegion:
    fire = _at(entry, "FireDetection")
    sides = [_number(_at(fire, f"FireRegion/{side}")) for side in ("x", "y", "width", "height")]
    known = [side for side in sides if side is not None]
    return AlertRegion(
        id=_integer(_at(entry, "regionID")),
        unit=_unit(_at(fire, "temperatureUnit")),
        temperature=_number(_at(fire, "fireMaxTemperature")),
        points=_points(entry, "RegionCoordinatesList"),
        hottest=_position(_at(fire, "HighestPoint")),
        fire=Area(*known) if len(known) == len(sides) else None,
        distance=_integer(_at(fire, "targetDistance")),
    )


def _interval_regions(alert: object) -> tuple[AlertRegion, ...]:
    """Read the whole picture of the normal mode, or the rules of the expert mode."""
    measured = _at(alert, "TemperatureIntervalMeasurement")
    unit = _unit(_at(measured, "thermometryUnit"))
    entries = _items(_at(measured, "ExpertMode"), "DetectionRegionList", "DetectionRegionEntry")
    return tuple(
        _interval_region(entry, unit) for entry in (entries or [_at(measured, "NormalMode")]) if entry
    )


def _interval_region(entry: dict[str, Any], unit: TemperatureUnit | None) -> AlertRegion:
    lowest = _number(_at(entry, "TemperatureInterval/minTemperature"))
    highest = _number(_at(entry, "TemperatureInterval/maxTemperature"))
    point = _position(_at(entry, "Point"))
    return AlertRegion(
        id=_integer(_at(entry, "id")),
        name=_text(_at(entry, "name")),
        kind=_kind(_at(entry, "type")),
        unit=unit,
        temperature=_number(_at(entry, "currTemperature")),
        interval=(lowest, highest) if lowest is not None and highest is not None else None,
        points=(point,) if point else _points(entry, "Line", "Point") or _points(entry, "Region", "Point"),
        hottest=_position(_at(entry, "CurrTemperaturePoint")),
    )
