"""How a device is connected: its interfaces, Wi-Fi, mobile network, cloud, and what it reports to.

Everything here is read only. Passwords, Wi-Fi keys, verification codes and community strings
are left out of every model: a document that carries one is read without it.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from aiohikvision.models._coded import CodedEnum, coded


@coded(STATIC=1, DHCP=2, LINK_LOCAL=3, OTHER=4)
class Addressing(CodedEnum):
    """Where the IPv4 address of an interface comes from."""

    STATIC = "static"
    """Set by hand."""
    DHCP = "dhcp"
    """Given by a DHCP server (``dynamic``)."""
    LINK_LOCAL = "link_local"
    """Chosen by the device itself, without a server (``apipa``)."""
    OTHER = "other"
    """A way this library does not know."""


@coded(CONNECTED=1, CONNECTING=2, FAILED=3, NO_MODULE=4, OTHER=5)
class WifiState(CodedEnum):
    """Whether a device is on its Wi-Fi network."""

    CONNECTED = "connected"
    """On the network (``success``)."""
    CONNECTING = "connecting"
    """Joining it."""
    FAILED = "failed"
    """It could not join (``fail``)."""
    NO_MODULE = "no_module"
    """The device has no Wi-Fi module (``nomodule``)."""
    OTHER = "other"
    """A state this library does not know."""


@coded(
    CONNECTED=1,
    DIALING=2,
    DISCONNECTED=3,
    DIAL_ERROR=4,
    AUTHENTICATION_FAILED=5,
    INVALID_NUMBER=6,
    TIMEOUT=7,
    MODEM_ERROR=8,
    SIM_ERROR=9,
    NETWORK_ERROR=10,
    OTHER=11,
)
class DialState(CodedEnum):
    """Whether a device is on the mobile network, and what keeps it off."""

    CONNECTED = "connected"
    """Dialed, on the network (``success``)."""
    DIALING = "dialing"
    """Dialing now."""
    DISCONNECTED = "disconnected"
    """Not dialed (``disconnect``)."""
    DIAL_ERROR = "dial_error"
    """The dialing itself went wrong (``shmError``)."""
    AUTHENTICATION_FAILED = "authentication_failed"
    """The operator refused the account (``certificationFailure``)."""
    INVALID_NUMBER = "invalid_number"
    """The number to dial has characters it may not have (``invalidDialingCharacters``)."""
    TIMEOUT = "timeout"
    """The network did not answer in time (``networkTimeout``)."""
    MODEM_ERROR = "modem_error"
    """The mobile module has a fault (``wirelessModemError``)."""
    SIM_ERROR = "sim_error"
    """The SIM card has a fault (``SIMError``)."""
    NETWORK_ERROR = "network_error"
    """The network has a fault (``networkError``)."""
    OTHER = "other"
    """A state this library does not know, or the device does not (``unknown``)."""


@coded(
    VALID=1,
    INVALID=2,
    ROAMING=3,
    ABSENT=4,
    WRONG_PIN=5,
    NO_SERVICE=6,
    EMERGENCY_ONLY=7,
    PIN_LOCKED=8,
    OTHER=9,
)
class SimState(CodedEnum):
    """The state of the SIM card of a device."""

    VALID = "valid"
    """It works."""
    INVALID = "invalid"
    """The network does not take it (``NOVALID``)."""
    ROAMING = "roaming"
    """It works on another operator's network (``ROAM``)."""
    ABSENT = "absent"
    """There is none (``NOEXIST``)."""
    WRONG_PIN = "wrong_pin"
    """The PIN the device has for it is wrong (``WRONGPINCODE``)."""
    NO_SERVICE = "no_service"
    """No network serves it here (``NONETWORKSERVICE``)."""
    EMERGENCY_ONLY = "emergency_only"
    """Only emergency calls are possible (``ONLYSUPPORTEMERGENCYCALL``)."""
    PIN_LOCKED = "pin_locked"
    """Too many wrong PINs locked it (``PINCODELOCKED``)."""
    OTHER = "other"
    """A state this library does not know, or the device does not (``UNKNOWN``)."""


