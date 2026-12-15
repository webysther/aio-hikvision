"""What an intercom device does through port 8000 in one answer: a notice, a door, its linked stations.

::

    async with aiohikvision.connect("192.0.2.20", "admin", "password", sdk=True) as hik:
        link = hik.device.link
        await intercom.notify(link, "Front door", "A parcel", picture=jpeg)
        linked = await intercom.read_linked_addresses(link)

No ISAPI request is known for a notice: this port is the only way. The others have one, for the devices
that take it. A device that refuses raises what :func:`~aiohikvision.sdk.statuses.fault_of` says:
``Unsupported``, ``Forbidden``, or ``DeviceRejected`` (``retryable`` when it is busy).
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Final

from aiohikvision.isapi.wire.faults import NotIsapi
from aiohikvision.isapi.wire.xmlview import XmlError, XmlNode, parse
from aiohikvision.sdk import intercom_frames as frames
from aiohikvision.sdk.intercom_frames import (
    INTERCOM_ABILITY,
    WHOLE_DEVICE,
    DoorCommand,
    IntercomCommand,
    LinkedAddresses,
    NoticeLevel,
    StationNumber,
    Unit,
)
from aiohikvision.sdk.statuses import fault_of
from aiohikvision.services._untried import untried

if TYPE_CHECKING:
    from aiohikvision.sdk.link import SdkLink

REASON: Final = "aiohikvision"
"""Why a door was opened, in the device's record of it: who asked."""


async def _ask(link: SdkLink, command: IntercomCommand, body: bytes, *, changes: bool = False) -> bytes:
    """Send a command and return the body of its answer; raise the fault of a refusal."""
    status, answer = await link.command(command, body, changes=changes)
    if (fault := fault_of(status)) is not None:
        raise fault
    return answer


async def notify(
    link: SdkLink,
    title: str,
    text: str,
    *,
    picture: bytes | None = None,
    level: NoticeLevel = NoticeLevel.NOTIFICATION,
    number: str | None = None,
    at: datetime | None = None,
) -> str:
    """Show a notice on the screen of an indoor station (a write); return its number.

    ``title``: 63 UTF-8 bytes at most, without line breaks; ``text``: 1023 at most. ``picture``: a JPEG of
    512 KiB at most. What does not fit raises ``ValueError``, and nothing is sent. ``number``: what the
    notice is known by, 31 bytes at most; made from the time when not given. ``at``: when it happened, in
    the station's own time; now, in this machine's, when not given.
    """
    at = at if at is not None else datetime.now().astimezone()
    number = number if number is not None else f"{at:%Y%m%d%H%M%S%f}"
    body = frames.notice_request(title, text, number=number, at=at, level=level, picture=picture)
    await _ask(link, IntercomCommand.NOTICE, body, changes=True)
    return number


async def open_door(link: SdkLink, door: int = 1, *, reason: str = REASON) -> None:
    """Open a door of a door station, for the time it is set to (a write).

    ``door``: from 1, the lock of the door station itself; 2 is the one of its external module. The
    device writes the ``reason`` (31 bytes at most) in its record of the unlocking.
    """
    await _ask(link, IntercomCommand.UNLOCK, frames.unlock_request(door, reason=reason), changes=True)


@untried
async def control_door(link: SdkLink, door: int, command: DoorCommand) -> None:
    """Open, close or hold a door of an access control device (a write); ``door`` is from 1.

    It is another command than :func:`open_door`'s, whose device only opens and closes: this is the one
    that can hold a door. One held stays so until it is told to close or open.
    """
    await _ask(link, IntercomCommand.CONTROL_DOOR, frames.control_request(door, command), changes=True)


async def read_linked_addresses(link: SdkLink) -> LinkedAddresses:
    """Read the addresses of the stations it is linked to: of an indoor station, its door station's."""
    return frames.read_linked_addresses(await _ask(link, IntercomCommand.LINKED_ADDRESSES, WHOLE_DEVICE))


async def read_station_number(link: SdkLink) -> StationNumber:
    """Read what the station is, and its place in the numbering of the building."""
    return frames.read_station_number(await _ask(link, IntercomCommand.STATION_NUMBER, WHOLE_DEVICE))


async def read_ability(link: SdkLink, ability: int = INTERCOM_ABILITY) -> XmlNode:
    """Read what the device says it can do, as a document: of an intercom device, unless asked another."""
    answer = await _ask(link, IntercomCommand.ABILITY, frames.ability_request(ability))
    try:
        return parse(answer.rstrip(b"\0"))
    except XmlError as err:
        msg = f"the ability {ability:#x} is no XML document"
        raise NotIsapi(msg) from err


async def count_outputs(link: SdkLink) -> int | None:
    """Read how many outputs (the relays of its doors) an intercom device has; None when it does not say."""
    for node in (await read_ability(link)).walk("IOOutNo"):
        if (most := node.attrs.get("max", "").strip()).isdecimal():
            return int(most)
    return None


__all__ = [
    "REASON",
    "DoorCommand",
    "LinkedAddresses",
    "NoticeLevel",
    "StationNumber",
    "Unit",
    "control_door",
    "count_outputs",
    "notify",
    "open_door",
    "read_ability",
    "read_linked_addresses",
    "read_station_number",
]
