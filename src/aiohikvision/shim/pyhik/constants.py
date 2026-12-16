"""The names of pyHik's ``constants`` that its users read."""

from __future__ import annotations

from typing import Final

DEFAULT_PORT: Final = 80
DEFAULT_RTSP_PORT: Final = 554

CAM_DEVICE: Final = "CAM"
NVR_DEVICE: Final = "NVR"

VALID_NOTIFICATION_METHODS: Final = frozenset({"center", "HTTP", "record", "email", "beep"})
"""How a device may notify an event for it to count."""

SENSOR_MAP: Final = {
    "vmd": "Motion",
    "linedetection": "Line Crossing",
    "fielddetection": "Field Detection",
    "videoloss": "Video Loss",
    "tamperdetection": "Tamper Detection",
    "shelteralarm": "Tamper Detection",
    "defocus": "Tamper Detection",
    "diskfull": "Disk Full",
    "diskerror": "Disk Error",
    "nicbroken": "Net Interface Broken",
    "ipconflict": "IP Conflict",
    "illaccess": "Illegal Access",
    "videomismatch": "Video Mismatch",
    "badvideo": "Bad Video",
    "pir": "PIR Alarm",
    "facedetection": "Face Detection",
    "scenechangedetection": "Scene Change Detection",
    "io": "I/O",
    "unattendedbaggage": "Unattended Baggage",
    "attendedbaggage": "Attended Baggage",
    "recordingfailure": "Recording Failure",
    "regionexiting": "Exiting Region",
    "regionentrance": "Entering Region",
    "duration": "Ongoing Events",
    "thermometry": "Thermometry",
}
"""The name pyHik gives each type of event; entities were named after them."""
