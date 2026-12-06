"""Whether each door of a door station follows its lock or is held open (``AcsWorkStatus``).

The access control's working status (``/ISAPI/AccessControl/AcsWorkStatus?format=json``) has
a list per door, the first item door 1: ``doorStatus`` 1 asleep, 2 held open, 3 held closed,
4 normal (it follows its lock). Its remote control holds a door open (``alwaysOpen``) and
brings it back to normal (``resume``); a DS-KD8003 (V3.7.3) offers no ``alwaysClose``. A door
held open stays unlocked until it is brought back.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from aiohikvision.services.intercom.access_log import DoorMode
from aiohikvision.services.intercom.capabilities import remote_door_command

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink

WORK_STATUS_PATH = "/ISAPI/AccessControl/AcsWorkStatus?format=json"
# The commands of the remote control that hold a door open, and bring it back to normal.
HOLD_OPEN: Final = "alwaysOpen"
RESUME: Final = "resume"
# doorStatus of AcsWorkStatus (asleep, 1, has no mode here).
_MODES: Final[dict[int, DoorMode]] = {
    2: DoorMode.ALWAYS_OPEN,
    3: DoorMode.ALWAYS_CLOSED,
    4: DoorMode.NORMAL,
}


def parse_door_modes(document: object) -> dict[int, DoorMode]:
    """Return the mode of each door from the working status; a door it does not say is left out."""
    body = document.get("AcsWorkStatus") if isinstance(document, dict) else None
    statuses = body.get("doorStatus") if isinstance(body, dict) else None
    if not isinstance(statuses, list):
        return {}
    return {
        door: mode
        for door, status in enumerate(statuses, start=1)
        if isinstance(status, int) and (mode := _MODES.get(status)) is not None
    }


async def read_door_modes(link: IsapiLink) -> dict[int, DoorMode]:
    """Read whether each door follows its lock or is held; empty when the device does not say."""
    return parse_door_modes(await link.read_json(WORK_STATUS_PATH, optional=True))


async def hold_door_open(link: IsapiLink, door: int, *, held: bool) -> None:
    """Hold a door open (its lock stays open), or bring it back to normal."""
    await remote_door_command(link, door, HOLD_OPEN if held else RESUME)


__all__ = ["HOLD_OPEN", "RESUME", "hold_door_open", "parse_door_modes", "read_door_modes"]
