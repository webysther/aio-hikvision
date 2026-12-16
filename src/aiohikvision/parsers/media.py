"""Recordings (search, days, download), image settings, text overlays and PTZ, as ISAPI writes them."""

from __future__ import annotations

import re
import uuid
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Final
from urllib.parse import parse_qsl, urlsplit
from xml.sax.saxutils import escape

from aiohikvision.models.media import ImageSetting, Preset, Recording, TextOverlay
from aiohikvision.models.temperature_range import TemperatureRange

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.xmlview import XmlNode

SEARCH: Final = "/ISAPI/ContentMgmt/search"
DOWNLOAD: Final = "/ISAPI/ContentMgmt/download"
DAYS: Final = "/ISAPI/ContentMgmt/record/tracks/{track}/dailyDistribution"
TIME: Final = "/ISAPI/System/time"
IMAGE: Final = "/ISAPI/Image/channels/{channel}"
RELAYED_IMAGE: Final = "/ISAPI/ContentMgmt/ImageProxy/channels/{channel}"
"""The picture of a camera a recorder relays."""
PRIVACY_MASK: Final = "/ISAPI/System/Video/inputs/channels/{channel}/privacyMask"
PTZ: Final = "/ISAPI/PTZCtrl/channels/{channel}"
TEXT_OVERLAYS: Final = "/ISAPI/System/Video/inputs/channels/{channel}/overlays/text"
"""The texts a camera writes over its picture (``TextOverlayList``); one of them is at
``<TEXT_OVERLAYS>/<id>`` (``TextOverlay``)."""

PAGE: Final = 50
"""Recordings asked for in one page of a search."""
QUARTER_HOUR: Final = 900
"""Time zones are whole quarters of an hour: a device's clock is UTC plus some of them."""
SECTION_RESOURCES: Final = {
    "CaptureMode": "capturemode",
    "DarkEnhance": "DarkEnhance",
    "IrcutFilter": "IrcutFilter",
    "ISPMode": "ISPMode",
    "JPEGParam": "JPEGParam",
    "LSE": "lse",
    "LSEDetail": "LSEDetail",
    "MCE": "mce",
    "NoiseReduce2D": "NoiseReduce2D",
    "Palettes": "Palettes",
}
"""Sections of the picture whose sub-resource is spelled its own way; the others start in lower
case unless all capitals (``Color`` → ``color``, ``WDR`` → ``WDR``)."""
MANUAL_RANGE: Final = "manual"
"""The mode of a thermal picture's temperature range (``TempRange``) whose limits were set."""
AUTOMATIC_RANGE: Final = "automatic"
"""The mode of a temperature range the camera chooses by what it sees."""


def isapi_time(moment: datetime, offset: timedelta) -> str:
    """Write a time the way a search takes it: the device's clock (``offset`` from UTC), "Z"."""
    return (moment.astimezone(UTC) + offset).strftime("%Y-%m-%dT%H:%M:%SZ")


def read_time(written: str | None, offset: timedelta) -> datetime | None:
    """Read a time of a search answer, written on the device's clock (``offset`` from UTC)."""
    try:
        value = (written or "").strip()
        wall = datetime.fromisoformat(value.removesuffix("Z"))
    except ValueError:
        return None
    if wall.tzinfo is not None:
        return wall.astimezone(UTC)
    return wall.replace(tzinfo=UTC) - offset


def starting_at(playback_uri: str, moment: datetime, offset: timedelta = timedelta(0)) -> str | None:
    """Return the playback address of a recording from ``moment`` on; None when it has no start."""
    if "starttime=" not in playback_uri:
        return None
    stamp = f"{moment.astimezone(UTC) + offset:%Y%m%dT%H%M%SZ}"
    return re.sub(r"starttime=[^&]*", f"starttime={stamp}", playback_uri, count=1)


