"""The protocols, holidays, alarm servers, disks and clock of a device, and the switch of a document."""

from __future__ import annotations

import ipaddress
import re
from dataclasses import replace
from datetime import date, datetime
from typing import TYPE_CHECKING, Final
from xml.sax.saxutils import escape

from aiohikvision.models.system import (
    AlarmServer,
    Clock,
    Disk,
    Holiday,
    Protocol,
    ProxyChannel,
)

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.xmlview import XmlNode

PROTOCOLS: Final = "/ISAPI/Security/adminAccesses"
HOLIDAYS: Final = "/ISAPI/System/Holidays"
ALARM_SERVERS: Final = "/ISAPI/Event/notification/httpHosts"
STORAGE: Final = "/ISAPI/ContentMgmt/Storage"
REBOOT: Final = "/ISAPI/System/reboot"
PROXY_CHANNELS: Final = "/ISAPI/ContentMgmt/InputProxy/channels"
PROXY_STATUS: Final = "/ISAPI/ContentMgmt/InputProxy/channels/status"
DEFAULT_ALARM_PORT: Final = 80
"""The port of a notification host given none: HTTP's."""
_ISAPI_ROOT: Final = 'version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema"'
_HOST_NODE: Final = re.compile(r"<HttpHostNotification\b[^>]*>.*?</HttpHostNotification>", re.DOTALL)
_HOST_ID: Final = re.compile(r"<id>\s*(\d+)\s*</id>")
# A stream's id is its channel times 100 plus its kind (101: channel 1, main)
_STREAMS_PER_CHANNEL: Final = 100
TIME: Final = "/ISAPI/System/time"

# Its attributes too: recorders write <enabled opt="true,false">
_ENABLED = re.compile(r"(<enabled(?:\s[^<>]*)?>)\s*([^<>]*?)\s*(</enabled>)", re.IGNORECASE)


def parse_protocols(document: XmlNode | None) -> tuple[Protocol, ...]:
    """Return the protocols of an ``AdminAccessProtocolList``, or the one of a document."""
    if document is None:
        return ()
    alone = document.name == "AdminAccessProtocol"
    return tuple(
        Protocol(
            (node.text("protocol") or "").lower(),
            port,
            node.flag("enabled") is not False,
        )
        for node in ([document] if alone else document.all("AdminAccessProtocol"))
        if node.text("protocol") and (port := node.numeric("portNo"))
    )


def parse_proxy_channels(document: XmlNode | None) -> tuple[ProxyChannel, ...]:
    """Return camera identity and address details from an InputProxyChannelList."""
    if document is None:
        return ()
    return tuple(
        ProxyChannel(
            number,
            node.text("name") or None,
            node.text("sourceInputPortDescriptor/ipAddress") or None,
            node.text("sourceInputPortDescriptor/model") or None,
            node.text("sourceInputPortDescriptor/serialNumber") or None,
            node.text("sourceInputPortDescriptor/firmwareVersion") or None,
        )
        for node in document.all("InputProxyChannel")
        if (number := node.numeric("id"))
    )


def parse_proxy_status(document: XmlNode | None) -> dict[int, tuple[bool | None, int | None]]:
    """Return, by proxy channel, whether its camera is online and the channel that streams it.

    From an ``InputProxyChannelStatusList``: ``online``, and the first of its
    ``streamingProxyChannelId``s over 100.
    """
    if document is None:
        return {}
    status: dict[int, tuple[bool | None, int | None]] = {}
    for node in document.all("InputProxyChannelStatus"):
        number = node.numeric("id")
        if not number:
            continue
        written = ((item.value or "").strip() for item in node.walk("streamingProxyChannelId"))
        streams = [int(text) for text in written if text.isdigit()]
        channel = streams[0] // _STREAMS_PER_CHANNEL if streams else None
        status[number] = (node.flag("online"), channel or None)
    return status


def with_status(
    channels: tuple[ProxyChannel, ...], status: dict[int, tuple[bool | None, int | None]]
) -> tuple[ProxyChannel, ...]:
    """Return the proxy channels with what their status says (online, the channel)."""
    return tuple(
        replace(channel, online=online, channel=streamed) if (online, streamed) != (None, None) else channel
        for channel in channels
        for online, streamed in [status.get(channel.id, (None, None))]
    )


def parse_holidays(document: XmlNode | None) -> tuple[Holiday, ...]:
    """Return the holidays of a ``HolidayList``."""
    if document is None:
        return ()
    return tuple(
        Holiday(
            number,
            node.text("holidayName") or None,
            node.flag("enabled") is True,
            _date(node.text("holidayDate/startDate")),
            _date(node.text("holidayDate/endDate")),
        )
        for node in document.all("holiday")
        if (number := node.numeric("id"))
    )


def _date(written: str | None) -> date | None:
    """Return an ISO date; None for no text or another one."""
    try:
        return date.fromisoformat(written or "")
    except ValueError:
        return None


