"""An indoor station as a home sees it: its scene, its alarm, its relays and its calls.

::

    async with aiohikvision.connect("192.0.2.20", "admin", "password") as hik:
        indoor = hik.indoor_station
        print(indoor.info.scenes, indoor.info.relays, await indoor.read_scene())
        await indoor.set_scene(Scene.OUT)
        await indoor.set_alarm(armed=True)
        await indoor.set_relay(0, on=True)
        await indoor.answer_call()

A device is an indoor station when its capabilities show its scenes or its alarm armed from
afar (``Domain.INDOOR_STATION``). Level 2 is ``indoor.device``, and the service it is made of.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Self

from aiohikvision.services.intercom.indoor import Indoor, IndoorStationInfo

if TYPE_CHECKING:
    from aiohikvision.device import Device


class IndoorStation(Indoor):
    """An indoor station: the controls of a device whose kind is an indoor station."""

    def __init__(self, device: Device, info: IndoorStationInfo) -> None:
        """Make the indoor station of a device, with what was read of it."""
        super().__init__(device.link)
        self.device = device
        self.info: IndoorStationInfo = info

    @classmethod
    async def from_device(cls, device: Device) -> Self:
        """Read what the indoor station of a device offers."""
        return cls(device, await Indoor(device.link).read(device.identity))

    async def read_info(self) -> IndoorStationInfo:
        """Read again what the indoor station offers."""
        return await self.read(self.device.identity)

    async def check(self) -> None:
        """Ask the indoor station who it is: raises when it does not answer or refuses the account."""
        await self.device.check()