@coded(ACTIVE=1, INACTIVE=2, CONFLICT=3, OTHER=4)
class PortMappingState(CodedEnum):
    """Whether the router forwards a port to the device."""

    ACTIVE = "active"
    """The port is open on the router."""
    INACTIVE = "inactive"
    """The router does not forward it."""
    CONFLICT = "conflict"
    """The router already forwards that port to another device."""
    OTHER = "other"
    """A state this library does not know."""


@dataclass(frozen=True, slots=True)
class IpSettings:
    """The addresses of an interface. An address not set (``0.0.0.0``, ``::``) is None or left out."""

    addressing: Addressing | None = None
    """Where the IPv4 address comes from."""
    address: str | None = None
    """The IPv4 address."""
    netmask: str | None = None
    """The IPv4 netmask, as ``255.255.255.0``."""
    gateway: str | None = None
    """The IPv4 router."""
    ipv6: tuple[str, ...] = ()
    """Every IPv6 address, the interface's main one first, without their prefix lengths."""
    ipv6_gateway: str | None = None
    """The IPv6 router."""
    dns: tuple[str, ...] = ()
    """The name servers, the primary first."""


@dataclass(frozen=True, slots=True)
class EthernetPort:
    """A network socket of a device that has several on one interface."""

    id: int
    """Its number, from 1."""
    mac: str | None = None
    """Its MAC address."""
    connected: bool | None = None
    """Whether a cable links it to something; None when the device does not say."""
    speed: int | None = None
    """Its speed in Mbit/s; None when the device does not say, or says 0."""


@dataclass(frozen=True, slots=True)
class NetworkInterface:
    """A network interface of a device (``/ISAPI/System/Network/interfaces``)."""

    id: int
    """Its number, from 1: the one the paths of its Wi-Fi name."""
    ip: IpSettings = field(default_factory=IpSettings)
    """Its addresses."""
    mac: str | None = None
    """Its MAC address, as the device writes it."""
    speed: int | None = None
    """Its speed in Mbit/s; None when the device does not say, or says 0.

    Some cameras that negotiate it write 10 here whatever they negotiated: with
    ``auto_negotiation``, do not take it for the speed of the link."""
    full_duplex: bool | None = None
    """Whether it sends and receives at once; as uncertain as ``speed`` with ``auto_negotiation``."""
    auto_negotiation: bool | None = None
    """Whether it agrees on its speed with the switch."""
    mtu: int | None = None
    """The largest packet it sends, in bytes."""
    default: bool | None = None
    """Whether the device prefers it to its other interfaces; None when it does not say."""
    upnp_discovery: bool | None = None
    """Whether the network finds the device by UPnP (not the ports of :class:`Upnp`)."""
    zeroconf: bool | None = None
    """Whether the network finds the device by zeroconf."""
    ports: tuple[EthernetPort, ...] = ()
    """Its sockets, when the device lists them."""


@dataclass(frozen=True, slots=True)
class Bond:
    """Several interfaces working as one (``/ISAPI/System/Network/Bond``)."""

    id: int
    """Its number, from 1."""
    enabled: bool | None = None
    """Whether the interfaces are bonded."""
    mode: str | None = None
    """How they share the traffic: ``balance-rr`` (in turns), ``active-backup`` (one spare)…"""
    primary: str | None = None
    """The id of the interface of the default route."""
    members: tuple[str, ...] = ()
    """The ids of its interfaces."""
    ip: IpSettings = field(default_factory=IpSettings)
    """Its addresses."""


@dataclass(frozen=True, slots=True)
class Wifi:
    """The Wi-Fi of an interface: the network it is set to join, and whether it has."""

    interface: int
    """The id of the interface."""
    enabled: bool | None = None
    """Whether the Wi-Fi is on."""
    state: WifiState | None = None
    """Whether it is connected; None when the device has no ``connectStatus``."""
    ssid: str | None = None
    """The name of the network."""
    signal: int | None = None
    """The strength of the signal, 0 to 100."""
    address: str | None = None
    """The address it has on the network."""
    security: str | None = None
    """How the network is protected: ``WPA2-personal``, ``disable`` (open)…"""
    channel: str | None = None
    """The radio channel it is set to: a number, or ``auto``."""


