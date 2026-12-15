"""What a thermal camera measures and watches for: temperatures, rules, alarms, fire, ships.

Nothing is converted: a temperature is the number the camera wrote, and each model says which
unit it is in. Some documents name their unit (``unit``), some are always in degrees Celsius,
and some name none: then the number is most likely in the unit the camera is set to
(:attr:`ThermometrySettings.unit`), which the camera does not confirm.

Positions are as the camera wrote them too: between 0 and 1 in its JSON, in the units of a
normalized screen (often 1000 wide and high) in its XML, from the top left corner.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime  # the dataclasses read their annotations
from typing import TypedDict

from aiohikvision.models._coded import CodedEnum, coded


@coded(CELSIUS=1, FAHRENHEIT=2, KELVIN=3, OTHER=4)
class TemperatureUnit(CodedEnum):
    """The unit a temperature is in."""

    CELSIUS = "celsius"
    FAHRENHEIT = "fahrenheit"
    KELVIN = "kelvin"
    OTHER = "other"
    """A unit this library does not know."""


@coded(METER=1, FEET=2, CENTIMETER=3, OTHER=4)
class DistanceUnit(CodedEnum):
    """The unit a distance to the target is in."""

    METER = "meter"
    FEET = "feet"
    CENTIMETER = "centimeter"
    OTHER = "other"
    """A unit this library does not know."""


@coded(POINT=1, LINE=2, AREA=3, OTHER=4)
class RuleKind(CodedEnum):
    """Where a rule measures."""

    POINT = "point"
    LINE = "line"
    AREA = "area"
    """A region of the picture (``region``; a frame in some answers)."""
    OTHER = "other"
    """A kind this library does not know."""


@coded(
    HIGHEST_ABOVE=1,
    HIGHEST_BELOW=2,
    LOWEST_ABOVE=3,
    LOWEST_BELOW=4,
    AVERAGE_ABOVE=5,
    AVERAGE_BELOW=6,
    DIFFERENCE_ABOVE=7,
    DIFFERENCE_BELOW=8,
    OTHER=9,
)
class AlarmCondition(CodedEnum):
    """Which temperature of a rule raises its alarm, above or below the limit."""

    HIGHEST_ABOVE = "highest_above"
    HIGHEST_BELOW = "highest_below"
    LOWEST_ABOVE = "lowest_above"
    LOWEST_BELOW = "lowest_below"
    AVERAGE_ABOVE = "average_above"
    AVERAGE_BELOW = "average_below"
    DIFFERENCE_ABOVE = "difference_above"
    """The highest less the lowest, above the limit."""
    DIFFERENCE_BELOW = "difference_below"
    OTHER = "other"
    """A condition this library does not know."""


@coded(NORMAL=1, EXPERT=2, OTHER=3)
class MeasuringMode(CodedEnum):
    """How a camera measures temperature."""

    NORMAL = "normal"
    """The whole picture, by the settings of the channel (:class:`ThermometrySettings`)."""
    EXPERT = "expert"
    """By the rules of each preset (:class:`MeasuringRule`)."""
    OTHER = "other"
    """A mode this library does not know."""


@coded(
    THERMOMETRY_AND_SMART=1,
    SHIP_DETECTION=2,
    FIRE_DETECTION=3,
    PICTURE_IN_PICTURE=4,
    SCREENING=5,
    THERMOMETRY_AND_SMOKE_FIRE=6,
    THERMOMETRY_AND_FIRE=7,
    SMART=8,
    THERMOMETRY=9,
    OTHER=10,
)
class ThermalFunction(CodedEnum):
    """What a thermal channel runs: some cameras run only one of these at a time."""

    THERMOMETRY_AND_SMART = "thermometry_and_smart"
    """Temperature measurement, and smart detections (line crossing, intrusion…)."""
    SHIP_DETECTION = "ship_detection"
    FIRE_DETECTION = "fire_detection"
    PICTURE_IN_PICTURE = "picture_in_picture"
    SCREENING = "screening"
    """The temperature of the people who pass."""
    THERMOMETRY_AND_SMOKE_FIRE = "thermometry_and_smoke_fire"
    THERMOMETRY_AND_FIRE = "thermometry_and_fire"
    SMART = "smart"
    THERMOMETRY = "thermometry"
    OTHER = "other"
    """A function this library does not know."""


@coded(
    THERMOMETRY=1,
    MEASURING_MODE=2,
    LIVE_MEASUREMENTS=3,
    PIXEL_TEMPERATURES=4,
    HISTORY=5,
    FIRE_DETECTION=6,
    SHIP_DETECTION=7,
    BURN_PREVENTION=8,
    PICTURE_IN_PICTURE=9,
    SCREENING=10,
    COMPENSATION=11,
    BLACK_BODY=12,
)
class ThermalFeature(CodedEnum):
    """Something a thermal camera may do, which its thermal capabilities (``ThermalCap``) tell."""

    THERMOMETRY = "thermometry"
    """Measure temperature."""
    MEASURING_MODE = "measuring_mode"
    """Choose between the normal and the expert mode."""
    LIVE_MEASUREMENTS = "live_measurements"
    """Send what it measures as it measures it."""
    PIXEL_TEMPERATURES = "pixel_temperatures"
    """Give a picture with the temperature of each pixel."""
    HISTORY = "history"
    """Give the temperatures it measured before."""
    FIRE_DETECTION = "fire_detection"
    SHIP_DETECTION = "ship_detection"
    """Detect and count ships, by scene."""
    BURN_PREVENTION = "burn_prevention"
    """Protect its sensor from the sun and other hot sources."""
    PICTURE_IN_PICTURE = "picture_in_picture"
    """Lay the thermal and the visible picture over each other."""
    SCREENING = "screening"
    """Measure the temperature of the people who pass."""
    COMPENSATION = "compensation"
    """Correct the temperature of a body for its surroundings."""
    BLACK_BODY = "black_body"
    """Calibrate itself on a black body in view."""


@dataclass(frozen=True, slots=True)
class Position:
    """A point of the picture, from its top left corner, as the camera wrote it."""

    x: float
    y: float


@dataclass(frozen=True, slots=True)
class Area:
    """A rectangle of the picture, as the camera wrote it."""

    x: float
    y: float
    width: float
    height: float


@dataclass(frozen=True, slots=True)
class Limit:
    """What a setting takes, as the camera says it."""

    options: tuple[str, ...] = ()
    """The values it takes, when it is a choice: what the setting's field reads as."""
    minimum: float | None = None
    """The lowest number it takes (of a text, its shortest length)."""
    maximum: float | None = None
    """The highest number it takes (of a text, its longest length)."""


