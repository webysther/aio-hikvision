# Copyright (c) 2026 yannik2480, MIT License
"""Reader for the device event stream (multipart alert stream)."""

from __future__ import annotations

import asyncio
import contextlib
import json
import re
import time
from collections.abc import Awaitable, Callable, Iterable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from enum import Enum
from typing import TYPE_CHECKING, Any, Final

from aiohikvision.errors import HikvisionError
from aiohikvision.isapi.wire.faults import BadCredentials, LockedOut, Unsupported, detail
from aiohikvision.isapi.wire.link import IsapiLink
from aiohikvision.isapi.wire.scrub import scrubbed_logger
from aiohikvision.isapi.wire.xmlview import XmlError, XmlNode, decode, parse

if TYPE_CHECKING:
    from contextlib import AbstractAsyncContextManager

    import aiohttp

_LOGGER = scrubbed_logger(__name__)
_JSON = json.JSONDecoder()

STREAM_PATH = "/ISAPI/Event/notification/alertStream"
MAX_PART_BYTES = 2 * 1024 * 1024
SILENCE_LIMIT = 60.0
BACKOFF_FIRST = 5.0
BACKOFF_MAX = 300.0
# A connection that ends sooner than this (seconds) without delivering anything is no sign of
# a working stream, so it does not reset the backoff (hikvision_bridge #84).
QUICK_CLOSE = 5.0
# Connections in a row that answer 200 without a multipart body and deliver nothing: some door
# stations answer so (a bare XML declaration, then a closed connection) instead of a 404.
# After this many the stream counts as unsupported.
BARE_LIMIT = 3
# How often (seconds) a stream that counts as unsupported is tried again, in case its firmware
# changes; the device is polled meanwhile.
UNSUPPORTED_RETRY = 3600.0
# ``FeedStats.last_error`` of those two cases.
NO_STREAM = "no event stream: 200 without a multipart body"
QUICK_CLOSE_ERROR = "stream closed right after connecting"
BACKLOG_TOLERANCE = timedelta(seconds=5)
# Devices replay their backlog right after connecting. Without heartbeats the device clock is
# unknown, so a frame arriving later than this into a connection is taken as live.
REPLAY_WINDOW = 3.0
# How long a frame waits for the pictures it announces (ANPR sends plate and scene pictures).
PICTURE_WAIT = 2.0
# Values plate cameras report when they saw a vehicle but could not read its plate.
_NO_PLATE = {"", "unknown", "noplate", "none", "无车牌"}  # last: "no plate" (zh)
ACCESS_EVENT = "accesscontrollerevent"
# What a subscription sends as keep-alive (``eventType`` ``heartBeat``), stamped with the device's clock.
HEARTBEAT = "heartbeat"
# The ``eventType`` of a keep-alive that says what it is only in its ``eventDescription``
# (``Heartbeat``), inactive: a DS-KB6003-WIP video doorbell, V1.4.62 (pyHik #16).
DESCRIBED_HEARTBEAT: Final = "other"
# The UTC offset of a time whose hour has one digit (``-6:00``), which an LTN8716T-HT recorder
# writes (pyHik #3) and ``datetime.fromisoformat`` refuses: its sign, its hour and its minutes.
_ONE_DIGIT_OFFSET: Final = re.compile(r"([+-])(\d):(\d\d)$")
# Events a door station posts as an access controller event, by (major, minor) type, and the
# event they are. (1, 3): its motion detection, which its log names "Motion Detection Alarm
# Started" (DS-KD8003-IME1(B) V3.7.3, measured 2026-12-07); posted active only.
ACCESS_EVENT_TYPES: dict[tuple[int, int], str] = {(1, 3): "VMD"}
# The call button of a door station that posts it without any ``eventType``: only these codes,
# (major, minor), tell it. 5 is the major type of events, 37 its "Doorbell Ring". 38 is a ring
# only here: with an ``eventType``, or in the access log, it is a fingerprint that matched.
UNTYPED_RINGS: Final = frozenset({(5, 37), (5, 38)})
RING = "doorbell"
# The ``eventType`` of an alert that says another event still goes on, and where it names that event.
ONGOING = "duration"
ONGOING_EVENT = "DurationList/Duration/relationEvent"


@dataclass(slots=True)
class Part:
    """One part of the multipart event stream: an event document or a picture."""

    headers: dict[str, str]
    """Its headers, names in lower case."""
    body: bytes
    """Its body; empty when it outgrew ``MAX_PART_BYTES`` and was skipped."""

    @property
    def content_type(self) -> str:
        """The media type of the part in lower case, without parameters (``image/jpeg``); empty when unnamed."""
        return self.headers.get("content-type", "").split(";")[0].strip().lower()

    @property
    def name(self) -> str | None:
        """File name of a picture part (``licensePlatePicture.jpg``), if the device sends one."""
        disposition = self.headers.get("content-disposition", "")
        for key in ("filename", "name"):
            match = re.search(rf'(?:^|;)\s*{key}="?([^";]+)"?', disposition, flags=re.IGNORECASE)
            if match:
                return match.group(1).strip()
        content_id = self.headers.get("content-id", "").strip("<> ")
        return content_id or None


