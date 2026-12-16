"""How a device is connected, from the documents under ``/ISAPI/System/Network``.

Some of these documents carry a password, a Wi-Fi key, a verification code or a community
string: none is read. A list of one entry may come as the entry itself, without its list.
"""

from __future__ import annotations

from ipaddress import ip_address
from typing import TYPE_CHECKING, Any, Final

from aiohikvision.models.network import (
    AccessPoint,
    Addressing,
    Bandwidth,
    Bond,
    CloudLink,
    DataUsage,
    Ddns,
    DialState,
    EthernetPort,
    FtpServer,
    IpSettings,
    MailSettings,
    MobileData,
    MobileNetwork,
    NetworkInterface,
    PortMapping,
    PortMappingState,
    RemoteStream,
    SimState,
    Snmp,
    Upnp,
    Wifi,
    WifiState,
)
from aiohikvision.parsers._json import flag as _flag
from aiohikvision.parsers._json import number as _number
from aiohikvision.parsers._json import text as _text

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from aiohikvision.isapi.wire.xmlview import XmlNode

NETWORK: Final = "/ISAPI/System/Network"
INTERFACES: Final = f"{NETWORK}/interfaces"
MOBILE: Final = f"{NETWORK}/WirelessDial/Interfaces"
BANDWIDTH: Final = f"{NETWORK}/resourceStatistics?format=json"

_ADDRESSING: Final = {
    "static": Addressing.STATIC,
    "dynamic": Addressing.DHCP,
    "apipa": Addressing.LINK_LOCAL,
}
_WIFI_STATES: Final = {
    "success": WifiState.CONNECTED,
    "connecting": WifiState.CONNECTING,
    "fail": WifiState.FAILED,
    "nomodule": WifiState.NO_MODULE,
}
_DIAL_STATES: Final = {
    "success": DialState.CONNECTED,
    "dialing": DialState.DIALING,
    "disconnect": DialState.DISCONNECTED,
    "shmerror": DialState.DIAL_ERROR,
    "certificationfailure": DialState.AUTHENTICATION_FAILED,
    "invaliddialingcharacters": DialState.INVALID_NUMBER,
    "networktimeout": DialState.TIMEOUT,
    "wirelessmodemerror": DialState.MODEM_ERROR,
    "simerror": DialState.SIM_ERROR,
    "networkerror": DialState.NETWORK_ERROR,
}
_SIM_STATES: Final = {
    "valid": SimState.VALID,
    "novalid": SimState.INVALID,
    "roam": SimState.ROAMING,
    "noexist": SimState.ABSENT,
    "wrongpincode": SimState.WRONG_PIN,
    "nonetworkservice": SimState.NO_SERVICE,
    "onlysupportemergencycall": SimState.EMERGENCY_ONLY,
    "pincodelocked": SimState.PIN_LOCKED,
}
_PORT_STATES: Final = {
    "active": PortMappingState.ACTIVE,
    "inactive": PortMappingState.INACTIVE,
    "conflict": PortMappingState.CONFLICT,
}
# How an SMTP server's document says its connection is encrypted: any of them does
_MAIL_ENCRYPTION: Final = ("enableSSL", "enableTLS", "startTLS")


def parse_interfaces(document: XmlNode | None) -> tuple[NetworkInterface, ...]:
    """Return the interfaces of a ``NetworkInterfaceList``."""
    return tuple(
        NetworkInterface(
            number,
            ip=_ip_settings(node.first("IPAddress")),
            mac=node.text("Link/MACAddress") or node.text("macAddress"),
            speed=node.numeric("Link/speed") or None,
            full_duplex=_says(node.text("Link/duplex"), yes="full", no="half"),
            auto_negotiation=node.flag("Link/autoNegotiation"),
            mtu=node.numeric("Link/MTU"),
            default=node.flag("defaultConnection"),
            upnp_discovery=node.flag("Discovery/UPnP/enabled"),
            zeroconf=node.flag("Discovery/Zeroconf/enabled"),
            ports=tuple(
                EthernetPort(
                    port_number,
                    mac=port.text("MACAddress"),
                    connected=_says(port.text("status"), yes="connected", no="disconnect"),
                    speed=port.numeric("speed") or None,
                )
                for port_number, port in _numbered(node.all("EthernetPortList/EthernetPort"))
            ),
        )
        for number, node in _numbered(_entries(document, "NetworkInterface"))
    )


def parse_bonds(document: XmlNode | None) -> tuple[Bond, ...]:
    """Return the bonds of a ``BondList``."""
    return tuple(
        Bond(
            number,
            enabled=node.flag("enabled"),
            mode=node.text("workMode"),
            primary=node.text("primaryIf"),
            members=tuple(member.value for member in node.all("slaveIfList/ethernetIfId") if member.value),
            ip=_ip_settings(node.first("IPAddress")),
        )
        for number, node in _numbered(_entries(document, "Bond"))
    )