@dataclass(frozen=True, slots=True)
class Measurement:
    """What a rule measures. Every temperature is in ``unit``."""

    rule_id: int | None
    """The rule, by its id; None when the camera names none."""
    unit: TemperatureUnit | None
    """The unit of every temperature below; None when the camera names none."""
    kind: RuleKind | None = None
    """Where it measures; None when the camera does not say."""
    name: str | None = None
    """The name of the rule."""
    preset: int | None = None
    """The preset the rule belongs to."""
    temperature: float | None = None
    """The temperature of a point; None for a line or an area."""
    maximum: float | None = None
    """The highest temperature of a line or an area."""
    minimum: float | None = None
    """The lowest temperature of a line or an area."""
    average: float | None = None
    """The average temperature of a line or an area."""
    difference: float | None = None
    """The highest temperature less the lowest."""
    hottest: Position | None = None
    """Where the highest temperature is, between 0 and 1."""
    coldest: Position | None = None
    """Where the lowest temperature is, between 0 and 1."""
    center_point: float | None = None
    """The temperature of the central point, when the camera measures its special points."""
    highest_point: float | None = None
    """The temperature of the hottest point, when the camera measures its special points."""
    lowest_point: float | None = None
    """The temperature of the coldest point, when the camera measures its special points."""
    frozen: bool | None = None
    """Whether the camera holds an old measurement (``isFreezedata``) instead of a new one."""


