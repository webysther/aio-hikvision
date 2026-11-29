"""The detections a camera can run, each switched on or off."""

from __future__ import annotations

from aiohikvision.models._coded import CodedEnum, coded


@coded(
    MOTION=1,
    TAMPER=2,
    LINE_CROSSING=3,
    INTRUSION=4,
    REGION_ENTRANCE=5,
    REGION_EXITING=6,
    SCENE_CHANGE=7,
    FACE=8,
    PIR=9,
)
class Detection(CodedEnum):
    """A detection of a camera; each raises the event of the same name."""

    MOTION = "motion"
    TAMPER = "tamper"
    """The view covered (``tamperDetection``)."""
    LINE_CROSSING = "line_crossing"
    INTRUSION = "intrusion"
    """Something inside a region (``FieldDetection``)."""
    REGION_ENTRANCE = "region_entrance"
    REGION_EXITING = "region_exiting"
    SCENE_CHANGE = "scene_change"
    FACE = "face"
    PIR = "pir"
    """The passive infrared sensor of a wireless-alarm camera: one per device, not per channel."""
