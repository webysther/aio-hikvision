"""An alarm panel (an AX PRO, a security control panel): its partitions, zones and peripherals.

Reads and writes. Each method asks the panel at once; :meth:`AlarmPanel.status` gets
everything in one request, the others one part each. The writes arm and disarm partitions,
clear their alarms, and bypass zones; each raises the panel's fault when it refuses.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Final

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.models.alarm_panel import PanelStatus, Partition, Zone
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
from aiohikvision.services._untried import untried
from aiohikvision.uncovered import not_yet

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.models.alarm_panel import Links, PanelBattery, Peripheral

ALL_PARTITIONS: Final = "0xffffffff"
"""The partition number that stands for every partition of the panel in a control path."""
ARM_PATH: Final = "/ISAPI/SecurityCP/control/arm/{partition}?ways={way}&format=json"
"""Arm a partition; ``way`` is ``away`` or ``stay``, the only two the panels offer."""
DISARM_PATH: Final = "/ISAPI/SecurityCP/control/disarm/{partition}?format=json"
CLEAR_ALARM_PATH: Final = "/ISAPI/SecurityCP/control/clearAlarm/{partition}?format=json"
BYPASS_PATH: Final = "/ISAPI/SecurityCP/control/bypass/{zone}?format=json"
END_BYPASS_PATH: Final = "/ISAPI/SecurityCP/control/bypassRecover/{zone}?format=json"
END_BYPASS_OTHER_PATH: Final = "/ISAPI/SecurityCP/control/Recoverbypass/{zone}?format=json"
"""How hikaxpro spells the end of a bypass; tried when a panel does not know ``bypassRecover``."""

_AWAY: Final = "away"
_STAY: Final = "stay"


def _partition(partition: int | Partition | None) -> str:
    """Return the number of a partition in a control path: its id, or every partition for None."""
    if partition is None:
        return ALL_PARTITIONS
    return str(partition.id if isinstance(partition, Partition) else partition)


def _zone(zone: int | Zone) -> str:
    """Return the number of a zone in a control path."""
    return str(zone.id if isinstance(zone, Zone) else zone)


class AlarmPanel:
    """The state of an alarm panel, read over its link, and its arming and bypasses."""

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

    # ------------------------------------------------------------- control

    async def arm_away(self, partition: int | Partition | None = None, *, code: str | None = None) -> None:
        """Arm a partition with nobody inside: every zone watched.

        ``partition`` is a partition or its id (from 1); None arms every partition. ``code`` is
        the operation code of a panel that asks for one (see :meth:`disarm`).
        """
        await self._control(ARM_PATH.format(partition=_partition(partition), way=_AWAY), code)

    async def arm_stay(self, partition: int | Partition | None = None, *, code: str | None = None) -> None:
        """Arm a partition with people inside (home): the perimeter only.

        ``partition`` and ``code`` as in :meth:`arm_away`.
        """
        await self._control(ARM_PATH.format(partition=_partition(partition), way=_STAY), code)

    async def disarm(self, partition: int | Partition | None = None, *, code: str | None = None) -> None:
        """Disarm a partition, or every partition with None.

        Without ``code`` the request has no body. With one, it is sent as
        ``{"Operate": {"moduleOperateCode": code}}``, as hikaxpro sends it. The code never
        reaches the logs: the link does not log what it sends, and the scrubber masks
        ``moduleOperateCode`` in any text it cleans.
        """
        await self._control(DISARM_PATH.format(partition=_partition(partition)), code)

    @untried
    async def clear_alarm(self, partition: int | Partition | None = None) -> None:
        """Clear the alarms of a partition, or of every partition with None."""
        await self._control(CLEAR_ALARM_PATH.format(partition=_partition(partition)), None)

    async def bypass(self, zone: int | Zone) -> None:
        """Leave a zone out of arming until :meth:`end_bypass`; ``zone`` is a zone or its id."""
        await self._control(BYPASS_PATH.format(zone=_zone(zone)), None)

    async def end_bypass(self, zone: int | Zone) -> None:
        """Watch a bypassed zone again when its partition is armed.

        The path is ``bypassRecover``; a panel that says it does not know it is asked again at
        ``Recoverbypass``, the path hikaxpro uses.
        """
        try:
            await self._control(END_BYPASS_PATH.format(zone=_zone(zone)), None)
        except Unsupported:
            await self._control(END_BYPASS_OTHER_PATH.format(zone=_zone(zone)), None)

    @not_yet("PUT", "/ISAPI/SecurityCP/control/siren/<ID>")
    async def switch_siren(self, siren: int, *, on: bool) -> None:
        """Not implemented yet: sound a siren of the panel, or silence it."""

    @not_yet("PUT", "/ISAPI/SecurityCP/control/oneKeyAlarm")
    async def raise_alarm(self, alarm: str) -> None:
        """Not implemented yet: raise an alarm by hand: panic, fire or medical."""

    @not_yet("PUT", "/ISAPI/SecurityCP/pircam/picture/channels/<ID>/mode")
    async def take_picture(self, detector: int) -> None:
        """Not implemented yet: take a picture with a detector that has a camera."""

    @not_yet("PUT", "/ISAPI/SecurityCP/control/systemFault")
    async def acknowledge_faults(self) -> None:
        """Not implemented yet: acknowledge the faults of the panel, so that it can be armed."""

    @not_yet("POST", "/ISAPI/SecurityCP/control/outputs")
    async def switch_outputs(self, *outputs: int, on: bool) -> None:
        """Not implemented yet: switch relays of the panel, all at once."""

    async def _control(self, path: str, code: str | None) -> None:
        """PUT a control request, with the operation code when one is given.

        The link raises the panel's fault when it refuses (``classify``).
        """
        if code is None:
            await self.link.call("PUT", path)
            return
        body = json.dumps({"Operate": {"moduleOperateCode": code}})
        await self.link.call("PUT", path, body=body, content_type="application/json")
