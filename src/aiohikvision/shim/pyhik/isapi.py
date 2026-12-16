# Copyright (c) John Mihalic 2016, MIT License
"""A stand-in for ``pyhik.isapi``: ``ISAPIClient``, on aiohikvision.

The names, the answers and the errors are those of pyHik (MIT, John Mihalic). Differs:

- an account the device refuses is not sent again by the same client, which goes on raising
  ``ISAPIAuthError``: the device would lock it. One that worked before has a second try, 20 seconds
  later, and raises ``ISAPIConnectionError`` meanwhile;
- a redirection is not followed: the password would go to another address;
- :meth:`ISAPIClient.request` and :meth:`ISAPIClient.custom_request` need ``xmltodict``, which comes
  with the extra ``shim``: their answers are its dictionaries.
"""

from __future__ import annotations

import importlib
import logging
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from enum import Enum
from http import HTTPStatus
from typing import TYPE_CHECKING, Any, Final, Self
from urllib.parse import quote
from xml.etree.ElementTree import ParseError

from multidict import CIMultiDict

from aiohikvision.errors import HikvisionError, MissingExtra
from aiohikvision.isapi.wire.xmlview import RawDocument
from aiohikvision.shim._background import address_of, run
from aiohikvision.shim.pyhik._raw import RawLink
from aiohikvision.shim.pyhik.constants import DEFAULT_RTSP_PORT
from aiohikvision.shim.pyhik.image import (
    ImageChannelInfo,
    ImageSetting,
    ImageWriteResult,
    apply_enable_and_mode,
    apply_image_changes,
    conflict_resolution,
    document,
    is_true,
    parse_image_capabilities,
    parse_image_channels,
    parse_image_values,
    parse_response_status,
)

if TYPE_CHECKING:
    from collections.abc import Callable
    from types import TracebackType

    from aiohikvision.isapi.wire.xmlview import XmlNode

_LOGGER = logging.getLogger(__name__)

ENDPOINT_DEVICE_INFO: Final = "/ISAPI/System/deviceInfo"
ENDPOINT_CAPABILITIES: Final = "/ISAPI/System/capabilities"
ENDPOINT_STORAGE: Final = "/ISAPI/ContentMgmt/Storage"
ENDPOINT_STREAMING_CHANNELS: Final = "/ISAPI/Streaming/channels"
ENDPOINT_INPUT_PROXY_CHANNELS: Final = "/ISAPI/ContentMgmt/InputProxy/channels"
ENDPOINT_IO_INPUTS: Final = "/ISAPI/System/IO/inputs"
ENDPOINT_IO_OUTPUTS: Final = "/ISAPI/System/IO/outputs"
ENDPOINT_EVENT_NOTIFICATION: Final = "/ISAPI/Event/notification/httpHosts"
ENDPOINT_HOLIDAYS: Final = "/ISAPI/System/Holidays"
ENDPOINT_IO_STATUS: Final = "/ISAPI/System/IO/status"
ENDPOINT_IO_PROXY_INPUTS: Final = "/ISAPI/ContentMgmt/IOProxy/inputs"
ENDPOINT_IO_PROXY_OUTPUTS: Final = "/ISAPI/ContentMgmt/IOProxy/outputs"
ENDPOINT_IO_PROXY_STATUS: Final = "/ISAPI/ContentMgmt/IOProxy/status"
ENDPOINT_REBOOT: Final = "/ISAPI/System/reboot"
ENDPOINT_EVENT_TRIGGERS: Final = "/ISAPI/Event/triggers"
ENDPOINT_SMART_CAPABILITIES: Final = "/ISAPI/Smart/capabilities"
ENDPOINT_IMAGE_CHANNEL: Final = "/ISAPI/Image/channels/{channel}"
ENDPOINT_IMAGE_CHANNELS: Final = "/ISAPI/Image/channels"
ENDPOINT_IMAGE_PROXY_CHANNEL: Final = "/ISAPI/ContentMgmt/ImageProxy/channels/{channel}"
ENDPOINT_IMAGE_PROXY_CHANNELS: Final = "/ISAPI/ContentMgmt/ImageProxy/channels"

EVENT_ENDPOINTS: Final = {
    "motionDetection": "/ISAPI/System/Video/inputs/channels/{channel}/motionDetection",
    "lineDetection": "/ISAPI/Smart/LineDetection/{channel}",
    "fieldDetection": "/ISAPI/Smart/FieldDetection/{channel}",
    "regionEntrance": "/ISAPI/Smart/RegionEntrance/{channel}",
    "regionExiting": "/ISAPI/Smart/RegionExiting/{channel}",
    "tamperDetection": "/ISAPI/System/Video/inputs/channels/{channel}/tamperDetection",
    "sceneChangeDetection": "/ISAPI/Smart/SceneChangeDetection/{channel}",
    "videoLoss": "/ISAPI/System/Video/inputs/channels/{channel}/videoLoss",
    "PIR": "/ISAPI/WLAlarm/PIR",
    "faceDetection": "/ISAPI/Smart/FaceDetect/{channel}",
}
"""Where each detection is, spelled as pyHik asks for it."""
DETECTIONS: Final = tuple(name for name in EVENT_ENDPOINTS if name not in {"PIR", "faceDetection"})
"""The detections of a video channel that can be turned on and off."""

REQUEST_TIMEOUT: Final = 20
"""Seconds an answer may take."""
IMAGE_CONFLICT_RETRIES: Final = 2
"""How many times a change is tried again once what is in its way is off."""

