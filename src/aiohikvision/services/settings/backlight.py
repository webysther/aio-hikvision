"""When the call buttons of a door station light up (``/ISAPI/VideoIntercom/SubModuleBacklight``, JSON).

The backlight of its modules' buttons (``backlightMode``): always on, off, automatic (by the
light it sees) or custom (between ``customBacklightTime``'s ``beginTime`` and ``endTime``; 18:00
to 06:00 on a DS-KD8003, V3.7.3, which offers the four). Its web page sets it from the page
of its call buttons. The document has no root, unlike its siblings; it belongs to the device:
the channel is ignored. The custom hours are kept as the device has them.
"""

from __future__ import annotations

import json
from typing import Any

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.isapi.wire.link import IsapiLink
from aiohikvision.models.settings import SettingCapability, SettingKind, SettingSpec, SettingValue
from aiohikvision.services.write import VerifyMismatch

# The paths its web page reads and writes (the plain path answers JSON too).
BACKLIGHT_PATH = "/ISAPI/VideoIntercom/SubModuleBacklight?format=json"
CAPS_PATH = "/ISAPI/VideoIntercom/SubModuleBacklight/capabilities?format=json"
CAPS_ROOT = "SubModuleBacklightCap"
MODE_FIELD = "backlightMode"

SETTINGS: tuple[SettingSpec, ...] = (
    SettingSpec(
        "button_backlight",
        SettingKind.SELECT,
        "",
        "",
        (MODE_FIELD,),
        enabled_default=True,
        source="backlight",
    ),
)


def parse_capabilities(capabilities: Any) -> dict[str, SettingCapability]:
    """The modes the backlight takes, when its capabilities list more than one."""
    body = capabilities.get(CAPS_ROOT) if isinstance(capabilities, dict) else None
    mode = body.get(MODE_FIELD) if isinstance(body, dict) else None
    offered = mode.get("@opt") if isinstance(mode, dict) else None
    if not isinstance(offered, list):
        return {}
    options = tuple(str(option) for option in offered)
    if len(options) < 2:  # a choice needs two options
        return {}
    return {"button_backlight": SettingCapability("button_backlight", options=options)}


def parse_values(document: Any, keys: set[str] | None = None) -> dict[str, SettingValue]:
    """The backlight's mode now."""
    if keys is not None and "button_backlight" not in keys:
        return {}
    mode = document.get(MODE_FIELD) if isinstance(document, dict) else None
    return {"button_backlight": SettingValue(MODE_FIELD, str(mode))} if isinstance(mode, str) else {}


async def read_capabilities(link: IsapiLink, channel_id: str) -> dict[str, SettingCapability]:
    """The modes of the buttons' backlight (it belongs to the device)."""
    return parse_capabilities(await link.read_json(CAPS_PATH, optional=True))


async def read_values(
    link: IsapiLink, channel_id: str, keys: set[str] | None = None
) -> dict[str, SettingValue] | None:
    """The backlight's mode now, if ``keys`` (None: every one) asks for it; the channel is ignored.

    None when the device does not serve ``SubModuleBacklight``.
    """
    document = await link.read_json(BACKLIGHT_PATH, optional=True)
    return parse_values(document, keys) if document is not None else None


async def write(link: IsapiLink, channel_id: str, key: str, field: str, value: str) -> None:
    """Change the backlight's mode and read it back; the custom hours are sent as they are."""
    document = await link.read_json(BACKLIGHT_PATH)
    if not isinstance(document, dict) or MODE_FIELD not in document:
        raise Unsupported(f"{BACKLIGHT_PATH} has no {MODE_FIELD}")
    document[MODE_FIELD] = value
    await link.call("PUT", BACKLIGHT_PATH, body=json.dumps(document), content_type="application/json")
    check = await link.read_json(BACKLIGHT_PATH)
    actual = check.get(MODE_FIELD) if isinstance(check, dict) else None
    if actual != value:
        raise VerifyMismatch(
            f"{MODE_FIELD} reads back as {actual!r} instead of {value!r}", 200, "verify", element=MODE_FIELD
        )
