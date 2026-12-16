# Copyright (c) Tomas Bedrich and the hikconnect contributors, MIT License
"""The alarm areas of a recorder: cameras the app arms and disarms together."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from aiohikvision.isapi.wire.faults import NotIsapi
from aiohikvision.models.cloud import AreaMode, CloudArea
from aiohikvision.parsers._json import text
from aiohikvision.parsers.cloud import block, entries, parse_area

if TYPE_CHECKING:
    from collections.abc import Iterable

    from aiohikvision.cloud.app.route import HikConnectApp

PATH: Final = "/v3/devices/group"


class Areas:
    """The alarm areas of a device. Their cameras are named by the ids of its ``cameras()``."""

    def __init__(self, route: HikConnectApp, serial: str) -> None:
        """Read and change those of a device."""
        self._route = route
        self._path = f"{PATH}/{serial}"

    async def read(self) -> tuple[CloudArea, ...]:
        """Return the areas of the device."""
        answer = await self._route.do("GET", f"{self._path}/list")
        return tuple(area for entry in entries(answer.get("list")) if (area := parse_area(entry)) is not None)

    async def cameras(self, area_id: int) -> tuple[str, ...]:
        """Return the ids of the cameras of an area."""
        answer = await self._route.do("GET", f"{self._path}/{area_id}")
        return tuple(
            camera
            for entry in entries(answer.get("list"))
            if (camera := text(entry.get("memberId"))) is not None
        )

    async def arm(self, area_id: int, *, silently: bool = False) -> None:
        """Arm an area; ``silently`` without a sound."""
        await self._switch(area_id, AreaMode.ARMED_SILENTLY if silently else AreaMode.ARMED)

    async def disarm(self, area_id: int) -> None:
        """Disarm an area."""
        await self._switch(area_id, AreaMode.DISARMED)

    async def _switch(self, area_id: int, mode: AreaMode) -> None:
        asked = {"groupId": area_id, "mode": mode.code}
        await self._route.do("POST", f"{self._path}/switchDefenceMode", json=asked)

    async def create(self, name: str, cameras: Iterable[str]) -> CloudArea:
        """Make an area with some cameras, at least one."""
        wanted = list(dict.fromkeys(cameras))
        if not wanted:
            msg = "an area has at least one camera"
            raise ValueError(msg)
        answer = await self._route.do("POST", self._path, json={"groupName": name, "resourceIds": wanted})
        area = parse_area(block(answer, "groupInfo"))
        if area is None:
            msg = "the cloud did not say which area it made"
            raise NotIsapi(msg)
        return area

    async def remove(self, area_id: int) -> None:
        """Remove an area."""
        await self._route.do("DELETE", f"{self._path}/{area_id}")

    async def replace(self, area_id: int, name: str, cameras: Iterable[str]) -> CloudArea:
        """Change the name and the cameras of an area; return it, with its new id.

        The cloud cannot change one: it is removed and made again, disarmed. If making it fails, it is
        gone, and the error says so.
        """
        wanted = list(dict.fromkeys(cameras))
        if not wanted:
            msg = "an area has at least one camera: remove it instead"
            raise ValueError(msg)
        await self.remove(area_id)
        try:
            return await self.create(name, wanted)
        except BaseException as err:
            err.add_note(
                f"The area {area_id} was removed and not made again: create({name!r}, {wanted}) does."
            )
            raise

    async def change_cameras(
        self, area_id: int, *, add: Iterable[str] = (), remove: Iterable[str] = ()
    ) -> CloudArea | None:
        """Add cameras to an area and take others out; return it, with its new id.

        None when no camera is left: the area is removed then. Nothing is sent when nothing changes.
        """
        before = await self.cameras(area_id)
        leaving = set(remove)
        after = tuple(camera for camera in dict.fromkeys((*before, *add)) if camera not in leaving)
        area = next((area for area in await self.read() if area.id == area_id), None)
        if area is None:
            msg = f"the device has no area {area_id}"
            raise LookupError(msg)
        if after == before:
            return area
        if after:
            return await self.replace(area_id, area.name or "", after)
        await self.remove(area_id)
        return None
