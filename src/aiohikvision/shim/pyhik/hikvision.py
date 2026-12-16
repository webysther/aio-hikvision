"""A stand-in for ``pyhik.hikvision``: ``HikCamera`` and ``get_video_channels``, on aiohikvision.

The id, the names of the events and the keys of the callbacks are pyHik's, so that what an application
keeps (the unique ids of Home Assistant) stays. Differs:

- an event is said once when it turns on and once when it turns off: the count and the time of its
  attributes are those of that moment, not of each post of the device;
- a camera of before ISAPI has its motion on channel 1, where its alert stream says it: pyHik takes the
  number of the trigger for the channel;
- a recording that cannot be downloaded raises aiohikvision's ``HikvisionError``, not an error of requests;
- the parts of its alert stream's thread (``alert_stream``, ``process_stream``, ``watchdog``, ``thrd``) and
  its sessions of requests are not there: :meth:`HikCamera.start_stream` follows the events.
"""

from __future__ import annotations

import asyncio
import inspect
import logging
import queue
import re
import threading
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import partial
from http import HTTPStatus
from typing import TYPE_CHECKING, Any, Final, Protocol, cast, overload
from urllib.parse import quote

from aiohikvision.errors import HikvisionError
from aiohikvision.isapi.wire.faults import BadCredentials, DeviceRejected, LockedOut, Unreachable
from aiohikvision.isapi.wire.xmlview import XmlError
from aiohikvision.models.detections import Detection
from aiohikvision.models.events import EventSource
from aiohikvision.parsers.events import EVENT_TRIGGERS, parse_triggers
from aiohikvision.parsers.identity import DEVICE_INFO
from aiohikvision.parsers.media import DOWNLOAD, SEARCH, download_document, search_document
from aiohikvision.shim._background import Connection, address_of, run
from aiohikvision.shim.pyhik.constants import (
    CAM_DEVICE,
    DEFAULT_PORT,
    DEFAULT_RTSP_PORT,
    NVR_DEVICE,
    SENSOR_MAP,
    TRIGGERS_CAP_EVENTS,
    TRIGGERS_CAP_SUFFIX,
    VALID_NOTIFICATION_METHODS,
)

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, Callable, Generator, Iterable, Iterator, Mapping
    from xml.etree.ElementTree import Element

    from aiohikvision.isapi.wire.xmlview import XmlNode
    from aiohikvision.patterns.hikvision import Hikvision

_LOGGER = logging.getLogger(__name__)

type Attributes = list[Any]
"""How an event stands: on or not, its channel, its count, when it changed, what it saw."""

STREAM_AUTH_RETRY_INTERVAL: Final = 1800.0
"""Seconds before the alert stream is asked for again once the device refused the account, as pyHik
waits: one try at that pace does not keep an account locked."""

_FALLBACK_ID_NAMESPACE: Final = uuid.UUID("5b0f6c5e-2f4e-4a8c-9b52-6d1c3a7e2f10")
"""What pyHik makes the ids of the devices without one from: another would change them."""
_SHORT_ID: Final = 10
"""A ``deviceID`` of this many characters or fewer is the number of a channel or a panel, no id."""
_PLACEHOLDERS: Final = frozenset({"n/a", "na", "none", "null", "unknown", "default"})
"""What devices write for a serial number they do not have."""
_MAC_DIGITS: Final = 12

_VIDEO_LOSS: Final = "videoloss"
"""The heartbeat of a device: left out of the events it has."""
_ONGOING: Final = "duration"
"""What an event that lasts posts: pyHik never turns it on."""
_TYPES: Final = {
    name: tuple(kind for kind, named in SENSOR_MAP.items() if named == name and kind != _ONGOING)
    for name in SENSOR_MAP.values()
}
"""The types of event behind each name of pyHik's."""
_CHANNEL_LISTS: Final = (
    ("/ISAPI/System/Video/inputs/channels", "VideoInputChannel"),
    ("/ISAPI/ContentMgmt/InputProxy/channels", "InputProxyChannel"),
)

TRIGGERS_CAPABILITIES: Final = "/ISAPI/Event/triggersCap"
_DEFAULT_TRACK: Final = 101
"""The track of a recording that does not say: the main stream of the first channel."""
_CHUNK: Final = 65536
"""How many bytes of a recording come at a time, unless told."""
_DAYS_PAGE: Final = 500
"""How many recordings of a day are asked for: one is enough to know it has some."""