_NOT_SUPPORTED: Final = "notSupport"
_NOT_SUPPORTED_SUB_STATUSES: Final = frozenset({_NOT_SUPPORTED, "invalidOperation"})
"""What a device answers of what it does not have, also with a 403."""
_BYTES_OF_A_MEGABYTE: Final = 1024 * 1024
_PORTS_OF_A_CHANNEL: Final = 100
"""The port of a recorder's camera is its channel times this, plus its own number; a stream's id too."""
_STREAMS_OF_A_CAMERA: Final = (1, 2)
"""The main and the sub stream of a recorder's camera."""


class HTTPMethod(Enum):
    """The methods of :meth:`ISAPIClient.request`."""

    GET = "GET"
    PUT = "PUT"
    POST = "POST"
    DELETE = "DELETE"


class ISAPIError(Exception):
    """A request that failed, with the HTTP status and the device's ``subStatusCode`` when there are."""

    def __init__(
        self, message: str = "", status_code: int | None = None, sub_status: str | None = None
    ) -> None:
        """Keep what the device answered."""
        super().__init__(message)
        self.status_code = status_code
        self.sub_status = sub_status or None
        self.also_changed: dict[str, str] = {}
        """The image settings switched off to make room before the failure, with their new value."""


class ISAPIConnectionError(ISAPIError):
    """No answer."""


class ISAPIAuthError(ISAPIError):
    """The device refuses the account, or what it asks for."""


class ISAPINotFoundError(ISAPIError):
    """The device has no such resource."""


class ISAPINotSupportedError(ISAPINotFoundError):
    """The device says it does not do this."""


@dataclass
class StorageDevice:
    """A disk, or a network one; the sizes are in bytes."""

    id: str
    name: str
    status: str
    type: str
    capacity: int | None = None
    free_space: int | None = None
    ip_address: str | None = None


@dataclass
class AlarmServerInfo:
    """Where the device posts its events."""

    protocol: str = ""
    address: str = ""
    port: int = 0
    path: str = ""


@dataclass
class StreamInfo:
    """A stream of a channel: 1 is the main one, 2 the sub stream."""

    id: str
    channel_id: int
    type_id: int
    name: str
    enabled: bool


@dataclass
class CameraInfo:
    """A channel, with its streams."""

    id: int
    name: str
    model: str | None = None
    serial_number: str | None = None
    input_port: int | None = None
    streams: list[StreamInfo] = field(default_factory=list)


@dataclass
class OutputPort:
    """An alarm output; of a recorder's camera, its channel and its own number too."""

    id: str
    name: str
    channel: int | None = None
    channel_port: int | None = None


@dataclass
class InputPort:
    """An alarm input, and whether it raises alarms when the list says."""

    id: str
    name: str
    enabled: bool | None = None
    channel: int | None = None
    channel_port: int | None = None


@dataclass
class IOPortState:
    """Whether an ``input`` or an ``output`` is active now."""

    id: str
    type: str
    active: bool
    channel: int | None = None
    channel_port: int | None = None


@dataclass
class Holiday:
    """Dates the schedules treat as a holiday while it is on; ``start`` and ``end`` of one by date."""

    id: str
    name: str
    enabled: bool
    mode: str
    start: str | None = None
    end: str | None = None


@dataclass
class EventState:
    """Whether a detection of a channel is on."""

    id: str
    channel: int
    type: str
    enabled: bool


@dataclass
class DeviceCapabilities:
    """What a device has, found by asking for it."""

    support_holiday_mode: bool = False
    support_alarm_server: bool = False
    support_io_outputs: bool = False
    support_io_inputs: bool = False
    support_storage: bool = False
    num_io_outputs: int = 0
    num_io_inputs: int = 0


@dataclass
class RawResponse:
    """An answer as it came, an error as any other."""

    status_code: int
    content: bytes
    headers: Mapping[str, str] = field(default_factory=CIMultiDict)

    @property
    def ok(self) -> bool:
        """Whether the status is a success."""
        return HTTPStatus.OK <= self.status_code < HTTPStatus.MULTIPLE_CHOICES

    @property
    def text(self) -> str:
        """The body as UTF-8, what is not replaced."""
        return self.content.decode("utf-8", errors="replace")


def split_proxy_port_id(port_id: str) -> tuple[int, int]:
    """Return the channel and the own number of a port of a recorder's camera: 203 is (2, 3)."""
    channel, port = divmod(int(port_id), _PORTS_OF_A_CHANNEL)
    if channel < 1 or port < 1:
        msg = f"Not the ID of a port of an NVR's camera: {port_id}"
        raise ValueError(msg)
    return channel, port


def _camera_port(port_id: str, *, proxy: bool) -> tuple[int, int] | tuple[None, None]:
    """Return the channel and the number of a port; none of the device's own, nor of an odd id."""
    try:
        return split_proxy_port_id(port_id) if proxy else (None, None)
    except ValueError:
        return None, None


def _response_status(content: bytes) -> XmlNode | None:
    """Return the ``ResponseStatus`` of a body; None when it is something else."""
    try:
        root = document(content)
    except ParseError:
        return None
    return root if root.name.lower() == "responsestatus" else None


def parse_sub_status(content: str | bytes) -> str:
    """Return the ``subStatusCode`` of a ``ResponseStatus``; empty for anything else."""
    body = _response_status(content.encode() if isinstance(content, str) else content)
    return (body.text("subStatusCode") if body is not None else None) or ""


def _word(*, on: bool) -> str:
    return "true" if on else "false"


