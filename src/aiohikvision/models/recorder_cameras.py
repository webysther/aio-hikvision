"""How a recorder gets along with its cameras, and the cameras it finds on the network."""

from __future__ import annotations

from dataclasses import dataclass, field

from aiohikvision.models._coded import CodedEnum, coded


@coded(
    CONNECTED=1,
    CONNECTING=2,
    UNREACHABLE=3,
    BAD_CREDENTIALS=4,
    BAD_HOST_NAME=5,
    BAD_CHANNEL=6,
    NOT_FOUND=7,
    ADDRESS_CONFLICT=8,
    NO_BANDWIDTH=9,
    NO_STREAM=10,
    TRANSPORT_UNSUPPORTED=11,
    RESOLUTION_UNSUPPORTED=12,
    OTHER=13,
)
class CameraConnection(CodedEnum):
    """What a recorder says of its connection to a camera (``chanDetectResult``)."""

    CONNECTED = "connected"
    CONNECTING = "connecting"
    UNREACHABLE = "unreachable"
    """Nothing answers at its address (``netUnreachable``)."""
    BAD_CREDENTIALS = "bad_credentials"
    """The camera refuses the recorder's account (``errorUserNameOrPasswd``)."""
    BAD_HOST_NAME = "bad_host_name"
    """The name set for it does not resolve (``domainError``)."""
    BAD_CHANNEL = "bad_channel"
    """The camera has no such channel (``chacnNoError``)."""
    NOT_FOUND = "not_found"
    """There is no such camera (``notExist``)."""
    ADDRESS_CONFLICT = "address_conflict"
    """It shares its address with the recorder or another camera."""
    NO_BANDWIDTH = "no_bandwidth"
    """The recorder has no bandwidth left for it (``overSysBandwidth``)."""
    NO_STREAM = "no_stream"
    """The camera answers, and its video does not come (``ipcStreamFail``)."""
    TRANSPORT_UNSUPPORTED = "transport_unsupported"
    """It does not stream over the transport the recorder asks for (``ipcStreamTypeNotSupport``)."""
    RESOLUTION_UNSUPPORTED = "resolution_unsupported"
    """The recorder does not take its resolution (``ipcResolutionNotSupport``)."""
    OTHER = "other"
    """An error this library does not know, or that the recorder calls unknown."""


@dataclass(frozen=True, slots=True)
class CameraState:
    """Whether a recorder reaches a camera, and why not."""

    id: int
    """The recorder's input channel, from 1: that of its ``ProxyChannel``."""
    online: bool | None = None
    """Whether the recorder reaches it; None when it does not say."""
    connection: CameraConnection | None = None
    """What the recorder says of the connection; None when it says nothing."""
    streams: tuple[int, ...] = ()
    """The recorder's ids of its streams (``101``, ``102``)."""
    password: str | None = None
    """How strong the recorder finds the camera's password, as it says it, in lower case
    (``strong``, ``weak``…); never the password. None when it does not say."""


@dataclass(frozen=True, slots=True)
class FoundCamera:
    """A camera a recorder finds on its network, added to it or not."""

    address: str | None
    """Its IPv4 or IPv6 address, or its host name; None when the recorder gives none."""
    port: int | None = None
    """The port it is managed at; None when the recorder does not say."""
    protocol: str | None = None
    """What it is spoken to with, in lower case: ``hikvision``, ``onvif``, ``isapi``…"""
    model: str | None = None
    """Its model; None when the recorder does not say."""
    firmware: str | None = None
    """Its firmware version; None when the recorder does not say."""
    channels: int | None = None
    """How many video channels it has; None when the recorder does not say."""
    serial: str | None = field(default=None, repr=False)
    """Its serial number; None when the recorder does not say."""
    mac: str | None = field(default=None, repr=False)
    """Its MAC address; None when the recorder does not say."""


__all__ = ["CameraConnection", "CameraState", "FoundCamera"]
