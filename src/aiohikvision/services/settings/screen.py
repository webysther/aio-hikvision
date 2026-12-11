"""Settings of a door station's touch screen (``VideoIntercom/SubModules/<n>/Configurations``, JSON).

A DS-KD8003 with a DS-KD-TDM touch screen module (V1.0.3) keeps here the screen's backlight
(``Backlight/brightness``, 1 to 10), whether it beeps when touched (``enableKeypadTone``), the
page it comes back to (``customInterface``: ``dial``, ``contacts``, ``callButton`` or ``card``)
and its theme (``themeMode``: ``dark`` or ``light``). The channel of these settings is the
number of the sub module; a sub module without a screen has no such document.
"""

from __future__ import annotations

from typing import Any

from aiohikvision.isapi.wire.link import IsapiLink
from aiohikvision.models.settings import SettingCapability, SettingKind, SettingSpec, SettingValue
from aiohikvision.parsers.ids import seg
from aiohikvision.services.write import patch_json_and_verify

ROOT = "SubModulesCfg"
CONFIG_PATH = "/ISAPI/VideoIntercom/SubModules/{module}/Configurations?format=json"
CAPS_PATH = "/ISAPI/VideoIntercom/SubModules/{module}/Configurations/capabilities?format=json"


def _s(key: str, platform: SettingKind, field: str) -> SettingSpec:
    """Shorthand for a :class:`SettingSpec` of the screen: one element of ``SubModulesCfg``."""
    return SettingSpec(key, platform, ROOT, "", (field,), enabled_default=True, source="screen")


SETTINGS: tuple[SettingSpec, ...] = (
    _s("screen_brightness", SettingKind.NUMBER, "Backlight/brightness"),
    _s("keypad_tone", SettingKind.SWITCH, "enableKeypadTone"),
    _s("home_screen", SettingKind.SELECT, "customInterface"),
    _s("screen_theme", SettingKind.SELECT, "themeMode"),
)
BY_KEY = {setting.key: setting for setting in SETTINGS}


def _body(document: Any) -> dict[str, Any]:
    """The ``SubModulesCfg`` object of a JSON document; empty when it has none."""
    body = document.get(ROOT) if isinstance(document, dict) else None
    return body if isinstance(body, dict) else {}


def _at(body: dict[str, Any], field: str) -> Any:  # any JSON value
    """Return the member a field names, following ``/``; None when absent."""
    value: Any = body
    for name in field.split("/"):
        value = value.get(name) if isinstance(value, dict) else None
    return value


def _text(value: Any) -> str:  # any JSON value
    """A JSON value as the text of a setting: booleans as ``true`` and ``false``."""
    return str(value).lower() if isinstance(value, bool) else str(value)


def _whole(value: Any) -> int | None:  # any JSON value
    """A JSON value as a whole number; None when it is not one."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _capability(setting: SettingSpec, entry: Any) -> SettingCapability | None:
    """What an entry of the capabilities allows a setting; None when it gives no choice.

    A number needs ``@min`` below ``@max``; a switch, both ``true`` and ``false``; a choice, two
    options at least.
    """
    if setting.kind == "number":
        low = _whole(entry.get("@min")) if isinstance(entry, dict) else None
        high = _whole(entry.get("@max")) if isinstance(entry, dict) else None
        if low is None or high is None or high <= low:
            return None
        return SettingCapability(setting.key, minimum=low, maximum=high)
    # A switch is offered as "true,false"; a choice lists its options under @opt.
    offered = entry.get("@opt") if isinstance(entry, dict) else entry
    if isinstance(offered, str):
        offered = offered.split(",")
    if not isinstance(offered, list):
        return None
    options = tuple(_text(option).strip() for option in offered)
    if setting.kind == "switch":
        return SettingCapability(setting.key) if {"true", "false"} <= set(options) else None
    return SettingCapability(setting.key, options=options) if len(options) > 1 else None


def parse_capabilities(document: Any) -> dict[str, SettingCapability]:  # JSON
    """The settings of the screen its capabilities describe."""
    body = _body(document)
    found: dict[str, SettingCapability] = {}
    for setting in SETTINGS:
        capability = _capability(setting, _at(body, setting.fields[0]))
        if capability is not None:
            found[setting.key] = capability
    return found


def parse_values(document: Any, keys: set[str] | None = None) -> dict[str, SettingValue]:
    """The settings of the screen now."""
    body = _body(document)
    values: dict[str, SettingValue] = {}
    for setting in SETTINGS:
        field = setting.fields[0]
        if (keys is None or setting.key in keys) and (value := _at(body, field)) is not None:
            values[setting.key] = SettingValue(field, _text(value))
    return values


async def read_capabilities(link: IsapiLink, channel_id: str) -> dict[str, SettingCapability]:
    """The settings of sub module ``channel_id``, if it is a screen."""
    return parse_capabilities(await link.read_json(CAPS_PATH.format(module=seg(channel_id)), optional=True))


async def read_values(
    link: IsapiLink, channel_id: str, keys: set[str] | None = None
) -> dict[str, SettingValue] | None:
    """The settings of sub module ``channel_id`` now, of ``keys`` (None: every one).

    None when the sub module has no configuration document (it is not a screen).
    """
    document = await link.read_json(CONFIG_PATH.format(module=seg(channel_id)), optional=True)
    return parse_values(document, keys) if document is not None else None


async def write(link: IsapiLink, channel_id: str, key: str, field: str, value: str) -> None:
    """Change one setting of the screen and read it back; numbers and switches as JSON ones."""
    kind = BY_KEY[key].kind
    sent: Any = value == "true" if kind == "switch" else int(value) if kind == "number" else value
    await patch_json_and_verify(link, CONFIG_PATH.format(module=seg(channel_id)), ROOT, {field: sent})
