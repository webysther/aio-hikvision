"""The legacy paths: those of cameras of before ISAPI, which have no ``/ISAPI`` prefix (pure).

Such a camera answers ``/System/deviceInfo`` where a later one answers
``/ISAPI/System/deviceInfo``, and switches its motion detection at ``/MotionDetection/<channel>``.
hikvision, the library of Home Assistant core's ``hikvisioncam``, asks for these two only (every
path of its 0.4, and of 2.0 with ``strict_isapi=False``). A link that finds
``/ISAPI/System/deviceInfo`` missing and :data:`LEGACY_PROBE_PATH` there sends each path below by
its legacy name (:func:`legacy_path`); any other path goes as it is, and such a camera has none.
"""

from __future__ import annotations

import re
from typing import Final

LEGACY_PROBE_PATH: Final = "/System/deviceInfo"
"""Who a camera of before ISAPI is: what ``/ISAPI/System/deviceInfo`` is on a later one."""

_LEGACY_PATHS: Final = (
    (re.compile(r"^/ISAPI/System/deviceInfo$", re.IGNORECASE), LEGACY_PROBE_PATH),
    # hikvision asks for channel 1 only; the channel is the same number in both.
    (
        re.compile(r"^/ISAPI/System/Video/inputs/channels/(\d+)/motionDetection$", re.IGNORECASE),
        r"/MotionDetection/\1",
    ),
)
"""Each ISAPI path a camera of before ISAPI serves, and its legacy name."""


def legacy_path(path: str) -> str:
    """Return the legacy name of an ISAPI path; the path itself when it has none."""
    for pattern, legacy in _LEGACY_PATHS:
        if pattern.match(path):
            return pattern.sub(legacy, path)
    return path