def parse_wifi(interface: int, settings: XmlNode | None, status: XmlNode | None) -> Wifi | None:
    """Return the Wi-Fi of an interface, from its ``Wireless`` and its ``WirelessConnectStatus``.

    Either may be missing; None without both. The network it is on wins over the one it is set to.
    """
    documents = [document for document in (status, settings) if document is not None]
    if not documents:
        return None
    enabled = [flag for document in documents if (flag := document.flag("enabled")) is not None]
    names = [name for document in documents if (name := document.text("ssid"))]
    return Wifi(
        interface,
        enabled=enabled[0] if enabled else None,
        state=_member(_WIFI_STATES, status.text("status"), WifiState.OTHER) if status else None,
        ssid=names[0] if names else None,
        signal=status.numeric("signalStrength") if status else None,
        address=_address(status.text("ipAddress")) if status else None,
        security=settings.text("WirelessSecurity/securityMode") if settings else None,
        channel=settings.text("channel") if settings else None,
    )


def parse_access_points(document: XmlNode | None) -> tuple[AccessPoint, ...]:
    """Return the networks of an ``accessPointList``, the strongest first; a hidden one is left out."""
    found = [
        AccessPoint(
            name,
            signal=node.numeric("signalStrength"),
            security=node.text("securityMode"),
            channel=node.text("channel"),
            speed=node.numeric("speed"),
            connected=node.flag("connected"),
        )
        for node in _entries(document, "accessPoint")
        if (name := node.text("ssid"))
    ]
    return tuple(sorted(found, key=lambda point: -(point.signal or 0)))


def parse_mobile_ids(document: XmlNode | None) -> tuple[int, ...]:
    """Return the ids of the mobile interfaces of a ``WirelessDialInterfaceList``."""
    return tuple(number for number, _ in _numbered(_entries(document, "WirelessDialInterface")))


def parse_mobile(
    number: int, settings: XmlNode | None, status: XmlNode | None, data: object
) -> MobileNetwork:
    """Return a mobile connection, from its ``Dial``, ``Dialstatus`` and traffic; any may be missing."""
    return MobileNetwork(
        number,
        enabled=settings.flag("enabled") if settings else None,
        state=_member(_DIAL_STATES, status.text("Dialstat"), DialState.OTHER) if status else None,
        sim=_member(_SIM_STATES, status.text("UIMInfo"), SimState.OTHER) if status else None,
        technology=status.text("RealtimeMode") if status else None,
        signal=status.numeric("SignalStrength") if status else None,
        operator=status.text("operator") if status else None,
        registered=status.flag("registrationStatus") if status else None,
        address=_either_address(status.first("IpAddress")) if status else None,
        apn=settings.text("APNname") if settings else None,
        data=parse_mobile_data(data),
    )


def parse_mobile_data(document: object) -> MobileData | None:
    """Return the mobile data used and left (``TrafficMonitorStatus``); None when not told."""
    status = document.get("TrafficMonitorStatus") if isinstance(document, dict) else None
    if not isinstance(status, dict):
        return None
    alert = _number(status.get("alertValue"))
    return MobileData(
        monitored=_flag(status.get("enabled")),
        plan=_text(status.get("packageType")),
        allowance=_number(status.get("trafficValue")),
        remaining=_number(status.get("remainTrafficValue")),
        alert_percent=None if alert is None else int(alert),
        today=_usage(status, "today"),
        month=_usage(status, "month"),
        year=_usage(status, "year"),
    )


def parse_ddns(document: XmlNode | None) -> tuple[Ddns, ...]:
    """Return the dynamic DNS services of a ``DDNSList``."""
    return tuple(
        Ddns(
            number,
            enabled=node.flag("enabled"),
            provider=node.text("provider"),
            server=_host(node.first("serverAddress")),
            port=node.numeric("portNo") or None,
            domain=node.text("deviceDomainName"),
        )
        for number, node in _numbered(_entries(document, "DDNS"))
    )


def parse_interface_ddns(interface: int, document: XmlNode) -> Ddns:
    """Return the dynamic DNS of an interface (``DDNS``), as a camera of before ISAPI keeps it."""
    return Ddns(
        interface,
        enabled=document.flag("enabled"),
        provider=document.text("provider"),
        server=_address(document.text("serverIPAddress")),
        port=document.numeric("portNo") or None,
        domain=document.text("domainName"),
    )


