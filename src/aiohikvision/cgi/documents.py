"""The elements Hikvision's CGI spells differently from ISAPI, in the documents both have (pure).

The services of the library know the names of ISAPI (``GovLength``). Where a document of CGI only
spells them differently (``keyFrameInterval``), the link renames them in what the device answers,
and back in what is written to it: :class:`CgiDialect`. A document whose parts are others, not
only its names, is read by the service itself (``aiohikvision.cgi.resources``).
"""

from __future__ import annotations

import re
from typing import Final

from aiohikvision.cgi.paths import cgi_path
from aiohikvision.isapi.wire.xmlview import decode

type Names = tuple[tuple[str, str], ...]
"""The elements that differ: each as CGI writes it, then as ISAPI does."""

_CHANNEL: Final = r"/ISAPI/System/Video/inputs/channels/\d+"
_POSITION: Final = (("posX", "positionX"), ("posY", "positionY"))

NEWER: Final = frozenset({"WDRExt", "IrcutFilterExt", "NosiseReduceExt"})
"""Sections a firmware from 1.5.9 on writes beside those they replace (``WDR``). They are the ones
ISAPI took over, under the old name: where both are, the two names are swapped."""

_DOCUMENTS: Final[tuple[tuple[re.Pattern[str], Names], ...]] = tuple(
    (re.compile(rf"^{pattern}$", re.IGNORECASE), names)
    for pattern, names in (
        (r"/ISAPI/Streaming/channels(?:/\d+(?:/capabilities)?)?", (("keyFrameInterval", "GovLength"),)),
        (
            r"/ISAPI/Image/channels(?:/.*)?",
            (
                ("WDRExt", "WDR"),
                ("IrcutFilterExt", "IrcutFilter"),
                ("NosiseReduceExt", "NoiseReduce"),
                ("WhiteBlance", "WhiteBalance"),
                ("WhiteBlanceStyle", "WhiteBalanceStyle"),
                ("WhiteBlanceRed", "WhiteBalanceRed"),
                ("WhiteBlanceBlue", "WhiteBalanceBlue"),
                ("gamaCorrection", "gammaCorrection"),
            ),
        ),
        (rf"{_CHANNEL}/overlays/text(?:/.*)?", (*_POSITION, ("message", "displayText"))),
        (
            rf"{_CHANNEL}/overlays/dateTimeOverlay(?:/capabilities)?",
            (("OsdDatetime", "DateTimeOverlay"), *_POSITION),
        ),
        (rf"{_CHANNEL}/focus", (("Focus", "FocusData"), ("focusSpeed", "focus"))),
        (rf"{_CHANNEL}/iris", (("Iris", "IrisData"), ("irisSpeed", "iris"))),
        (
            r"/ISAPI/System/Network/interfaces/\d+/wireless/accessPointList",
            (("DetectedWirelessList", "accessPointList"), ("DetectedWireless", "accessPoint")),
        ),
    )
)
"""The names that differ in each document, by its ISAPI path."""

STREAMS: Final = "/ISAPI/Streaming/channels"
"""The list of the streams, which tells how the device numbers them."""
_PLAIN_STREAM: Final = re.compile(
    r"<(?:[\w.-]+:)?StreamingChannel(?:\s[^>]*)?>\s*<(?:[\w.-]+:)?id>\s*\d{1,2}\s*<", re.IGNORECASE
)
"""A stream whose id is only its place (``1``), without its channel (``101``)."""
_FIRST_CHANNEL_STREAM: Final = re.compile(r"(?<=/Streaming/channels/)1(\d{2})(?=/|\?|$)")


class CgiDialect:
    """What a device of before ISAPI writes its own way, learnt from its answers.

    A name is put back in what is written only where it was changed in what was read: a device that
    already has ISAPI's, as some do, is written as it is. A document written without being read
    has every name of CGI.
    """

    def __init__(self) -> None:
        """Know nothing of the device yet."""
        self._changed: dict[str, Names] = {}
        self._plain_streams = False
        self.streams_known = False
        """Whether the device said how it numbers its streams, or that it has no list of them."""

    def needs_streams(self, path: str) -> bool:
        """Tell whether the name of a path waits for the list of the streams (:data:`STREAMS`)."""
        return not self.streams_known and _FIRST_CHANNEL_STREAM.search(cgi_path(path)) is not None

    def path(self, path: str) -> str:
        """Return the name a path is sent by: CGI's, its stream as the device numbers it.

        A camera of one video input may number its streams ``1`` and ``2``, which the library
        calls ``101`` and ``102``.
        """
        name = cgi_path(path)
        if self._plain_streams:
            return _FIRST_CHANNEL_STREAM.sub(lambda found: str(int(found[1])), name)
        return name

    def answer(self, path: str, body: bytes) -> bytes:
        """Return what the device answered to a read of ``path``, with the names of ISAPI."""
        if path.lower() == STREAMS.lower():
            self.streams_known = True
            self._plain_streams = _PLAIN_STREAM.search(decode(body)) is not None
        names = _names_of(path)
        if not names:
            return body
        text = decode(body)
        changed = tuple(
            (theirs, ours)
            for theirs, ours in names
            if _has(text, theirs) and (theirs in NEWER or not _has(text, ours))
        )
        self._changed[path.lower()] = changed
        return _renamed(text, changed).encode() if changed else body

    def body(self, path: str, body: bytes) -> bytes:
        """Return what is written to ``path``, with the names the device has for its elements."""
        names = self._changed.get(path.lower(), _names_of(path))
        return _renamed(decode(body), names).encode() if names else body


def _names_of(path: str) -> Names:
    """Return the names that differ in the document at an ISAPI path; none for most."""
    return next((names for pattern, names in _DOCUMENTS if pattern.match(path)), ())


def _has(text: str, name: str) -> bool:
    """Tell whether a document has an element of this very name."""
    return re.search(rf"<(?:[\w.-]+:)?{name}[\s/>]", text) is not None


def _renamed(text: str, names: Names) -> str:
    """Return a document with the two names of each pair swapped.

    A swap undoes itself, and where only one of the two is there it is a change of name.
    """
    other = {pair[side]: pair[1 - side] for pair in names for side in (0, 1)}
    return re.sub(rf"(?<=[</:])(?:{'|'.join(other)})(?=[\s/>])", lambda found: other[found[0]], text)
