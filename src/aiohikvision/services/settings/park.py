# Copyright (c) 2026 yannik2480, MIT License
"""Park action of a PTZ channel: what the camera does after it was left idle.

``/ISAPI/PTZCtrl/channels/<ch>/parkaction`` holds whether the park action is on, the idle
time and the action (preset, patrol, pattern, scans) with its number. Ranges and action types
come from ``parkaction/capabilities`` where the device offers it; otherwise the limits of the
web interface are used, as long as the park action document itself is readable.

Type and number are one setting on the device: after a scan it stores the number 0, which a
preset refuses. A change of type therefore sends a number the new action accepts.
"""

from __future__ import annotations

from typing import Any

from aiohikvision.isapi.wire.link import IsapiLink
from aiohikvision.isapi.wire.xmlview import XmlNode
from aiohikvision.models.settings import SettingCapability, SettingKind, SettingSpec, SettingValue
from aiohikvision.parsers.ids import seg
from aiohikvision.parsers.media import PTZ, parse_presets
from aiohikvision.services.write import patch_and_verify

PARK_PATH = "/ISAPI/PTZCtrl/channels/{ch}/parkaction"


def _s(key: str, platform: SettingKind, field: str, **kw: Any) -> SettingSpec:
    """Shorthand for a :class:`SettingSpec` of the park action: one element of ``ParkAction``."""
    return SettingSpec(key, platform, "ParkAction", "", (field,), enabled_default=True, source="park", **kw)


SETTINGS: tuple[SettingSpec, ...] = (
    _s("park_action", SettingKind.SWITCH, "enabled"),
    _s("park_time", SettingKind.NUMBER, "Parktime", seconds=True),
    _s("park_action_type", SettingKind.SELECT, "Action/ActionType"),
    _s("park_action_number", SettingKind.SELECT, "Action/ActionNum"),
)

# Used when the device has no capability document for the park action.
DEFAULT_TIME = (5, 720)
DEFAULT_NUMBER = (1, 300)
DEFAULT_TYPES = (
    "autoscan",
    "framescan",
    "randomscan",
    "patrol",
    "pattern",
    "preset",
    "panoramascan",
    "tiltscan",
)
# Actions that take a number, with the numbers of the web interface; scans take none.
NUMBERED: dict[str, tuple[int, int]] = {"preset": (1, 32), "patrol": (1, 8), "pattern": (1, 4)}
NUMBER_FIELD = "Action/ActionNum"


def _span(node: XmlNode | None, default: tuple[int, int]) -> tuple[int, int]:
    """Return the ``min`` and ``max`` of a capability element; ``default`` when they make no range."""
    if node is None:
        return default
    try:
        low, high = int(node.attrs["min"]), int(node.attrs["max"])
    except (KeyError, ValueError):
        return default
    return (low, high) if high > low else default


def parse_capabilities(document: XmlNode | None, caps: XmlNode | None) -> dict[str, SettingCapability]:
    """Park settings of a channel; nothing when the park action document is missing."""
    if document is None:
        return {}
    present = {s.key for s in SETTINGS if document.first(s.fields[0]) is not None}
    found: dict[str, SettingCapability] = {}
    if "park_action" in present:
        found["park_action"] = SettingCapability("park_action")
    if "park_time" in present:
        low, high = _span(caps.first("Parktime") if caps else None, DEFAULT_TIME)
        found["park_time"] = SettingCapability("park_time", minimum=low, maximum=high)
    if "park_action_type" in present:
        types = tuple(caps.options("Action/ActionType")) if caps else ()
        found["park_action_type"] = SettingCapability(
            "park_action_type", options=types if len(types) > 1 else DEFAULT_TYPES
        )
    if "park_action_number" in present:
        low, high = _span(caps.first(NUMBER_FIELD) if caps else None, DEFAULT_NUMBER)
        found["park_action_number"] = SettingCapability("park_action_number", minimum=low, maximum=high)
    return found


def parse_values(document: XmlNode | None, keys: set[str] | None = None) -> dict[str, SettingValue]:
    """Return the values of the park settings of ``keys`` (None: every one) in a park action document.

    A setting whose element the document lacks is left out; empty without a document.
    """
    if document is None:
        return {}
    values: dict[str, SettingValue] = {}
    for setting in SETTINGS:
        if keys is not None and setting.key not in keys:
            continue
        field = setting.fields[0]
        text = document.text(field)
        if text is not None:
            values[setting.key] = SettingValue(field, text)
    return values


def action_numbers(action_type: str | None, span: tuple[int, int], presets: dict[str, str]) -> dict[str, str]:
    """Numbers the action takes (number -> shown name); empty for the scans.

    A preset is one of the stored presets where the channel has any. Otherwise the numbers of
    the web interface are used, within the range the device reports.
    """
    kind = (action_type or "").lower()
    if kind not in NUMBERED:
        return {}
    if kind == "preset" and presets:
        return dict(presets)
    low, high = NUMBERED[kind]
    if max(low, span[0]) <= min(high, span[1]):
        low, high = max(low, span[0]), min(high, span[1])
    return {str(n): str(n) for n in range(low, high + 1)}


async def _number_for(link: IsapiLink, channel_id: str, action_type: str) -> dict[str, str]:
    """Number to send with a new action type: the current one if it fits, else the first."""
    path = PARK_PATH.format(ch=seg(channel_id))
    document = await link.read_xml(path, optional=True)
    if document is None or document.first(NUMBER_FIELD) is None:
        return {}
    caps = await link.read_xml(f"{path}/capabilities", optional=True)
    presets = await link.read_xml(f"{PTZ.format(channel=seg(channel_id))}/presets", optional=True)
    numbers = action_numbers(
        action_type,
        _span(caps.first(NUMBER_FIELD) if caps else None, DEFAULT_NUMBER),
        {str(preset.id): preset.name or str(preset.id) for preset in parse_presets(presets)},
    )
    if not numbers:
        return {}
    current = document.text(NUMBER_FIELD)
    return {NUMBER_FIELD: current if current in numbers else next(iter(numbers))}


async def read_capabilities(link: IsapiLink, channel_id: str) -> dict[str, SettingCapability]:
    """Read the park settings a PTZ channel offers (``/ISAPI/PTZCtrl/channels/<ch>/parkaction``).

    Empty when the device does not serve the park action; its capabilities document, when
    served, gives the ranges and action types.
    """
    path = PARK_PATH.format(ch=seg(channel_id))
    document = await link.read_xml(path, optional=True)
    if document is None:
        return {}
    caps = await link.read_xml(f"{path}/capabilities", optional=True)
    return parse_capabilities(document, caps)


async def read_values(
    link: IsapiLink, channel_id: str, keys: set[str] | None = None
) -> dict[str, SettingValue] | None:
    """Read the park settings of a PTZ channel now (``/ISAPI/PTZCtrl/channels/<ch>/parkaction``).

    ``keys`` None reads every setting; None when the device does not serve the resource.
    """
    document = await link.read_xml(PARK_PATH.format(ch=seg(channel_id)), optional=True)
    return parse_values(document, keys) if document is not None else None


async def write(link: IsapiLink, channel_id: str, key: str, field: str, value: str) -> None:
    """Change one park setting and read it back (``VerifyMismatch`` when it did not stick).

    A new action type is sent with a number it accepts: the current one if it fits, else the first.
    """
    edits = {field: value}
    if key == "park_action_type":
        edits.update(await _number_for(link, channel_id, value))
    await patch_and_verify(link, PARK_PATH.format(ch=seg(channel_id)), edits)
