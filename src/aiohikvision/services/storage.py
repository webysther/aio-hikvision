"""The disks a device records on: their state, details and health, and how they are shared out."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from aiohikvision.cgi.resources import VOLUMES, parse_volumes, volume_ids
from aiohikvision.models.storage import SmartTest
from aiohikvision.parsers.ids import seg
from aiohikvision.parsers.storage import (
    KEEP_FAILING,
    POLICY,
    QUOTAS,
    SECTOR_TEST,
    SLEEP,
    SMART_CONFIG,
    SMART_START,
    SMART_STATUS,
    SSDS,
    parse_disk_details,
    parse_mode,
    parse_policy,
    parse_quotas,
    parse_sector_test,
    parse_smart,
    parse_ssds,
    smart_test_document,
)
from aiohikvision.parsers.system import STORAGE, parse_disks
from aiohikvision.services._untried import untried
from aiohikvision.services.write import patch_and_verify

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.models.storage import (
        DiskDetails,
        Quota,
        SectorTest,
        SmartState,
        Ssd,
        StorageMode,
        StoragePolicy,
    )
    from aiohikvision.models.system import Disk


def _disk_path(path: str, disk: int, *, ssd: bool = False) -> str:
    return path.format(kind="ssd" if ssd else "hdd", disk=seg(str(disk)))


class Storage:
    """The disks of a device: local ones and NAS.

    A disk is named by its number (``Disk.id``), that of a local disk: SMART and bad sectors are
    of those, never of a NAS.
    """

    def __init__(self, link: IsapiLink) -> None:
        """Talk to the device through its link."""
        self.link = link

    async def disks(self) -> tuple[Disk, ...]:
        """Return the disks of the device; none for a device without storage."""
        document = await self.link.read_xml(STORAGE, optional=True)
        if not self.link.cgi:
            return parse_disks(document)
        volumes = volume_ids(document)
        statuses = await asyncio.gather(
            *(self.link.read_xml(f"{VOLUMES}/{volume}/status", optional=True) for volume in volumes)
        )
        free = {
            volume: status.numeric("freeSpace")
            for volume, status in zip(volumes, statuses, strict=True)
            if status is not None
        }
        return parse_volumes(document, free)

    async def details(self) -> tuple[DiskDetails, ...]:
        """Return what each disk is: its model, what it is used for, whether it is encrypted."""
        return parse_disk_details(await self.link.read_xml(STORAGE, optional=True))

    async def ssds(self) -> tuple[Ssd, ...]:
        """Return the solid state disks the device has beside those it records on."""
        return parse_ssds(await self.link.read_xml(SSDS, optional=True))

    # -------------------------------------------------------------- health

    async def smart(self, disk: int, *, ssd: bool = False) -> SmartState | None:
        """Return the health a disk reports (SMART) and its last test; None when it has none.

        ``ssd``: the number is that of one of :meth:`ssds`.
        """
        return parse_smart(await self.link.read_xml(_disk_path(SMART_STATUS, disk, ssd=ssd), optional=True))

    @untried
    async def start_smart_test(
        self, disk: int, test: SmartTest = SmartTest.SHORT, *, ssd: bool = False
    ) -> None:
        """Have a disk test itself; :meth:`smart` says how far it is. It only reads the disk."""
        await self.link.write_xml(_disk_path(SMART_START, disk, ssd=ssd), smart_test_document(test, ssd=ssd))

    async def keeps_failing_disks(self) -> bool | None:
        """Return whether a disk that failed its SMART test stays in use; None when it does not say."""
        document = await self.link.read_xml(SMART_CONFIG, optional=True)
        return document.flag(KEEP_FAILING) if document is not None else None

    @untried
    async def keep_failing_disks(self, *, on: bool) -> None:
        """Keep using a disk that failed its SMART test, or stop using it, and read it back."""
        await patch_and_verify(self.link, SMART_CONFIG, {KEEP_FAILING: _flag(on=on)})

    async def sector_test(self, disk: int) -> SectorTest | None:
        """Return the last search for bad sectors of a disk; None when the device has no such test."""
        return parse_sector_test(await self.link.read_xml(_disk_path(SECTOR_TEST, disk), optional=True))

    # ------------------------------------------------------------- sharing

    async def mode(self) -> StorageMode | None:
        """Return how the disks are shared out among the channels; None when it does not say."""
        return parse_mode(await self.link.read_xml(STORAGE, optional=True))

    async def quotas(self) -> tuple[Quota, ...]:
        """Return the share of the disks each channel has; none when they are not shared by quota."""
        return parse_quotas(await self.link.read_xml(QUOTAS, optional=True))

    async def policy(self) -> StoragePolicy | None:
        """Return how the device writes on its disks; None when it does not say."""
        return parse_policy(await self.link.read_xml(POLICY, optional=True))

    @untried
    async def let_disks_sleep(self, *, on: bool) -> None:
        """Spin the disks not in use down, or keep them spinning, and read it back."""
        await patch_and_verify(self.link, POLICY, {SLEEP: _flag(on=on)})


def _flag(*, on: bool) -> str:
    return "true" if on else "false"