@dataclass
class Recording:
    """A recording, with the times as the device writes them."""

    source_id: str
    track_id: int
    start_time: datetime
    end_time: datetime
    content_type: str
    playback_uri: str


@dataclass
class RecordingDay:
    """A day with recordings."""

    date: datetime
    has_recordings: bool


@dataclass
class VideoChannel:
    """A video channel of a device."""

    id: int
    name: str
    enabled: bool = True


def _is_real(value: str) -> bool:
    """Tell whether a serial number or a MAC address tells a device apart: no word, no 00000000."""
    return value not in _PLACEHOLDERS and len(set(value)) > 1


def _digits(mac: str) -> str:
    """Return a MAC address without its separators."""
    return re.sub(r"[:.-]", "", mac).lower()


def _mac_address(mac: str) -> str:
    """Return a MAC address as aa:bb:cc:dd:ee:ff; empty for a placeholder, as it is when it is none."""
    digits = _digits(mac)
    if not _is_real(digits):
        return ""
    if re.fullmatch(rf"[0-9a-f]{{{_MAC_DIGITS}}}", digits) is None:
        return mac
    return ":".join(re.findall("..", digits))


def _device_id(info: XmlNode) -> str | uuid.UUID:
    """Return the id pyHik gives a device: its ``deviceID``, or one made from its serial and its MAC.

    A device with none of them gets another at each connection.
    """
    device_id = info.text("deviceID") or ""
    if len(device_id) > _SHORT_ID:
        return device_id
    serial = (info.text("serialNumber") or "").lower()
    mac = re.sub("[^0-9a-f]", "", (info.text("macAddress") or "").lower())
    known = [f"serialNumber:{serial}"] if _is_real(serial) else []
    if len(mac) == _MAC_DIGITS and _is_real(mac):
        known.append(f"macAddress:{mac}")
    return uuid.uuid5(_FALLBACK_ID_NAMESPACE, "|".join(known)) if known else uuid.uuid4()


def _moment(written: str | None) -> datetime | None:
    """Return a time as the device writes it; None for anything else."""
    try:
        return datetime.fromisoformat(written or "")
    except ValueError:
        return None


async def _download(hik: Hikvision, playback_uri: str, size: int) -> AsyncGenerator[bytes]:
    """Yield a recording as the device sends it, ``size`` bytes at a time at most."""
    question = download_document(playback_uri)
    async with hik.device.link.open_stream(DOWNLOAD, method="POST", body=question) as response:
        async for chunk in response.content.iter_chunked(size):
            yield chunk


async def _next(stream: AsyncGenerator[bytes]) -> bytes:
    """Return what comes next; nothing at the end."""
    return await anext(stream, b"")


def _by_type(sources: Iterable[EventSource], names: Mapping[str, str]) -> dict[str, list[int]]:
    """Return the channels of each type of event, named as the device writes it."""
    events: dict[str, list[int]] = {}
    for source in dict.fromkeys(sources):
        events.setdefault(names.get(source.type, source.type), []).append(source.channel)
    return events


class SupportsWrite(Protocol):
    """Where a recording is written: a file, or anything that takes bytes."""

    def write(self, data: bytes, /) -> object:
        """Take some bytes."""