def wall_offset(local_time: str | None, now: datetime) -> timedelta:
    """Return how far a device's clock is ahead of UTC, from its ``localTime``, in quarter hours."""
    try:
        wall = datetime.fromisoformat((local_time or "").strip()[:19]).replace(tzinfo=UTC)
    except ValueError:
        return timedelta(0)
    return timedelta(seconds=round((wall - now).total_seconds() / QUARTER_HOUR) * QUARTER_HOUR)


def search_document(track: str, start: str, end: str, position: int, limit: int = PAGE) -> str:
    """Return a ``CMSearchDescription`` of one page of recordings of a track, ``limit`` at most."""
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<CMSearchDescription version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">'
        f"<searchID>{{{uuid.uuid4()}}}</searchID>"
        f"<trackList><trackID>{escape(track)}</trackID></trackList>"
        f"<timeSpanList><timeSpan><startTime>{start}</startTime><endTime>{end}</endTime></timeSpan></timeSpanList>"
        f"<maxResults>{limit}</maxResults><searchResultPostion>{position}</searchResultPostion>"
        "<metadataList><metadataDescriptor>//recordType.meta.std-cgi.com</metadataDescriptor></metadataList>"
        "</CMSearchDescription>"
    )


def parse_search(document: XmlNode | None, offset: timedelta) -> tuple[tuple[Recording, ...], bool]:
    """Return the recordings of one page of a search, and whether the device has more."""
    if document is None:
        return (), False
    found = []
    for item in document.all("matchList/searchMatchItem"):
        start = read_time(item.text("timeSpan/startTime"), offset)
        end = read_time(item.text("timeSpan/endTime"), offset)
        uri = item.text("mediaSegmentDescriptor/playbackURI")
        if start and end and uri:
            query = dict(parse_qsl(urlsplit(uri).query))
            size = query.get("size", "")
            descriptor = item.text("metadataMatches/metadataDescriptor") or ""
            found.append(
                Recording(
                    track=item.text("trackID") or "",
                    start=start,
                    end=end,
                    uri=uri,
                    kind=descriptor.rstrip("/").rsplit("/", 1)[-1].lower() or None,
                    size=int(size) if size.isdecimal() else None,
                    # Older recorders name the file only in the playback URI
                    name=item.text("mediaSegmentDescriptor/name") or query.get("name"),
                    locked=_locked(item),
                )
            )
    return tuple(found), (document.text("responseStatusStrg") or "").upper() == "MORE"


def _locked(item: XmlNode) -> bool:
    """Return whether a recording is locked against overwriting.

    Recorders say it as ``mediaSegmentDescriptor/lockStatus`` (``lock`` or ``unlock``); some
    answer a ``locked`` flag instead.
    """
    status = (item.text("mediaSegmentDescriptor/lockStatus") or "").lower()
    return status == "lock" or bool(item.flag("locked", default=False))


def days_document(year: int, month: int) -> str:
    """Return the question of which days of a month have recordings."""
    return f"<trackDailyParam><year>{year}</year><monthOfYear>{month}</monthOfYear></trackDailyParam>"


def parse_days(document: XmlNode | None) -> tuple[int, ...] | None:
    """Return the recorded days, or ``None`` when the answer has no calendar."""
    if document is None or document.first("dayList") is None:
        return None
    return tuple(
        sorted(
            number
            for day in document.all("dayList/day")
            if (number := day.numeric("dayOfMonth")) and (day.text("record") or "").lower() == "true"
        )
    )


def download_document(uri: str) -> str:
    """Return the request of the download of a recorded file."""
    return f"<downloadRequest><playbackURI>{escape(uri)}</playbackURI></downloadRequest>"


def parse_image(capabilities: XmlNode | None, values: XmlNode | None) -> tuple[ImageSetting, ...]:
    """Return each setting the capabilities describe (a level or a choice), with its value now.

    A setting absent from ``values`` is not adjustable now (another mode is on): left out.
    """
    if capabilities is None:
        return ()
    settings = []
    for section in capabilities.children():
        for name, node in _leaves(section, ""):
            low, high, options = limits(node)
            path = f"{section.name}/{name}"
            value = (values.text(path) if values is not None else None) or node.value
            if (low is not None or len(options) > 1) and value is not None:
                settings.append(ImageSetting(section.name, name, value, low, high, options, step_of(node)))
    return tuple(settings)