@dataclass(frozen=True, slots=True)
class PastTemperature:
    """A temperature a rule measured before."""

    rule_id: int
    time: datetime
    """When, as the camera wrote it: without an offset when it gave none."""
    temperature: float
    """In ``unit``."""
    unit: TemperatureUnit | None
    """The unit of the temperature; None when the camera names none."""


@dataclass(frozen=True, slots=True)
class PixelTemperatures:
    """A picture and the temperature of each of its pixels, as the camera packed them.

    ``data`` is not decoded: the camera gives the size of a value and how 2-byte values are
    scaled, but neither their byte order, nor what a 4-byte value is, nor the unit.
    """

    data: bytes
    """The temperatures, as they came."""
    value_size: int | None
    """How many bytes each temperature takes: 2 or 4."""
    data_size: int | None
    """How many bytes of temperatures the camera announced: ``data`` is shorter when it was cut."""
    scale: float | None = None
    """The scale of 2-byte values."""
    offset: float | None = None
    """The offset of 2-byte values."""
    width: int | None = None
    """The width of the picture, in pixels."""
    height: int | None = None
    """The height of the picture, in pixels."""
    frozen: bool | None = None
    """Whether the camera holds an old measurement instead of a new one."""
    pictures: tuple[bytes, ...] = ()
    """The JPEG pictures that came along: the thermal one, and the visible one when the camera is set to
    send it."""


@dataclass(frozen=True, slots=True)
class MeasuringRule:
    """A point, a line or an area of a preset whose temperature the camera measures."""

    id: int
    enabled: bool | None = None
    name: str | None = None
    kind: RuleKind | None = None
    points: tuple[Position, ...] = ()
    """The point, the two ends of the line, or the corners of the area, on the preset's screen."""
    emissivity: float | None = None
    """How much of its heat the target radiates, from 0.01 to 1."""
    emissivity_mode: str | None = None
    """A surface the camera knows the emissivity of (``rougher``, ``rough``, ``smooth``, ``smoother``), or
    ``customsettings``."""
    distance: int | None = None
    """How far the target is, in ``distance_unit``; in meters when the camera names no unit."""
    distance_unit: DistanceUnit | None = None
    reflection: bool | None = None
    """Whether the heat the target reflects is taken into account."""
    reflected_temperature: float | None = None
    """The temperature of what the target reflects. The camera does not say its unit."""
    temperature: float | None = None
    """The temperature of a point. The camera does not say its unit, here and below; a
    :class:`Measurement` says it."""
    maximum: float | None = None
    minimum: float | None = None
    average: float | None = None
    difference: float | None = None


@dataclass(frozen=True, slots=True)
class MeasuringPreset:
    """The rules of a preset (a scene) of the camera."""

    id: int
    width: int | None
    """The width of the screen the points of the rules are drawn on."""
    height: int | None
    """The height of the screen the points of the rules are drawn on."""
    rules: tuple[MeasuringRule, ...] = ()


@dataclass(frozen=True, slots=True)
class AlarmRule:
    """When the temperature of a rule raises an alarm.

    The camera does not say the unit of the temperatures.
    """

    id: int
    """The id of the rule it watches."""
    enabled: bool | None = None
    name: str | None = None
    condition: AlarmCondition | None = None
    pre_alarm: float | None = None
    """The temperature that raises the pre-alarm (``alert``)."""
    alarm: float | None = None
    """The temperature that raises the alarm."""
    threshold: float | None = None
    """The threshold temperature, which the camera names beside the two above."""
    pre_alarm_delay: int | None = None
    """How many seconds the temperature lasts before the pre-alarm."""
    alarm_delay: int | None = None
    """How many seconds the temperature lasts before the alarm."""