class HikCamera:
    """A camera or a recorder, read as it is made. Nothing is raised: a device out of reach has no id."""

    def __init__(
        self,
        host: str | None = None,
        port: int | None = DEFAULT_PORT,
        usr: str | None = None,
        pwd: str | None = None,
        verify_ssl: bool | str = True,  # noqa: FBT001, FBT002  # as pyHik takes it
    ) -> None:
        """Connect to a device and read who it is, its events and its motion detection."""
        self.event_states: dict[str, list[Attributes]] | None = {}
        self.name: str | None = ""
        self.cam_id: str | uuid.UUID | int | None = 0
        self.usr = usr or ""
        self.pwd = pwd or ""
        self.host = host or ""
        self.auth_failed = False
        self.device_type: str | None = None
        self.device_model = ""
        self.firmware_version = ""
        self.firmware_build = ""
        self.serial_number = ""
        self.mac_address = ""
        self.motion_detection: bool | None = None
        self._reach: Callable[[], Connection] | None = None
        self._connection: Connection | None = None
        self._stream_connected = False
        self._callbacks: list[tuple[Callable[[str], object], str]] = []
        self._active: set[tuple[str, int]] = set()
        self._changes: queue.SimpleQueue[Callable[[], None] | None] = queue.SimpleQueue()
        self._teller: threading.Thread | None = None
        self._watching: asyncio.Task[None] | None = None
        self._unsubscribe: Callable[[], None] | None = None
        if not host:
            _LOGGER.error("No host to connect to")
            return
        self.host, port, https = address_of(host, port)
        self._reach = partial(
            Connection, self.host, self.usr, self.pwd, port=port, https=https, verify=verify_ssl
        )
        self.initialize()

    def initialize(self) -> None:
        """Read the device again, all of it: one out of reach before may answer now."""
        info = self._read_info()
        if info is None:
            self.name = self.cam_id = self.event_states = None
            return
        self.event_states = self.event_states or {}
        self._read(info)

    def _read_info(self) -> XmlNode | None:
        """Read what the device says of itself; None, and whether it refused the account, when it cannot."""
        if self._reach is None:
            return None
        self.auth_failed = False
        try:
            self._connection = self._connection or self._reach()
            return run(self._connection.hik.device.link.read_xml(DEVICE_INFO))
        except HikvisionError as err:
            _LOGGER.error("Unable to read the device at %s: %s", self.host, err)  # noqa: TRY400  # said, not a bug
            self.auth_failed = isinstance(err, BadCredentials | LockedOut)
            return None

    def get_device_info(self) -> dict[str, str | None] | None:
        """Return what the device says of itself, by element; None when it cannot be read."""
        info = self._read_info()
        return None if info is None else {node.name: node.element.text for node in info.children()}

    def _read(self, info: XmlNode) -> None:
        """Keep who the device is, and what it notifies."""
        self.device_model = info.text("model") or ""
        self.firmware_version = info.text("firmwareVersion") or ""
        self.firmware_build = info.text("firmwareReleasedDate") or ""
        serial = info.text("serialNumber") or ""
        self.serial_number = serial if _is_real(serial.lower()) else ""
        self.mac_address = _mac_address(info.text("macAddress") or "")
        self.name = info.text("deviceName") or ""
        self.cam_id = _device_id(info)
        kind = (info.text("deviceType") or "").lower()
        if "nvr" in kind or "dvr" in kind:
            self.device_type = NVR_DEVICE
        for event, channels in (self.get_event_triggers(VALID_NOTIFICATION_METHODS) or {}).items():
            name = SENSOR_MAP.get(event.lower())
            if name is not None and event.lower() != _VIDEO_LOSS:
                self.inject_events({name: channels})
        self.get_motion_detection()

    @property
    def _hik(self) -> Hikvision | None:
        return self._connection.hik if self._connection is not None else None

    # ------------------------------------------------------------- who it is

    @property
    def get_id(self) -> str | uuid.UUID | int | None:
        """The id of the device; None when it could not be read."""
        return self.cam_id

    @property
    def get_name(self) -> str | None:
        """The name of the device; None when it could not be read."""
        return self.name

    @property
    def get_type(self) -> str | None:
        """``NVR`` for a device with events on more than one channel, ``CAM`` for the others."""
        return self.device_type

    def get_channels(self) -> list[int]:
        """Return the channels with events; the first without any."""
        states = (self.event_states or {}).values()
        return sorted({entry[1] for entries in states for entry in entries if entry[1] > 0}) or [1]

    # --------------------------------------------------------------- pictures

    def get_snapshot(self, channel: int = 1) -> bytes | None:
        """Return a JPEG of a channel; None when the device gives none."""
        wanted = channel if self.device_type == NVR_DEVICE else 1
        cameras = self._hik.cameras if self._hik is not None else ()
        camera = next((camera for camera in cameras if camera.channel == wanted), None)
        if camera is None:
            _LOGGER.debug("%s has no channel %s", self.name, wanted)
            return None
        try:
            return run(camera.snapshot())
        except HikvisionError as err:
            _LOGGER.error("Unable to read a picture of %s: %s", self.name, err)  # noqa: TRY400  # said, not a bug
            return None

    def get_stream_url(self, channel: int = 1, protocol: str = "rtsp", stream_type: int = 1) -> str | None:
        """Return the RTSP address of a channel, with the account in it; stream 2 is the sub stream."""
        if protocol != "rtsp":
            _LOGGER.warning("No address for the protocol %s", protocol)
            return None
        stream = channel * 100 + stream_type if self.device_type == NVR_DEVICE else stream_type
        account = f"{quote(self.usr, safe='')}:{quote(self.pwd, safe='')}"
        return f"rtsp://{account}@{self.host}:{DEFAULT_RTSP_PORT}/Streaming/Channels/{stream}"

    def get_video_encryption(self) -> bool | None:
        """Return whether the video is encrypted; None for a device that does not say."""
        if self._hik is None:
            return None
        try:
            return run(self._hik.video_encryption())
        except HikvisionError as err:
            _LOGGER.debug("Unable to read the encryption of the video of %s: %s", self.name, err)
            return None

    # ------------------------------------------------------------- recordings

    def get_recording_days(
        self, track_id: int, start_date: datetime, end_date: datetime
    ) -> list[RecordingDay]:
        """Return the days with recordings of a track (101 is channel 1), the last first."""
        days: dict[str, RecordingDay] = {}
        while start_date < end_date:
            until = min(start_date + timedelta(days=1), end_date)
            for node in self._search(track_id, start_date, until, _DAYS_PAGE):
                moment = _moment(node.text("timeSpan/startTime"))
                if moment is not None:
                    day = moment.replace(hour=0, minute=0, second=0, microsecond=0)
                    days.setdefault(f"{day:%Y-%m-%d}", RecordingDay(day, has_recordings=True))
            start_date = until
        return sorted(days.values(), key=lambda day: day.date, reverse=True)

    def search_recordings(
        self, track_id: int, start_time: datetime, end_time: datetime, max_results: int = 100
    ) -> list[Recording]:
        """Return the recordings of a track (101 is channel 1), the last first.

        The times go as given and come back as written: on the clock the device records by.
        """
        found = [
            Recording(
                source_id=node.text("sourceID") or "",
                track_id=node.numeric("trackID", _DEFAULT_TRACK) or _DEFAULT_TRACK,
                start_time=start,
                end_time=end,
                content_type=node.text("mediaSegmentDescriptor/contentType") or "video",
                playback_uri=node.text("mediaSegmentDescriptor/playbackURI") or "",
            )
            for node in self._search(track_id, start_time, end_time, max_results)
            if (start := _moment(node.text("timeSpan/startTime"))) is not None
            and (end := _moment(node.text("timeSpan/endTime"))) is not None
        ]
        return sorted(found, key=lambda recording: recording.start_time, reverse=True)

    def _search(self, track: int, start: datetime, end: datetime, limit: int) -> list[XmlNode]:
        """Return the entries of one page of a search; none when the device cannot tell."""
        if self._hik is None:
            return []
        question = search_document(
            str(track), f"{start:%Y-%m-%dT%H:%M:%S}Z", f"{end:%Y-%m-%dT%H:%M:%S}Z", 0, limit
        )
        try:
            answer = run(self._hik.device.link.call("POST", SEARCH, body=question)).xml()
        except (HikvisionError, XmlError) as err:
            _LOGGER.warning("Unable to search the recordings of %s: %s", self.name, err)
            return []
        return list(answer.walk("searchMatchItem"))

    def _chunks(self, playback_uri: str, size: int) -> Generator[bytes]:
        """Yield a recording, as much at a time; the download ends with the iterator."""
        if self._hik is None:
            msg = f"{self.host} could not be read"
            raise Unreachable(msg)
        stream = _download(self._hik, playback_uri, size)
        try:
            while chunk := run(_next(stream)):
                yield chunk
        finally:
            run(stream.aclose())

    @overload
    def download_recording(
        self, playback_uri: str, output_stream: None = None, chunk_size: int = ...
    ) -> Iterator[bytes]: ...

    @overload
    def download_recording(
        self, playback_uri: str, output_stream: SupportsWrite, chunk_size: int = ...
    ) -> int: ...

    def download_recording(
        self, playback_uri: str, output_stream: SupportsWrite | None = None, chunk_size: int = _CHUNK
    ) -> Iterator[bytes] | int:
        """Write a recording to a file and return how many bytes it has, or yield it without a file.

        Raises a ``HikvisionError`` when the device gives none.
        """
        chunks = self._chunks(playback_uri, chunk_size)
        if output_stream is None:
            return chunks
        total = 0
        for chunk in chunks:
            output_stream.write(chunk)
            total += len(chunk)
        return total

    async def async_download_recording(
        self, playback_uri: str, output_stream: SupportsWrite | None = None, chunk_size: int = _CHUNK
    ) -> bytes | int:
        """Return a recording, or write it to a file and return its size; ``write`` may be a coroutine."""
        chunks = self._chunks(playback_uri, chunk_size)
        total, whole = 0, bytearray()
        try:
            while chunk := await asyncio.to_thread(next, chunks, b""):
                total += len(chunk)
                if output_stream is None:
                    whole += chunk
                elif inspect.isawaitable(written := output_stream.write(chunk)):
                    await written
        finally:
            await asyncio.to_thread(chunks.close)
        return bytes(whole) if output_stream is None else total

    # ------------------------------------------------------- motion detection

    @property
    def current_motion_detection_state(self) -> bool | None:
        """Whether the motion detection is on, as last read or set."""
        return self.motion_detection

    def get_motion_detection(self) -> bool | None:
        """Read whether the motion detection is on; None for a device that does not say."""
        self.motion_detection = None
        if self._hik is not None:
            try:
                state = run(self._hik.device.detections.read(Detection.MOTION))
            except HikvisionError as err:
                _LOGGER.error("Unable to read the motion detection of %s: %s", self.name, err)  # noqa: TRY400
            else:
                self.motion_detection = state.enabled if state is not None else None
        return self.motion_detection

    def enable_motion_detection(self) -> None:
        """Turn the motion detection on."""
        self._switch_motion(on=True)

    def disable_motion_detection(self) -> None:
        """Turn the motion detection off."""
        self._switch_motion(on=False)

    def _switch_motion(self, *, on: bool) -> None:
        if self._hik is None:
            return
        try:
            run(self._hik.device.detections.switch(Detection.MOTION, on=on))
        except HikvisionError as err:
            _LOGGER.error("Unable to set the motion detection of %s: %s", self.name, err)  # noqa: TRY400
        else:
            self.motion_detection = on

    # ----------------------------------------------------------------- events

    @property
    def current_event_states(self) -> dict[str, list[Attributes]] | None:
        """How each event stands, by its name; None when the device could not be read."""
        return self.event_states

    def get_event_triggers(
        self, notification_methods: Iterable[str] | None = None
    ) -> dict[str, list[int]] | None:
        """Return the channels of each event the device notifies by one of these methods.

        By ``center`` (the alert stream) or ``HTTP`` unless told others. None when it does not tell.
        """
        if self._hik is None:
            return None
        link = self._hik.device.link
        try:
            document = cast("XmlNode", run(link.read_xml(EVENT_TRIGGERS)))
        except HikvisionError as err:
            broken = isinstance(err, DeviceRejected) and err.status >= HTTPStatus.INTERNAL_SERVER_ERROR
            if broken and self._hik.events is not None and self._hik.events.sources:
                # The library found them in what the device says it can notify
                self.device_type = self.device_type or CAM_DEVICE
                return _by_type(self._hik.events.sources, {})
            _LOGGER.error("Unable to read the events of %s: %s", self.name, err)  # noqa: TRY400  # said, not a bug
            return None
        triggers = parse_triggers(document, numbered=link.cgi)
        wanted = {method.lower() for method in notification_methods or ("center", "http")}
        names = {node.value.lower(): node.value for node in document.walk("eventType") if node.value}
        self.device_type = (
            NVR_DEVICE if any(trigger.source.channel > 1 for trigger in triggers) else CAM_DEVICE
        )
        return _by_type((trigger.source for trigger in triggers if trigger.methods & wanted), names)

    def get_event_triggers_from_capabilities(self) -> dict[str, list[int]] | None:
        """Return the events a device says it can notify, all of channel 1; None when it does not tell."""
        if self._hik is None:
            return None
        try:
            document = run(self._hik.device.link.read_xml(TRIGGERS_CAPABILITIES, optional=True))
        except HikvisionError as err:
            _LOGGER.debug("Unable to read the events %s can notify: %s", self.name, err)
            return None
        names = [node.name for node in document.children()] if document is not None else []
        keys = [
            name.removesuffix(TRIGGERS_CAP_SUFFIX).lower()
            for name in names
            if name.endswith(TRIGGERS_CAP_SUFFIX)
        ]
        events = [TRIGGERS_CAP_EVENTS.get(key, key) for key in keys]
        found = {event: [1] for event in events if event.lower() in SENSOR_MAP}
        if not found:
            return None
        self.device_type = self.device_type or CAM_DEVICE
        return found

    def element_query(self, element: str, context: str | None = None) -> str:
        """Return the path of an element in any namespace, for ElementTree."""
        _ = context
        return f"{{*}}{element}"

    def element_text(self, tree: Element, element: str, context: str | None = None) -> str | None:
        """Return the text of an element; None when it has none, or is not there."""
        return (tree.findtext(self.element_query(element, context)) or "").strip() or None

    def inject_events(self, events: Mapping[str, Iterable[int]]) -> None:
        """Follow more events, by the names of ``SENSOR_MAP`` and their channels."""
        states = self.event_states if self.event_states is not None else {}
        for name, channels in events.items():
            entries = states.setdefault(name, [])
            for channel in channels:
                if all(entry[1] != channel for entry in entries):
                    entries.append([False, channel, 0, datetime.now(), None])  # noqa: DTZ005  # as pyHik's

    def fetch_attributes(self, event: str, channel: int) -> Attributes | None:
        """Return how an event of a channel stands; None for one not followed."""
        entries = (self.event_states or {}).get(event, [])
        return next((entry for entry in entries if entry[1] == int(channel)), None)

    def update_attributes(self, event: str, channel: int, attr: Attributes) -> None:
        """Set how an event of a channel stands; nothing for one not followed."""
        entries = (self.event_states or {}).get(event, [])
        entries[:] = [attr if entry[1] == int(channel) else entry for entry in entries]

    def publish_changes(self, etype: str, echid: int) -> None:
        """Call who follows an event of a channel."""
        changed = f"{self.cam_id}.{etype}.{echid}"
        for callback, sensor in list(self._callbacks):
            if sensor == changed:
                _call(callback, sensor)

    def add_update_callback(self, callback: Callable[[str], object], sensor: str) -> None:
        """Call ``callback`` when an event changes: ``sensor`` is ``<id>.<name>.<channel>``.

        It is called, in a thread of its own, with ``sensor``; also when the alert stream opens or drops.
        """
        self._callbacks.append((callback, sensor))

    def remove_update_callback(self, callback: Callable[[str], object], sensor: str) -> None:
        """Stop calling ``callback``; nothing when it was not added."""
        if (callback, sensor) in self._callbacks:
            self._callbacks.remove((callback, sensor))

    # ----------------------------------------------------------- alert stream

    @property
    def stream_connected(self) -> bool:
        """Whether the alert stream is open."""
        return self._stream_connected

    @property
    def stream_auth_failed(self) -> bool:
        """Whether the device refuses the account for the alert stream."""
        events = self._hik.events if self._hik is not None else None
        return events is not None and isinstance(events.fault, BadCredentials | LockedOut)

    def start_stream(self) -> None:
        """Follow the events of the device, until :meth:`disconnect`."""
        if self._connection is None or self._hik is None or self._hik.events is None:
            return
        self._teller = threading.Thread(target=self._tell, name="aiohikvision-shim-events", daemon=True)
        self._teller.start()
        self._unsubscribe = self._hik.events.subscribe(self._on_change)
        self._watching = self._connection.start(_watch(self._hik, self.usr, self.pwd))

    def disconnect(self) -> None:
        """Stop following the events; nothing when they were not followed."""
        if self._watching is None or self._unsubscribe is None or self._teller is None:
            return
        Connection.end(self._watching)
        self._unsubscribe()
        self._changes.put(None)
        if self._teller is not threading.current_thread():
            self._teller.join()
        self._watching = self._unsubscribe = self._teller = None

    def _tell(self) -> None:
        """Say the changes one after the other, until :meth:`disconnect`.

        In a thread of its own: a callback may ask the device for something, and wait.
        """
        while (change := self._changes.get()) is not None:
            change()

    def _on_change(self) -> None:
        """Find what changed, in the event loop: the stream, or events that turned on or off."""
        events = self._hik.events if self._hik is not None else None
        if events is None:  # pragma: no cover  # only subscribed to what is there
            return
        if events.connected != self._stream_connected:
            self._changes.put(partial(self._set_stream_connected, connected=events.connected))
        for name, entries in list((self.event_states or {}).items()):
            for channel in [entry[1] for entry in entries]:
                states = [events.state(EventSource(kind, channel)) for kind in _TYPES.get(name, ())]
                active = any(state.active for state in states)
                if active is ((name, channel) in self._active):
                    continue
                self._active ^= {(name, channel)}
                last = max(states, key=lambda state: state.changed or datetime.min.replace(tzinfo=UTC))
                at = cast("datetime", last.changed).astimezone().replace(tzinfo=None)
                self._changes.put(
                    partial(self._publish, name, [active, channel, last.count, at, last.target])
                )

    def _set_stream_connected(self, *, connected: bool) -> None:
        if connected is self._stream_connected:
            return
        self._stream_connected = connected
        for callback, sensor in list(self._callbacks):
            _call(callback, sensor)

    def _publish(self, name: str, attributes: Attributes) -> None:
        """Keep how an event stands now, and call who follows it.

        In a list of its own, as pyHik does: a callback may keep the one it read, to look at it later.
        """
        self.update_attributes(name, attributes[1], attributes)
        self.publish_changes(name, attributes[1])


