"""The temperatures a thermal picture is drawn over (``/ISAPI/Image/channels/<ch>/tempRange``).

Its limits have a decimal and only make sense together, so they are no setting of the table of
``services.settings.image``, which holds the mode alone (``temperature_range_mode``: give the
limits back to the camera with its ``automatic``).
"""

from __future__ import annotations

from typing import Final

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.isapi.wire.link import IsapiLink
from aiohikvision.isapi.wire.xmlview import RawDocument
from aiohikvision.models.temperature_range import TemperatureRange
from aiohikvision.parsers.ids import seg
from aiohikvision.parsers.media import MANUAL_RANGE, parse_temperature_range
from aiohikvision.services._untried import untried
from aiohikvision.services.write import VerifyMismatch

PATH: Final = "/ISAPI/Image/channels/{ch}/tempRange"


async def read(link: IsapiLink, channel_id: str) -> TemperatureRange | None:
    """Return the range a thermal channel draws now; None when it has none to set."""
    return parse_temperature_range(await link.read_xml(PATH.format(ch=seg(channel_id)), optional=True))


@untried
async def write(link: IsapiLink, channel_id: str, lower: float, upper: float) -> None:
    """Draw a channel over a range of its own, in degrees Celsius to one decimal, and read it back.

    The camera stops choosing the range. Raises ``ValueError`` when the lower limit is not
    below the upper one, ``Unsupported`` when the channel has no such range, and
    ``VerifyMismatch`` when the camera kept another one.
    """
    wanted = TemperatureRange(automatic=False, lower=round(float(lower), 1), upper=round(float(upper), 1))
    if lower >= upper or wanted.lower == wanted.upper:
        msg = f"the lower limit {lower} is not below the upper one {upper}"
        raise ValueError(msg)
    path = PATH.format(ch=seg(channel_id))
    document = RawDocument(await link.read_text(path) or "")
    if not document.set("mode", MANUAL_RANGE):
        msg = f"{path} has no mode"
        raise Unsupported(msg)
    # A camera that chooses the range may leave the limits out: they follow the mode, upper first.
    for name, value in (("temperatureLowerLimit", wanted.lower), ("temperatureUpperLimit", wanted.upper)):
        if not document.set(name, str(value)):
            document.insert_after("mode", name, str(value))
    await link.write_xml(path, document.text)
    if await read(link, channel_id) != wanted:
        msg = f"{path} kept another range"
        raise VerifyMismatch(msg, 200, "verify", element="TempRange")