@dataclass(frozen=True, slots=True)
class DifferenceAlarm:
    """When the difference between two rules raises an alarm."""

    id: int
    enabled: bool | None = None
    rules: tuple[int, ...] = ()
    """The ids of the two rules compared."""
    condition: AlarmCondition | None = None
    difference: float | None = None
    """The difference that raises it. The camera does not say its unit."""


@dataclass(frozen=True, slots=True)
class ThermometrySettings:
    """How a channel measures temperature (``ThermometryBasicParam``).

    The emissivity, the distance and the alarms are those of the normal mode; in the expert mode
    each rule has its own.
    """

    channel: int
    enabled: bool | None = None
    unit: TemperatureUnit | None = None
    """The unit the camera shows temperatures in."""
    temperature_range: str | None = None
    """The range it measures, as it writes it (``-20-150``, ``0-550``, ``automatic``), in ``unit``: the same
    range has another name in Fahrenheit (``-4-302``)."""
    emissivity: float | None = None
    """How much of its heat the target radiates, from 0.01 to 1."""
    emissivity_mode: str | None = None
    """As :attr:`MeasuringRule.emissivity_mode`."""
    distance: int | None = None
    """How far the target is, in ``distance_unit``; in meters when the camera names no unit."""
    distance_unit: DistanceUnit | None = None
    reflection: bool | None = None
    """Whether the heat the target reflects is taken into account."""
    reflected_temperature: float | None = None
    """The temperature of what the target reflects. The camera does not say its unit."""
    environment_temperature: int | None = None
    """The temperature around the camera, in degrees Celsius."""
    humidity: int | None = None
    """The humidity around the camera, in percent."""
    transmittance: float | None = None
    """How much heat the optics let through, from 0.001 to 1."""
    window_temperature: float | None = None
    """The temperature of the window or optics before the lens, in degrees Celsius."""
    pre_alarm: float | None = None
    """The temperature that raises the pre-alarm (``alert``). The camera does not say its unit."""
    alarm: float | None = None
    """The temperature that raises the alarm. The camera does not say its unit."""
    tolerance: float | None = None
    """The tolerance of the alarms, in degrees Celsius."""
    pre_alarm_delay: int | None = None
    """How many seconds the temperature lasts before the pre-alarm."""
    alarm_delay: int | None = None
    """How many seconds the temperature lasts before the alarm."""
    stream_overlay: bool | None = None
    """Whether the temperatures are written on the video."""
    picture_overlay: bool | None = None
    """Whether the temperatures are written on the pictures it takes."""


class ThermometryChanges(TypedDict, total=False):
    """What :class:`ThermometrySettings` takes: only the settings named are changed."""

    enabled: bool
    unit: TemperatureUnit
    temperature_range: str
    emissivity: float
    emissivity_mode: str
    distance: int
    distance_unit: DistanceUnit
    reflection: bool
    reflected_temperature: float
    environment_temperature: int
    humidity: int
    transmittance: float
    window_temperature: float
    pre_alarm: float
    alarm: float
    tolerance: float
    pre_alarm_delay: int
    alarm_delay: int
    stream_overlay: bool
    picture_overlay: bool


class RuleChanges(TypedDict, total=False):
    """What a :class:`MeasuringRule` takes: only the settings named are changed."""

    enabled: bool
    name: str
    emissivity: float
    emissivity_mode: str
    distance: int
    distance_unit: DistanceUnit
    reflection: bool
    reflected_temperature: float


class AlarmRuleChanges(TypedDict, total=False):
    """What an :class:`AlarmRule` takes: only the settings named are changed."""

    enabled: bool
    condition: AlarmCondition
    pre_alarm: float
    alarm: float
    threshold: float
    pre_alarm_delay: int
    alarm_delay: int


class DifferenceAlarmChanges(TypedDict, total=False):
    """What a :class:`DifferenceAlarm` takes: only the settings named are changed."""

    enabled: bool
    condition: AlarmCondition
    difference: float


