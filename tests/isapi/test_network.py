"""How a device is connected: interfaces, Wi-Fi, mobile network, cloud, and what it reports to.

The answers below are made up, with the fields, the loose types and the gaps a device may send;
the interfaces, the cloud link, the SIP lines and SSH are also read from the captured devices.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import aiohttp
import pytest

from aiohikvision.isapi.wire.faults import DeviceRejected
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import parse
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
    RemoteAccess,
    RemoteStream,
    SimState,
    Snmp,
    Upnp,
    Wifi,
    WifiState,
)
from aiohikvision.parsers import network as parsers
from aiohikvision.services.network import Network, NetworkOverview
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer


type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]
type Open = Callable[[FakeIsapiDevice], Awaitable[Network]]

NETWORK = "/ISAPI/System/Network"
SECRET = "not-to-be-kept"
INTERFACES = """<NetworkInterfaceList version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">
<NetworkInterface><id>1</id>
<IPAddress><ipVersion>dual</ipVersion><addressingType>dynamic</addressingType>
<ipAddress>192.0.2.10</ipAddress><subnetMask>255.255.255.0</subnetMask>
<ipv6Address>fe80::1</ipv6Address><bitMask>64</bitMask>
<DefaultGateway><ipAddress>192.0.2.1</ipAddress><ipv6Address>::</ipv6Address></DefaultGateway>
<PrimaryDNS><ipAddress>192.0.2.1</ipAddress><ipv6Address>fe80::2</ipv6Address></PrimaryDNS>
<SecondaryDNS><ipAddress>0.0.0.0</ipAddress></SecondaryDNS>
<Ipv6Mode><ipv6AddressList><v6Address><id>1</id><address>fe80::1</address></v6Address>
<v6Address><id>2</id><address>2001:db8::10</address></v6Address><v6Address><id>3</id></v6Address>
</ipv6AddressList></Ipv6Mode></IPAddress>
<Discovery><UPnP><enabled>true</enabled></UPnP><ZeroConf><enabled>false</enabled></ZeroConf></Discovery>
<Link><MACAddress>00:00:5e:00:53:01</MACAddress><autoNegotiation>false</autoNegotiation>
<speed>1000</speed><duplex>full</duplex><MTU>1500</MTU></Link>
<defaultConnection>true</defaultConnection>
<EthernetPortList size="2"><EthernetPort><id>1</id><MACAddress>00:00:5e:00:53:02</MACAddress>
<status>connected</status><speed>1000</speed></EthernetPort>
<EthernetPort><id>2</id><status>disconnect</status><speed>0</speed></EthernetPort></EthernetPortList>
</NetworkInterface>
<NetworkInterface><id>2</id><macAddress>00:00:5e:00:53:03</macAddress>
<IPAddress><addressingType>bootp</addressingType><ipAddress>not an address</ipAddress></IPAddress>
<Link><speed>fast</speed><duplex>auto</duplex></Link></NetworkInterface>
<NetworkInterface><id>3</id></NetworkInterface>
<NetworkInterface><IPAddress/></NetworkInterface>
</NetworkInterfaceList>"""
BONDS = """<BondList><Bond><id>1</id><enabled>true</enabled><workMode>active-backup</workMode>
<primaryIf>1</primaryIf><slaveIfList><ethernetIfId>1</ethernetIfId><ethernetIfId>2</ethernetIfId>
<ethernetIfId/></slaveIfList><IPAddress><addressingType>apipa</addressingType>
<ipAddress>192.0.2.11</ipAddress></IPAddress></Bond></BondList>"""
WIRELESS = f"""<Wireless><enabled>true</enabled><channel>auto</channel><ssid>REDACTED</ssid>
<WirelessSecurity><securityMode>WPA2-personal</securityMode><WEP><EncryptionKeyList>
<encryptionKey>{SECRET}</encryptionKey></EncryptionKeyList></WEP>
<WPA><sharedKey>{SECRET}</sharedKey></WPA></WirelessSecurity></Wireless>"""
CONNECT_STATUS = """<WirelessConnectStatus><enabled>true</enabled><status>success</status>
<ssid>REDACTED 2</ssid><signalStrength>72</signalStrength><ipAddress>192.0.2.12</ipAddress>
</WirelessConnectStatus>"""
ACCESS_POINTS = """<accessPointList>
<accessPoint><id>1</id><ssid>weak</ssid><securityMode>disable</securityMode></accessPoint>
<accessPoint><id>2</id><ssid>near</ssid><channel>6</channel><speed>54</speed><signalStrength>90</signalStrength>
<securityMode>WPA2-personal</securityMode><connected>true</connected></accessPoint>
<accessPoint><id>3</id><ssid/><signalStrength>99</signalStrength></accessPoint></accessPointList>"""
DIAL = f"""<Dial><enabled>true</enabled><APNname>internet</APNname><Username>REDACTED</Username>
<Password>{SECRET}</Password><pinCode>{SECRET}</pinCode></Dial>"""
DIAL_STATUS = """<Dialstatus><RealtimeMode>LTE</RealtimeMode><UIMInfo>VALID</UIMInfo>
<SignalStrength>23</SignalStrength><Dialstat>success</Dialstat>
<IpAddress><ipAddress>198.51.100.7</ipAddress></IpAddress><operator>REDACTED</operator>
<registrationStatus>true</registrationStatus></Dialstatus>"""
TRAFFIC = """{"TrafficMonitorStatus": {"remainTrafficValue": "512.5", "trafficValue": 1024,
"todayUsedTrafficValue": 3.25, "todayUsedUpstreamTrafficValue": 3, "todayUsedDownstreamTrafficValue": 0.25,
"monthUsedTrafficValue": 511.5, "enabled": "true", "packageType": "month", "alertValue": 80}}"""
DDNS = f"""<DDNSList><DDNS><id>1</id><enabled>true</enabled><provider>IPServer</provider>
<serverAddress><addressingFormatType>ipaddress</addressingFormatType><hostName>old.example.com</hostName>
<ipAddress>203.0.113.5</ipAddress></serverAddress><portNo>80</portNo>
<deviceDomainName>door.example.com</deviceDomainName><userName>REDACTED</userName>
<password>{SECRET}</password></DDNS><DDNS><id>2</id><provider>NO-IP</provider></DDNS></DDNSList>"""
UPNP_PORTS = """<ports><enabled>true</enabled><mapmode>manual</mapmode>
<natRouterLanAddr><ipVersion>v4</ipVersion><ipAddress>192.0.2.1</ipAddress></natRouterLanAddr>
<portList><port><id>1</id><enabled>true</enabled><internalPort>HTTP</internalPort><externalPort>8080</externalPort></port>
<port><id>2</id><enabled>true</enabled><internalPort>rtsp</internalPort><externalPort>554</externalPort></port>
<port><id>3</id><enabled>false</enabled></port></portList></ports>"""
UPNP_STATUS = """<portsStatus><enabled>true</enabled>
<natRouterLanAddr><ipAddress>0.0.0.0</ipAddress></natRouterLanAddr>
<natRouterWanAddr><ipVersion>v6</ipVersion><ipv6Address>2001:db8::1</ipv6Address></natRouterWanAddr>
<portStatusList><portStatus><id>1</id><enabled>true</enabled><internalPort>http</internalPort>
<externalPort>8080</externalPort><status>active</status></portStatus>
<portStatus><id>2</id><enabled>true</enabled><internalPort>rtsp</internalPort>
<externalPort>554</externalPort><status>conflict</status></portStatus></portStatusList></portsStatus>"""
CLOUD = f"""<EZVIZ><enabled>true</enabled><registerStatus>false</registerStatus>
<serverAddress><addressingFormatType>hostname</addressingFormatType><hostName>cloud.example.com</hostName>
<ipAddress>203.0.113.9</ipAddress></serverAddress><verificationCode>{SECRET}</verificationCode>
<offlineStatus>secretKeyInvalid</offlineStatus><operateCode>{SECRET}</operateCode>
<streamEncrypteEnabled>true</streamEncrypteEnabled><bindStatus>unbind</bindStatus></EZVIZ>"""
FTP = f"""<FTPNotificationList><FTPNotification><id>1</id><enabled>true</enabled><useSSL>false</useSSL>
<addressingFormatType>ipaddress</addressingFormatType><ipAddress>192.0.2.30</ipAddress><portNo>21</portNo>
<userName>REDACTED</userName><password>{SECRET}</password><annoyftp>false</annoyftp>
<uploadPicture>true</uploadPicture><uploadVideoClip>false</uploadVideoClip></FTPNotification>
<FTPNotification><id>2</id><enabled>false</enabled><addressingFormatType>ipaddress</addressingFormatType>
<ipAddress>0.0.0.0</ipAddress><portNo>0</portNo></FTPNotification></FTPNotificationList>"""
MAIL = f"""<mailingList><mailing><id>1</id><enabled>true</enabled><sender><name>REDACTED</name>
<emailAddress>door@example.com</emailAddress><smtp><enableAuthorization>true</enableAuthorization>
<enableSSL>false</enableSSL><addressingFormatType>hostname</addressingFormatType>
<hostName>smtp.example.com</hostName><portNo>587</portNo><accountName>REDACTED</accountName>
<password>{SECRET}</password><enableTLS>true</enableTLS><startTLS>true</startTLS></smtp></sender>
<receiverList><receiver><id>1</id><name>REDACTED</name><emailAddress>home@example.com</emailAddress></receiver>
<receiver><id>2</id><name/><emailAddress/></receiver></receiverList>
<attachment><snapshot><enabled>true</enabled><interval>2</interval></snapshot></attachment></mailing>
</mailingList>"""
SNMP = f"""<SNMP><SNMPv1c><enabled>false</enabled></SNMPv1c>
<SNMPv2c><enabled>true</enabled><communityString>{SECRET}</communityString></SNMPv2c>
<SNMPAdvanced><enabled>false</enabled></SNMPAdvanced><listenPort>161</listenPort></SNMP>"""
BANDWIDTH = """{"inputBandwidth": 20480.5, "outputBandwidth": "4096", "StreamingInformation": [
{"moduleType": "remoteStreaming", "ipAddress": "192.0.2.40", "bandwidth": 4096.0},
{"moduleType": "remotePlayBack", "ipAddress": "", "ipv6Address": "2001:db8::40", "bandwidth": true},
"not a stream"]}"""

ANSWERS = {
    "interfaces": INTERFACES,
    "Bond": BONDS,
    "interfaces/2/wireless": WIRELESS,
    "interfaces/2/wireless/connectStatus": CONNECT_STATUS,
    "interfaces/2/wireless/accessPointList": ACCESS_POINTS,
    "WirelessDial/Interfaces": (
        "<WirelessDialInterfaceList><WirelessDialInterface><id>1</id></WirelessDialInterface>"
        "</WirelessDialInterfaceList>"
    ),
    "WirelessDial/Interfaces/1/dial": DIAL,
    "WirelessDial/Interfaces/1/dialstatus": DIAL_STATUS,
    "WirelessDial/Interfaces/1/trafficMonitor/status?format=json": TRAFFIC,
    "DDNS": DDNS,
    "UPnP": "<UPnP><enabled>true</enabled></UPnP>",
    "UPnP/ports": UPNP_PORTS,
    "UPnP/ports/status": UPNP_STATUS,
    "EZVIZ": CLOUD,
    "ftp": FTP,
    "mailing": MAIL,
    "ssh": "<SSH><enabled>true</enabled></SSH>",
    "telnetd": "<Telnetd><enabled>false</enabled></Telnetd>",
    "SNMP": SNMP,
    "resourceStatistics?format=json": BANDWIDTH,
}

INTERFACE = NetworkInterface(
    1,
    ip=IpSettings(
        addressing=Addressing.DHCP,
        address="192.0.2.10",
        netmask="255.255.255.0",
        gateway="192.0.2.1",
        ipv6=("fe80::1", "2001:db8::10"),
        ipv6_gateway=None,
        dns=("192.0.2.1", "fe80::2"),
    ),
    mac="00:00:5e:00:53:01",
    speed=1000,
    full_duplex=True,
    auto_negotiation=False,
    mtu=1500,
    default=True,
    upnp_discovery=True,
    zeroconf=False,
    ports=(
        EthernetPort(1, mac="00:00:5e:00:53:02", connected=True, speed=1000),
        EthernetPort(2, connected=False),
    ),
)
WIFI = Wifi(
    2,
    enabled=True,
    state=WifiState.CONNECTED,
    ssid="REDACTED 2",
    signal=72,
    address="192.0.2.12",
    security="WPA2-personal",
    channel="auto",
)
MOBILE = MobileNetwork(
    1,
    enabled=True,
    state=DialState.CONNECTED,
    sim=SimState.VALID,
    technology="LTE",
    signal=23,
    operator="REDACTED",
    registered=True,
    address="198.51.100.7",
    apn="internet",
    data=MobileData(
        monitored=True,
        plan="month",
        allowance=1024,
        remaining=512.5,
        alert_percent=80,
        today=DataUsage(total=3.25, up=3, down=0.25),
        month=DataUsage(total=511.5),
    ),
)


@pytest.fixture
async def open_network(serve: Serve) -> AsyncIterator[Open]:
    """Yield what serves a fake device and returns its network service."""
    async with aiohttp.ClientSession() as session:

        async def opened(fake: FakeIsapiDevice) -> Network:
            server = await serve(fake)
            return Network(
                IsapiLink(session, Endpoint("127.0.0.1", server.port), fake.username, fake.password)
            )

        yield opened


def connected_device() -> FakeIsapiDevice:
    """Return a fake device that has every part of the network, as no real one does."""
    fake = FakeIsapiDevice("door_station")
    fake.documents.update({f"{NETWORK}/{path}": text for path, text in ANSWERS.items()})
    return fake


async def test_the_overview_reads_every_part(open_network: Open) -> None:
    fake = connected_device()
    network = await open_network(fake)
    overview = await network.overview()

    assert [interface.id for interface in overview.interfaces] == [1, 2, 3]
    assert overview.interfaces[0] == INTERFACE
    assert overview.bonds == (
        Bond(
            1,
            enabled=True,
            mode="active-backup",
            primary="1",
            members=("1", "2"),
            ip=IpSettings(addressing=Addressing.LINK_LOCAL, address="192.0.2.11"),
        ),
    )
    assert overview.wifi == (WIFI,)
    assert overview.mobile == (MOBILE,)
    assert overview.cloud == CloudLink(
        enabled=True,
        registered=False,
        bound=False,
        server="cloud.example.com",
        offline_reason="secretKeyInvalid",
        encrypted=True,
    )
    assert overview.cloud.online is False
    assert overview.ddns == (
        Ddns(1, enabled=True, provider="IPServer", server="203.0.113.5", port=80, domain="door.example.com"),
        Ddns(2, provider="NO-IP"),
    )
    assert overview.upnp == Upnp(
        enabled=True,
        automatic=False,
        router="192.0.2.1",
        external_address="2001:db8::1",
        ports=(
            PortMapping(1, "http", 8080, enabled=True, state=PortMappingState.ACTIVE),
            PortMapping(2, "rtsp", 554, enabled=True, state=PortMappingState.CONFLICT),
            PortMapping(3, enabled=False),
        ),
    )
    assert [port.service for port in overview.upnp.exposed] == ["http"]
    assert [(line.line, line.enabled, line.server) for line in overview.sip] == [
        (1, True, "192.0.2.20"),
        (2, False, ""),
    ]
    assert overview.ftp == (
        FtpServer(
            1,
            enabled=True,
            server="192.0.2.30",
            port=21,
            user_name="REDACTED",
            anonymous=False,
            encrypted=False,
            pictures=True,
            clips=False,
        ),
        FtpServer(2, enabled=False),
    )
    assert overview.mail == (
        MailSettings(
            1,
            enabled=True,
            server="smtp.example.com",
            port=587,
            encrypted=True,
            user_name="REDACTED",
            sender="door@example.com",
            recipients=("home@example.com",),
            pictures=True,
        ),
    )
    assert overview.remote_access == RemoteAccess(
        ssh=True, telnet=False, snmp=Snmp(v1=False, v2c=True, v3=False, port=161)
    )

    assert SECRET not in repr(overview)
    assert {method for method, _ in fake.requests} == {"GET"}
    assert not [path for _, path in fake.requests if "accessPointList" in path or "test" in path]


async def test_the_wifi_alone_and_the_networks_in_reach(open_network: Open) -> None:
    network = await open_network(connected_device())
    assert await network.wifi() == (WIFI,)
    assert await network.access_points(2) == (
        AccessPoint("near", signal=90, security="WPA2-personal", channel="6", speed=54, connected=True),
        AccessPoint("weak", security="disable"),
    )
    assert await network.access_points(1) == ()


async def test_the_traffic_of_a_device(open_network: Open) -> None:
    network = await open_network(connected_device())
    assert await network.bandwidth() == Bandwidth(
        incoming=20480.5,
        outgoing=4096,
        streams=(
            RemoteStream("192.0.2.40", "remoteStreaming", 4096),
            RemoteStream("2001:db8::40", "remotePlayBack"),
        ),
    )


async def test_a_device_without_any_of_it(open_network: Open) -> None:
    fake = FakeIsapiDevice("nvr")
    for part in ("interfaces", "EZVIZ"):
        fake.overrides[f"{NETWORK}/{part}"] = (
            403,
            "<ResponseStatus><statusCode>4</statusCode></ResponseStatus>",
        )
    network = await open_network(fake)
    assert await network.overview() == NetworkOverview()
    assert await network.bandwidth() is None
    # What it does not have is asked once
    asked = len(fake.requests)
    assert await network.overview() == NetworkOverview()
    assert len(fake.requests) == asked


async def test_a_fault_of_a_part_the_device_has_is_raised(open_network: Open) -> None:
    fake = connected_device()
    network = await open_network(fake)
    await network.overview()
    fake.overrides[f"{NETWORK}/EZVIZ"] = (
        500,
        "<ResponseStatus><statusCode>3</statusCode><subStatusCode>deviceError</subStatusCode></ResponseStatus>",
    )
    with pytest.raises(DeviceRejected):
        await network.overview()


async def test_the_captured_devices(open_network: Open) -> None:
    recorder = await (await open_network(FakeIsapiDevice("nvr"))).overview()
    (interface,) = recorder.interfaces
    assert (interface.ip.address, interface.ip.gateway) == ("198.51.100.12", "198.51.100.1")
    assert interface.ip.ipv6 == ("fe80::1", "fd00::10")
    assert interface.speed is None  # it writes 0, with its link up
    assert recorder.cloud is not None
    assert (recorder.cloud.online, recorder.cloud.bound) == (True, True)
    assert "ABCDEF" not in repr(recorder)  # its verification code
    assert recorder.bonds == ()

    camera = await (await open_network(FakeIsapiDevice("camera_g2"))).overview()
    assert camera.interfaces[0].ip.addressing is Addressing.STATIC
    assert camera.interfaces[0].ip.gateway is None
    assert camera.interfaces[0].ip.dns == ("198.51.100.1",)
    assert camera.cloud is not None
    assert (camera.cloud.online, camera.cloud.bound) == (False, None)

    door = await (await open_network(FakeIsapiDevice("door_station"))).overview()
    assert [line.line for line in door.sip] == [1, 2]
    assert door.remote_access == RemoteAccess(ssh=False)


def test_missing_and_unknown_values_of_the_interfaces() -> None:
    first, second, third = parsers.parse_interfaces(parse(INTERFACES))
    assert first == INTERFACE
    assert second == NetworkInterface(
        2,
        ip=IpSettings(addressing=Addressing.OTHER, address="not an address"),
        mac="00:00:5e:00:53:03",
    )
    assert third == NetworkInterface(3)
    assert parsers.parse_interfaces(None) == ()


def test_a_wifi_told_by_one_document_only() -> None:
    assert parsers.parse_wifi(1, None, None) is None
    assert parsers.parse_wifi(1, parse(WIRELESS), None) == Wifi(
        1, enabled=True, ssid="REDACTED", security="WPA2-personal", channel="auto"
    )
    assert parsers.parse_wifi(1, None, parse("<WirelessConnectStatus/>")) == Wifi(1)
    for written, state in {
        "connecting": WifiState.CONNECTING,
        "FAIL": WifiState.FAILED,
        "nomodule": WifiState.NO_MODULE,
        "asleep": WifiState.OTHER,
    }.items():
        status = parse(f"<WirelessConnectStatus><status>{written}</status></WirelessConnectStatus>")
        assert parsers.parse_wifi(1, None, status) == Wifi(1, state=state)


def test_a_single_entry_without_its_list() -> None:
    entry = parse("<WirelessDialInterface><id>1</id></WirelessDialInterface>")
    assert parsers.parse_mobile_ids(entry) == (1,)
    assert parsers.parse_mail(parse("<mailing><id>1</id></mailing>")) == (MailSettings(1),)


def test_a_mobile_network_that_says_little() -> None:
    assert parsers.parse_mobile(1, None, None, None) == MobileNetwork(1)
    assert parsers.parse_mobile(1, parse("<Dial/>"), parse("<Dialstatus/>"), {}) == MobileNetwork(1)
    status = parse("<Dialstatus><Dialstat>unknown</Dialstat><UIMInfo>UNKNOWN</UIMInfo></Dialstatus>")
    unknown = parsers.parse_mobile(1, None, status, "no object")
    assert (unknown.state, unknown.sim) == (DialState.OTHER, SimState.OTHER)
    loose = {"alertValue": "much", "trafficValue": "nan", "enabled": 1, "packageType": " "}
    assert parsers.parse_mobile_data({"TrafficMonitorStatus": loose}) == MobileData()


def test_upnp_told_by_some_of_its_documents() -> None:
    assert parsers.parse_upnp(None, None, None) is None
    assert parsers.parse_upnp(parse("<UPnP/>"), None, None) == Upnp()
    only_status = parsers.parse_upnp(None, None, parse(UPNP_STATUS))
    assert only_status is not None
    assert [(port.service, port.state) for port in only_status.ports] == [
        ("http", PortMappingState.ACTIVE),
        ("rtsp", PortMappingState.CONFLICT),
    ]
    assert only_status.router is None
    only_ports = parsers.parse_upnp(None, parse(UPNP_PORTS), None)
    assert only_ports is not None
    assert (only_ports.enabled, only_ports.exposed) == (True, ())


def test_whether_snmp_is_on() -> None:
    assert Snmp(v1=False, v2c=False, v3=False).enabled is False
    assert Snmp(v3=True).enabled is True
    assert Snmp(v3=False).enabled is None  # the other versions are not told
    assert parsers.parse_snmp(parse("<SNMP><SNMPv2c/></SNMP>")) == Snmp()


def test_whether_the_cloud_is_on() -> None:
    assert CloudLink().online is None
    assert CloudLink(enabled=True, registered=True).online is True
    assert CloudLink(enabled=False, registered=True).online is False


def test_a_bandwidth_without_its_streams() -> None:
    assert parsers.parse_bandwidth({"inputBandwidth": None}) == Bandwidth()
    assert parsers.parse_bandwidth([]) is None