@dataclass(frozen=True, slots=True)
class AccessPoint:
    """A Wi-Fi network in reach of a device."""

    ssid: str
    """Its name."""
    signal: int | None = None
    """The strength of its signal, 0 to 100."""
    security: str | None = None
    """How it is protected: ``WPA2-personal``, ``disable`` (open)…"""
    channel: str | None = None
    """Its radio channel."""
    speed: int | None = None
    """Its speed in Mbit/s."""
    connected: bool | None = None
    """Whether the device is on it."""


@dataclass(frozen=True, slots=True)
class DataUsage:
    """The mobile data used in a period, in megabytes; None where the device does not say."""

    total: float | None = None
    up: float | None = None
    """Sent by the device."""
    down: float | None = None
    """Received by it."""


@dataclass(frozen=True, slots=True)
class MobileData:
    """The mobile data a device used and has left."""

    monitored: bool | None = None
    """Whether the device counts it."""
    plan: str | None = None
    """The period of the data plan: ``day``, ``month`` or ``year``."""
    allowance: float | None = None
    """The data of the plan, in megabytes."""
    remaining: float | None = None
    """What is left of it, in megabytes."""
    alert_percent: int | None = None
    """The share of the plan at which the device warns, in percent."""
    today: DataUsage = field(default_factory=DataUsage)
    month: DataUsage = field(default_factory=DataUsage)
    year: DataUsage = field(default_factory=DataUsage)


@dataclass(frozen=True, slots=True)
class MobileNetwork:
    """A mobile connection of a device (3G, 4G…)."""

    id: int
    """The number of its interface among the mobile ones, from 1."""
    enabled: bool | None = None
    """Whether the device dials."""
    state: DialState | None = None
    """Whether it is connected, or what keeps it from it."""
    sim: SimState | None = None
    """The state of its SIM card."""
    technology: str | None = None
    """What it is connected by, as the device writes it: ``LTE``, ``WCDMA``, ``GPRS``…"""
    signal: int | None = None
    """The strength of the signal, as the device writes it: its scale is not known."""
    operator: str | None = None
    """The network's operator."""
    registered: bool | None = None
    """Whether the network has registered the device."""
    address: str | None = None
    """Its address on the mobile network."""
    apn: str | None = None
    """The access point name it dials with."""
    data: MobileData | None = None
    """What it used of its data plan; None when the device does not count it."""


@dataclass(frozen=True, slots=True)
class Ddns:
    """A dynamic DNS service a device is set to keep its address at."""

    id: int
    """Its number, from 1."""
    enabled: bool | None = None
    """Whether the device uses it. Whether the service took its address is not told."""
    provider: str | None = None
    """The service: ``DynDNS``, ``NO-IP``, ``HiDDNS``, ``IPServer``…"""
    server: str | None = None
    """The address of the service, when it is one of the user's own."""
    port: int | None = None
    """Its port."""
    domain: str | None = None
    """The name the device is reached by."""


@dataclass(frozen=True, slots=True)
class PortMapping:
    """A port of the device the router is asked to forward."""

    id: int
    """Its number, from 1."""
    service: str | None = None
    """What listens there, in lower case: ``http``, ``https``, ``rtsp``, ``admin`` (the SDK)…"""
    external_port: int | None = None
    """The port on the router."""
    enabled: bool | None = None
    """Whether the device asks for it."""
    state: PortMappingState | None = None
    """Whether the router forwards it; None when the device does not say."""


@dataclass(frozen=True, slots=True)
class Upnp:
    """The ports a device asks the router to open to the internet, by UPnP."""

    enabled: bool | None = None
    """Whether it asks."""
    automatic: bool | None = None
    """Whether the device chooses the ports (``auto``) rather than the user (``manual``)."""
    router: str | None = None
    """The router's address on the local network."""
    external_address: str | None = None
    """The router's address on the internet."""
    ports: tuple[PortMapping, ...] = ()
    """Each port."""

    @property
    def exposed(self) -> tuple[PortMapping, ...]:
        """The ports the router forwards now: what the internet reaches."""
        return tuple(port for port in self.ports if port.state is PortMappingState.ACTIVE)