class MultipartSplitter:
    """Incrementally cuts a multipart byte stream into parts.

    Uses ``Content-Length`` when present and the boundary otherwise. Oversized parts are
    skipped without ending the stream. It also accepts firmware that omits the boundary before
    the first headers, streams with no boundary, and incomplete parts that must be resynchronized
    at the next boundary; aiohttp's MultipartReader rejects these responses.
    """

    def __init__(self, boundary: str | None) -> None:
        """Cut at ``boundary`` (from the ``Content-Type``, quotes allowed); None when it named none."""
        self._boundary = ("--" + boundary.strip('"')).encode() if boundary else None
        self._buffer = bytearray()
        self._skip = 0

    def push(self, chunk: bytes) -> Iterator[Part]:
        """Add the next bytes of the stream and yield the parts they complete.

        Consume the iterator before the next push: a part left unread stays in the buffer.
        """
        self._buffer.extend(chunk)
        while True:
            if self._skip:
                dropped = min(self._skip, len(self._buffer))
                del self._buffer[:dropped]
                self._skip -= dropped
                if self._skip:
                    return
            part = self._next()
            if part is None:
                return
            yield part

    def _boundary_at_start(self) -> int | None:
        """Strip leading blank lines and a boundary line; return header start or None."""
        buf = self._buffer
        while buf[:2] == b"\r\n" or buf[:1] == b"\n":
            del buf[: 2 if buf[:2] == b"\r\n" else 1]
        if not buf.startswith(b"--"):
            # Some firmwares omit the boundary before the first headers.
            if re.match(rb"[A-Za-z-]+:", bytes(buf[:40])):
                return 0
            # Neither a boundary nor headers: what is left of a boundary a part's length reached
            # into (a VDM10 counts its access events four bytes too long). Resynchronise at the
            # next boundary.
            nxt = buf.find(self._boundary) if self._boundary else -1
            if nxt < 0:
                return None
            del buf[:nxt]
        line_end = buf.find(b"\n")
        if line_end == -1:
            return None
        return line_end + 1

    def _drop_if_oversized(self, start: int) -> None:
        """Give up on an unfinished part that outgrew the cap and resync to the next boundary."""
        if len(self._buffer) - start <= MAX_PART_BYTES:
            return
        nxt = self._buffer.find(self._boundary, 1) if self._boundary else -1
        del self._buffer[: nxt if nxt != -1 else len(self._buffer)]
        return

    def _next(self) -> Part | None:
        """Cut the next complete part from the buffer; None until more bytes arrive.

        An oversized part with a ``Content-Length`` comes out with an empty body while the rest
        of it is skipped as it arrives.
        """
        start = self._boundary_at_start()
        if start is None:
            if len(self._buffer) > MAX_PART_BYTES:
                self._buffer.clear()
            return None
        header_end = self._buffer.find(b"\r\n\r\n", start)
        sep = 4
        if header_end == -1:
            header_end = self._buffer.find(b"\n\n", start)
            sep = 2
        if header_end == -1:
            self._drop_if_oversized(start)
            return None
        headers: dict[str, str] = {}
        for line in decode(bytes(self._buffer[start:header_end])).splitlines():
            key, _, value = line.partition(":")
            if value:
                headers[key.strip().lower()] = value.strip()
        body_start = header_end + sep
        length = headers.get("content-length")
        if length and length.isdigit():
            size = int(length)
            if size > MAX_PART_BYTES:
                available = len(self._buffer) - body_start
                del self._buffer[:body_start]
                self._skip = size - min(size, available)
                del self._buffer[: min(size, available)]
                return Part(headers, b"")
            if len(self._buffer) - body_start < size:
                return None
            body = bytes(self._buffer[body_start : body_start + size])
            del self._buffer[: body_start + size]
            return Part(headers, body)
        if self._boundary is None:
            self._drop_if_oversized(body_start)
            return None
        end = self._buffer.find(self._boundary, body_start)
        if end == -1:
            self._drop_if_oversized(body_start)
            return None
        body = bytes(self._buffer[body_start:end]).rstrip(b"\r\n")
        del self._buffer[:end]
        return Part(headers, body)


@dataclass(frozen=True, slots=True)
class PlateRead:
    """What a licence plate (ANPR) camera read for one vehicle."""

    number: str | None
    """The plate as read; None when the camera saw a vehicle but could not read it (``unknown``)."""
    country: str | None = None
    """The country the camera took the plate for, as it says it (``DE``)."""
    direction: str | None = None
    """Which way the vehicle went, as the camera says it (``forward``, ``reverse``)."""
    confidence: int | None = None
    """How sure the camera is of the reading (``confidenceLevel``), in percent."""
    plate_type: str | None = None
    """The kind of plate, as the camera names it (``unknown`` when it cannot tell)."""
    plate_color: str | None = None
    """The colour of the plate, as the camera names it (``white``)."""
    vehicle_type: str | None = None
    """The kind of vehicle, as the camera names it (``vehicle``, or a code on some firmware)."""
    vehicle_color: str | None = None
    """The colour of the vehicle, as the camera names it (``blue``)."""
    list_name: str | None = None
    """The list the plate is on: ``allow``, ``block`` or ``other`` (older ``white`` and ``black`` renamed)."""

    def as_dict(self) -> dict[str, Any]:
        """Return the reading as plain data (``plate``, ``list``…), for event payloads."""
        return {
            "plate": self.number,
            "country": self.country,
            "direction": self.direction,
            "confidence": self.confidence,
            "plate_type": self.plate_type,
            "plate_color": self.plate_color,
            "vehicle_type": self.vehicle_type,
            "vehicle_color": self.vehicle_color,
            "list": self.list_name,
        }


def _plate_number(raw: Any) -> str | None:
    """The plate as text; None when the camera reports it could not read one (``_NO_PLATE``)."""
    if raw is None:
        return None
    text = str(raw).strip()
    return None if text.lower() in _NO_PLATE else text