def _with_holiday(xml: str, chosen: Callable[[int, XmlNode], bool], *, on: bool) -> str | None:
    """Return the list with the chosen holidays on or off; None when none is, or one has no switch."""
    edited, switches, found = RawDocument(xml), 0, False
    for number, holiday in enumerate(document(xml).all("holiday")):
        switch = holiday.first("enabled")
        if chosen(number, holiday):
            if switch is None:
                return None
            found = True
            if is_true(switch) is not on:
                edited.set("holiday/enabled", _word(on=on), switches)
        switches += switch is not None
    return edited.text if found else None


def _one_section(changes: Mapping[str, str]) -> tuple[str, dict[str, str]] | None:
    """Return the section the changes are all in, and their paths in it; None when there is no one."""
    parts = [(*path.partition("/")[::2], value) for path, value in changes.items()]
    sections = {section for section, _, _ in parts}
    if len(sections) != 1 or not all(section and inner for section, inner, _ in parts):
        return None
    return sections.pop(), {inner: value for _, inner, value in parts}


def _changed(xml: str, changes: dict[str, str]) -> str | None:
    """Return an image document with the changes it has a place for; None when it has for none."""
    edited, missing = apply_image_changes(xml, changes)
    for path in missing:
        _LOGGER.debug("No image setting %s", path)
    return edited if len(missing) < len(changes) else None


