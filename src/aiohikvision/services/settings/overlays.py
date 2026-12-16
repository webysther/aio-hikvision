"""What a camera writes over its picture (``/ISAPI/System/Video/inputs/channels/<n>/overlays``).

Whether it writes the date and time (``DateTimeOverlay/enabled``) and its own name
(``channelNameOverlay/enabled``) in a corner of its video and of its snapshots. A switch is
offered when the capabilities of the overlays have its element (and, when they list its choices,
both ``true`` and ``false``): a DS-KD8003 (V3.7.3) lists them for the date, not for the name.
The name itself, and the formats of the date and time, are not settings. The channel of these
settings is the camera's.
"""

from __future__ import annotations

from aiohikvision.cgi.resources import DATE_OVERLAY, NAME_OVERLAY
from aiohikvision.isapi.wire.link import IsapiLink
from aiohikvision.isapi.wire.xmlview import XmlNode
from aiohikvision.models.settings import SettingCapability, SettingKind, SettingSpec, SettingValue
from aiohikvision.parsers.ids import seg
from aiohikvision.services.write import patch_and_verify

OVERLAYS_PATH = "/ISAPI/System/Video/inputs/channels/{channel}/overlays"


def _s(key: str, field: str) -> SettingSpec:
    """Shorthand for a :class:`SettingSpec` of an overlay: the switch of one element."""
    return SettingSpec(key, SettingKind.SWITCH, "", "", (field,), enabled_default=False, source="overlays")


SETTINGS: tuple[SettingSpec, ...] = (
    _s("date_overlay", "DateTimeOverlay/enabled"),
    _s("name_overlay", "channelNameOverlay/enabled"),
)


ALONE = {"date_overlay": DATE_OVERLAY, "name_overlay": NAME_OVERLAY}
"""Each overlay alone: a camera of before ISAPI has no document of them all."""


def _path(channel: str) -> str:
    return OVERLAYS_PATH.format(channel=seg(channel))


async def _read_alone(link: IsapiLink, channel_id: str, keys: set[str] | None) -> dict[str, SettingValue]:
    """Whether each overlay of a camera of before ISAPI is shown now, each read by itself."""
    values: dict[str, SettingValue] = {}
    for setting in SETTINGS:
        if keys is not None and setting.key not in keys:
            continue
        document = await link.read_xml(ALONE[setting.key].format(channel=seg(channel_id)), optional=True)
        if document is not None and (text := document.text("enabled")) is not None:
            values[setting.key] = SettingValue(setting.fields[0], text)
    return values


def parse_capabilities(document: XmlNode | None) -> dict[str, SettingCapability]:
    """The overlays the capabilities let switch."""
    if document is None:
        return {}
    found: dict[str, SettingCapability] = {}
    for setting in SETTINGS:
        node = document.first(setting.fields[0])
        if node is None:
            continue
        choices = {choice.lower() for choice in node.options("")}
        if not choices or {"true", "false"} <= choices:
            found[setting.key] = SettingCapability(setting.key)
    return found


def parse_values(document: XmlNode | None, keys: set[str] | None = None) -> dict[str, SettingValue]:
    """Whether each overlay is shown now."""
    if document is None:
        return {}
    values: dict[str, SettingValue] = {}
    for setting in SETTINGS:
        field = setting.fields[0]
        text = document.text(field)
        if (keys is None or setting.key in keys) and text is not None:
            values[setting.key] = SettingValue(field, text)
    return values


async def read_capabilities(link: IsapiLink, channel_id: str) -> dict[str, SettingCapability]:
    """The overlays of a camera that can be switched: those it has, on a camera of before ISAPI."""
    if link.cgi:
        return {key: SettingCapability(key) for key in await _read_alone(link, channel_id, None)}
    return parse_capabilities(await link.read_xml(f"{_path(channel_id)}/capabilities", optional=True))


async def read_values(
    link: IsapiLink, channel_id: str, keys: set[str] | None = None
) -> dict[str, SettingValue] | None:
    """Whether each overlay of a camera is shown now, of ``keys`` (None: every one).

    None when the device does not serve the overlays of the channel.
    """
    if link.cgi:
        return await _read_alone(link, channel_id, keys) or None
    document = await link.read_xml(_path(channel_id), optional=True)
    return parse_values(document, keys) if document is not None else None


async def write(link: IsapiLink, channel_id: str, key: str, field: str, value: str) -> None:
    """Show or hide an overlay and read it back; the rest of the overlays are sent as they are."""
    if link.cgi:
        path = ALONE[key].format(channel=seg(channel_id))
        await patch_and_verify(link, path, {field.rpartition("/")[2]: value})
        return
    await patch_and_verify(link, _path(channel_id), {field: value})