def _list_name(raw: Any) -> str | None:
    """AllowList / blockList / otherList (older firmware: whiteList / blackList)."""
    if raw in (None, ""):
        return None
    text = str(raw).strip().lower().removesuffix("list")
    return {"white": "allow", "black": "block"}.get(text, text) or None


def _to_int(raw: Any) -> int | None:
    try:
        return int(float(str(raw)))
    except (TypeError, ValueError):
        return None


def picture_slot(name: str | None) -> str:
    """Which picture a part is: the plate crop or the full scene."""
    return "plate" if name and "plate" in name.lower() else "scene"


@dataclass(slots=True)
class FeedFrame:
    """One normalised notification from a device."""

    raw_type: str
    """The event type as the device names it (``VMD``, ``linedetection``, ``doorbell``…).

    A duration alert takes the type of the event it relates to, an access controller event the
    type of ``ACCESS_EVENT_TYPES``, and a door station's call that names no type (major 5, minor 37
    or 38) ``doorbell``.
    """
    state: str
    """``active`` or ``inactive``, in lower case; ``active`` when the device does not say."""
    channel_id: str | None = None
    """The video channel the event is on; None when it names none."""
    port_id: str | None = None
    """The alarm input the event is on; None when it names none."""
    device_time: datetime | None = None
    """When it happened on the device's clock, with its offset (UTC when it gives none); None when unstamped."""
    received: datetime = field(default_factory=lambda: datetime.now(UTC))
    """When it arrived, on the local clock, in UTC."""
    targets: tuple[str, ...] = ()
    """What the detection saw, in lower case (``human``, ``vehicle``); empty when it does not say."""
    region_id: str | None = None
    """The region of the detection rule that fired; None when it names none."""
    description: str | None = None
    """The device's own description of the event (``eventDescription``)."""
    channel_name: str | None = None
    """The name of the channel as the device knows it; None when it does not send it."""
    mac: str | None = None
    """The MAC address of the device that sent it."""
    picture: bytes | None = None
    """The first picture that came with the event; None when none came."""
    pictures: dict[str, bytes] = field(default_factory=dict)
    """The pictures that came with the event, by :func:`picture_slot`: ``plate`` or ``scene``."""
    pictures_expected: int = 0
    """How many pictures the event announced (``pictureInfo`` elements or ``picNum``)."""
    pictures_received: int = 0
    """How many pictures arrived after the event so far."""
    plate: PlateRead | None = None
    """What a plate camera read; None for other events."""
    extra: dict[str, Any] = field(default_factory=dict)
    """Further details: ``active_count`` (``activePostCount``, how often an active event was
    posted, XML only), ``via`` (``duration`` when a duration alert carried the event), and for
    an access controller event its codes as the access log keeps them: ``major``, ``minor`` and
    ``door`` (None when it names none)."""
    replayed: bool = False
    """Whether the device says it happened before, while nobody listened (``currentEvent`` false)."""
    document: XmlNode | dict[str, Any] | None = field(default=None, repr=False, compare=False)
    """The whole document of the event (an XML tree, or the JSON object), for the parsers of what the
    fields above leave out: ``parsers.plates``, ``faces``, ``counting``, ``thermal``. Out of the
    ``repr``: it may name people and plates."""

    def add_picture(self, data: bytes, name: str | None) -> None:
        """Attach a picture part that followed the event; ``name`` is the part's file name."""
        if self.picture is None:
            self.picture = data
        self.pictures.setdefault(picture_slot(name), data)
        self.pictures_received += 1

    @property
    def pictures_complete(self) -> bool:
        """True once every announced picture arrived (at least one when none are announced)."""
        return self.pictures_received >= max(self.pictures_expected, 1)

    @property
    def is_active(self) -> bool:
        """Tell whether the event started (``active``) rather than ended."""
        return self.state == "active"

    @property
    def heartbeat(self) -> bool:
        """Whether it only says the device is there.

        An alert stream sends inactive video loss notices for that, a subscription a type of its own,
        and some doorbells an event of type ``other`` described as a heartbeat.
        """
        kind = self.raw_type.lower()
        return (
            kind == HEARTBEAT
            or (kind == "videoloss" and not self.is_active)
            or (kind == DESCRIBED_HEARTBEAT and (self.description or "").strip().lower() == HEARTBEAT)
        )


def _device_clock(raw: str | None) -> datetime | None:
    """A device's ISO 8601 time; one without an offset is taken as UTC; None when unreadable."""
    if not raw:
        return None
    try:
        parsed = datetime.fromisoformat(_ONE_DIGIT_OFFSET.sub(r"\g<1>0\2:\3", raw.replace("Z", "+00:00")))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def _non_empty(value: str | None) -> str | None:
    return value if value not in (None, "") else None


def _plate_from_xml(node: XmlNode) -> PlateRead | None:
    """Read the ``ANPR`` block of a plate notification (``vehicleInfo`` holds the vehicle)."""
    anpr = next(node.walk("ANPR"), None)
    if anpr is None:
        return None
    vehicle = anpr.first("vehicleInfo")
    return PlateRead(
        number=_plate_number(anpr.text("licensePlate") or anpr.text("originalLicensePlate")),
        country=anpr.text("country"),
        direction=anpr.text("direction"),
        confidence=anpr.numeric("confidenceLevel"),
        plate_type=anpr.text("plateType"),
        plate_color=anpr.text("plateColor"),
        vehicle_type=anpr.text("vehicleType") or (vehicle.text("vehicleType") if vehicle else None),
        vehicle_color=vehicle.text("color") if vehicle else None,
        list_name=_list_name(anpr.text("vehicleListName")),
    )