class ISAPIClient:
    """A device asked one thing at a time; nothing is sent before the first question."""

    def __init__(  # as pyHik takes them
        self,
        host: str,
        port: int = 80,
        username: str = "",
        password: str = "",
        ssl: bool = False,  # noqa: FBT001, FBT002
        verify_ssl: bool = True,  # noqa: FBT001, FBT002
        rtsp_port: int = DEFAULT_RTSP_PORT,
    ) -> None:
        """Keep where the device is; ``host`` may be an address with its port."""
        self.host, found, _ = address_of(host, port)
        self.port = found or port
        self.username = username
        self.password = password
        self.ssl = ssl
        self.verify_ssl = verify_ssl
        self.rtsp_port = rtsp_port
        self.base_url = f"{'https' if ssl else 'http'}://{self.host}:{self.port}"
        self._link: RawLink | None = None
        self._device_info: dict[str, Any] = {}
        self._capabilities: DeviceCapabilities | None = None

    def close(self) -> None:
        """Close the session; another question opens one again."""
        if self._link is not None:
            run(self._link.close())
            self._link = None

    def __enter__(self) -> Self:
        """Use it in a ``with`` statement."""
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        """Close the session."""
        self.close()

    # ---------------------------------------------------------------- requests

    def request_raw(
        self,
        method: str,
        endpoint: str,
        body: str | bytes | None = None,
        params: Mapping[str, object] | None = None,
    ) -> RawResponse:
        """Send a request as it is, and return its answer as it came, whatever its status.

        Raises ``ISAPIConnectionError`` when there is none.
        """
        verb = HTTPMethod(method.upper()).value
        if self._link is None:
            self._link = RawLink(
                self.host,
                self.port,
                self.username,
                self.password,
                https=self.ssl,
                verify=self.verify_ssl,
                timeout=REQUEST_TIMEOUT,
            )
        try:
            answer = self._link.ask(verb, endpoint, body.encode() if isinstance(body, str) else body, params)
        except HikvisionError as err:
            msg = f"Cannot connect to {self.host}: {err}"
            raise ISAPIConnectionError(msg) from err
        return RawResponse(answer.status, answer.body, answer.headers)

    def request(
        self,
        method: HTTPMethod,
        endpoint: str,
        data: Mapping[str, Any] | None = None,
        params: Mapping[str, object] | None = None,
    ) -> dict[str, Any] | bytes:
        """Send a request, its body from a dictionary; return the answer as one, or a picture's bytes."""
        response = self._asked(
            method,
            endpoint,
            _xmltodict().unparse(data) if data else None,
            params if method is HTTPMethod.GET else None,
        )
        kind = response.headers.get("Content-Type", "")
        if "image" in kind or "octet-stream" in kind:
            return response.content
        return _dictionary(response.text)

    def _asked(
        self,
        method: HTTPMethod,
        endpoint: str,
        body: str | None = None,
        params: Mapping[str, object] | None = None,
    ) -> RawResponse:
        """Send a request; an error status raises, by its number alone."""
        response = self.request_raw(method.value, endpoint, body, params)
        status = response.status_code
        if status == HTTPStatus.UNAUTHORIZED:
            msg = "Invalid credentials"
            raise ISAPIAuthError(msg, status)
        if status == HTTPStatus.FORBIDDEN:
            msg = "Insufficient permissions"
            raise ISAPIAuthError(msg, status)
        if status == HTTPStatus.NOT_FOUND:
            msg = f"Endpoint not found: {endpoint}"
            raise ISAPINotFoundError(msg, status)
        if status >= HTTPStatus.BAD_REQUEST:
            msg = f"Request failed with status {status}"
            raise ISAPIError(msg, status)
        return response

    def _listed(self, endpoint: str, *paths: str) -> list[XmlNode]:
        """Return the entries of the lists of a document; none when the answer is not XML."""
        content = self._asked(HTTPMethod.GET, endpoint).content
        try:
            root = document(content)
        except ParseError:
            return []
        return [node for path in paths for node in root.all(path)]

    def custom_request(self, method: str, endpoint: str, data: str | None = None) -> dict[str, Any]:
        """Send a request, its body XML as text; return the answer as a dictionary."""
        result = self.request(HTTPMethod(method.upper()), endpoint, data=_dictionary(data) if data else None)
        return {"raw_bytes": True, "length": len(result)} if isinstance(result, bytes) else result

    def _read(self, endpoint: str, *, absent: frozenset[str]) -> str:
        """Return a document as text; ``absent`` are the reasons of a device that does not have it."""
        response = self.request_raw("GET", endpoint)
        _refuse_unauthorized(response)
        if not response.ok:
            status, sub_status = response.status_code, parse_sub_status(response.content)
            gone = status in {HTTPStatus.NOT_FOUND, HTTPStatus.NOT_IMPLEMENTED}
            if gone or sub_status in absent:
                msg = f"Not supported by the device: {endpoint}"
                raise ISAPINotSupportedError(msg, status, sub_status)
            if status == HTTPStatus.FORBIDDEN:
                msg = "Insufficient permissions"
                raise ISAPIAuthError(msg, status, sub_status)
            msg = f"Request failed with status {status}"
            raise ISAPIError(msg, status, sub_status)
        try:
            return response.content.decode()
        except UnicodeDecodeError as err:
            msg = f"Invalid XML from {endpoint}: {err}"
            raise ISAPIError(msg) from err

    def _read_root(self, endpoint: str) -> XmlNode:
        return _parsed(endpoint, document, self._read(endpoint, absent=_NOT_SUPPORTED_SUB_STATUSES))

    def _write(self, endpoint: str, xml: str) -> ImageWriteResult:
        """Write a document: a success is one unless its body says otherwise."""
        response = self.request_raw("PUT", endpoint, xml)
        _refuse_unauthorized(response)
        status, sub_status = response.status_code, parse_sub_status(response.content)
        if response.ok:
            if _response_status(response.content) is None:
                return ImageWriteResult(success=True, status_code=status, sub_status="ok")
            return replace(parse_response_status(response.content, HTTPStatus.OK), status_code=status)
        if status == HTTPStatus.FORBIDDEN and sub_status not in _NOT_SUPPORTED_SUB_STATUSES:
            msg = "Insufficient permissions"
            raise ISAPIAuthError(msg, status, sub_status)
        return parse_response_status(response.content, status)

    def _write_edited(self, endpoint: str, original: str, edited: str | None) -> ImageWriteResult:
        """Write what an edit made of a document: nothing when it found no place, or changed nothing."""
        if edited is None:
            return ImageWriteResult(success=False, status_code=0, sub_status="pathNotFound")
        if edited == original:
            return ImageWriteResult(success=True, status_code=int(HTTPStatus.OK), sub_status="ok")
        return self._write(endpoint, edited)

    def _read_switch(self, endpoint: str) -> bool:
        switch = self._read_root(endpoint).first("enabled")
        if switch is None:
            msg = f"No enabled in {endpoint}"
            raise ISAPIError(msg)
        return is_true(switch)

    def _write_switch(self, endpoint: str, *, on: bool) -> ImageWriteResult:
        """Turn the switch of a document on or off, the rest as it was."""
        original = self._read(endpoint, absent=_NOT_SUPPORTED_SUB_STATUSES)
        switch = _parsed(endpoint, document, original).first("enabled")
        if switch is None:
            return self._write_edited(endpoint, original, None)
        edited = RawDocument(original)
        if is_true(switch) is not on:
            edited.set("enabled", _word(on=on))
        return self._write_edited(endpoint, original, edited.text)

    # -------------------------------------------------------------- the device

    def get_device_info(self) -> dict[str, Any]:
        """Return what the device says of itself, kept once read; empty for an answer that is not it."""
        if not self._device_info:
            response = self.request(HTTPMethod.GET, ENDPOINT_DEVICE_INFO)
            info = response.get("DeviceInfo") if isinstance(response, dict) else None
            if not isinstance(info, dict):
                return {}
            self._device_info = info
        return self._device_info

    def get_device_serial(self) -> str:
        """Return the serial number."""
        return self._said("serialNumber")

    def get_device_name(self) -> str:
        """Return the name."""
        return self._said("deviceName")

    def get_device_model(self) -> str:
        """Return the model."""
        return self._said("model")

    def get_device_type(self) -> str:
        """Return the type: ``IPCamera``, ``NVR``, ``DVR``."""
        return self._said("deviceType", "Camera")

    def get_firmware_version(self) -> str:
        """Return the version of the firmware."""
        return self._said("firmwareVersion")

    def _said(self, name: str, default: str = "") -> str:
        said: str = self.get_device_info().get(name, default)
        return said

    def get_capabilities(self) -> DeviceCapabilities:
        """Return what the device has, kept once read."""
        if self._capabilities is None:
            outputs = self._count(ENDPOINT_IO_OUTPUTS, "IOOutputPort")
            inputs = self._count(ENDPOINT_IO_INPUTS, "IOInputPort")
            self._capabilities = DeviceCapabilities(
                support_holiday_mode=self._count(ENDPOINT_HOLIDAYS) is not None,
                support_alarm_server=self._count(ENDPOINT_EVENT_NOTIFICATION) is not None,
                support_io_outputs=bool(outputs),
                support_io_inputs=bool(inputs),
                support_storage=self._count(ENDPOINT_STORAGE) is not None,
                num_io_outputs=outputs or 0,
                num_io_inputs=inputs or 0,
            )
        return self._capabilities

    def _count(self, endpoint: str, *names: str) -> int | None:
        """Return how many entries a list has; None for a device without it."""
        try:
            return len(self._listed(endpoint, *names))
        except ISAPIError:
            return None

    def reboot(self) -> None:
        """Restart the device."""
        self._asked(HTTPMethod.PUT, ENDPOINT_REBOOT)

    def get_storage_devices(self) -> list[StorageDevice]:
        """Return the disks, then the network ones; none for a device without storage."""
        try:
            disks = self._listed(ENDPOINT_STORAGE, "hddList/hdd", "nasList/nas")
        except ISAPINotFoundError:
            return []
        return [
            StorageDevice(
                id=node.text("id") or "",
                name=node.text(f"{node.name}Name") or f"{node.name.upper()} {node.text('id') or ''}",
                status=node.text("status") or "unknown",
                type=node.name.upper(),
                capacity=_size(node.text("capacity")),
                free_space=_size(node.text("freeSpace")),
                ip_address=node.text("ipAddress") if node.name == "nas" else None,
            )
            for node in disks
        ]

    def get_alarm_server_info(self) -> AlarmServerInfo:
        """Return the first address the device posts its events to."""
        try:
            hosts = self._listed(ENDPOINT_EVENT_NOTIFICATION, "HttpHostNotification")
        except ISAPINotFoundError:
            hosts = []
        if not hosts:
            return AlarmServerInfo()
        host = hosts[0]
        return AlarmServerInfo(
            protocol=host.text("protocolType") or "",
            address=host.text("ipAddress") or host.text("hostName") or "",
            port=host.numeric("portNo") or 0,
            path=host.text("url") or "",
        )

    # ------------------------------------------------------- channels and video

    def get_streaming_channels(self) -> list[StreamInfo]:
        """Return the streams; of a recorder that does not list them, the two of each camera."""
        try:
            streams = [
                StreamInfo(
                    id=written,
                    channel_id=int(written) // _PORTS_OF_A_CHANNEL,
                    type_id=int(written) % _PORTS_OF_A_CHANNEL,
                    name=node.text("channelName") or f"Channel {int(written) // _PORTS_OF_A_CHANNEL}",
                    enabled=(node.text("enabled") or "true").lower() == "true",
                )
                for node in self._listed(ENDPOINT_STREAMING_CHANNELS, "StreamingChannel")
                if (written := node.text("id") or "").isdecimal()
            ]
        except ISAPIError:
            streams = []
        if streams:
            return streams
        try:
            cameras = self._listed(ENDPOINT_INPUT_PROXY_CHANNELS, "InputProxyChannel")
        except ISAPIError:
            return []
        return [
            StreamInfo(f"{channel}{stream:02}", channel, stream, name, enabled=True)
            for node in cameras
            if (channel := node.numeric("id")) is not None
            for name in [node.text("name") or f"Channel {channel}"]
            for stream in _STREAMS_OF_A_CAMERA
        ]

    def get_cameras(self) -> list[CameraInfo]:
        """Return the channels, each with its streams."""
        cameras: dict[int, CameraInfo] = {}
        for stream in self.get_streaming_channels():
            camera = cameras.setdefault(stream.channel_id, CameraInfo(stream.channel_id, stream.name))
            camera.streams.append(stream)
        return list(cameras.values())

    def get_snapshot(
        self, channel: int = 1, stream_type: int = 1, width: int | None = None, height: int | None = None
    ) -> bytes:
        """Return a picture of a channel."""
        stream = channel * _PORTS_OF_A_CHANNEL + stream_type
        size = {name: value for name, value in (("width", width), ("height", height)) if value}
        picture = self.request(
            HTTPMethod.GET, f"{ENDPOINT_STREAMING_CHANNELS}/{stream}/picture", params=size or None
        )
        if isinstance(picture, bytes):
            return picture
        msg = "Failed to get snapshot"
        raise ISAPIError(msg)

    def get_rtsp_url(
        self,
        channel: int = 1,
        stream_type: int = 1,
        include_credentials: bool = True,  # noqa: FBT001, FBT002  # as pyHik takes it
    ) -> str:
        """Return the RTSP address of a stream, with the account in it unless told not to."""
        account = ""
        if include_credentials:
            account = f"{quote(self.username, safe='')}:{quote(self.password, safe='')}@"
        stream = channel * _PORTS_OF_A_CHANNEL + stream_type
        return (
            f"{'rtsps' if self.ssl else 'rtsp'}://{account}{self.host}:{self.rtsp_port}"
            f"/Streaming/Channels/{stream}"
        )

    # ------------------------------------------------- alarm inputs and outputs

    def _ports(self, endpoint: str, name: str, *, proxy: bool) -> list[tuple[XmlNode, str, Any]]:
        """Return each port of a list with its id, and where it is on a recorder; none without a list."""
        try:
            listed = self._read_root(endpoint).all(name)
        except ISAPINotSupportedError:
            return []
        return [
            (node, number, _camera_port(number, proxy=proxy))
            for node in listed
            if (number := node.text("id"))
        ]

    def get_output_ports(self, proxy: bool = False) -> list[OutputPort]:  # noqa: FBT001, FBT002
        """Return the alarm outputs, or with ``proxy`` those of a recorder's cameras."""
        where = (
            (ENDPOINT_IO_PROXY_OUTPUTS, "IOProxyOutputPort")
            if proxy
            else (ENDPOINT_IO_OUTPUTS, "IOOutputPort")
        )
        return [
            OutputPort(
                number, node.text("name") or node.text("outputName") or f"Output {number}", *camera_port
            )
            for node, number, camera_port in self._ports(*where, proxy=proxy)
        ]

    def get_input_ports(self, proxy: bool = False) -> list[InputPort]:  # noqa: FBT001, FBT002
        """Return the alarm inputs, or with ``proxy`` those of a recorder's cameras."""
        where = (
            (ENDPOINT_IO_PROXY_INPUTS, "IOProxyInputPort") if proxy else (ENDPOINT_IO_INPUTS, "IOInputPort")
        )
        return [
            InputPort(
                number,
                node.text("name") or node.text("inputName") or f"Input {number}",
                {"true": True, "false": False}.get((node.text("enabled") or "").lower()),
                *camera_port,
            )
            for node, number, camera_port in self._ports(*where, proxy=proxy)
        ]

    def get_io_status(self, proxy: bool = False) -> list[IOPortState]:  # noqa: FBT001, FBT002
        """Return whether each input and output is active, or those of a recorder's cameras."""
        root = self._read_root(ENDPOINT_IO_PROXY_STATUS if proxy else ENDPOINT_IO_STATUS)
        return [
            IOPortState(
                number,
                (node.text("ioPortType") or "").lower(),
                (node.text("ioState") or "").lower() == "active",
                *_camera_port(number, proxy=proxy),
            )
            for node in root.all("IOPortStatus")
            if (number := node.text("ioPortID"))
        ]

    def get_output_active(self, output_id: str) -> bool:
        """Return whether an output is active."""
        return self._active(_below(ENDPOINT_IO_OUTPUTS, output_id, "/status"))

    def get_input_active(self, input_id: str) -> bool:
        """Return whether an input is active."""
        return self._active(_below(ENDPOINT_IO_INPUTS, input_id, "/status"))

    def _active(self, endpoint: str) -> bool:
        state = self._read_root(endpoint).first("ioState")
        if state is None:
            msg = f"No ioState in {endpoint}"
            raise ISAPIError(msg)
        return (state.value or "").lower() == "active"

    def set_output_active(self, output_id: str, active: bool) -> ImageWriteResult:  # noqa: FBT001
        """Make an output active or not."""
        return self._write(
            _below(ENDPOINT_IO_OUTPUTS, output_id, "/trigger"),
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<IOPortData version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">'
            f"<outputState>{'high' if active else 'low'}</outputState></IOPortData>",
        )

    def get_output_state(self, output_id: str) -> bool:
        """Return whether an output is active; False when it cannot be read."""
        return _or_false(lambda: self.get_output_active(output_id))

    def set_output_state(self, output_id: str, state: bool) -> None:  # noqa: FBT001
        """Make an output active or not; a refusal raises."""
        _insist(self.set_output_active(output_id, state), f"output {output_id}")

    def get_input_enabled(self, input_id: str) -> bool:
        """Return whether an input raises alarms."""
        return self._read_switch(_below(ENDPOINT_IO_INPUTS, input_id))

    def set_input_enabled(self, input_id: str, enabled: bool) -> ImageWriteResult:  # noqa: FBT001
        """Have an input raise alarms or not."""
        return self._write_switch(_below(ENDPOINT_IO_INPUTS, input_id), on=enabled)

    # ---------------------------------------------------------------- holidays

    def get_holidays(self) -> list[Holiday]:
        """Return the holidays; none for a device without them."""
        try:
            listed = self._read_root(ENDPOINT_HOLIDAYS).all("holiday")
        except ISAPINotSupportedError:
            return []
        holidays = []
        for node in listed:
            number, mode = node.text("id"), node.text("holidayMode") or ""
            if number is None:
                continue
            by_date = mode == "date"
            holidays.append(
                Holiday(
                    id=number,
                    name=node.text("holidayName") or f"Holiday {number}",
                    enabled=(node.text("enabled") or "").lower() == "true",
                    mode=mode,
                    start=node.text("holidayDate/startDate") if by_date else None,
                    end=node.text("holidayDate/endDate") if by_date else None,
                )
            )
        return holidays

    def _set_holidays(self, chosen: Callable[[int, XmlNode], bool], *, on: bool) -> ImageWriteResult:
        original = self._read(ENDPOINT_HOLIDAYS, absent=_NOT_SUPPORTED_SUB_STATUSES)
        edited = _parsed(ENDPOINT_HOLIDAYS, lambda xml: _with_holiday(xml, chosen, on=on), original)
        return self._write_edited(ENDPOINT_HOLIDAYS, original, edited)

    def set_holiday_enabled(self, holiday_id: int | str, enabled: bool) -> ImageWriteResult:  # noqa: FBT001
        """Turn one holiday on or off."""
        wanted = str(holiday_id).strip()
        return self._set_holidays(lambda _, holiday: holiday.text("id") == wanted, on=enabled)

    def get_holiday_mode_enabled(self) -> bool:
        """Return whether any holiday is on; False when they cannot be read."""
        return _or_false(lambda: any(holiday.enabled for holiday in self.get_holidays()))

    def set_holiday_mode_enabled(self, enabled: bool) -> None:  # noqa: FBT001
        """Turn the first holiday on or off; nothing for a device without any."""
        try:
            result = self._set_holidays(lambda number, _: number == 0, on=enabled)
        except ISAPINotSupportedError:
            return
        if result.status_code:
            _insist(result, "holiday mode")

    # -------------------------------------------------------------- detections

    def get_detection_enabled(self, detection: str, channel: int | str = 1) -> bool:
        """Return whether a detection of a channel is on."""
        return self._read_switch(_detection(detection, channel))

    def set_detection_enabled(
        self,
        detection: str,
        enabled: bool,  # noqa: FBT001  # as pyHik takes it
        channel: int | str = 1,
    ) -> ImageWriteResult:
        """Turn a detection of a channel on or off, its regions and lines as they were."""
        return self._write_switch(_detection(detection, channel), on=enabled)

    def get_event_states(self) -> list[EventState]:
        """Return whether each detection of each channel is on; those it cannot read are left out."""
        states = []
        for camera in self.get_cameras():
            for detection in EVENT_ENDPOINTS:
                try:
                    enabled = self.get_detection_enabled(detection, camera.id)
                except ISAPIError as err:
                    if err.status_code == HTTPStatus.UNAUTHORIZED:
                        raise
                    continue
                states.append(EventState(f"{detection}_{camera.id}", camera.id, detection, enabled))
        return states

    def set_event_enabled(self, event_type: str, channel: int, enabled: bool) -> None:  # noqa: FBT001
        """Turn a detection of a channel on or off; a refusal raises."""
        if event_type not in EVENT_ENDPOINTS:
            msg = f"Unknown event type: {event_type}"
            raise ISAPIError(msg)
        _insist(self.set_detection_enabled(event_type, enabled, channel), event_type)

    # ----------------------------------------------------------- image settings

    def _read_image(self, endpoint: str) -> str:
        return self._read(endpoint, absent=frozenset({_NOT_SUPPORTED}))

    def get_image_channels(self, proxy: bool = False) -> list[ImageChannelInfo]:  # noqa: FBT001, FBT002
        """Return the channels with image settings, or with ``proxy`` a recorder's cameras."""
        endpoint = ENDPOINT_IMAGE_PROXY_CHANNELS if proxy else ENDPOINT_IMAGE_CHANNELS
        return _parsed(endpoint, parse_image_channels, self._read_image(endpoint))

    def get_image_settings(
        self,
        channel: int | str = 1,
        proxy: bool = False,  # noqa: FBT001, FBT002  # as pyHik takes it
    ) -> list[ImageSetting]:
        """Return the settings of a channel's picture, with their values."""
        endpoint = _image(channel, proxy=proxy)
        capabilities = self._read_image(f"{endpoint}/capabilities")
        try:
            values = self._read_image(endpoint)
        except ISAPINotFoundError:
            values = None
        return _parsed(endpoint, lambda xml: parse_image_capabilities(xml, values), capabilities)

    def get_image_values(
        self,
        channel: int | str = 1,
        proxy: bool = False,  # noqa: FBT001, FBT002  # as pyHik takes it
    ) -> dict[str, str]:
        """Return the values of a channel's picture by their path: one request."""
        endpoint = _image(channel, proxy=proxy)
        return _parsed(endpoint, parse_image_values, self._read_image(endpoint))

    def put_image_settings(
        self,
        changes: dict[str, str],
        channel: int | str = 1,
        proxy: bool = False,  # noqa: FBT001, FBT002  # as pyHik takes it
    ) -> ImageWriteResult:
        """Write settings together, the rest of the document as it was.

        A camera that takes no whole document is written the section they are all in.
        """
        section = _one_section(changes)
        return self._put_image(
            _image(channel, proxy=proxy),
            lambda xml: _changed(xml, changes),
            None if proxy or section is None else section[0],
            lambda xml: _changed(xml, section[1] if section else {}),
        )

    def put_image_setting_with_enable(
        self,
        enabled_path: str,
        mode_path: str,
        mode_value: str,
        channel: int | str = 1,
        proxy: bool = False,  # noqa: FBT001, FBT002  # as pyHik takes it
    ) -> ImageWriteResult:
        """Turn a feature on and set its mode, together."""
        section, _, switch = enabled_path.partition("/")
        mode_section, _, mode = mode_path.partition("/")
        return self._put_image(
            _image(channel, proxy=proxy),
            lambda xml: apply_enable_and_mode(xml, enabled_path, mode_path, mode_value),
            None if proxy or not switch or section != mode_section else section,
            lambda xml: apply_enable_and_mode(xml, switch, mode, mode_value),
        )

    def _put_image(
        self,
        endpoint: str,
        edit: Callable[[str], str | None],
        section: str | None,
        edit_section: Callable[[str], str | None],
    ) -> ImageWriteResult:
        """Write an image document edited; its ``section`` alone when the device takes no whole one."""
        edited = _parsed(endpoint, edit, self._read_image(endpoint))
        if edited is None:
            return ImageWriteResult(success=False, status_code=0, sub_status="pathNotFound")
        result = self._put_image_xml(endpoint, edited)
        if result.success or result.sub_status != _NOT_SUPPORTED or section is None:
            return result
        endpoint = f"{endpoint}/{section}"
        response = self.request_raw("GET", endpoint)
        _refuse_unauthorized(response)
        if not response.ok:
            return ImageWriteResult(
                success=False, status_code=response.status_code, sub_status="subEndpointGetFailed"
            )
        try:
            edited = edit_section(response.text)
        except ParseError:
            return ImageWriteResult(
                success=False, status_code=response.status_code, sub_status="invalidResponse"
            )
        if edited is None:
            return ImageWriteResult(success=False, status_code=0, sub_status="pathNotFoundInSubEndpoint")
        return self._put_image_xml(endpoint, edited)

    def _put_image_xml(self, endpoint: str, xml: str) -> ImageWriteResult:
        response = self.request_raw("PUT", endpoint, xml)
        _refuse_unauthorized(response)
        return parse_response_status(response.content, response.status_code)

    def set_image_setting(
        self,
        path: str,
        value: str,
        channel: int | str = 1,
        proxy: bool = False,  # noqa: FBT001, FBT002  # as pyHik takes it
    ) -> ImageWriteResult:
        """Set one setting, switching off first what the device says is in its way.

        What was switched off is in ``also_changed``, of the result or of the error raised after.
        """
        return self._making_room(
            lambda: self.put_image_settings({path: value}, channel, proxy), path, channel, proxy=proxy
        )

    def set_image_linked_setting(
        self,
        setting: ImageSetting,
        value: str,
        channel: int | str = 1,
        proxy: bool = False,  # noqa: FBT001, FBT002  # as pyHik takes it
    ) -> ImageWriteResult:
        """Set a choice that is one control with a switch: its off option turns the feature off."""
        switch = setting.linked_enabled_path
        if switch is None:
            return self.set_image_setting(setting.path, value, channel, proxy)
        if setting.off_value is not None and value.lower() == setting.off_value.lower():
            changes = {switch: "false"}
            if setting.off_value_written:
                changes[setting.path] = setting.off_value
            return self.put_image_settings(changes, channel, proxy)
        return self._making_room(
            lambda: self.put_image_setting_with_enable(switch, setting.path, value, channel, proxy),
            setting.path,
            channel,
            proxy=proxy,
        )

    def _making_room(
        self, attempt: Callable[[], ImageWriteResult], path: str, channel: int | str, *, proxy: bool
    ) -> ImageWriteResult:
        """Try a change until nothing is in its way, and tell what was switched off, also in an error."""
        switched_off: dict[str, str] = {}
        try:
            result = self._attempts(attempt, path, channel, switched_off, proxy=proxy)
        except ISAPIError as err:
            err.also_changed = switched_off
            raise
        if not result.success:
            _LOGGER.warning("Setting %s failed: %s", path, result.error_description)
        return replace(result, also_changed=switched_off)

    def _attempts(
        self,
        attempt: Callable[[], ImageWriteResult],
        path: str,
        channel: int | str,
        switched_off: dict[str, str],
        *,
        proxy: bool,
    ) -> ImageWriteResult:
        result = attempt()
        for _ in range(IMAGE_CONFLICT_RETRIES):
            blockers = (
                {} if result.success else self._in_the_way(result.sub_status, path, channel, proxy=proxy)
            )
            if not blockers:
                break
            _LOGGER.info("%s is in the way of %s: switching off %s", result.sub_status, path, blockers)
            before = dict(switched_off)
            switched_off |= blockers  # before it is sent: one without an answer may have been done
            made_room = self.put_image_settings(blockers, channel, proxy)
            if not made_room.success:
                switched_off.clear()
                switched_off |= before
                return made_room
            result = attempt()
        return result

    def _in_the_way(self, sub_status: str, path: str, channel: int | str, *, proxy: bool) -> dict[str, str]:
        """Return what to switch off for a refused change, as the device spells it; none already off."""
        resolution = conflict_resolution(sub_status, path)
        if resolution is None:
            return {}
        current = {
            name.lower(): (name, value) for name, value in self.get_image_values(channel, proxy).items()
        }
        found = ((current.get(blocker.lower()), off) for blocker, off in resolution.items())
        return {now[0]: off for now, off in found if now is not None and now[1].lower() != off}


