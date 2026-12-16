"""A stand-in for ``pyhik.hikvision``: ``HikCamera`` and ``get_video_channels``, on aiohikvision.

The id, the names of the events and the keys of the callbacks are pyHik's, so that what an application
keeps (the unique ids of Home Assistant) stays. Differs:

- an event is said once when it turns on and once when it turns off: the count and the time of its
  attributes are those of that moment, not of each post of the device;
- a camera of before ISAPI has its motion on channel 1, where its alert stream says it: pyHik takes the
  number of the trigger for the channel.
"""

from __future__ import annotations

import asyncio
import logging
import queue
import re
import threading
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import partial
from http import HTTPStatus
from typing import TYPE_CHECKING, Any, Final, NoReturn, cast
from urllib.parse import quote

from aiohikvision.errors import HikvisionError
from aiohikvision.isapi.wire.faults import BadCredentials, DeviceRejected, LockedOut
from aiohikvision.models.detections import Detection
from aiohikvision.models.events import EventSource
from aiohikvision.parsers.events import EVENT_TRIGGERS, parse_triggers
from aiohikvision.parsers.identity import DEVICE_INFO
from aiohikvision.shim._background import Connection, address_of, run
from aiohikvision.shim._missing import refuse
from aiohikvision.shim.pyhik.constants import (
    CAM_DEVICE,
    DEFAULT_PORT,
    DEFAULT_RTSP_PORT,
    NVR_DEVICE,
    SENSOR_MAP,
    VALID_NOTIFICATION_METHODS,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping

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

_INSTEAD: Final = {
    "get_video_encryption": "await hik.video_encryption()",
    "get_recording_days": "await hik.camera.recorded_days(year, month)",
    "search_recordings": "await hik.camera.recordings(start, end)",
    "download_recording": "hik.camera.download(recording)",
}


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


def _by_type(sources: Iterable[EventSource], names: Mapping[str, str]) -> dict[str, list[int]]:
    """Return the channels of each type of event, named as the device writes it."""
    events: dict[str, list[int]] = {}
    for source in dict.fromkeys(sources):
        events.setdefault(names.get(source.type, source.type), []).append(source.channel)
    return events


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
        try:
            self._connection = Connection(
                self.host, self.usr, self.pwd, port=port, https=https, verify=verify_ssl
            )
            info = run(self._connection.hik.device.link.read_xml(DEVICE_INFO))
        except HikvisionError as err:
            _LOGGER.error("Unable to read the device at %s: %s", self.host, err)  # noqa: TRY400  # said, not a bug
            self.auth_failed = isinstance(err, BadCredentials | LockedOut)
            self.name = self.cam_id = self.event_states = None
            return
        self._read(cast("XmlNode", info))  # read_xml() raises rather than give none

    if not TYPE_CHECKING:  # pragma: no branch

        def __getattr__(self, name: str) -> NoReturn:
            """Say what does, in aiohikvision, what this stand-in leaves out."""
            refuse("HikCamera", name, _INSTEAD)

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
        entries = (self.event_states or {}).get(name, [])
        entries[:] = [attributes if entry[1] == attributes[1] else entry for entry in entries]
        changed = f"{self.cam_id}.{name}.{attributes[1]}"
        for callback, sensor in list(self._callbacks):
            if sensor == changed:
                _call(callback, sensor)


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
