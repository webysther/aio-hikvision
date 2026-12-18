"""The extras of aiohikvision: each part installs what it needs, and nothing else.

``pip install aiohikvision`` installs no dependency: the models, the behaviours of the
devices, the digest authentication and the media codecs use the standard library only. A part
that needs more says so when it is imported, with :class:`~aiohikvision.errors.MissingExtra`.
"""

from __future__ import annotations

import importlib.util
from typing import Final

from aiohikvision.errors import MissingExtra

EXTRAS: Final[dict[str, tuple[str, ...]]] = {
    # defusedxml comes with [isapi] too, but is not required: without it the XML of the devices
    # is read by a guarded parser that refuses DTDs (isapi.wire.xmlview). Home Assistant does
    # not ship it, and checks only the version of a requirement, not its extras.
    "isapi": ("aiohttp", "yarl"),
    "cgi": ("aiohttp", "yarl"),
    "rtp": ("audioop",),
    "rtsp": ("av",),
    "video": ("aiortc", "av"),
    "webrtc": ("aiortc", "av", "audioop"),
    "sip": ("aiosipua",),
    "crypto": ("cryptography",),
    "sdk": ("cryptography",),
    "cloud": ("aiohttp", "yarl", "cryptography"),
    "shim": ("aiohttp", "yarl", "cryptography"),
    "api": ("aiohttp", "yarl"),
}
"""The modules each part needs to import."""


def installed(extra: str) -> bool:
    """Return whether every module of the extra is installed (found, not imported)."""
    try:
        require(extra)
    except MissingExtra:
        return False
    return True


def require(extra: str) -> None:
    """Raise :class:`MissingExtra` when a module of the extra is not installed.

    The modules are found, not imported: a part imports what it uses when it uses it (aiortc,
    and PyAV with it, only for the video of a call).
    """
    for module in EXTRAS[extra]:
        try:
            found = importlib.util.find_spec(module)
        except (ImportError, ValueError) as err:
            raise MissingExtra(extra, module) from err
        if found is None:
            raise MissingExtra(extra, module)
