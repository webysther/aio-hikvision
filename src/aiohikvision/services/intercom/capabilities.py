"""Hikvision Video Intercom and Access Control."""

from __future__ import annotations

import json
from dataclasses import dataclass

from aiohikvision.isapi.wire.link import IsapiLink
from aiohikvision.isapi.wire.xmlview import XmlNode
from aiohikvision.parsers.ids import seg
from aiohikvision.services._untried import untried

_DOOR_CONTROL_CMD = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<RemoteControlDoor version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">'
    "<cmd>{cmd}</cmd></RemoteControlDoor>"
)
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
    """What a door station's video intercom and remote door control say they can do."""

    has_call_status: bool = False
    """Whether it answers ``/ISAPI/VideoIntercom/callStatus``, by its flag or, when the flag is
    missing, by asking."""
    doors: tuple[int, ...] = ()
    """The doors its remote control opens, by number from 1; empty when it opens none."""
    doors_listed: bool = False
    """Whether the doors come from the remote door control capabilities, which list them all,
    rather than from a single flag of the intercom's (then door 1 alone)."""
    door_commands: tuple[str, ...] = ()
    """The commands the remote door control takes, as written (``open``, ``close``,
    ``alwaysOpen``, ``resume`` on a DS-KD8003, V3.7.3); empty when it does not say."""


def parse_capabilities(intercom_doc: XmlNode | None, door_doc: XmlNode | None) -> IntercomCapabilities | None:
    """Return the capabilities from the intercom's and the remote door control's documents.

    The doors are the remote door control's range of ``doorNo`` when it takes ``open`` (door 1
    when it gives no range), else door 1 when the intercom says it opens a door remotely. None
    when neither document was answered.
    """
    if intercom_doc is None and door_doc is None:
        return None
    has_call_status = bool(intercom_doc and intercom_doc.flag("isSupportCallStatus", False))
    doors: list[int] = []
    if door_doc is not None:
        door_node = door_doc.first("doorNo")
        cmds = [c.lower() for c in door_doc.options("cmd")]
        if not cmds or "open" in cmds:
            if door_node is not None:
                min_door = door_node.attrs.get("min")
                max_door = door_node.attrs.get("max")
                if min_door and max_door and min_door.isdigit() and max_door.isdigit():
                    doors.extend(range(int(min_door), int(max_door) + 1))
            if not doors:
                doors.append(1)
    elif intercom_doc and intercom_doc.flag("isSupportRemoteOpenDoor", False):
        doors.append(1)
    return IntercomCapabilities(
        has_call_status=has_call_status,
        doors=tuple(doors),
        doors_listed=door_doc is not None,
        door_commands=tuple(door_doc.options("cmd")) if door_doc is not None else (),
    )


async def read_capabilities(link: IsapiLink) -> IntercomCapabilities | None:
    """Read the capabilities of the video intercom and the remote door control.

    None when the device answers neither (it is no door station). A call status the intercom
    does not mention is asked for, as some door stations answer it all the same.
    """
    intercom_doc = await link.read_xml("/ISAPI/VideoIntercom/capabilities", optional=True)
    door_doc = await link.read_xml("/ISAPI/AccessControl/RemoteControl/door/capabilities", optional=True)
    caps = parse_capabilities(intercom_doc, door_doc)
    # Some door stations (Safire SF-VI111, firmware V2.2.53) answer callStatus
    # without advertising isSupportCallStatus, so an absent flag is settled by
    # asking the endpoint itself. An explicit false is taken at its word.
    if (
        caps is not None
        and not caps.has_call_status
        and intercom_doc is not None
        and intercom_doc.flag("isSupportCallStatus") is None
        and await read_call_status(link) is not None
    ):
        caps.has_call_status = True
    return caps


def canonical_call_status(raw: str | None) -> str:
    """Return a door station's call status in one spelling: ``idle``, ``ringing`` or ``on_call``.

    ``ring`` and ``onCall`` are spelled the library's way; anything else, or nothing, is ``idle``.
    """
    if not raw:
        return "idle"
    clean = raw.strip().lower()
    if clean in ("ring", "ringing"):
        return "ringing"
    if clean in ("oncall", "on_call"):
        return "on_call"
    return "idle"


async def read_call_status(link: IsapiLink) -> str | None:
    """Read where the door station's call stands (:func:`canonical_call_status`).

    None when the door station does not answer ``/ISAPI/VideoIntercom/callStatus`` or answers
    something other than its JSON.
    """
    reply = await link.read_text("/ISAPI/VideoIntercom/callStatus?format=json", optional=True)
    if reply is None:
        return None
    try:
        data = json.loads(reply)
        status = data.get("CallStatus", {}).get("status")
        return canonical_call_status(status)
    except (json.JSONDecodeError, KeyError, AttributeError):
        return None


async def remote_open_door(link: IsapiLink, door_no: int = 1) -> None:
    """Open a door by its remote control: its lock relay pulses for the door's open time.

    Raises HikvisionError when the door station refuses it.
    """
    await remote_door_command(link, door_no, "open")


@untried
async def open_first_door(link: IsapiLink) -> None:
    """Open door 1 by the video intercom (``remoteOpenDoor``), for a door station without the remote control.

    It opens no other door. Raises HikvisionError when the door station refuses it.
    """
    await link.write_xml("/ISAPI/VideoIntercom/remoteOpenDoor", _REMOTE_OPEN_DOOR)


async def remote_door_command(link: IsapiLink, door_no: int, cmd: str) -> None:
    """Send a door a command of its remote control (open, close, alwaysOpen, resume...)."""
    await link.write_xml(
        f"/ISAPI/AccessControl/RemoteControl/door/{seg(str(door_no))}",
        _DOOR_CONTROL_CMD.format(cmd=cmd),
    )


async def open_door_from_indoor(link: IsapiLink, door_no: int = 1) -> None:
    """Have an indoor station open a door of the door station it is linked to.

    Raises HikvisionError when the indoor station refuses it.
    """
    await link.write_xml(f"/ISAPI/AccessControl/RemoteControl/door/{seg(str(door_no))}", _INDOOR_DOOR_CONTROL)