def _size(megabytes: str | None) -> int | None:
    """Return the bytes of a size written in megabytes; None for anything else."""
    try:
        return int(megabytes or "") * _BYTES_OF_A_MEGABYTE
    except ValueError:
        return None


def _xmltodict() -> Any:  # noqa: ANN401  # a module without types
    """Return the module of the dictionaries: only those who ask for them need it."""
    extra, name = "shim", "xmltodict"
    try:
        return importlib.import_module(name)
    except ImportError as err:
        raise MissingExtra(extra, name) from err


def _dictionary(xml: str) -> dict[str, Any]:
    """Return a document as a dictionary; ``raw`` is the text of what is no XML."""
    read = _xmltodict()
    try:
        parsed: dict[str, Any] = read.parse(xml)
    except Exception:  # noqa: BLE001  # expat's errors and xmltodict's own, as pyHik takes them
        return {"raw": xml}
    return parsed


def _parsed[Read](endpoint: str, read: Callable[[str], Read], xml: str) -> Read:
    """Return what ``read`` finds in a document; one that is not XML raises an ``ISAPIError``."""
    try:
        return read(xml)
    except ParseError as err:
        msg = f"Invalid XML from {endpoint}: {err}"
        raise ISAPIError(msg) from err


def _below(endpoint: str, number: str, suffix: str = "") -> str:
    """Return the resource of one entry of a list: its id is one part of the path, whatever it holds."""
    return f"{endpoint}/{quote(str(number), safe='')}{suffix}"


