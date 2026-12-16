"""A door station as its indoor station sees it: its doors, inputs, outputs, settings and speaker.

::

    async with aiohikvision.connect("192.0.2.10", "admin", "password") as hik:
        door = hik.door_station
        print(door.info.doors, door.info.talk)
        await door.open_door(1)

Its calls are SIP (``aiohikvision.sip``); its picture and streams are those of any camera
(``hik.camera``). Level 2 is ``door.device``, and the intercom service it is made of.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Self

from aiohikvision.services.intercom import DoorStationInfo, Intercom

if TYPE_CHECKING:
    from aiohikvision.device import Device


class DoorStation(Intercom):
    """A video door station: the intercom of a device whose kind is a door station."""

    def __init__(self, device: Device, info: DoorStationInfo) -> None:
        """Make the door station of a device, with what was read of it."""
        super().__init__(device.link, device.behaviours)
        self.device = device
        self.info: DoorStationInfo = info

    @classmethod
    async def from_device(cls, device: Device) -> Self:
        """Read what the door station of a device has; ``NotADoorStation`` for another device."""
        return cls(device, await Intercom(device.link, device.behaviours).read(device.identity))

    async def read_info(self) -> DoorStationInfo:
        """Read again what the door station has."""
        return await self.read(self.device.identity)

    async def check(self) -> None:
        """Ask the door station who it is: raises when it does not answer or refuses the account."""
        await self.device.check()
