"""The detections a camera can run, each switched on or off."""

from __future__ import annotations

from dataclasses import dataclass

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
    VIDEO_LOSS=10,
    THERMOMETRY=11,
)
class Detection(CodedEnum):
    """A detection of a camera; each raises the event of the same name."""

    MOTION = "motion"
    """Something moving in the picture (``motionDetection``)."""
    TAMPER = "tamper"
    """The view covered (``tamperDetection``)."""
    LINE_CROSSING = "line_crossing"
    """Something crossing a line drawn on the picture (``LineDetection``)."""
    INTRUSION = "intrusion"
    """Something inside a region (``FieldDetection``)."""
    REGION_ENTRANCE = "region_entrance"
    """Something entering a region (``regionEntrance``)."""
    REGION_EXITING = "region_exiting"
    """Something leaving a region (``regionExiting``)."""
    SCENE_CHANGE = "scene_change"
    """The camera moved or its view changed (``SceneChangeDetection``)."""
    FACE = "face"
    """A face in the picture (``FaceDetect``)."""
    PIR = "pir"
    """The passive infrared sensor of a wireless-alarm camera: one per device, not per channel."""
    VIDEO_LOSS = "video_loss"
    """Whether a recorder input has a video signal."""
    THERMOMETRY = "thermometry"
    """The temperature measurement of a thermal camera (``ThermometryBasicParam``), on its thermal
    channel; only on a device whose capabilities say it measures temperature."""


@dataclass(frozen=True, slots=True)
class DetectionState:
    """Whether a detection is enabled and whether it has a configured region."""

    enabled: bool
    """Whether the detection is on."""
    area_defined: bool | None = None
    """Whether its line or region has points other than the origin; None for the detections that have
    neither (motion, tamper…)."""
    target_filter: tuple[str, ...] = ()
    """The targets its motion layout keeps (``human``, ``vehicle``); empty when it keeps any."""


@dataclass(frozen=True, slots=True)
class DetectionExclusion:
    """A detection that is on and keeps another from being switched on (``mutexFunction``).

    Some cameras cannot run certain detections together (motion with line crossing or intrusion
    on some models): they name, for a detection about to be switched on, those in its way.
    """

    function: str
    """The detection in the way, as the device names it (``linedetection``, ``VMDHumanVehicle``)."""
    detection: Detection | None
    """That detection, None for a name this library does not know."""
    channels: tuple[int, ...] = ()
    """The channels where it is on; empty when the device did not say."""


@dataclass(frozen=True, slots=True)
class Analysis:
    """The kind of analysis a camera runs on a channel, of those it can run (``VCAResource``).

    Some cameras run one at a time: while one compares faces, say, its line crossing is
    missing or refused, until the kind is changed on the camera's web page.
    """

    running: str
    """The kind it runs now, as the device names it (``smart``, ``facesnap``, ``close`` for none)."""
    offered: tuple[str, ...] = ()
    """The kinds it can be changed to, as the device names them; empty when it does not say."""
