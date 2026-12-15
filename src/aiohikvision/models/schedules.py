"""When each detection is armed: the week in which it raises its events."""

from __future__ import annotations

from dataclasses import dataclass

from aiohikvision.models._coded import CodedEnum, coded
from aiohikvision.models.detections import Detection
from aiohikvision.models.week import WeekSchedule


@coded(
    LOITERING=1,
    PEOPLE_COUNTING=2,
    REVERSE_ENTRANCE=3,
    QUEUE=4,
    FACE_CAPTURE=5,
    FACE_COMPARISON=6,
    STRANGER=7,
    FREQUENT_PERSON=8,
    FACE_TEMPERATURE=9,
    MIXED_TARGET=10,
    SAFETY_HELMET=11,
    HEAT_MAP=12,
    INTERSECTION=13,
    VEHICLE=14,
    PLATE_BLOCK_LIST=15,
    PLATE_ALLOW_LIST=16,
    VIBRATION=17,
    TEMPERATURE_PRE_ALARM=18,
    RADAR_INTRUSION=19,
    RADAR_LINE_CROSSING=20,
)
class Analytic(CodedEnum):
    """What some cameras analyse beyond the detections of :class:`~aiohikvision.Detection`."""

    LOITERING = "loitering"
    """Somebody staying in a region (``loitering``)."""
    PEOPLE_COUNTING = "people_counting"
    """People entering and leaving (``countings``)."""
    REVERSE_ENTRANCE = "reverse_entrance"
    """Somebody passing a people counter the wrong way (``reverseEntrance``)."""
    QUEUE = "queue"
    """The people waiting in a queue (``personQueueDetection``)."""
    FACE_CAPTURE = "face_capture"
    """A picture taken of each face (``faceSnap``)."""
    FACE_COMPARISON = "face_comparison"
    """A face found in a library (``faceContrast``)."""
    STRANGER = "stranger"
    """A face found in no library (``whiteListFaceContrast``)."""
    FREQUENT_PERSON = "frequent_person"
    """Somebody seen often (``HFPD``)."""
    FACE_TEMPERATURE = "face_temperature"
    """The temperature of a face (``faceThermometry``)."""
    MIXED_TARGET = "mixed_target"
    """People, vehicles and other targets at once (``mixedTargetDetection``)."""
    SAFETY_HELMET = "safety_helmet"
    """Somebody without a safety helmet (``safetyHelmetDetection``)."""
    HEAT_MAP = "heat_map"
    """Where people stay (``heatMaps``)."""
    INTERSECTION = "intersection"
    """The ways people take at a crossing (``intersectionAnalysis``)."""
    VEHICLE = "vehicle"
    """A vehicle, and its plate (``vehicledetects``)."""
    PLATE_BLOCK_LIST = "plate_block_list"
    """A plate of the list of those not allowed (``blackList``)."""
    PLATE_ALLOW_LIST = "plate_allow_list"
    """A plate of the list of those allowed (``whiteList``)."""
    VIBRATION = "vibration"
    """The camera shaken (``vibrationDetection``)."""
    TEMPERATURE_PRE_ALARM = "temperature_pre_alarm"
    """A temperature near its alarm (``TMPA``)."""
    RADAR_INTRUSION = "radar_intrusion"
    """Something inside a region, seen by a radar (``radarFieldDetection``)."""
    RADAR_LINE_CROSSING = "radar_line_crossing"
    """Something crossing a line, seen by a radar (``radarLineDetection``)."""


@dataclass(frozen=True, slots=True)
class ArmingSchedule:
    """The week in which a detection of a channel is armed.

    Outside it the detection raises no event, even switched on.
    """

    detection: Detection | Analytic
    """What it arms."""
    id: str
    """Its id, as the device names it (``VMD-1``, ``loitering-1``, ``1``…)."""
    channel: int | None
    """The channel it watches: the one the device writes, else the number its id ends in."""
    week: WeekSchedule
    """When it is armed."""
