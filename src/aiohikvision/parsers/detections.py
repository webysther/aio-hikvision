"""Where each detection of a camera is switched."""

from __future__ import annotations

from typing import Final

from aiohikvision.models.detections import Detection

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