@dataclass(frozen=True, slots=True)
class FireDetection:
    """How a channel detects fire and smoke (``FireDetection``)."""

    channel: int
    enabled: bool | None = None
    sensitivity: int | None = None
    """From 1 to 100."""
    confirm_time: int | None = None
    """How long a fire lasts before the alarm, from 0 to 120. The camera does not say the unit."""
    mode: str | None = None
    """Whether it looks at one picture or several, as the camera writes it (``singleFarme``,
    ``multipleFarme``)."""
    strategy: str | None = None
    """What raises the alarm, as the camera writes it (``any``, ``cooperate``, ``appointFire``…)."""
    smoke: bool | None = None
    """Whether smoke is detected too."""
    smoke_sensitivity: int | None = None
    """From 1 to 100."""
    overlay: bool | None = None
    """Whether the fire is framed on the video."""


class FireDetectionChanges(TypedDict, total=False):
    """What :class:`FireDetection` takes: only the settings named are changed."""

    enabled: bool
    sensitivity: int
    confirm_time: int
    mode: str
    strategy: str
    smoke: bool
    smoke_sensitivity: int
    overlay: bool


@dataclass(frozen=True, slots=True)
class BurnPrevention:
    """How a channel protects its sensor from the sun and other hot sources (``BurningPrevention``)."""

    channel: int
    enabled: bool | None = None
    mode: str | None = None
    """``manual`` or ``automatic``: in the second the camera works its shutter alone."""
    protection: str | None = None
    """How it protects itself: ``lensMovement`` or ``shutterClose``."""
    closed_for: int | None = None
    """How many seconds the shutter stays closed."""
    shutter: str | None = None
    """``open`` or ``closed``; the camera takes no change of it in the automatic mode."""
    recovery: bool | None = None
    """Whether it tries to undo a burn."""
    movement_for: int | None = None
    """How many minutes the lens moves away."""


class BurnPreventionChanges(TypedDict, total=False):
    """What :class:`BurnPrevention` takes: only the settings named are changed."""

    enabled: bool
    mode: str
    protection: str
    closed_for: int
    shutter: str
    recovery: bool
    movement_for: int


@dataclass(frozen=True, slots=True)
class PictureInPicture:
    """How the thermal and the visible picture are laid over each other (``ThermalPip``)."""

    channel: int
    enabled: bool | None = None
    mode: str | None = None
    """``normal``, ``overlap`` (one over the other) or ``fusion`` (both as one)."""
    overlap: str | None = None
    """Which is on top: ``visibleOverlapThermal`` or ``thermalOverlapVisible``."""
    transparency: int | None = None
    image_fusion: int | None = None
    """How much of the two pictures is merged, from 0 to 100."""
    border_fusion: int | None = None
    """How much of the borders of the two pictures is merged, from 0 to 100."""
    distance: float | None = None
    """The distance the two pictures match at, in meters."""


class PictureInPictureChanges(TypedDict, total=False):
    """What :class:`PictureInPicture` takes: only the settings named are changed."""

    enabled: bool
    mode: str
    overlap: str
    transparency: int
    image_fusion: int
    border_fusion: int
    distance: float


@dataclass(frozen=True, slots=True)
class Screening:
    """How a channel measures the temperature of the people who pass (``FaceThermometry``)."""

    channel: int
    enabled: bool | None = None
    mode: str | None = None
    """``barrierPassing`` (people pass one by one) or ``targeting`` (find who is hot in a crowd)."""
    alarm: bool | None = None
    """Whether a high temperature raises an alarm."""
    alarm_interval: float | None = None
    """How many seconds pass between two alarms."""
    temperature_overlay: bool | None = None
    """Whether the temperature is written on the video."""
    face_pictures: bool | None = None
    """Whether the camera sends the pictures of the faces."""


class ScreeningChanges(TypedDict, total=False):
    """What :class:`Screening` takes: only the settings named are changed."""

    enabled: bool
    mode: str
    alarm: bool
    alarm_interval: float
    temperature_overlay: bool
    face_pictures: bool


