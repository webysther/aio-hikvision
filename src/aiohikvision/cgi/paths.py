"""The ISAPI paths that Hikvision's CGI has, and their name there (pure).

The library asks for a document by its ISAPI path; on a device of before ISAPI the link sends it
by the name :func:`cgi_path` gives. A path without one goes as it is, and is missing there.

These are the paths pyHik and hikvision, the libraries of Home Assistant core's ``hikvision`` and
``hikvisioncam``, read such cameras by. CGI has more: each is added when somebody can try it.
"""

from __future__ import annotations

import re
from typing import Final

CGI_PROBE_PATH: Final = "/System/deviceInfo"
"""Who a device of before ISAPI is: what ``/ISAPI/System/deviceInfo`` is on a later one."""

_CGI_PATHS: Final = (
    (re.compile(r"^/ISAPI/System/deviceInfo$", re.IGNORECASE), CGI_PROBE_PATH),
    # The number is that of the video channel in both.
    (
        re.compile(r"^/ISAPI/System/Video/inputs/channels/(\d+)/motionDetection$", re.IGNORECASE),
        r"/MotionDetection/\1",
    ),
    # The list alone: CGI numbers its triggers (4), which ISAPI names by their event (VMD-1).
    (re.compile(r"^/ISAPI/Event/triggers$", re.IGNORECASE), "/Event/triggers"),
    (
        re.compile(r"^/ISAPI/Event/notification/alertStream$", re.IGNORECASE),
        "/Event/notification/alertStream",
    ),
)
"""Each ISAPI path the library asks a device of before ISAPI for, and its name in CGI."""


def cgi_path(path: str) -> str:
    """Return the CGI name of an ISAPI path; the path itself when it has none."""
    for pattern, name in _CGI_PATHS:
        if pattern.match(path):
            return pattern.sub(name, path)
    return path