def _whole(raw: Any) -> int | None:
    """A JSON or XML number as an int; None when it is none."""
    try:
        return int(str(raw))
    except ValueError:
        return None


def _access_event(raw_type: str, major: Any, minor: Any) -> str:
    """The event an access controller event is (``ACCESS_EVENT_TYPES``); else ``raw_type``."""
    major, minor = _whole(major), _whole(minor)
    if raw_type.lower() != ACCESS_EVENT or major is None or minor is None:
        return raw_type
    return ACCESS_EVENT_TYPES.get((major, minor), raw_type)


def _access_codes(raw_type: str, major: Any, minor: Any, door: Any) -> dict[str, int | None]:
    """The codes of an access controller event, as the access log keeps them; empty for another event.

    ``major`` and ``minor`` are its ``majorEventType`` and ``subEventType``, ``door`` its
    ``doorNo`` (None when it names none): what ``access_event_of`` reads.
    """
    major, minor = _whole(major), _whole(minor)
    if raw_type.lower() != ACCESS_EVENT or major is None or minor is None:
        return {}
    return {"major": major, "minor": minor, "door": _whole(door) or None}


def _untyped_event(major: Any, minor: Any) -> str | None:
    """The type of a notification that gives none, told by its access control codes; None when they do not."""
    return RING if (_whole(major), _whole(minor)) in UNTYPED_RINGS else None


def _event_going_on(raw_type: str, named: Iterable[str | None]) -> str | None:
    """The event a duration alert is about, the first that ``named`` gives; None for any other alert.

    None too when it names no event: the alert then stands for itself.
    """
    if raw_type.strip().lower() != ONGOING:
        return None
    return next((event for name in named if name and (event := name.strip())), None)


def _is_replay(current: Any) -> bool:
    """Whether ``currentEvent`` says an event is not happening now; one that does not say it is."""
    return str(current).strip().lower() == "false"


def frame_from_xml(node: XmlNode) -> FeedFrame | None:
    """Read an XML ``EventNotificationAlert``; None when neither its type nor its codes name an event."""
    major_type = next((n.value for n in node.walk("majorEventType")), None)
    minor_type = next((n.value for n in node.walk("subEventType")), None)
    raw_type = node.text("eventType") or _untyped_event(major_type, minor_type)
    if not raw_type:
        return None
    door = next((n.value for n in node.walk("doorNo")), None)
    extra: dict[str, Any] = {
        "active_count": node.numeric("activePostCount"),
        **_access_codes(raw_type, major_type, minor_type, door),
    }
    raw_type = _access_event(raw_type, major_type, minor_type)
    if ongoing := _event_going_on(raw_type, (n.value for n in node.all(ONGOING_EVENT))):
        extra["via"], raw_type = raw_type, ongoing
    targets: list[str] = []
    for name in ("detectionTarget", "targetType", "TargetType"):
        for found in node.walk(name):
            if found.value:
                targets.extend(t.strip().lower() for t in found.value.split(",") if t.strip())
    region = next((n.value for n in node.walk("regionID") if n.value), None)
    port = (
        node.text("inputIOPortID")
        or node.text("dynInputIOPortID")
        or node.text("IOPortID")
        or next((n.value for n in node.walk("inputIOPortID") if n.value), None)
    )
    channel = _non_empty(node.text("channelID")) or _non_empty(node.text("dynChannelID"))
    announced = sum(1 for _ in node.walk("pictureInfo")) or node.numeric("picNum") or 0
    return FeedFrame(
        raw_type=raw_type,
        state=(node.text("eventState") or "active").lower(),
        channel_id=channel,
        port_id=_non_empty(port),
        device_time=_device_clock(node.text("dateTime")),
        targets=tuple(dict.fromkeys(targets)),
        region_id=region,
        description=node.text("eventDescription"),
        channel_name=node.text("channelName"),
        mac=node.text("macAddress"),
        pictures_expected=announced,
        plate=_plate_from_xml(node),
        extra=extra,
        replayed=_is_replay(next((n.value for n in node.walk("currentEvent")), None)),
        document=node,
    )


def _json_find(data: Any, key: str) -> Any:
    """The value of the first key of that name (case-insensitive) at any depth, the shallowest first.

    Firmwares nest the same fields at different depths of the JSON alert.
    """
    wanted = key.lower()
    if isinstance(data, dict):
        for k, v in data.items():
            if k.lower() == wanted:
                return v
        for v in data.values():
            found = _json_find(v, key)
            if found is not None:
                return found
    elif isinstance(data, list):
        for item in data:
            found = _json_find(item, key)
            if found is not None:
                return found
    return None


def _json_text(data: Any, key: str) -> str | None:
    """The value of a key (:func:`_json_find`) as text; None when missing, empty or not a scalar."""
    value = _json_find(data, key)
    return None if value in (None, "") or isinstance(value, dict | list) else str(value)


def _plate_from_json(data: Any) -> PlateRead | None:
    """Read the ``ANPR`` object of a JSON plate notification, as :func:`_plate_from_xml` reads XML."""
    anpr = _json_find(data, "ANPR")
    if not isinstance(anpr, dict):
        return None
    vehicle = _json_find(anpr, "vehicleInfo")
    vehicle = vehicle if isinstance(vehicle, dict) else {}
    return PlateRead(
        number=_plate_number(_json_find(anpr, "licensePlate") or _json_find(anpr, "originalLicensePlate")),
        country=_json_text(anpr, "country"),
        direction=_json_text(anpr, "direction"),
        confidence=_to_int(_json_find(anpr, "confidenceLevel")),
        plate_type=_json_text(anpr, "plateType"),
        plate_color=_json_text(anpr, "plateColor"),
        vehicle_type=_json_text(anpr, "vehicleType") or _json_text(vehicle, "vehicleType"),
        vehicle_color=_json_text(vehicle, "color"),
        list_name=_list_name(_json_find(anpr, "vehicleListName")),
    )


