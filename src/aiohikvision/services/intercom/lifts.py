"""The lifts a door station calls for a visitor, through their controller.

A door station sends a visitor's lift to the floor of the indoor station that let them in, through
a lift controller on the network (``/ISAPI/VideoIntercom/Elevators/<n>/ControlCfg``: a DS-K2210,
up to four lifts on a DS-KD8003), and can be asked to call it (``callElevator``).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

from aiohikvision.parsers import intercom as parse
from aiohikvision.parsers.ids import seg
from aiohikvision.services._untried import untried
from aiohikvision.services.intercom.station import check_port
from aiohikvision.services.write import patch_json_and_verify

if TYPE_CHECKING:
    from collections.abc import Sequence

    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.models.intercom import LiftControl

CONTROL: Final = "/ISAPI/VideoIntercom/Elevators/{lift}/ControlCfg?format=json"
CALL: Final = "/ISAPI/VideoIntercom/callElevator"
_CALL_DOCUMENT: Final = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<CallElevatorCfg version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">'
    "<floorNumber>{floor}</floorNumber>{authorized}</CallElevatorCfg>"
)


class Lifts:
    """The lifts of a door station: their controllers, and calling one."""

    def __init__(self, link: IsapiLink) -> None:
        """Read and change them through the link of the door station."""
        self.link = link

    async def control(self, lift: int = 1) -> LiftControl | None:
        """Read how it reaches the controller of a lift; None when it has none to reach."""
        path = CONTROL.format(lift=seg(str(lift)))
        return parse.parse_lift(await self.link.read_json(path, optional=True))

    @untried
    async def set_control(  # what a controller needs
        self,
        lift: int = 1,
        *,
        enabled: bool | None = None,
        address: str | None = None,
        port: int | None = None,
        basements: int | None = None,
        username: str | None = None,
        password: str | None = None,
    ) -> None:
        """Change how it reaches the controller of a lift, read back; what is None stays as it is.

        The account of the controller is sent as it is and never read back: prefer HTTPS.
        """
        check_port(port)
        asked: dict[str, Any] = {"enable": enabled, "serverPort": port, "numOfNegFloors": basements}
        if address is not None:
            asked |= {f"ServerAddress/{name}": value for name, value in parse.address_fields(address).items()}
        edits = {name: value for name, value in asked.items() if value is not None}
        account = {
            name: value
            for name, value in (("userName", username), ("password", password))
            if value is not None
        }
        if not edits and not account:
            msg = "nothing to change"
            raise ValueError(msg)
        path = CONTROL.format(lift=seg(str(lift)))
        await patch_json_and_verify(self.link, path, "ElevatorControlCfg", edits, unread=account)

    @untried
    async def call(self, floor: int, *, authorized: Sequence[int] = ()) -> None:
        """Call the lift to a floor, letting whoever rides it go to the ``authorized`` ones.

        A DS-KD8003 says which floors it takes, not how it is asked: this is sent as its other
        commands are.
        """
        floors = "".join(f"<number>{number}</number>" for number in authorized)
        allowed = f"<authorizedFloorList>{floors}</authorizedFloorList>" if floors else ""
        await self.link.write_xml(CALL, _CALL_DOCUMENT.format(floor=floor, authorized=allowed))


__all__ = ["Lifts"]
