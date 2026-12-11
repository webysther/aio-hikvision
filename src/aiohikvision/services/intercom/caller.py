"""Who is calling: ``/ISAPI/VideoIntercom/callerInfo``.

A door station names the device of a call by where it sits in a building's intercom numbering
(building, unit, floor, zone, device number) and by its type, as an indoor station shows it
when it rings. A DS-KD8003 (V3.7.3) at rest answers building 1, unit 1, floor 1, zone 1,
device 0, type 1, one lock, idle; its capabilities give the ranges: building 1 to 999, unit 1
to 99, floor -10 to 10, zone 1 to 9, device 0 to 65535, type 1 to 12, locks 1 to 2.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from aiohikvision.services.intercom._json import block, integer, text
from aiohikvision.services.intercom.call_status import CallStatus
from aiohikvision.services.intercom.capabilities import canonical_call_status

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink

CALLER_PATH = "/ISAPI/VideoIntercom/callerInfo?format=json"


@dataclass(frozen=True, slots=True)
class CallerInfo:
    """The device of a call, in the numbering of a building's intercom; None where it does not say."""

    building: int | None = None
    """Its building number (``buildingNo``)."""
    unit: int | None = None
    """Its unit within the building (``unitNo``)."""
    floor: int | None = None
    """Its floor (``floorNo``); below ground is negative."""
    zone: int | None = None
    """Its zone, the community it belongs to (``zoneNo``)."""
    device_number: int | None = None
    """Its number among the devices of its place (``devNo``)."""
    device_type: int | None = None
    """The code of its kind of device (``devType``, 1 to 12), as the door station writes it:
    the codes are not documented, so it is left a number."""
    locks: int | None = None
    """How many locks it opens (``lockNum``)."""
    status: CallStatus | None = None
    """Where the call stands: idle, ringing or in a call."""


def parse_caller(document: object) -> CallerInfo | None:
    """Return the device of a call from ``callerInfo``; None when the document holds none."""
    info = block(document, "CallerInfo")
    if not info:
        return None
    status = text(info.get("status"))
    return CallerInfo(
        building=integer(info.get("buildingNo")),
        unit=integer(info.get("unitNo")),
        floor=integer(info.get("floorNo")),
        zone=integer(info.get("zoneNo")),
        device_number=integer(info.get("devNo")),
        device_type=integer(info.get("devType")),
        locks=integer(info.get("lockNum")),
        status=CallStatus.of(canonical_call_status(status)) if status is not None else None,
    )


async def read_caller(link: IsapiLink) -> CallerInfo | None:
    """Read the device of the call; None when the door station does not answer ``callerInfo``."""
    return parse_caller(await link.read_json(CALLER_PATH, optional=True))
