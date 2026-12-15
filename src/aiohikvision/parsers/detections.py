"""Where each detection of a camera is switched."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

from aiohikvision.models.detections import Analysis, Detection, DetectionExclusion

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.xmlview import XmlNode

_CHANNEL: Final = "/ISAPI/System/Video/inputs/channels/{channel}"
_RELAYED: Final = "/ISAPI/ContentMgmt/InputProxy/channels/{channel}/video"

PATHS: Final = {
    Detection.MOTION: f"{_CHANNEL}/motionDetection",
    Detection.TAMPER: f"{_CHANNEL}/tamperDetection",
    Detection.LINE_CROSSING: "/ISAPI/Smart/LineDetection/{channel}",
    Detection.INTRUSION: "/ISAPI/Smart/FieldDetection/{channel}",
    Detection.REGION_ENTRANCE: "/ISAPI/Smart/regionEntrance/{channel}",
    Detection.REGION_EXITING: "/ISAPI/Smart/regionExiting/{channel}",
    Detection.SCENE_CHANGE: "/ISAPI/Smart/SceneChangeDetection/{channel}",
    Detection.FACE: "/ISAPI/Smart/FaceDetect/{channel}",
    Detection.PIR: "/ISAPI/WLAlarm/PIR",
    Detection.VIDEO_LOSS: f"{_CHANNEL}/videoLoss",
    Detection.THERMOMETRY: "/ISAPI/Thermal/channels/{channel}/thermometry/basicParam",
}
"""The document of each detection of a channel; its ``enabled`` switches it."""

RELAYED_PATHS: Final = {
    Detection.MOTION: f"{_RELAYED}/motionDetection",
    Detection.TAMPER: f"{_RELAYED}/tamperDetection",
    Detection.VIDEO_LOSS: f"{_RELAYED}/videoLoss",
}
"""Where a recorder switches the detections a camera of its own runs, when the channel has none."""

REQUIRED_CAPABILITY: Final = {
    Detection.THERMOMETRY: "ThermalCap/isSupportThermometry",
}
"""The flag of the device's capabilities a detection needs: a device whose capabilities lack it, or
say ``false``, is not asked for the detection. Thermal cameras, and the recorders that relay them,
say ``true`` in their ``ThermalCap``."""


def paths(detection: Detection, channel: int) -> tuple[str, ...]:
    """Return where to switch a detection of a channel, the channel's own path first."""
    return tuple(
        path.format(channel=channel) for path in (PATHS[detection], RELAYED_PATHS.get(detection)) if path
    )


EXCLUSIONS_PATH: Final = "/ISAPI/System/mutexFunction?format=json"
"""Where a device names the detections in the way of one about to be switched on (a POST of
``{"function": …, "channelID": …}``)."""

EXCLUSIONS_CAPABILITY: Final = "isSupportGetmutexFuncErrMsg"
"""The flag of the device's capabilities (``DeviceCap``) that says it answers at
:data:`EXCLUSIONS_PATH`; a device without it is not asked."""

EXCLUSION_FUNCTIONS: Final = {
    # Motion is asked by the name of its human and vehicle filter: the plain names are not
    # recognised there, though the answers may use them.
    Detection.MOTION: "VMDHumanVehicle",
    Detection.LINE_CROSSING: "linedetection",
    Detection.INTRUSION: "fielddetection",
    Detection.SCENE_CHANGE: "scenechangedetection",
}
"""The detections that may exclude others, each by the name the device is asked with."""

_DETECTION_OF_FUNCTION: Final = {
    "vmd": Detection.MOTION,
    "vmdhumanvehicle": Detection.MOTION,
    "motiondetection": Detection.MOTION,
    "shelteralarm": Detection.TAMPER,
    "tamperdetection": Detection.TAMPER,
    "linedetection": Detection.LINE_CROSSING,
    "fielddetection": Detection.INTRUSION,
    "regionentrance": Detection.REGION_ENTRANCE,
    "regionexiting": Detection.REGION_EXITING,
    "scenechangedetection": Detection.SCENE_CHANGE,
    "facedetection": Detection.FACE,
}
"""The detection of each name a device answers with, in lower case: it mixes the event names
(``vmd``, ``shelteralarm``) with the names it is asked by."""


def exclusion_query(detection: Detection, channel: int) -> dict[str, Any] | None:
    """Return what to ask a device about the detections in the way of one; None when none can be."""
    function = EXCLUSION_FUNCTIONS.get(detection)
    if function is None or channel < 1:
        return None
    return {"function": function, "channelID": channel}


def _channels(value: object) -> tuple[int, ...]:
    """Read a channel or a list of channels, numbers or numeric text; anything else is left out."""
    items = value if isinstance(value, list) else [value]
    return tuple(int(item) for item in items if isinstance(item, int | str) and str(item).strip().isdigit())


def parse_exclusions(document: object) -> tuple[DetectionExclusion, ...]:
    """Read a device's answer at :data:`EXCLUSIONS_PATH`: the detections in the way, if any."""
    if not isinstance(document, dict):
        return ()
    items = next((value for key, value in document.items() if key.lower() == "mutexfunctionlist"), None)
    if not isinstance(items, list):
        return ()
    exclusions = []
    for item in items:
        if not isinstance(item, dict) or not isinstance(function := item.get("mutexFunction"), str):
            continue
        exclusions.append(
            DetectionExclusion(
                function, _DETECTION_OF_FUNCTION.get(function.lower()), _channels(item.get("channelID"))
            )
        )
    return tuple(exclusions)


ANALYSIS_PATH: Final = f"{_CHANNEL}/VCAResource"
"""The kind of analysis a channel runs; its ``capabilities`` list those it can be changed to."""

ANALYSED: Final = frozenset(
    {
        Detection.LINE_CROSSING,
        Detection.INTRUSION,
        Detection.REGION_ENTRANCE,
        Detection.REGION_EXITING,
        Detection.SCENE_CHANGE,
        Detection.FACE,
    }
)
"""The detections that come from the analysis of the picture: those another kind may leave out."""


def parse_analysis(document: XmlNode | None, capabilities: XmlNode | None) -> Analysis | None:
    """Return the kind of analysis a channel runs and those it offers; None when it has no such choice."""
    running = document.text("type") if document is not None else None
    if not running:
        return None
    offered = capabilities.options("type") if capabilities is not None else ()
    return Analysis(running, tuple(offered))
