"""The ISAPI paths that Hikvision's CGI has, and their name there (pure).

The library asks for a document by its ISAPI path; on a device of before ISAPI the link sends it
by the name :func:`cgi_path` gives. Most resources only lose ``/ISAPI``; some have another name,
or another place (:data:`_RULES`). A path CGI does not have goes as it is, and is missing there.

A resource that is in CGI alone has no ISAPI path: ``aiohikvision.cgi.resources`` names it.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Callable

CGI_PROBE_PATH: Final = "/System/deviceInfo"
"""Who a device of before ISAPI is: what ``/ISAPI/System/deviceInfo`` is on a later one."""

_KEPT: Final = (
    "System/deviceInfo",
    "System/configurationFile",
    "System/factoryDefault",
    "System/firmwareUpgrade",
    "System/reboot",
    "System/status",
    "System/time",
    "Security/users",
    "Streaming/status",
    "Streaming/channels",
    "PTZCtrl/channels",
    "Event/triggers",
    "Event/notification/alertStream",
)
"""What is in CGI under the same name, with all it holds: only ``/ISAPI`` goes."""

_IMAGE_SECTIONS: Final = {
    "color": "Color",
    "sharpness": "Sharpness",
    "whitebalance": "WhiteBlance",  # spelled so by the cameras, as the next one
    "noisereduce": "NosiseReduceExt",
    "ircutfilter": "IrcutFilterExt",
    "wdr": "WDRExt",
    # The same three as firmwares of before 1.5.9 had them (documents.NEWER swaps them)
    "nosisereduceext": "NoiseReduce",
    "ircutfilterext": "IrcutFilter",
    "wdrext": "WDR",
    "imageflip": "ImageFlip",
    "imagefreeze": "ImageFreeze",
    "imageenhancement": "Imageenhancement",
    "exposure": "Exposure",
    "shutter": "Shutter",
    "gain": "Gain",
    "gammacorrection": "gamaCorrection",
    "scene": "Scene",
    "chromasuppress": "ChromaSuppress",
    "zoomlimit": "ZoomLimit",
    "expcomp": "ExpComp",
    "irlight": "IrLight",
    "focus": "Focus",
    "iris": "Iris",
    "lensinitialization": "LensInitialization",
}
"""The sections of the picture CGI spells its own way, by their name in ISAPI in lower case; the
others keep theirs."""

_CHANNEL: Final = r"System/Video/inputs/channels/(\d+)"

_RULES: Final[tuple[tuple[str, str | Callable[[re.Match[str]], str]], ...]] = (
    # The number is that of the video channel in both
    (rf"{_CHANNEL}/motionDetection", r"/MotionDetection/\1"),
    (rf"{_CHANNEL}/tamperDetection", r"/Video/inputs/channels/\1/shelterAlarm"),
    (rf"{_CHANNEL}/overlays/dateTimeOverlay", r"/Video/inputs/channels/\1/osdDatetime"),
    (rf"{_CHANNEL}/privacyMask/privacyMaskCap", r"/Video/inputs/channels/\1/privacyMask/capabilities"),
    (
        rf"{_CHANNEL}/(focus|iris)",
        lambda found: f"/Image/channels/{found[1]}/{found[2].capitalize()}",
    ),
    (r"System/Video/inputs", "/Video/inputs"),
    (
        r"Image/channels/(\d+)/([A-Za-z]+)",
        lambda found: f"/Image/channels/{found[1]}/{_IMAGE_SECTIONS.get(found[2].lower(), found[2])}",
    ),
    (r"Image/channels", "/Image/channels"),
    (r"System/IO", "/IO"),
    (r"System/Audio/channels", "/Audio/channels"),
    # One speaker, so no channel to name; the sound goes to another name too
    (r"System/TwoWayAudio/channels/\d+/(open|close)", lambda found: f"/TwowayAudio/{found[1].lower()}"),
    (r"System/TwoWayAudio/channels/\d+/audioData", "/TwowayAudio/sendData"),
    (r"System/Serial/ports", "/Serial/ports"),
    (
        r"System/Network/interfaces/(\d+)/wireless/accessPointList",
        r"/Network/interfaces/\1/detectedWirelessList",
    ),
    (r"System/Network/interfaces", "/Network/interfaces"),
    (r"System/Network/mailing", "/Event/notification/mailing"),
    (r"Security/adminAccesses", "/Security/adminAccess"),
    (r"ContentMgmt/Storage/hdd/(\d+)/format", r"/System/Storage/volumes/\1/format"),
    (rf"({'|'.join(_KEPT)})", lambda found: f"/{_in_its_case(found[1])}"),
)
"""Each path of ISAPI without ``/ISAPI/``, and its name in CGI. The first that matches counts;
what follows it in the path follows its name too."""

_WHOLE: Final = {"/isapi/contentmgmt/storage": "/System/Storage/volumes"}
"""Those that have a name in CGI for themselves and not for what is under them."""


def _in_its_case(written: str) -> str:
    """Return a path of :data:`_KEPT` as CGI writes it, however it was written."""
    return next(kept for kept in _KEPT if kept.lower() == written.lower())


_CGI_PATHS: Final = tuple(
    (re.compile(rf"^/ISAPI/{pattern}(?=/|$)", re.IGNORECASE), name) for pattern, name in _RULES
)


def cgi_path(path: str) -> str:
    """Return the CGI name of an ISAPI path, its query kept; the path itself when it has none."""
    resource, mark, query = path.partition("?")
    whole = _WHOLE.get(resource.lower())
    if whole is not None:
        return f"{whole}{mark}{query}"
    for pattern, name in _CGI_PATHS:
        if pattern.match(resource):
            return f"{pattern.sub(name, resource)}{mark}{query}"
    return path