def _image(channel: int | str, *, proxy: bool) -> str:
    template = ENDPOINT_IMAGE_PROXY_CHANNEL if proxy else ENDPOINT_IMAGE_CHANNEL
    return template.format(channel=quote(str(channel), safe=""))


def _detection(name: str, channel: int | str) -> str:
    if name not in EVENT_ENDPOINTS:
        msg = f"Unknown detection: {name}"
        raise ValueError(msg)
    return EVENT_ENDPOINTS[name].format(channel=quote(str(channel), safe=""))


def _refuse_unauthorized(response: RawResponse) -> None:
    """Raise for a refused account, whatever the body says."""
    if response.status_code == HTTPStatus.UNAUTHORIZED:
        msg = "Invalid credentials"
        raise ISAPIAuthError(msg, response.status_code, parse_sub_status(response.content))


def _insist(result: ImageWriteResult, what: str) -> None:
    """Raise for a change the device refused."""
    if not result.success:
        msg = f"Cannot set {what}: {result.sub_status}"
        raise ISAPIError(msg, result.status_code, result.sub_status)


def _or_false(read: Callable[[], bool]) -> bool:
    """Return what is read, or False when it cannot be; a refused account raises."""
    try:
        return read()
    except ISAPIError as err:
        if err.status_code == HTTPStatus.UNAUTHORIZED:
            raise
        return False