def parse_upnp(settings: XmlNode | None, ports: XmlNode | None, status: XmlNode | None) -> Upnp | None:
    """Return the ports asked of the router, from ``UPnP``, its ``ports`` and their ``portsStatus``.

    The settings list each port and the status says which the router forwards; either lists
    them alone when the other is missing. None without any of the three.
    """
    documents = [document for document in (settings, ports, status) if document is not None]
    if not documents:
        return None
    listed = dict(_numbered(status.all("portStatusList/portStatus"))) if status else {}
    asked = dict(_numbered(ports.all("portList/port"))) if ports else {}
    enabled = [flag for document in documents if (flag := document.flag("enabled")) is not None]
    router = [address for each in (status, ports) if each and (address := _lan_address(each))]
    return Upnp(
        enabled=enabled[0] if enabled else None,
        automatic=_says(ports.text("mapmode"), yes="auto", no="manual") if ports else None,
        router=router[0] if router else None,
        external_address=_either_address(status.first("natRouterWanAddr")) if status else None,
        ports=tuple(
            PortMapping(
                number,
                service=(node.text("internalPort") or "").lower() or None,
                external_port=node.numeric("externalPort") or None,
                enabled=node.flag("enabled"),
                state=(
                    _member(_PORT_STATES, listed[number].text("status"), PortMappingState.OTHER)
                    if number in listed
                    else None
                ),
            )
            for number, node in (asked or listed).items()
        ),
    )


def parse_cloud(document: XmlNode | None) -> CloudLink | None:
    """Return the link to Hik-Connect (``EZVIZ``), without its verification code."""
    if document is None:
        return None
    return CloudLink(
        enabled=document.flag("enabled"),
        registered=document.flag("registerStatus"),
        bound=_says(document.text("bindStatus"), yes="bind", no="unbind"),
        server=_host(document.first("serverAddress")),
        offline_reason=document.text("offlineStatus"),
        encrypted=document.flag("streamEncrypteEnabled"),  # spelled so by the devices
    )


def parse_sip_lines(document: XmlNode | None) -> tuple[tuple[int, XmlNode], ...]:
    """Return each ``SIPServer`` of a ``SIPServerList``, with the number of its line."""
    return tuple(_numbered(_entries(document, "SIPServer")))


def parse_ftp(document: XmlNode | None) -> tuple[FtpServer, ...]:
    """Return the FTP servers of an ``FTPNotificationList``, without their passwords."""
    return tuple(
        FtpServer(
            number,
            enabled=node.flag("enabled"),
            server=_host(node),
            port=node.numeric("portNo") or None,
            user_name=node.text("userName"),
            anonymous=node.flag("annoyftp"),  # the element is spelled so
            encrypted=node.flag("useSSL"),
            pictures=node.flag("uploadPicture"),
            clips=node.flag("uploadVideoClip"),
        )
        for number, node in _numbered(_entries(document, "FTPNotification"))
    )


def parse_mail(document: XmlNode | None) -> tuple[MailSettings, ...]:
    """Return the e-mail settings of a ``mailingList``, without the passwords of the accounts.

    Or of a ``MailingNotificationList``, as a camera of before ISAPI writes them.
    """
    if notifications := _entries(document, "MailingNotification"):
        return tuple(_mail_notification(number, node) for number, node in _numbered(notifications))
    return tuple(
        MailSettings(
            number,
            enabled=node.flag("enabled"),
            server=_host(node.first("sender/smtp")),
            port=node.numeric("sender/smtp/portNo") or None,
            encrypted=_any(node.flag(f"sender/smtp/{name}") for name in _MAIL_ENCRYPTION),
            user_name=node.text("sender/smtp/accountName"),
            sender=node.text("sender/emailAddress"),
            recipients=tuple(
                address
                for receiver in node.all("receiverList/receiver")
                if (address := receiver.text("emailAddress"))
            ),
            pictures=node.flag("attachment/snapshot/enabled"),
        )
        for number, node in _numbered(_entries(document, "mailing"))
    )


def _mail_notification(number: int, node: XmlNode) -> MailSettings:
    """Return the e-mail settings of a ``MailingNotification``, flat but for its addresses."""
    addresses = node.first("EmailFormatExt") or node.first("EmailFormat") or node
    return MailSettings(
        number,
        server=_host(node),
        port=node.numeric("portNo") or None,
        encrypted=node.flag("sslEnable"),
        user_name=node.text("accountName"),
        sender=addresses.text("senderEmailAddress"),
        recipients=tuple(
            address
            for receiver in addresses.walk("receiverEmailAddress")
            if (address := receiver.text("EmailAddress") or receiver.value)
        ),
        pictures=node.flag("attachmentEnable"),
    )


def parse_snmp(document: XmlNode | None) -> Snmp | None:
    """Return which versions of SNMP are on (``SNMP``), without their community strings."""
    if document is None:
        return None
    return Snmp(
        v1=document.flag("SNMPv1c/enabled"),  # SNMP v1: the element has that "c"
        v2c=document.flag("SNMPv2c/enabled"),
        v3=document.flag("SNMPAdvanced/enabled"),
        port=document.numeric("listenPort") or None,
    )


