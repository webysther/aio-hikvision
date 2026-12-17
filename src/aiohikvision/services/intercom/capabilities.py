"""What a door station can do as an intercom, the state of its call, and opening its doors.

Its capabilities are in two documents, either of which a model may lack: the video intercom's,
and that of the remote control of its doors.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from aiohikvision.isapi.wire.link import IsapiLink
from aiohikvision.isapi.wire.xmlview import XmlNode, escape
from aiohikvision.parsers.ids import seg
from aiohikvision.services._untried import untried
from aiohikvision.services.intercom._json import text

_INTERCOM: Final = "/ISAPI/VideoIntercom/capabilities"
_DOOR_CONTROL: Final = "/ISAPI/AccessControl/RemoteControl/door/capabilities"
_CALL_STATUS: Final = "/ISAPI/VideoIntercom/callStatus?format=json"
_CALL_STATUS_FLAG: Final = "isSupportCallStatus"
_OPEN: Final = "open"
"""The command that pulses the lock's relay."""
_DOOR_ONE: Final = 1
"""The first door: doors are numbered from 1. Only an indoor station's range starts at 0."""
_FIRST_DOOR: Final = (_DOOR_ONE,)
"""The doors of a door station that opens one without saying which."""
_INDOOR_CONTROL: Final = "controlType"
"""What only an indoor station's remote door control has: whether it opens the door as it watches the
door station or in a call (``monitor``, ``calling``), with the ``channelNo`` of the door station. Its
``doorNo`` then numbers the doors of any door station it opens, none of its own: 0 to 99 on a
DS-KH6320-WTE1 and an SMA-VIPTS1-700407 (V2.2.96), 0 to 16 on a DS-KH9310-WTE1(B) (V2.2.36)."""
_IDLE: Final = "idle"
_CALL_STATES: Final = {"ring": "ringing", "ringing": "ringing", "oncall": "on_call", "on_call": "on_call"}
"""The states of a call by what devices write, in lower case; whatever else they write is no call."""
_DOOR_COMMAND: Final = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<RemoteControlDoor version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">'
    "<cmd>{cmd}</cmd></RemoteControlDoor>"
)
"""What the remote control of a door station is sent: a command, for the door of the path."""
_INDOOR_DOOR_CONTROL = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<RemoteControlDoor version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">'
    "<channelNo>1</channelNo><cmd>open</cmd><controlType>monitor</controlType></RemoteControlDoor>"
)
"""How an indoor station is told to open a door of its door station, as while it watches it."""
_REMOTE_OPEN_DOOR = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<RemoteOpenDoor version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">'
    "<gateWayIndex>1</gateWayIndex><command>unlock</command><controlSrc>aiohikvision</controlSrc></RemoteOpenDoor>"
)
"""How a door station without the remote door control is told to open its only door."""


@dataclass(slots=True)
class IntercomCapabilities:
    """What a door station offers to whoever answers its calls."""

    has_call_status: bool = False
    """Whether ``/ISAPI/VideoIntercom/callStatus`` tells where its call stands."""
    doors: tuple[int, ...] = ()
    """The doors that can be opened from afar, numbered from 1; empty when none can."""
    doors_listed: bool = False
    """Whether ``doors`` are all it has, as the remote control of its doors lists them. When not,
    they come from a flag of the intercom, which speaks of door 1 alone."""
    door_commands: tuple[str, ...] = ()
    """What the remote control of its doors takes, in the device's own spelling (``open``, ``close``,
    ``alwaysOpen`` and ``resume`` on a DS-KD8003, V3.7.3); empty when it does not say."""


def _door_range(door_doc: XmlNode) -> tuple[int, ...]:
    """The doors between the ends of ``doorNo``, from door 1.

    Door 1 alone when they are no numbers, hold no door, or are an indoor station's
    (:data:`_INDOOR_CONTROL`).
    """
    number = door_doc.first("doorNo")
    ends = [number.attrs.get(end, "").strip() for end in ("min", "max")] if number is not None else []
    if not ends or not all(end.isdecimal() for end in ends) or door_doc.first(_INDOOR_CONTROL) is not None:
        return _FIRST_DOOR
    first, last = map(int, ends)
    return tuple(range(max(first, _DOOR_ONE), last + 1)) or _FIRST_DOOR


