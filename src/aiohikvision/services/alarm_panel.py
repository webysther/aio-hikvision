"""An alarm panel (an AX PRO, a security control panel): the state of its partitions, zones and peripherals.

Only reads. Each method asks the panel at once; :meth:`AlarmPanel.status` gets everything in
one request, the others one part each.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from aiohikvision.models.alarm_panel import PanelStatus
from aiohikvision.parsers.alarm_panel import (
    BATTERIES_PATH,
    LINKS_PATH,
    PARTITIONS_PATH,
    PERIPHERALS_PATH,
    STATUS_PATH,
    ZONES_PATH,
    parse_batteries,
    parse_links,
    parse_partitions,
    parse_peripherals,
    parse_status,
    parse_zones,
)

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.models.alarm_panel import Links, PanelBattery, Partition, Peripheral, Zone


class AlarmPanel:
    """The state of an alarm panel, read over its link."""

    def __init__(self, link: IsapiLink) -> None:
        """Talk to the panel through its link."""
        self.link = link

    async def status(self) -> PanelStatus:
        """Return the whole state of the panel.

        One request when the panel answers ``status/host``; otherwise the parts are read one by
        one, so a panel that answers only some of them still gives those.
        """
        document = await self.link.read_json(STATUS_PATH, optional=True)
        if document is not None:
            return parse_status(document)
        return PanelStatus(
            partitions=await self.partitions(),
            zones=await self.zones(),
            peripherals=await self.peripherals(),
            batteries=await self.batteries(),
            links=await self.links(),
        )

    async def partitions(self) -> tuple[Partition, ...]:
        """Return each partition: whether it is armed, and how, and whether it is in alarm."""
        return parse_partitions(await self.link.read_json(PARTITIONS_PATH, optional=True))

    async def zones(self) -> tuple[Zone, ...]:
        """Return each zone: its detector's state, whether it is armed, bypassed or in alarm."""
        return parse_zones(await self.link.read_json(ZONES_PATH, optional=True))

    async def peripherals(self) -> tuple[Peripheral, ...]:
        """Return the sirens, keypads, repeaters, outputs, card readers and modules."""
        return parse_peripherals(await self.link.read_json(PERIPHERALS_PATH, optional=True))

    async def batteries(self) -> tuple[PanelBattery, ...]:
        """Return the panel's own backup batteries."""
        return parse_batteries(await self.link.read_json(BATTERIES_PATH, optional=True))

    async def links(self) -> Links | None:
        """Return how the panel reaches the outside; None when it does not say."""
        return parse_links(await self.link.read_json(LINKS_PATH, optional=True))