@dataclass(frozen=True, slots=True)
class CloudLink:
    """The link of a device to Hik-Connect (EZVIZ), without its verification code."""

    enabled: bool | None = None
    """Whether the device uses the cloud."""
    registered: bool | None = None
    """Whether it is online there now."""
    bound: bool | None = None
    """Whether an account has added it; None when the device does not say."""
    server: str | None = None
    """The server it registers with."""
    offline_reason: str | None = None
    """Why it is offline, when it says: ``secretKeyInvalid`` (its verification code is refused)."""
    encrypted: bool | None = None
    """Whether the streams it sends through the cloud are encrypted."""

    @property
    def online(self) -> bool | None:
        """Whether the device is reached through the cloud now; None when it does not say."""
        return False if self.enabled is False else self.registered


@dataclass(frozen=True, slots=True)
class FtpServer:
    """An FTP server a device sends its pictures to, without its password."""

    id: int
    """Its number, from 1."""
    enabled: bool | None = None
    """Whether the device sends to it."""
    server: str | None = None
    """Its address; None when none is set."""
    port: int | None = None
    """Its port."""
    user_name: str | None = None
    """The account the device logs in with."""
    anonymous: bool | None = None
    """Whether it logs in without an account."""
    encrypted: bool | None = None
    """Whether the connection uses TLS."""
    pictures: bool | None = None
    """Whether the pictures of the events are sent."""
    clips: bool | None = None
    """Whether the video clips of the events are sent."""


@dataclass(frozen=True, slots=True)
class MailSettings:
    """How a device sends e-mail about its events, without the password of the account."""

    id: int
    """Its number, from 1."""
    enabled: bool | None = None
    """Whether it sends any; None when the device does not say."""
    server: str | None = None
    """The SMTP server; None when none is set."""
    port: int | None = None
    """Its port."""
    encrypted: bool | None = None
    """Whether the connection uses TLS or SSL, from the start or after ``STARTTLS``."""
    user_name: str | None = None
    """The account it logs in with."""
    sender: str | None = None
    """The address it writes from."""
    recipients: tuple[str, ...] = ()
    """The addresses it writes to."""
    pictures: bool | None = None
    """Whether it attaches pictures."""


@dataclass(frozen=True, slots=True)
class Snmp:
    """Which versions of SNMP a device answers, without their community strings and users."""

    v1: bool | None = None
    v2c: bool | None = None
    v3: bool | None = None
    port: int | None = None
    """The port it listens on."""

    @property
    def enabled(self) -> bool | None:
        """Whether any version is on; None when none is known to be and one is not told."""
        versions = (self.v1, self.v2c, self.v3)
        return True if True in versions else None if None in versions else False


@dataclass(frozen=True, slots=True)
class RemoteAccess:
    """The ways into a device for its maintenance; None for each it does not have."""

    ssh: bool | None = None
    """Whether SSH is on."""
    telnet: bool | None = None
    """Whether telnet is on."""
    snmp: Snmp | None = None
    """SNMP, which lets a network tool watch it."""


@dataclass(frozen=True, slots=True)
class RemoteStream:
    """A stream a device is sending to somebody."""

    address: str | None = None
    """Who receives it."""
    kind: str | None = None
    """``remoteStreaming`` (live) or ``remotePlayBack`` (a recording)."""
    kbps: float | None = None
    """The bandwidth it takes, in kbit/s."""


@dataclass(frozen=True, slots=True)
class Bandwidth:
    """The traffic of a device now, in kbit/s; None where it does not say."""

    incoming: float | None = None
    """What it receives: on a recorder, the streams of its cameras."""
    outgoing: float | None = None
    """What it sends: the live streams and recordings watched from afar."""
    streams: tuple[RemoteStream, ...] = ()
    """Each stream it sends, when it lists them."""