def _call(callback: Callable[[str], object], sensor: str) -> None:
    """Call who follows an event; what it raises does not stop the others."""
    try:
        callback(sensor)
    except Exception:
        _LOGGER.exception("The callback of %s failed", sensor)


async def _watch(hik: Hikvision, username: str, password: str) -> None:
    """Keep the alert stream open, asking again now and then once the device refused the account."""
    events = hik.events
    while events is not None:  # pragma: no branch  # only called with events
        await events.run()
        if not isinstance(events.fault, BadCredentials | LockedOut):
            return  # the device has no alert stream
        await asyncio.sleep(STREAM_AUTH_RETRY_INTERVAL)
        hik.device.link.replace_credentials(username, password)


def inject_events_into_camera(camera: HikCamera, events: Mapping[str, Iterable[int]]) -> None:
    """Have a camera follow more events, as :meth:`HikCamera.inject_events`."""
    camera.inject_events(events)


def get_video_channels(  # as pyHik takes them
    host: str,
    port: int | None,
    username: str,
    password: str,
    ssl: bool = False,  # noqa: FBT001, FBT002
    verify_ssl: bool | str | None = None,  # noqa: FBT001
) -> list[VideoChannel]:
    """Return the video channels of a device; none when it cannot be read.

    A certificate is checked over HTTPS unless ``verify_ssl`` is False.
    """
    host, port, _ = address_of(host, port)
    verify = ssl if verify_ssl is None else verify_ssl
    try:
        connection = Connection(host, username, password, port=port, https=ssl, verify=verify)
        return run(_read_channels(connection.hik))
    except HikvisionError as err:
        _LOGGER.warning("Unable to read the video channels of %s: %s", host, err)
        return []


async def _read_channels(hik: Hikvision) -> list[VideoChannel]:
    """Read the channels of the device's own inputs, else those of a recorder's, else those that stream."""
    for path, element in _CHANNEL_LISTS:
        document = await hik.device.link.read_xml(path, optional=True)
        if document is None:
            continue
        found = [
            VideoChannel(
                number,
                node.text("name") or node.text("channelName") or f"Channel {number}",
                node.flag("enabled") is not False and node.flag("online") is not False,
            )
            for node in document.walk(element)
            if (number := node.numeric("id")) is not None
        ]
        if found:
            return found
    return [
        VideoChannel(camera.channel, camera.name or f"Channel {camera.channel}")
        for camera in hik.cameras
        if camera.streams
    ]
