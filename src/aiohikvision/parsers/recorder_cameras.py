"""A recorder's connection to its cameras, who they are, and the cameras on its network."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from aiohikvision.isapi.wire.faults import NotIsapi
from aiohikvision.models.recorder_cameras import CameraConnection, CameraState, FoundCamera
from aiohikvision.parsers.identity import parse_identity
from aiohikvision.parsers.system import PROXY_CHANNELS

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.xmlview import XmlNode
    from aiohikvision.models.identity import Identity

CAMERA_STATUS: Final = f"{PROXY_CHANNELS}/{{camera}}/status"
CAMERA_INFO: Final = f"{PROXY_CHANNELS}/{{camera}}/deviceInfo"
NETWORK_SEARCH: Final = "/ISAPI/ContentMgmt/InputProxy/search"

_CONNECTIONS: Final = {
    "connect": CameraConnection.CONNECTED,
    "connecting": CameraConnection.CONNECTING,
    "netunreachable": CameraConnection.UNREACHABLE,
    "errorusernameorpasswd": CameraConnection.BAD_CREDENTIALS,
    "domainerror": CameraConnection.BAD_HOST_NAME,
    # Misspelled in ISAPI, as the two conflicts of addresses; the right spelling is taken too
    "chacnnoerror": CameraConnection.BAD_CHANNEL,
    "channoerror": CameraConnection.BAD_CHANNEL,
    "notexist": CameraConnection.NOT_FOUND,
    "cipaddrconflictwithdev": CameraConnection.ADDRESS_CONFLICT,
    "ipaddrconflictwithdev": CameraConnection.ADDRESS_CONFLICT,
    "ipaddrconflicwithipc": CameraConnection.ADDRESS_CONFLICT,
    "ipaddrconflictwithipc": CameraConnection.ADDRESS_CONFLICT,
    "oversysbandwidth": CameraConnection.NO_BANDWIDTH,
    "ipcstreamfail": CameraConnection.NO_STREAM,
    "ipcstreamtypenotsupport": CameraConnection.TRANSPORT_UNSUPPORTED,
    "ipcresolutionnotsupport": CameraConnection.RESOLUTION_UNSUPPORTED,
}


def parse_camera_states(document: XmlNode | None) -> tuple[CameraState, ...]:
    """Return the state of each camera of an ``InputProxyChannelStatusList``, or of the one given."""
    if document is None:
        return ()
    alone = document.name == "InputProxyChannelStatus"
    nodes = [document] if alone else document.all("InputProxyChannelStatus")
    return tuple(
        CameraState(
            number,
            online=node.flag("online"),
            connection=_connection(node.text("chanDetectResult")),
            streams=tuple(
                int(stream.value)
                for stream in node.walk("streamingProxyChannelId")
                if stream.value and stream.value.isdecimal()
            ),
            password=(node.text("SecurityStatus/PasswordStatus") or "").lower() or None,
        )
        for node in nodes
        if (number := node.numeric("id"))
    )


def _connection(written: str | None) -> CameraConnection | None:
    return _CONNECTIONS.get(written.lower(), CameraConnection.OTHER) if written else None


def parse_camera_identity(document: XmlNode | None) -> Identity | None:
    """Return who a camera is, from its ``DeviceInfo``; None when the recorder does not know."""
    try:
        return parse_identity(document)
    except NotIsapi:
        return None


def parse_found_cameras(document: XmlNode | None) -> tuple[FoundCamera, ...]:
    """Return the cameras of a ``VideoSourceList``; the account an entry may hold is never read."""
    if document is None:
        return ()
    return tuple(
        FoundCamera(
            address=node.text("ipAddress") or node.text("ipv6Address") or node.text("hostName"),
            port=node.numeric("managePortNo"),
            protocol=(node.text("proxyProtocol") or "").lower() or None,
            model=node.text("deviceModel") or node.text("model"),
            firmware=node.text("firmwareVersion"),
            channels=node.numeric("srcInputPortNums"),
            serial=node.text("serialNumber"),
            mac=node.text("macAddress"),
        )
        for node in document.all("VideoSourceDescriptor")
    )