@dataclass(frozen=True, slots=True)
class ScreeningRule:
    """An area where the temperature of people is measured."""

    id: int
    name: str | None = None
    enabled: bool | None = None
    sensitivity: int | None = None
    """From 1 to 5."""
    target_speed: int | None = None
    """How soon someone in view is measured, from 1 to 5."""
    alarm_temperature: float | None = None
    """The temperature that raises the alarm, in degrees Celsius."""
    pre_alarm: float | None = None
    """The temperature that raises the pre-alarm (``alert``), in degrees Celsius."""
    condition: AlarmCondition | None = None
    points: tuple[Position, ...] = ()
    """The corners of the area."""


class ScreeningRuleChanges(TypedDict, total=False):
    """What a :class:`ScreeningRule` takes: only the settings named are changed."""

    name: str
    enabled: bool
    sensitivity: int
    target_speed: int
    alarm_temperature: float
    pre_alarm: float
    condition: AlarmCondition


@dataclass(frozen=True, slots=True)
class ScreeningResult:
    """What an area of the screening measured last. Every temperature is in degrees Celsius."""

    rule_id: int
    name: str | None
    time: datetime | None
    """When, as the camera wrote it: without an offset when it gave none."""
    face: bool | None
    """Whether it found a face."""
    temperature: float | None
    """The temperature that raised the alarm (``alarmTemperature``)."""
    limit: float | None
    """The temperature set in the rule."""
    minimum: float | None
    average: float | None
    condition: AlarmCondition | None


@dataclass(frozen=True, slots=True)
class Compensation:
    """How the temperature of a body is corrected for its surroundings (``BodyTemperatureCompensation``)."""

    channel: int
    mode: str | None = None
    """``manual`` or ``auto``: which of the settings below is at work."""
    manual_enabled: bool | None = None
    manual_value: float | None = None
    """What is added to the temperature, in degrees Celsius."""
    manual_environment: float | None = None
    """The temperature around, as it was set. The camera does not say its unit."""
    automatic_enabled: bool | None = None
    automatic_value: float | None = None
    """What the camera adds to the temperature by itself, in degrees Celsius: only read."""
    automatic_correction: float | None = None
    """A correction of what the camera adds, in degrees Celsius."""
    automatic_environment: float | None = None
    """The temperature around, as the camera measures it: only read. It does not say its unit."""


class CompensationChanges(TypedDict, total=False):
    """What :class:`Compensation` takes: only the settings named are changed."""

    mode: str
    manual_enabled: bool
    manual_value: float
    manual_environment: float
    automatic_enabled: bool
    automatic_correction: float


@dataclass(frozen=True, slots=True)
class BlackBody:
    """The black body in view that the camera calibrates itself on (``ThermalBlackBody``)."""

    channel: int
    enabled: bool | None = None
    temperature: float | None = None
    """The temperature it is heated to, in degrees Celsius."""
    emissivity: float | None = None
    """How much of its heat it radiates, from 0.01 to 1."""
    distance: float | None = None
    """How far it is from the lens, in meters."""
    center: Position | None = None


class BlackBodyChanges(TypedDict, total=False):
    """What :class:`BlackBody` takes: only the settings named are changed."""

    enabled: bool
    temperature: float
    emissivity: float
    distance: float


@dataclass(frozen=True, slots=True)
class ShipDetection:
    """How a channel detects ships."""

    channel: int
    enabled: bool | None = None
    overlay: bool | None = None
    """Whether the ships are described on the video."""
    camera_height: float | None = None
    """How high the camera stands. The camera does not say the unit."""
    return_after: int | None = None
    """After how many seconds it goes back to its scene."""
    sensitivity: int | None = None
    """The threshold of the detection, from 0 to 4; None when the camera has no such setting."""
    generation_speed: int | None = None
    """How soon a ship in view is taken as one, from 0 to 4; None when the camera has no such setting."""


