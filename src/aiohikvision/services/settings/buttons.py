"""The number each call button of a door station calls (``/ISAPI/VideoIntercom/keyCfg/<n>``).

A call button (``KeyCfg``) calls a room by its number (``callNumber``, 1 to 9999 on a DS-KD8003,
V3.7.3, whose one button calls room 1) when its ``callMethod`` is ``callNumber``; the room's
number leads to its indoor station, or to a SIP number (the door station's Number Settings).
Only that number is a setting, offered when the button calls a number and its capabilities
give the range; its schedule (``templateNo`` and the week and holiday plans) is not. The
channel is the button's ``id``, as ``keyCfg`` lists them (``read_call_buttons``).
"""

from __future__ import annotations

from aiohikvision.isapi.wire.link import IsapiLink
from aiohikvision.isapi.wire.xmlview import XmlNode
from aiohikvision.models.settings import SettingCapability, SettingKind, SettingSpec, SettingValue
from aiohikvision.parsers.ids import seg
from aiohikvision.services.write import patch_and_verify

BUTTONS_PATH = "/ISAPI/VideoIntercom/keyCfg"
BUTTON_PATH = "/ISAPI/VideoIntercom/keyCfg/{button}"
NUMBER_FIELD = "callNumber"
METHOD_FIELD = "callMethod"
# The method of a button that calls a room (the other one calls the management center).
CALLS_A_NUMBER = "callNumber"

SETTINGS: tuple[SettingSpec, ...] = (
    SettingSpec(
        "call_button_number",
        SettingKind.NUMBER,
        "",
        "",
        (NUMBER_FIELD,),
        source="button",
    ),
)


def _path(button: str) -> str:
    return BUTTON_PATH.format(button=seg(button))


def parse_call_buttons(document: XmlNode | None) -> tuple[int, ...]:
    """The ids of the call buttons ``keyCfg`` lists, in order."""
    if document is None:
        return ()
    ids = (node.text("id") for node in document.all("KeyCfg"))
    return tuple(int(text) for text in ids if text is not None and text.strip().isdigit())


async def read_call_buttons(link: IsapiLink) -> tuple[int, ...]:
    """Read the call buttons of a door station; none when it has no ``keyCfg``."""
    return parse_call_buttons(await link.read_xml(BUTTONS_PATH, optional=True))


def parse_capabilities(
    document: XmlNode | None, capabilities: XmlNode | None
) -> dict[str, SettingCapability]:
    """The number of a button that calls a room, with the range its capabilities give."""
    if (
        document is None
        or document.text(METHOD_FIELD) != CALLS_A_NUMBER
        or document.text(NUMBER_FIELD) is None
    ):
        return {}
    node = capabilities.first(NUMBER_FIELD) if capabilities is not None else None
    if node is None:
        return {}
    try:
        low, high = int(node.attrs["min"]), int(node.attrs["max"])
    except (KeyError, ValueError):
        return {}
    if high <= low:
        return {}
    return {"call_button_number": SettingCapability("call_button_number", minimum=low, maximum=high)}


def parse_values(document: XmlNode | None, keys: set[str] | None = None) -> dict[str, SettingValue]:
    """The number a button calls now."""
    if document is None or (keys is not None and "call_button_number" not in keys):
        return {}
    text = document.text(NUMBER_FIELD)
    return {"call_button_number": SettingValue(NUMBER_FIELD, text)} if text is not None else {}


async def read_capabilities(link: IsapiLink, channel_id: str) -> dict[str, SettingCapability]:
    """The number button ``channel_id`` calls, if it calls a room."""
    document = await link.read_xml(_path(channel_id), optional=True)
    if document is None:
        return {}
    return parse_capabilities(
        document, await link.read_xml(f"{_path(channel_id)}/capabilities", optional=True)
    )


async def read_values(
    link: IsapiLink, channel_id: str, keys: set[str] | None = None
) -> dict[str, SettingValue] | None:
    """The number button ``channel_id`` calls now, if ``keys`` (None: every one) asks for it.

    None when the device has no such button.
    """
    document = await link.read_xml(_path(channel_id), optional=True)
    return parse_values(document, keys) if document is not None else None


async def write(link: IsapiLink, channel_id: str, key: str, field: str, value: str) -> None:
    """Change the number a button calls and read it back."""
    await patch_and_verify(link, _path(channel_id), {field: value})
