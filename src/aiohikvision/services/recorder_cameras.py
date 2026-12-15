"""The cameras of a recorder: whether it reaches them and why not, who they are, those on its network.

Which cameras it has, with their names and addresses, is
:meth:`~aiohikvision.services.system.System.proxy_channels`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from aiohikvision.isapi.wire.faults import NotIsapi, Unsupported
from aiohikvision.isapi.wire.xmlview import XmlError
from aiohikvision.parsers.ids import seg
from aiohikvision.parsers.recorder_cameras import (
    CAMERA_INFO,
    CAMERA_STATUS,
    NETWORK_SEARCH,
    parse_camera_identity,
    parse_camera_states,
    parse_found_cameras,
)
from aiohikvision.parsers.system import PROXY_STATUS

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.models.identity import Identity
    from aiohikvision.models.recorder_cameras import CameraState, FoundCamera

SEARCH_SECONDS: Final = 60.0
"""Seconds a search of the network may take: the recorder answers once it is over, and how long
it takes is not stated, so it is given more than any other request."""


class RecorderCameras:
    """The cameras a recorder reaches through its input proxy, named by its channels (from 1)."""

    def __init__(self, link: IsapiLink) -> None:
        """Talk to the recorder through its link."""
        self.link = link

    async def states(self) -> tuple[CameraState, ...]:
        """Return whether the recorder reaches each camera, and why not; none for no recorder."""
        return parse_camera_states(await self.link.read_xml(PROXY_STATUS, optional=True))

    async def state(self, camera: int) -> CameraState | None:
        """Return whether the recorder reaches one camera; None when it has no such camera."""
        document = await self.link.read_xml(CAMERA_STATUS.format(camera=seg(str(camera))), optional=True)
        return next(iter(parse_camera_states(document)), None)

    async def identity(self, camera: int) -> Identity | None:
        """Return who a camera is, as it tells the recorder; None when the recorder does not know."""
        return parse_camera_identity(
            await self.link.read_xml(CAMERA_INFO.format(camera=seg(str(camera))), optional=True)
        )

    async def find(self) -> tuple[FoundCamera, ...]:
        """Have the recorder look for cameras on its network, and return them; nothing is added.

        It may take a while (``SEARCH_SECONDS`` at most). None at all from a device that cannot.
        """
        try:
            reply = await self.link.call("GET", NETWORK_SEARCH, answer_within=SEARCH_SECONDS)
        except Unsupported:
            return ()
        try:
            return parse_found_cameras(reply.xml())
        except XmlError as err:
            msg = f"{NETWORK_SEARCH}: {err}"
            raise NotIsapi(msg) from err