def parse_enabled(document: XmlNode | None) -> bool | None:
    """Return whether a service is on (``SSH``, ``Telnetd``); None when the device has none."""
    return None if document is None else document.flag("enabled")


def parse_bandwidth(document: object) -> Bandwidth | None:
    """Return the traffic of a device now (``resourceStatistics``); None when it does not say."""
    if not isinstance(document, dict):
        return None
    streams = document.get("StreamingInformation")
    return Bandwidth(
        incoming=_number(document.get("inputBandwidth")),
        outgoing=_number(document.get("outputBandwidth")),
        streams=tuple(
            RemoteStream(
                address=_address(_text(stream.get("ipAddress")))
                or _address(_text(stream.get("ipv6Address"))),
                kind=_text(stream.get("moduleType")),
                kbps=_number(stream.get("bandwidth")),
            )
            for stream in (streams if isinstance(streams, list) else ())
            if isinstance(stream, dict)
        ),
    )


def _entries(document: XmlNode | None, name: str) -> list[XmlNode]:
    """Return the entries of a list by their name, or the document itself when it is one entry."""
    if document is None:
        return []
    return [document] if document.name.lower() == name.lower() else document.all(name)


def _numbered(nodes: Iterable[XmlNode]) -> Iterable[tuple[int, XmlNode]]:
    """Yield each entry with its id; one without an id cannot be named, and is left out."""
    return ((number, node) for node in nodes if (number := node.numeric("id")) is not None)


def _ip_settings(node: XmlNode | None) -> IpSettings:
    """Return the addresses of an ``IPAddress`` element."""
    if node is None:
        return IpSettings()
    written = (
        node.text("ipv6Address"),
        *(each.text("address") for each in node.all("Ipv6Mode/ipv6AddressList/v6Address")),
    )
    servers = (
        server.text(family)
        for name in ("PrimaryDNS", "SecondaryDNS")
        if (server := node.first(name))
        for family in ("ipAddress", "ipv6Address")
    )
    return IpSettings(
        addressing=_member(_ADDRESSING, node.text("addressingType"), Addressing.OTHER),
        address=_address(node.text("ipAddress")),
        netmask=_address(node.text("subnetMask")),
        gateway=_address(node.text("DefaultGateway/ipAddress")),
        ipv6=_addresses(written),
        ipv6_gateway=_address(node.text("DefaultGateway/ipv6Address")),
        dns=_addresses(servers),
    )


def _address(written: str | None) -> str | None:
    """Return an address as it is written; None when none is set (``0.0.0.0``, ``::``)."""
    if not written:
        return None
    try:
        return None if ip_address(written).is_unspecified else written
    except ValueError:
        return written  # spelled in a way Python refuses: still what the device says


def _addresses(written: Iterable[str | None]) -> tuple[str, ...]:
    """Return the addresses that are set, each once, in their order."""
    return tuple(dict.fromkeys(address for each in written if (address := _address(each))))


def _either_address(node: XmlNode | None) -> str | None:
    """Return the IPv4 address of an element or, without one, its IPv6 address."""
    if node is None:
        return None
    return _address(node.text("ipAddress")) or _address(node.text("ipv6Address"))


def _lan_address(document: XmlNode) -> str | None:
    """Return the router's local address in a document of the mapped ports."""
    return _either_address(document.first("natRouterLanAddr"))


def _host(node: XmlNode | None) -> str | None:
    """Return the server an element names, by the kind it says it uses: a name or an address."""
    if node is None:
        return None
    name, address = node.text("hostName"), _either_address(node)
    by_name = (node.text("addressingFormatType") or "").lower() == "hostname"
    return (name or address) if by_name else (address or name)


def _member[E](table: Mapping[str, E], written: str | None, other: E) -> E | None:
    """Return what a spelling names, its case ignored: ``other`` when unknown, None when missing."""
    return table.get(written.lower(), other) if written else None


def _says(written: str | None, *, yes: str, no: str) -> bool | None:
    """Return whether a text says ``yes`` or ``no``; None for another text, or none."""
    return {yes: True, no: False}.get((written or "").lower())


def _any(flags: Iterable[bool | None]) -> bool | None:
    """Return whether one of the flags is on; None when no flag is there."""
    known = [flag for flag in flags if flag is not None]
    return any(known) if known else None


def _usage(status: dict[str, Any], period: str) -> DataUsage:
    """Return the mobile data of a period (``today``, ``month``, ``year``)."""
    return DataUsage(
        total=_number(status.get(f"{period}UsedTrafficValue")),
        up=_number(status.get(f"{period}UsedUpstreamTrafficValue")),
        down=_number(status.get(f"{period}UsedDownstreamTrafficValue")),
    )