def parse_capabilities(intercom_doc: XmlNode | None, door_doc: XmlNode | None) -> IntercomCapabilities | None:
    """Put together what the two documents of a door station say; None when it has neither.

    The remote control of the doors has the last word on them: where it takes commands but not
    ``open``, no door opens, whatever the intercom says.
    """
    if intercom_doc is None and door_doc is None:
        return None
    found = IntercomCapabilities()
    if intercom_doc is not None:
        found.has_call_status = intercom_doc.flag(_CALL_STATUS_FLAG) or False
        if intercom_doc.flag("isSupportRemoteOpenDoor"):
            found.doors = _FIRST_DOOR
    if door_doc is not None:
        commands = tuple(door_doc.options("cmd"))
        opens = not commands or _OPEN in (command.lower() for command in commands)
        found.doors = _door_range(door_doc) if opens else ()
        found.doors_listed = True
        found.door_commands = commands
    return found


async def read_capabilities(link: IsapiLink) -> IntercomCapabilities | None:
    """Ask a device what it can do as a door station; None when it is none.

    An intercom that says nothing of the call status is asked for it: a Safire SF-VI111 (V2.2.53)
    has it all the same.
    """
    intercom_doc = await link.read_xml(_INTERCOM, optional=True)
    found = parse_capabilities(intercom_doc, await link.read_xml(_DOOR_CONTROL, optional=True))
    if found is not None and intercom_doc is not None and intercom_doc.first(_CALL_STATUS_FLAG) is None:
        found.has_call_status = await read_call_status(link) is not None
    return found


def canonical_call_status(raw: str | None) -> str:
    """Return ``ringing``, ``on_call`` or ``idle`` for the state of a call as a device spells it."""
    return _CALL_STATES.get((raw or "").strip().lower(), _IDLE)


async def read_call_status(link: IsapiLink) -> str | None:
    """Read where the call of a door station stands (:func:`canonical_call_status`).

    None when it does not answer that, or answers something else.
    """
    document = await link.read_json(_CALL_STATUS, optional=True)
    call = document.get("CallStatus") if isinstance(document, dict) else None
    return canonical_call_status(text(call.get("status"))) if isinstance(call, dict) else None


async def remote_door_command(link: IsapiLink, door_no: int, cmd: str) -> None:
    """Send a command to the remote control of a door, as ``door_commands`` spells it.

    Raises HikvisionError when the door station refuses it.
    """
    path = f"/ISAPI/AccessControl/RemoteControl/door/{seg(str(door_no))}"
    await link.write_xml(path, _DOOR_COMMAND.format(cmd=escape(cmd)))


async def remote_open_door(link: IsapiLink, door_no: int = 1) -> None:
    """Unlock a door for as long as its settings say: its relay pulses, then the lock is back.

    Raises HikvisionError when the door station refuses it.
    """
    await remote_door_command(link, door_no, _OPEN)


@untried
async def open_first_door(link: IsapiLink) -> None:
    """Open door 1 by the video intercom (``remoteOpenDoor``), for a door station without the remote control.

    It opens no other door. Raises HikvisionError when the door station refuses it.
    """
    await link.write_xml("/ISAPI/VideoIntercom/remoteOpenDoor", _REMOTE_OPEN_DOOR)


async def open_door_from_indoor(link: IsapiLink, door_no: int = 1) -> None:
    """Have an indoor station open a door of the door station it is linked to.

    Raises HikvisionError when the indoor station refuses it.
    """
    await link.write_xml(f"/ISAPI/AccessControl/RemoteControl/door/{seg(str(door_no))}", _INDOOR_DOOR_CONTROL)