def _leaves(node: XmlNode, prefix: str) -> list[tuple[str, XmlNode]]:
    """Return the elements under a node that hold no element, each with its path from it."""
    leaves = []
    for child in node.children():
        name = f"{prefix}{child.name}"
        inner = list(child.children())
        leaves.extend(_leaves(child, f"{name}/") if inner else [(name, child)])
    return leaves


def number(written: str | None) -> int | None:
    """Return a whole number the device wrote; None for nothing, or anything else."""
    try:
        return int(written or "")
    except ValueError:
        return None


def limits(node: XmlNode) -> tuple[int | None, int | None, tuple[str, ...]]:
    """Return what an element of a capabilities document allows: its ``min``, ``max`` and ``opt``.

    The one reading of a picture's capabilities: ``parse_image`` (every setting) and the
    curated image settings (``services.settings.image``) both go through it.
    """
    return number(node.attrs.get("min")), number(node.attrs.get("max")), tuple(node.options(""))


def step_of(node: XmlNode) -> int:
    """Return how far apart the numbers of an element are (its ``step``); 1 when it does not say."""
    step = number(node.attrs.get("step"))
    return step if step is not None and step > 0 else 1


def image_resource(section: str) -> str:
    """Return the sub-resource of a section of the picture: ``Color`` is ``color``."""
    if section.isupper() and section not in SECTION_RESOURCES:
        return section
    return SECTION_RESOURCES.get(section, section[0].lower() + section[1:])


def parse_temperature_range(document: XmlNode | None) -> TemperatureRange | None:
    """Return the range of a ``TempRange``; None without a document."""
    if document is None:
        return None
    mode = (document.text("mode") or "").lower()
    return TemperatureRange(
        automatic={AUTOMATIC_RANGE: True, MANUAL_RANGE: False}.get(mode),
        lower=_decimal(document.text("temperatureLowerLimit")),
        upper=_decimal(document.text("temperatureUpperLimit")),
    )


def _decimal(written: str | None) -> float | None:
    """Return a number the device wrote; None for nothing, or anything else."""
    try:
        return float(written or "")
    except ValueError:
        return None


def parse_text_overlays(document: XmlNode | None) -> tuple[TextOverlay, ...]:
    """Return the text overlays of a ``TextOverlayList``, or the one of a ``TextOverlay``.

    An overlay without an id cannot be changed, nor told from the others: left out.
    """
    if document is None:
        return ()
    nodes = [document] if document.name == "TextOverlay" else list(document.walk("TextOverlay"))
    overlays = []
    for node in nodes:
        overlay_id = node.text("id")
        if overlay_id is None:
            continue
        x, y = node.numeric("positionX"), node.numeric("positionY")
        overlays.append(
            TextOverlay(
                overlay_id,
                enabled=node.flag("enabled", default=False) is True,
                text=node.text("displayText") or "",
                position=(x, y) if x is not None and y is not None else None,
            )
        )
    return tuple(overlays)


def parse_presets(document: XmlNode | None) -> tuple[Preset, ...]:
    """Return the presets of a ``PTZPresetList`` a PTZ camera has set."""
    if document is None:
        return ()
    return tuple(
        Preset(number, node.text("presetName") or None)
        for node in document.all("PTZPreset")
        if (number := node.numeric("id")) and node.flag("enabled") is not False
    )


def move_document(pan: int, tilt: int, zoom: int) -> str:
    """Return a continuous move: each speed from -100 to 100, 0 to stop."""
    return f"<PTZData><pan>{pan}</pan><tilt>{tilt}</tilt><zoom>{zoom}</zoom></PTZData>"
