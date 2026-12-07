"""The system of a device: who it is and what it can do."""

from __future__ import annotations

from typing import TYPE_CHECKING

from aiohikvision.parsers.capabilities import SYSTEM_CAPABILITIES, parse_capabilities
from aiohikvision.parsers.identity import DEVICE_INFO, parse_identity
from aiohikvision.parsers.system import (
    HOLIDAYS,
    PROTOCOLS,
    PROXY_CHANNELS,
    PROXY_STATUS,
    REBOOT,
    TIME,
    parse_clock,
    parse_holidays,
    parse_protocols,
    parse_proxy_channels,
    parse_proxy_status,
    with_status,
)
from aiohikvision.services._switch import switch

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.models.capabilities import Capabilities
    from aiohikvision.models.identity import Identity
    from aiohikvision.models.system import Clock, Holiday, Protocol, ProxyChannel


class System:
    """The system of a device, which every ISAPI device has."""

    def __init__(self, link: IsapiLink) -> None:
        """Talk to the device through its link."""
        self.link = link

    async def identity(self) -> Identity:
        """Return who the device is; an answer without device information is no ISAPI device."""
        return parse_identity(await self.link.read_xml(DEVICE_INFO))

    async def capabilities(self) -> Capabilities:
        """Return what the device says it can do; a device that does not say has UNKNOWN domains."""
        return parse_capabilities(await self.link.read_xml(SYSTEM_CAPABILITIES, optional=True))

    async def protocols(self) -> tuple[Protocol, ...]:
        """Return the protocols the device is reached by, with their ports."""
        return parse_protocols(await self.link.read_xml(PROTOCOLS, optional=True))

    async def proxy_channels(self) -> tuple[ProxyChannel, ...]:
        """Return the cameras a recorder reaches through its input proxy channels.

        With their status read too: whether each is online, and the channel that streams it.
        """
        channels = parse_proxy_channels(await self.link.read_xml(PROXY_CHANNELS, optional=True))
        if not channels:
            return ()
        return with_status(
            channels, parse_proxy_status(await self.link.read_xml(PROXY_STATUS, optional=True))
        )

    async def clock(self) -> Clock | None:
        """Return the time the device keeps, and how it is set; None when it does not say."""
        return parse_clock(await self.link.read_xml(TIME, optional=True))

    async def holidays(self) -> tuple[Holiday, ...]:
        """Return the holidays of the device's schedules; none when it has no holidays."""
        return parse_holidays(await self.link.read_xml(HOLIDAYS, optional=True))

    async def set_holiday(self, holiday: int, *, enabled: bool) -> None:
        """Enable or disable a holiday of the schedules (the recordings follow its plan)."""
        await switch(self.link, HOLIDAYS, on=enabled, element="holiday", number=holiday)

    async def reboot(self) -> None:
        """Restart the device: it is unreachable for a minute or two."""
        await self.link.write_xml(REBOOT, "")