def parse_clock(document: XmlNode | None) -> Clock | None:
    """Return the clock of a ``Time`` document; None without one, or without its mode."""
    mode = document.text("timeMode") if document is not None else None
    if document is None or not mode:
        return None
    return Clock(mode.strip().lower(), instant(document.text("localTime")), document.text("timeZone") or None)


def instant(written: str | None) -> datetime | None:
    """Read an ISO 8601 time with its offset (``2026-01-01T12:00:00+01:00``); None without one."""
    try:
        instant = datetime.fromisoformat(written.strip()) if written else None
    except ValueError:
        return None
    return instant if instant is not None and instant.tzinfo is not None else None


def parse_alarm_servers(document: XmlNode | None) -> tuple[AlarmServer, ...]:
    """Return the alarm servers of an ``HttpHostNotificationList``, or the one of a document."""
    if document is None:
        return ()
    nodes = [document] if document.name == "HttpHostNotification" else document.all("HttpHostNotification")
    return tuple(
        AlarmServer(
            number,
            node.text("ipAddress") or node.text("hostName") or None,
            node.numeric("portNo"),
            node.text("url") or "/",
            (node.text("protocolType") or "http").lower(),
        )
        for node in nodes
        if (number := node.numeric("id"))
    )


def alarm_server_document(server: AlarmServer) -> str:
    """Return the ``HttpHostNotification`` that points the device's events at a server."""
    return '<?xml version="1.0" encoding="UTF-8"?>' + _alarm_server_node(server).replace(
        "<HttpHostNotification>", f"<HttpHostNotification {_ISAPI_ROOT}>", 1
    )


def alarm_server_list(document: str | None, server: AlarmServer) -> str:
    """Return an ``HttpHostNotificationList`` with ``server`` in its slot, the others kept as read.

    ``document`` is the list as the device gave it (None: it gave none). A slot of the same
    ``id`` is replaced, otherwise the server is added; the other slots keep their text, so
    their accounts and settings survive the write.
    """
    node = _alarm_server_node(server)
    hosts = [match.group(0) for match in _HOST_NODE.finditer(document or "")]
    for index, host in enumerate(hosts):
        if _id_of(host) == server.id:
            hosts[index] = node
            break
    else:
        hosts.append(node)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        f"<HttpHostNotificationList {_ISAPI_ROOT}>{''.join(hosts)}</HttpHostNotificationList>"
    )


def _id_of(host: str) -> int | None:
    """Return the id of an ``HttpHostNotification`` kept as text; None when it has none."""
    match = _HOST_ID.search(host)
    return int(match.group(1)) if match else None


def _alarm_server_node(server: AlarmServer) -> str:
    """Return one ``HttpHostNotification``, as it sits in a list (no namespace of its own)."""
    host = escape(server.host or "")
    try:
        ipaddress.ip_address(host)
        address = f"<addressingFormatType>ipaddress</addressingFormatType><ipAddress>{host}</ipAddress>"
    except ValueError:
        address = f"<addressingFormatType>hostname</addressingFormatType><hostName>{host}</hostName>"
    return (
        f"<HttpHostNotification><id>{server.id}</id><url>{escape(server.path)}</url>"
        f"<protocolType>{server.protocol.upper()}</protocolType>"
        f"<parameterFormatType>XML</parameterFormatType>{address}"
        f"<portNo>{server.port or DEFAULT_ALARM_PORT}</portNo>"
        "<httpAuthenticationMethod>none</httpAuthenticationMethod></HttpHostNotification>"
    )


def parse_disks(document: XmlNode | None) -> tuple[Disk, ...]:
    """Return the local disks (``hdd``) and the NAS (``nas``) of a ``storage`` document."""
    if document is None:
        return ()
    return tuple(
        Disk(
            number,
            node.text("hddName") or node.text("ipAddress") or None,
            node.name == "nas",
            (node.text("status") or "").lower() or None,
            node.numeric("capacity"),
            node.numeric("freeSpace"),
            node.text("path") or None,
        )
        for node in (*document.all("hddList/hdd"), *document.all("nasList/nas"))
        if (number := node.numeric("id"))
    )


def _flip(text: str, value: str) -> str:
    """Return a document with its first ``enabled`` set to ``true`` or ``false``.

    Unchanged when that one holds another word (``disable``): the next belongs to a part of the
    document (a region), which is not what is switched.
    """
    first = _ENABLED.search(text)
    if first is None or first.group(2).lower() not in {"true", "false"}:
        return text
    return f"{text[: first.end(1)]}{value}{text[first.start(3) :]}"


def switched(text: str, *, on: bool, element: str | None = None, number: int | None = None) -> str:
    """Return a document with its first ``enabled`` set, or that of the ``element`` of id ``number``.

    The rest of the document stays as the device wrote it, so a PUT of it changes nothing else.
    """
    value = "true" if on else "false"
    if element is None:
        return _flip(text, value)
    block = re.compile(
        rf"<{element}\b[^>]*>(?:(?!</{element}>).)*?<id>\s*{number}\s*</id>.*?</{element}>",
        re.DOTALL,
    )
    return block.sub(
        lambda found: _flip(found.group(0), value),
        text,
        count=1,
    )