class ShipDetectionChanges(TypedDict, total=False):
    """What :class:`ShipDetection` takes: only the settings named are changed."""

    enabled: bool
    overlay: bool
    return_after: int
    sensitivity: int
    generation_speed: int


@dataclass(frozen=True, slots=True)
class ShipScene:
    """A view where a camera detects ships."""

    id: int
    name: str | None = None


@dataclass(frozen=True, slots=True)
class ShipCount:
    """How many ships a scene counted since ``since``."""

    scene: int | None
    total: int | None
    upstream: int | None
    downstream: int | None
    left: int | None
    right: int | None
    since: datetime | None
    """When the count began, as the camera wrote it: without an offset when it gave none."""


@coded(
    ALARM=1,
    PRE_ALARM=2,
    DIFFERENCE=3,
    INTERVAL=4,
    FIRE=5,
    SHIP=6,
    DREDGER=7,
    CALIBRATION_FAULT=8,
)
class ThermalAlertType(CodedEnum):
    """What a thermal camera alerts of."""

    ALARM = "alarm"
    """A temperature past the limit of its alarm (``TMA``)."""
    PRE_ALARM = "pre_alarm"
    """A temperature past the limit of its pre-alarm (``TMPA``), that of a person included."""
    DIFFERENCE = "difference"
    """Two rules whose temperatures differ too much (``TDA``)."""
    INTERVAL = "interval"
    """A temperature inside an interval it watches (``temperatureIntervalMeasurement``)."""
    FIRE = "fire"
    """Fire or smoke (``fireDetection``)."""
    SHIP = "ship"
    """A ship (``shipsDetection``)."""
    DREDGER = "dredger"
    """A dredger at work (``dredgerDetection``)."""
    CALIBRATION_FAULT = "calibration_fault"
    """The camera's calibration file cannot be used (``thermalCalibrationFileException``)."""


@dataclass(frozen=True, slots=True)
class Ship:
    """A ship an alert describes. The camera does not say the unit of its sizes."""

    id: int | None
    length: float | None
    height: float | None
    width: float | None


@dataclass(frozen=True, slots=True)
class AlertRegion:
    """What a region of an alert measured. Every temperature is in ``unit``."""

    id: int | None = None
    """The region, or the rule, by its id; None when the alert names none."""
    name: str | None = None
    kind: RuleKind | None = None
    preset: int | None = None
    """The preset the rule belongs to."""
    unit: TemperatureUnit | None = None
    """The unit of every temperature here; None when the alert names none."""
    temperature: float | None = None
    """The temperature measured; of a fire, its highest."""
    limit: float | None = None
    """The temperature set in the rule."""
    pre_alarm_limit: float | None = None
    """The temperature set for the pre-alarm."""
    difference: float | None = None
    """The difference measured between the two rules."""
    difference_limit: float | None = None
    """The difference set in the rule."""
    interval: tuple[float, float] | None = None
    """The lowest and the highest temperature of the interval it is inside."""
    condition: AlarmCondition | None = None
    """What raised it; None when the alert does not say."""
    points: tuple[Position, ...] = ()
    """The corners of the region."""
    hottest: Position | None = None
    """Where the temperature was measured: the hottest point."""
    fire: Area | None = None
    """Where the fire is."""
    distance: int | None = None
    """How far the fire is, as the camera writes it (``-1`` when it cannot tell). It does not say the unit."""
    ships: tuple[Ship, ...] = ()


@dataclass(frozen=True, slots=True)
class ThermalAlert:
    """An alert of a thermal camera."""

    type: ThermalAlertType
    active: bool
    """Whether it started, rather than ended."""
    channel: int | None = None
    time: datetime | None = None
    """When, as the camera wrote it: without an offset when it gave none."""
    regions: tuple[AlertRegion, ...] = ()
    scene: int | None = None
    """The scene of a ship or a dredger."""
    scene_name: str | None = None
