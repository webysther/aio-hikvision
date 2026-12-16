"""How a device is connected: interfaces, Wi-Fi, mobile network, cloud, and what it reports to.

Only reads: a wrong network setting puts a device out of reach, so none is written here. What
does not risk that (the cloud, the e-mail, the FTP servers) has its methods, not implemented
yet. A part the device does not have is None or empty. No password, Wi-Fi key, verification
code nor community string is kept from what is read.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from aiohikvision.models.network import (
    Bond,
    CloudLink,
    Ddns,
    FtpServer,
    MailSettings,
    MobileNetwork,
    NetworkInterface,
    RemoteAccess,
    Upnp,
    Wifi,
)
from aiohikvision.parsers.network import (
    BANDWIDTH,
    INTERFACES,
    MOBILE,
    NETWORK,
    parse_access_points,
    parse_bandwidth,
    parse_bonds,
    parse_cloud,
    parse_ddns,
    parse_enabled,
    parse_ftp,
    parse_interface_ddns,
    parse_interfaces,
    parse_mail,
    parse_mobile,
    parse_mobile_ids,
    parse_sip_lines,
    parse_snmp,
    parse_upnp,
    parse_wifi,
)
from aiohikvision.services.intercom.voip import VoipLine, parse_voip_line
from aiohikvision.uncovered import not_yet

if TYPE_CHECKING:
    from collections.abc import Iterable

    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.isapi.wire.xmlview import XmlNode
    from aiohikvision.models.network import AccessPoint, Bandwidth


@dataclass(frozen=True, slots=True)
class NetworkOverview:
    """How a device is connected, in one read: None or empty for each part it does not have."""

    interfaces: tuple[NetworkInterface, ...] = ()
    bonds: tuple[Bond, ...] = ()
    wifi: tuple[Wifi, ...] = ()
    mobile: tuple[MobileNetwork, ...] = ()
    cloud: CloudLink | None = None
    ddns: tuple[Ddns, ...] = ()
    upnp: Upnp | None = None
    sip: tuple[VoipLine, ...] = ()
    ftp: tuple[FtpServer, ...] = ()
    mail: tuple[MailSettings, ...] = ()
    remote_access: RemoteAccess = field(default_factory=RemoteAccess)


class Network:
    """How a device is connected, read over its link."""

    def __init__(self, link: IsapiLink) -> None:
        """Talk to the device through its link."""
        self.link = link

    async def overview(self) -> NetworkOverview:
        """Return how the device is connected: every part below, read at once.

        Left out are the Wi-Fi networks in reach (:meth:`access_points`), which make the device
        scan, and its traffic (:meth:`bandwidth`), which changes all the time. A part the
        device does not have is asked once, not again by the next overview.
        """
        interfaces = await self.interfaces()
        (bonds, wifi, mobile, cloud, ddns), (upnp, sip, ftp, mail, remote_access) = await asyncio.gather(
            asyncio.gather(self.bonds(), self._wifi(interfaces), self.mobile(), self.cloud(), self.ddns()),
            asyncio.gather(self.upnp(), self.sip(), self.ftp(), self.mail(), self.remote_access()),
        )
        return NetworkOverview(
            interfaces=interfaces,
            bonds=bonds,
            wifi=wifi,
            mobile=mobile,
            cloud=cloud,
            ddns=ddns,
            upnp=upnp,
            sip=sip,
            ftp=ftp,
            mail=mail,
            remote_access=remote_access,
        )

    async def interfaces(self) -> tuple[NetworkInterface, ...]:
        """Return each network interface: its addresses, MAC address and link."""
        return parse_interfaces(await self.link.read_xml(INTERFACES, optional=True))

    async def bonds(self) -> tuple[Bond, ...]:
        """Return the interfaces that work as one, on a device with several."""
        return parse_bonds(await self._read("Bond"))

    async def wifi(self) -> tuple[Wifi, ...]:
        """Return the Wi-Fi of each interface that has one: its network, signal and state."""
        return await self._wifi(await self.interfaces())

    async def access_points(self, interface: int) -> tuple[AccessPoint, ...]:
        """Return the Wi-Fi networks in reach of an interface, the strongest first.

        ``interface`` is the id of one with Wi-Fi (:attr:`Wifi.interface`). The device may scan
        to answer: ask when somebody wants the list, not every minute.
        """
        path = f"{INTERFACES}/{interface:d}/wireless/accessPointList"
        return parse_access_points(await self.link.read_xml(path, optional=True))

    async def mobile(self) -> tuple[MobileNetwork, ...]:
        """Return each mobile connection: its state, SIM card, signal, and the data it used."""
        numbers = parse_mobile_ids(await self.link.read_xml(MOBILE, optional=True))
        return tuple(await asyncio.gather(*(self._mobile(number) for number in numbers)))

    async def cloud(self) -> CloudLink | None:
        """Return whether the device is on Hik-Connect; None when it has no such link.

        A door station also tells it on the home page of its web page
        (:mod:`aiohikvision.services.intercom.overview`).
        """
        return parse_cloud(await self._read("EZVIZ"))

    async def ddns(self) -> tuple[Ddns, ...]:
        """Return the dynamic DNS services the device has settings for."""
        if self.link.cgi:  # each interface has its own
            numbers = [interface.id for interface in await self.interfaces()]
            paths = [f"{INTERFACES}/{number}/ddns" for number in numbers]
            found = await asyncio.gather(*(self.link.read_xml(path, optional=True) for path in paths))
            return tuple(
                parse_interface_ddns(number, document)
                for number, document in zip(numbers, found, strict=True)
                if document is not None
            )
        return parse_ddns(await self._read("DDNS"))

    async def upnp(self) -> Upnp | None:
        """Return the ports the device has the router open, and which are; None without UPnP."""
        return parse_upnp(
            *await asyncio.gather(
                self._read("UPnP"), self._read("UPnP/ports"), self._read("UPnP/ports/status")
            )
        )

    async def sip(self) -> tuple[VoipLine, ...]:
        """Return each line the device calls over standard SIP, and whether it is registered.

        :func:`~aiohikvision.services.intercom.voip.point_voip_line` sets a door station's.
        """
        lines = parse_sip_lines(await self._read("SIP"))
        return tuple(line for number, node in lines if (line := parse_voip_line(node, number)) is not None)

    async def ftp(self) -> tuple[FtpServer, ...]:
        """Return the FTP servers the device sends its pictures to, without their passwords."""
        return parse_ftp(await self._read("ftp"))

    async def mail(self) -> tuple[MailSettings, ...]:
        """Return how the device sends e-mail, without the passwords of the accounts."""
        return parse_mail(await self._read("mailing"))

    async def remote_access(self) -> RemoteAccess:
        """Return whether SSH, telnet and SNMP are on; None for each the device does not have."""
        ssh, telnet, snmp = await asyncio.gather(self._read("ssh"), self._read("telnetd"), self._read("SNMP"))
        return RemoteAccess(ssh=parse_enabled(ssh), telnet=parse_enabled(telnet), snmp=parse_snmp(snmp))

    async def bandwidth(self) -> Bandwidth | None:
        """Return what the device receives and sends now, and to whom; None when it does not say."""
        return parse_bandwidth(await self.link.read_json(BANDWIDTH, optional=True))

    @not_yet("PUT", "/ISAPI/System/Network/EZVIZ")
    async def switch_cloud(self, *, on: bool) -> None:
        """Not implemented yet: connect the device to Hik-Connect, or not."""

    @not_yet("PUT", "/ISAPI/System/Network/mailing/<ID>")
    async def change_mail(
        self, mail: int = 1, *, server: str | None = None, recipients: Iterable[str] | None = None
    ) -> None:
        """Not implemented yet: change how the device sends e-mail (:meth:`mail`)."""

    @not_yet("POST", "/ISAPI/System/Network/mailing/test")
    async def test_mail(self, mail: int = 1) -> None:
        """Not implemented yet: have the device send a test e-mail."""

    @not_yet("PUT", "/ISAPI/System/Network/ftp/<ID>")
    async def change_ftp(
        self,
        ftp: int = 1,
        *,
        server: str | None = None,
        user_name: str | None = None,
        password: str | None = None,
    ) -> None:
        """Not implemented yet: change an FTP server the device sends its pictures to (:meth:`ftp`)."""

    @not_yet("POST", "/ISAPI/System/Network/ftp/test")
    async def test_ftp(self, ftp: int = 1) -> None:
        """Not implemented yet: have the device try an FTP server."""

    async def _read(self, part: str) -> XmlNode | None:
        """Read a document under ``/ISAPI/System/Network``; None when the device has none."""
        return await self.link.read_xml(f"{NETWORK}/{part}", optional=True)

    async def _wifi(self, interfaces: tuple[NetworkInterface, ...]) -> tuple[Wifi, ...]:
        """Ask each interface for its Wi-Fi: nothing in the list tells which has one."""

        async def ask(interface: int) -> Wifi | None:
            path = f"{INTERFACES}/{interface}/wireless"
            settings, status = await asyncio.gather(
                self.link.read_xml(path, optional=True),
                self.link.read_xml(f"{path}/connectStatus", optional=True),
            )
            return parse_wifi(interface, settings, status)

        found = await asyncio.gather(*(ask(interface.id) for interface in interfaces))
        return tuple(wifi for wifi in found if wifi is not None)

    async def _mobile(self, number: int) -> MobileNetwork:
        """Read a mobile connection: how it is set, its state, and its data."""
        path = f"{MOBILE}/{number}"
        settings, status, data = await asyncio.gather(
            self.link.read_xml(f"{path}/dial", optional=True),
            self.link.read_xml(f"{path}/dialstatus", optional=True),
            self.link.read_json(f"{path}/trafficMonitor/status?format=json", optional=True),
        )
        return parse_mobile(number, settings, status, data)
