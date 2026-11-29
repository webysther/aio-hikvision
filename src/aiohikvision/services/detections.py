"""The detections of a camera, each switched on or off."""

from __future__ import annotations

from typing import TYPE_CHECKING

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.models.detections import Detection
from aiohikvision.parsers.detections import paths
from aiohikvision.services._switch import switch

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink


class Detections:
    """The detections of the channels of a device."""

    def __init__(self, link: IsapiLink) -> None:
        """Talk to the device through its link."""
        self.link = link

    async def states(self, channel: int = 1) -> dict[Detection, bool]:
        """Return each detection the channel has, and whether it is on."""
        states = {}
        for detection in Detection:
            found = await self._find(detection, channel)
            if found is not None:
                states[detection] = found[1]
        return states

    async def switch(self, detection: Detection, channel: int = 1, *, on: bool) -> None:
        """Switch a detection of a channel on or off; raises ``Unsupported`` when it has none."""
        found = await self._find(detection, channel)
        if found is None:
            msg = f"channel {channel} has no {detection} detection"
            raise Unsupported(msg)
        await switch(self.link, found[0], on=on)

    async def _find(self, detection: Detection, channel: int) -> tuple[str, bool] | None:
        """Return where a detection of a channel is, and whether it is on; None when it has none."""
        for path in paths(detection, channel):
            document = await self.link.read_xml(path, optional=True)
            if document is not None and (on := document.flag("enabled")) is not None:
                return path, on
        return None