def _events_going_on(data: Any) -> Iterator[str | None]:
    """What each ``Duration`` of a JSON alert is about: it holds one, or a list of them."""
    durations = _json_find(_json_find(data, "DurationList"), "Duration")
    for duration in durations if isinstance(durations, list) else [durations]:
        yield _json_text(duration, "relationEvent")


def frame_from_json(data: Any) -> FeedFrame | None:
    """Read a JSON event notification, as :func:`frame_from_xml` reads XML; None too when it is no object."""
    if not isinstance(data, dict):
        return None
    major, minor = _json_find(data, "majorEventType"), _json_find(data, "subEventType")
    raw_type = _json_find(data, "eventType") or _untyped_event(major, minor)
    if not raw_type:
        return None
    extra: dict[str, Any] = _access_codes(str(raw_type), major, minor, _json_find(data, "doorNo"))
    raw_type = _access_event(str(raw_type), major, minor)
    if ongoing := _event_going_on(raw_type, _events_going_on(data)):
        extra["via"], raw_type = raw_type, ongoing
    channel = _json_find(data, "channelID") or _json_find(data, "dynChannelID")
    target = _json_find(data, "targetType") or _json_find(data, "detectionTarget")
    targets = tuple(t.strip().lower() for t in str(target).split(",")) if target else ()
    port = _json_find(data, "inputIOPortID") or _json_find(data, "ioPortID")
    region = _json_find(data, "regionID")
    return FeedFrame(
        raw_type=str(raw_type),
        state=str(_json_find(data, "eventState") or "active").lower(),
        channel_id=str(channel) if channel not in (None, "") else None,
        port_id=str(port) if port not in (None, "") else None,
        device_time=_device_clock(_json_find(data, "dateTime")),
        targets=targets,
        region_id=str(region) if region not in (None, "") else None,
        description=_json_find(data, "eventDescription"),
        channel_name=_json_find(data, "channelName"),
        mac=_json_find(data, "macAddress"),
        pictures_expected=_to_int(_json_find(data, "picNum")) or 0,
        plate=_plate_from_json(data),
        extra=extra,
        replayed=_is_replay(_json_find(data, "currentEvent")),
        document=data,
    )


def frame_from_part(part: Part) -> FeedFrame | bytes | None:
    """Turn a part into a frame, a picture (bytes) or nothing."""
    ctype = part.content_type
    if ctype.startswith("image/"):
        return part.body or None
    text = decode(part.body).strip()
    if not text:
        return None
    if "json" in ctype or text.startswith("{"):
        try:
            # The first value only: what follows it is the start of a boundary that a length
            # counted too long took with the part (a VDM10's access events).
            return frame_from_json(_JSON.raw_decode(text)[0])
        except ValueError:
            return None
    try:
        return frame_from_xml(parse(text))
    except XmlError:
        _LOGGER.debug("Skipping unparsable event part (%d bytes)", len(part.body))
        return None


def boundary_of(content_type: str) -> str | None:
    """Return the multipart boundary a ``Content-Type`` names; None when it names none.

    A boundary never ends in a space (RFC 2046): one written after it ends the header, as a
    DS-2CD2132F-IS on V5.2.5 writes its header values (hikvision_next #159).
    """
    match = re.search(r'boundary="?([^";]+)"?', content_type, flags=re.IGNORECASE)
    return match.group(1).strip() if match else None


FrameHandler = Callable[[FeedFrame], None]
StateHandler = Callable[[bool, HikvisionError | None], Awaitable[None] | None]
FrameFixer = Callable[[FeedFrame], Awaitable[FeedFrame]]
"""What completes a frame before it is handed on: it may ask the device, and the next frames wait."""


@dataclass(slots=True)
class FeedStats:
    """Counters of an :class:`AlarmFeed`, for diagnostics."""

    connects: int = 0
    """Connections the device answered."""
    frames: int = 0
    """Events delivered to the handler (heartbeats and dropped replays are not)."""
    heartbeats: int = 0
    """Heartbeats received: what some devices send as keep-alive (:attr:`FeedFrame.heartbeat`)."""
    backlog_dropped: int = 0
    """Events dropped as replays of the device's backlog: stamped before the connection, or said so."""
    pictures: int = 0
    """Picture parts received."""
    last_frame: float | None = None
    """When an event or a heartbeat last arrived, on the :func:`time.monotonic` clock; None before the first."""
    connected_since: datetime | None = None
    """When the last connection was answered, in UTC; None before the first."""
    last_error: str | None = None
    """The class name of the last fault, or what the stream's behaviour records (``NO_STREAM``…)."""


PROBE_TIMEOUT = 15.0


async def stream_missing(link: IsapiLink, path: str = STREAM_PATH) -> bool:
    """True only when the firmware has no event stream at all (it answers 404), or the link carries none.

    Busy, refused or silent streams count as present: the feed keeps retrying those.
    The wait is bounded, since the stream request has no read timeout and setup awaits it.
    """
    if not link.carries_streams:
        return True
    try:
        async with asyncio.timeout(PROBE_TIMEOUT), link.open_stream(path):
            return False
    except (BadCredentials, LockedOut):
        raise
    except Unsupported as err:
        return str(err).startswith("HTTP 404")
    except (HikvisionError, TimeoutError):
        return False


