"""The disks a device records on."""

from __future__ import annotations

from typing import TYPE_CHECKING

from aiohikvision.parsers.system import STORAGE, parse_disks

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.models.system import Disk


class Storage:
    """The disks of a device: local ones and NAS."""

    def __init__(self, link: IsapiLink) -> None:
        """Talk to the device through its link."""
        self.link = link

    async def disks(self) -> tuple[Disk, ...]:
        """Return the disks of the device; none for a device without storage."""
        return parse_disks(await self.link.read_xml(STORAGE, optional=True))
