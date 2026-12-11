"""How long each door of an access-control device stays open, and its name (``Door/param``).

``/ISAPI/AccessControl/Door/param/<door>`` holds a door's name (``doorName``, "Door1" and
"Door2" on a DS-KD8003, V3.7.3, until its web page changes them) and ``openDuration``: how long
its lock relay stays released when the door is opened, in seconds (1 s for door 1 and 7 s for
door 2 on the same device). The channel of these settings is the door's number.
"""

from __future__ import annotations

from typing import Final

from aiohikvision.isapi.wire.link import IsapiLink
from aiohikvision.isapi.wire.xmlview import XmlNode
from aiohikvision.models.settings import SettingCapability, SettingKind, SettingSpec, SettingValue
from aiohikvision.parsers.ids import seg
from aiohikvision.services.write import patch_and_verify

DOOR_PATH = "/ISAPI/AccessControl/Door/param/{door}"
OPEN_TIME_FIELD = "openDuration"
# The name of a door as its web page sets it ("Door1", "Door2" until someone changes them).
NAME_FIELD = "doorName"
# The range of openDuration in Hikvision's access control guide (seconds), used when the door
# has no capabilities document; the device itself refuses a value outside its own range.
DEFAULT_OPEN_TIME: Final = (1, 255)
# The length of doorName a DS-KD8003 (V3.7.3) takes, as its capabilities say: used when the
# door has no capabilities document, or one without it.
DEFAULT_NAME_LENGTH: Final = (1, 32)

SETTINGS: tuple[SettingSpec, ...] = (
    SettingSpec(
        "open_time",
        SettingKind.NUMBER,
        "",
        "",
        (OPEN_TIME_FIELD,),
        enabled_default=True,
        seconds=True,
        source="door",
    ),
    SettingSpec("door_name", SettingKind.TEXT, "", "", (NAME_FIELD,), enabled_default=True, source="door"),
)


def _path(door: str) -> str:
    return DOOR_PATH.format(door=seg(door))


# The settings of a door, by the element of its parameters each one is
FIELDS: Final = {"open_time": OPEN_TIME_FIELD, "door_name": NAME_FIELD}


def _range(capabilities: XmlNode | None, field: str, default: tuple[int, int]) -> tuple[int, int]:
    """The range the capabilities give an element, or ``default`` when they give none that holds."""
    node = capabilities.first(field) if capabilities is not None else None
    if node is None:
        return default
    try:
        low, high = int(node.attrs["min"]), int(node.attrs["max"])
    except (KeyError, ValueError):
        return default
    return (low, high) if low < high else default


def parse_capabilities(
    document: XmlNode | None, capabilities: XmlNode | None
) -> dict[str, SettingCapability]:
    """The open time and the name of a door, those its parameters have, with their ranges.

    The range of the name is that of its length.
    """
    if document is None:
        return {}
    found: dict[str, SettingCapability] = {}
    if document.text(OPEN_TIME_FIELD) is not None:
        low, high = _range(capabilities, OPEN_TIME_FIELD, DEFAULT_OPEN_TIME)
        found["open_time"] = SettingCapability("open_time", minimum=low, maximum=high)
    if document.text(NAME_FIELD) is not None:
        low, high = _range(capabilities, NAME_FIELD, DEFAULT_NAME_LENGTH)
        found["door_name"] = SettingCapability("door_name", minimum=low, maximum=high)
    return found


def parse_values(document: XmlNode | None, keys: set[str] | None = None) -> dict[str, SettingValue]:
    """The open time and the name of a door now, those wanted (all by default)."""
    if document is None:
        return {}
    values: dict[str, SettingValue] = {}
    for key, field in FIELDS.items():
        text = document.text(field) if keys is None or key in keys else None
        if text is not None:
            values[key] = SettingValue(field, text)
    return values


def parse_name(document: XmlNode | None) -> str | None:
    """The name of a door, if its parameters give one."""
    name = (document.text(NAME_FIELD) or "").strip() if document is not None else ""
    return name or None


async def read_name(link: IsapiLink, door: int) -> str | None:
    """Read the name of a door; None when the device has no door parameters or leaves it empty."""
    return parse_name(await link.read_xml(_path(str(door)), optional=True))


async def read_capabilities(link: IsapiLink, channel_id: str) -> dict[str, SettingCapability]:
    """The open time and the name of door ``channel_id``, if the device has door parameters."""
    document = await link.read_xml(_path(channel_id), optional=True)
    if document is None:
        return {}
    capabilities = await link.read_xml(f"{_path(channel_id)}/capabilities", optional=True)
    return parse_capabilities(document, capabilities)


async def read_values(
    link: IsapiLink, channel_id: str, keys: set[str] | None = None
) -> dict[str, SettingValue] | None:
    """The open time and the name of door ``channel_id`` now, of ``keys`` (None: every one).

    None when the device has no parameters for that door.
    """
    document = await link.read_xml(_path(channel_id), optional=True)
    return parse_values(document, keys) if document is not None else None


async def write(link: IsapiLink, channel_id: str, key: str, field: str, value: str) -> None:
    """Change how long a door stays open, or its name, and read it back."""
    await patch_and_verify(link, _path(channel_id), {field: value})