class SessionEnd(Enum):
    """Why a connection to the event stream ended without an error."""

    CLOSED = "closed"
    """The device closed it."""
    QUIET = "quiet"
    """Nothing came for ``SILENCE_LIMIT`` seconds."""


@dataclass(frozen=True, slots=True)
class Session:
    """What one connection to the event stream did: what the reconnect decision reads."""

    end: SessionEnd
    """How it ended."""
    multipart: bool
    """The answer named a multipart boundary."""
    frames: int
    """Frames delivered (backlog replays dropped are not)."""
    seconds: float
    """From the answer to the end."""

    @property
    def bare(self) -> bool:
        """A 200 without a multipart body that delivered nothing: no event stream behind it."""
        return not self.multipart and not self.frames

    @property
    def worked(self) -> bool:
        """It showed a working stream: frames, a quiet device, or a connection that lasted."""
        return bool(self.frames) or self.end is SessionEnd.QUIET or self.seconds >= QUICK_CLOSE


class StreamBehaviour(Enum):
    """How the event stream of a device behaves, judged from its connections.

    Each is a behaviour measured on some devices or firmware, decided in one place
    (:class:`Reconnects`) instead of in the loop of the feed.
    """

    LIVE = "live"
    """Frames, or a connection that lasted: connect again after the first delay. Its end is no drop,
    as that of ``QUIET``, unless the feed says otherwise (:attr:`Retry.drop`)."""
    QUIET = "quiet"
    """Nothing for ``SILENCE_LIMIT``: door stations send no heartbeats. Reopened at once, and the
    feed stays connected (a failing reconnect still reports the drop); a subscription has heartbeats,
    so its silence is a drop."""
    QUICK_CLOSE = "quick_close"
    """Closed at once with nothing in it: no sign of a working stream, the backoff keeps growing."""
    BARE = "bare"
    """200 without a multipart body, then closed: door stations on some firmware answer so (a
    bare XML declaration) instead of a 404 (hikvision_bridge #84). Backs off like ``QUICK_CLOSE``."""
    NO_STREAM = "no_stream"
    """``BARE_LIMIT`` bare answers in a row: the device has no event stream. Reported as
    :class:`~aiohikvision.isapi.wire.faults.Unsupported`, tried again every ``UNSUPPORTED_RETRY``."""

    @property
    def error(self) -> str | None:
        """What it records in ``FeedStats.last_error``; None when it is no error."""
        return _BEHAVIOUR_ERRORS.get(self)


_BEHAVIOUR_ERRORS = {
    StreamBehaviour.QUICK_CLOSE: QUICK_CLOSE_ERROR,
    StreamBehaviour.BARE: NO_STREAM,
    StreamBehaviour.NO_STREAM: NO_STREAM,
}


@dataclass(frozen=True, slots=True)
class Retry:
    """The decision after a connection: how the stream behaves, and when to connect again."""

    behaviour: StreamBehaviour
    """How the stream behaved at that connection."""
    delay: float
    """Seconds to wait before connecting again; 0 to reconnect at once."""
    drop: bool
    """Whether ``on_state`` is told the stream is down until then, and up once it is back. Not for a
    stream that works and is soon open again: only a failed reconnect is its drop."""


class Reconnects:
    """When to connect again to an event stream, from what its connections did.

    Pure, without I/O: the feed tells it each session or failure and follows the answer. The
    delay starts at the first one and doubles up to BACKOFF_MAX until a connection works.
    """

    def __init__(
        self, first: float | None = None, after_quiet: float = 0.0, *, every_end_drops: bool = False
    ) -> None:
        """Start at the ``first`` delay (BACKOFF_FIRST unless given), with no bare answer seen.

        ``after_quiet`` is the delay after a silence: 0, unless the device says it is there.
        ``every_end_drops`` makes the end of a stream that works a drop too, for one that cannot be
        opened again soon: what happens meanwhile is missed, and whoever listens has to know.
        """
        self._first = BACKOFF_FIRST if first is None else first
        self._after_quiet = after_quiet
        self._every_end_drops = every_end_drops
        self._delay = self._first
        self._bare_streak = 0

    def after(self, session: Session) -> Retry:
        """Judge a connection that ended without an error."""
        self._bare_streak = self._bare_streak + 1 if session.bare else 0
        if self._bare_streak >= BARE_LIMIT:
            return Retry(StreamBehaviour.NO_STREAM, UNSUPPORTED_RETRY, drop=True)
        if session.worked:
            self._delay = self._first
        if session.end is SessionEnd.QUIET:
            return Retry(StreamBehaviour.QUIET, self._after_quiet, drop=self._every_end_drops)
        if self._bare_streak:
            behaviour = StreamBehaviour.BARE
        elif session.worked:
            behaviour = StreamBehaviour.LIVE
        else:
            behaviour = StreamBehaviour.QUICK_CLOSE
        drop = self._every_end_drops or behaviour is not StreamBehaviour.LIVE
        return Retry(behaviour, self._next_delay(), drop=drop)

    def after_failure(self) -> float:
        """The delay after a connection that failed (refused, timed out, broken)."""
        return self._next_delay()

    def _next_delay(self) -> float:
        """The current delay, doubling the next one up to ``BACKOFF_MAX``."""
        delay = self._delay
        self._delay = min(delay * 2, BACKOFF_MAX)
        return delay


class AlarmFeed:
    """Keeps the event stream of one device open and delivers frames."""

    def __init__(
        self,
        link: IsapiLink,
        on_frame: FrameHandler,
        on_state: StateHandler,
        path: str = STREAM_PATH,
        *,
        fix: FrameFixer | None = None,
    ) -> None:
        """Read the stream at ``path`` through ``link``; nothing is sent before :meth:`start` or :meth:`run`.

        ``on_frame`` is called with each event delivered, ``on_state`` (a function or a coroutine
        function) with whether the stream is connected and the fault that ended it, if any.
        ``fix`` completes each event first, in the order they came.
        """
        self._link = link
        self._on_frame = on_frame
        self._on_state = on_state
        self._path = path
        self._fix = fix
        self._to_fix: asyncio.Queue[FeedFrame] = asyncio.Queue()
        self._task: asyncio.Task[None] | None = None
        self._connected = False
        self._clock_offset = timedelta(0)
        # Where the offset came from: None (unknown), "heartbeat", "event" or "clock".
        self._offset_source: str | None = None
        self.stats = FeedStats()
        """The counters of the feed."""
        self._behaviour: StreamBehaviour | None = None

    @property
    def connected(self) -> bool:
        """Tell whether the stream is open now (one whose end is no drop counts as open: :class:`Retry`)."""
        return self._connected

    @property
    def behaviour(self) -> StreamBehaviour | None:
        """How the stream behaved at its last connection; None before the first one ends."""
        return self._behaviour

    @property
    def clock_offset(self) -> timedelta:
        """Device clock minus local clock, learnt from heartbeats (or live events without)."""
        return self._clock_offset

    @property
    def clock_offset_source(self) -> str | None:
        """Where :attr:`clock_offset` was learnt: ``heartbeat``, ``event``, or None while unknown.

        ``clock`` when the device was asked for its time, through port 8000.
        """
        return self._offset_source

    def start(self, create_task: Callable[..., asyncio.Task[None]]) -> None:
        """Run the feed in a task made by ``create_task(coroutine, name)``; nothing when it runs already.

        ``create_task`` is the caller's, so the task belongs to its loop and lifecycle (Home
        Assistant's ``async_create_background_task``, for one).
        """
        if self._task is None:
            self._task = create_task(self.run(), f"aiohikvision feed {self._link.endpoint.host}")

    async def stop(self) -> None:
        """Cancel the task :meth:`start` made, wait for it, and report the stream disconnected."""
        task, self._task = self._task, None
        if task is not None:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
        await self._set_state(False, None)

    async def _set_state(self, connected: bool, fault: HikvisionError | None) -> None:
        """Call ``on_state`` when the connection changes, or with any fault, awaiting a coroutine."""
        if connected == self._connected and fault is None:
            return
        self._connected = connected
        result = self._on_state(connected, fault)
        if asyncio.iscoroutine(result):
            await result

    def _stream(self) -> AbstractAsyncContextManager[aiohttp.ClientResponse]:
        """Open a connection to the stream."""
        return self._link.open_stream(self._path)

    def _reconnects(self) -> Reconnects:
        """Return when to connect again."""
        return Reconnects()

    @property
    def silence_limit(self) -> float:
        """Return how long the stream may say nothing before it is opened again, in seconds."""
        return SILENCE_LIMIT

    def _answered(self, part: Part) -> None:
        """Read a part that is no event nor picture; nothing on an alert stream."""

    async def run(self) -> None:
        """Keep the stream open, reconnecting, until cancelled or the account is refused."""
        if self._fix is None:
            await self._keep_open()
            return
        fixing = asyncio.create_task(self._hand_on_fixed(self._fix))
        try:
            await self._keep_open()
        finally:
            fixing.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await fixing

    async def _hand_on_fixed(self, fix: FrameFixer) -> None:
        """Hand on each frame once completed; as it came when the device does not help."""
        while True:
            frame = await self._to_fix.get()
            try:
                frame = await fix(frame)
            except HikvisionError as err:
                _LOGGER.debug(
                    "%s left %s as it came: %s", self._link.endpoint.host, frame.raw_type, detail(err)
                )
            self._hand_on(frame)

    async def _keep_open(self) -> None:
        """Open the stream again each time it ends, until cancelled or the account is refused."""
        reconnects = self._reconnects()
        while True:
            try:
                retry = reconnects.after(await self._session())
                await self._report(retry)
                delay = retry.delay
            except (BadCredentials, LockedOut) as err:
                self.stats.last_error = type(err).__name__
                await self._set_state(False, err)
                return
            except HikvisionError as err:
                delay = reconnects.after_failure()
                self.stats.last_error = type(err).__name__
                _LOGGER.debug(
                    "Event stream of %s failed: %s; retrying in %d s",
                    self._link.endpoint.host,
                    detail(err),
                    delay,
                )
                await self._set_state(False, err)
            except asyncio.CancelledError:
                raise
            except Exception as err:
                delay = reconnects.after_failure()
                self.stats.last_error = type(err).__name__
                _LOGGER.exception("Event stream of %s failed unexpectedly", self._link.endpoint.host)
                await self._set_state(False, None)
            await asyncio.sleep(delay)

    async def _report(self, retry: Retry) -> None:
        """Make known how the stream behaved: the state, the last error, a warning."""
        behaviour, previous = retry.behaviour, self._behaviour
        self._behaviour = behaviour
        if behaviour.error is not None:
            self.stats.last_error = behaviour.error
        if not retry.drop:
            return
        if behaviour is not StreamBehaviour.NO_STREAM:
            await self._set_state(False, None)
            return
        if previous is not StreamBehaviour.NO_STREAM:
            _LOGGER.warning(
                "%s answers the event stream request without events (%d times in a row); "
                "relying on polling, retrying every %g s",
                self._link.endpoint.host,
                BARE_LIMIT,
                UNSUPPORTED_RETRY,
            )
        await self._set_state(False, Unsupported(NO_STREAM))

    async def _session(self) -> Session:
        """Run one connection, and say what it did."""
        host = self._link.endpoint.host
        async with self._stream() as response:
            connected_at = datetime.now(UTC)
            self.stats.connects += 1
            self.stats.connected_since = connected_at
            content_type = response.headers.get("Content-Type", "")
            boundary = boundary_of(content_type)
            splitter = MultipartSplitter(boundary)
            frames_before = self.stats.frames
            _LOGGER.debug(
                "Event stream of %s connected (%s, %s)",
                host,
                content_type or "no content type",
                "multipart boundary" if boundary else "no multipart boundary",
            )
            await self._set_state(True, None)
            answered = time.monotonic()

            def ended(end: SessionEnd) -> Session:
                frames = self.stats.frames - frames_before
                return Session(end, boundary is not None, frames, time.monotonic() - answered)

            pending: FeedFrame | None = None
            pending_until = 0.0
            last_chunk = time.monotonic()
            while True:
                wait = self.silence_limit - (time.monotonic() - last_chunk)
                if pending is not None:
                    wait = min(wait, pending_until - time.monotonic())
                try:
                    async with asyncio.timeout(max(wait, 0.0)):
                        chunk = await response.content.readany()
                except TimeoutError:
                    if pending is not None:
                        # The announced pictures did not all arrive: deliver what came.
                        self._deliver(pending, connected_at)
                        pending = None
                        continue
                    _LOGGER.debug(
                        "Event stream of %s went silent after %d frame(s); reconnecting",
                        host,
                        self.stats.frames - frames_before,
                    )
                    return ended(SessionEnd.QUIET)
                if not chunk:
                    if pending is not None:
                        self._deliver(pending, connected_at)
                    _LOGGER.debug(
                        "Event stream of %s closed by the device after %d frame(s); reconnecting",
                        host,
                        self.stats.frames - frames_before,
                    )
                    return ended(SessionEnd.CLOSED)
                last_chunk = time.monotonic()
                for part in splitter.push(chunk):
                    item = frame_from_part(part)
                    if isinstance(item, bytes):
                        self.stats.pictures += 1
                        if pending is not None:
                            pending.add_picture(item, part.name)
                            if pending.pictures_complete:
                                self._deliver(pending, connected_at)
                                pending = None
                        continue
                    if pending is not None:
                        self._deliver(pending, connected_at)
                        pending = None
                    if item is None:
                        self._answered(part)
                        continue
                    self.stats.last_frame = time.monotonic()
                    if item.heartbeat:
                        self.stats.heartbeats += 1
                        if item.device_time is not None:
                            # Heartbeats are "now" on the device clock: track the offset.
                            self._clock_offset = item.device_time - item.received
                            self._offset_source = "heartbeat"
                        continue
                    # Hold the frame briefly: a picture part may follow it.
                    pending = item
                    pending_until = time.monotonic() + PICTURE_WAIT
                if (
                    pending is not None
                    and pending.pictures_received >= pending.pictures_expected
                    and splitter_idle(splitter)
                ):
                    self._deliver(pending, connected_at)
                    pending = None

    def _deliver(self, frame: FeedFrame, connected_at: datetime) -> None:
        """Hand a frame to ``on_frame`` unless it is a replay of the device's backlog.

        A frame stamped before the connection (by the device's clock, corrected by the offset) is
        a replay, unless the device sends no heartbeats and the frame came after ``REPLAY_WINDOW``:
        then it is live, and its stamp gives the clock offset instead.
        """
        host = self._link.endpoint.host
        if frame.replayed:
            self.stats.backlog_dropped += 1
            _LOGGER.debug("Event stream of %s dropped %s, which it says is not of now", host, frame.raw_type)
            return
        if frame.device_time is not None:
            live = (
                self._offset_source not in ("heartbeat", "clock")
                and (frame.received - connected_at).total_seconds() > REPLAY_WINDOW
            )
            if live:
                # No heartbeats (door stations): the replay is over, so this frame is live and
                # shows the device clock. A clock behind Home Assistant no longer drops events.
                self._clock_offset = frame.device_time - frame.received
                self._offset_source = "event"
            # Events stamped before the connection existed are replays of a device backlog.
            local_time = frame.device_time - self._clock_offset
            if not live and local_time < connected_at - BACKLOG_TOLERANCE:
                self.stats.backlog_dropped += 1
                # Without heartbeats the clock offset stays unknown: a device clock behind
                # Home Assistant shows up here as every event being dropped.
                _LOGGER.debug(
                    "Event stream of %s dropped %s stamped %s before the connection (clock offset %.0f s)",
                    host,
                    frame.raw_type,
                    frame.device_time.isoformat(),
                    self._clock_offset.total_seconds(),
                )
                return
        self.stats.frames += 1
        _LOGGER.debug(
            "Event stream of %s delivered %s (%s, channel %s, port %s)",
            host,
            frame.raw_type,
            frame.state,
            frame.channel_id,
            frame.port_id,
        )
        if self._fix is None:
            self._hand_on(frame)
        else:
            self._to_fix.put_nowait(frame)

    def _hand_on(self, frame: FeedFrame) -> None:
        """Give a frame to ``on_frame``, logging what that raises so that the stream goes on."""
        try:
            self._on_frame(frame)
        except Exception:
            _LOGGER.exception("Event handler failed")


def splitter_idle(splitter: MultipartSplitter) -> bool:
    """True when no partial part is buffered (the next chunk starts a new part)."""
    return not splitter._buffer.strip(b"\r\n")
