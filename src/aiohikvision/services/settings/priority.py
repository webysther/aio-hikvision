"""How long a door station rings its VoIP line (``/ISAPI/VideoIntercom/callPriority``, JSON).

A door station calls its targets by priority: those of priority 0 first and, when its
``timeout`` passes unanswered, those of the next one. A SIP call rings for the timeout of the
priority whose targets hold the VoIP line (60 s on a DS-KD8003, V3.7.3, which takes 30 to
120 s), not for ``maxRingTime`` (``calls``). Only that priority is offered, as
``voip_ring_time``: none when no priority calls the VoIP line. Its range comes from the
capabilities' ``timeout`` (``@min``, ``@max``), never from a constant. The setting belongs to
the device: its channel is ignored.
"""

from __future__ import annotations

import json
from typing import Any

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.isapi.wire.link import IsapiLink
from aiohikvision.models.settings import SettingCapability, SettingKind, SettingSpec, SettingValue
from aiohikvision.services.write import VerifyMismatch

ROOT = "CallPriority"
PRIORITY_PATH = "/ISAPI/VideoIntercom/callPriority?format=json"
CAPS_PATH = "/ISAPI/VideoIntercom/callPriority/capabilities?format=json"
# The unit type of the VoIP line among the targets of a priority (with platform and indoor).
VOIP = "VoIP"
TIMEOUT_FIELD = "timeout"

SETTINGS: tuple[SettingSpec, ...] = (
    SettingSpec(
        "voip_ring_time",
        SettingKind.NUMBER,
        ROOT,
        "",
        (TIMEOUT_FIELD,),
        enabled_default=True,
        seconds=True,
        source="priority",
    ),
)


def voip_priority(document: Any) -> dict[str, Any] | None:
    """The priority whose targets hold the VoIP line, if one does."""
    body = document.get(ROOT) if isinstance(document, dict) else None
    priorities = body.get("Priorities") if isinstance(body, dict) else None
    for priority in priorities if isinstance(priorities, list) else ():
        if not isinstance(priority, dict):
            continue
        targets = priority.get("targets")
        units = targets.get("unitType") if isinstance(targets, dict) else None
        if isinstance(units, list) and VOIP in units:
            return priority
    return None


def parse_capabilities(document: Any, capabilities: Any) -> dict[str, SettingCapability]:
    """The ring time of the VoIP line, when a priority calls it and the capabilities give a range."""
    priority = voip_priority(document)
    if priority is None or TIMEOUT_FIELD not in priority:
        return {}
    body = capabilities.get(ROOT) if isinstance(capabilities, dict) else None
    priorities = body.get("Priorities") if isinstance(body, dict) else None
    timeout = priorities.get(TIMEOUT_FIELD) if isinstance(priorities, dict) else None
    if not isinstance(timeout, dict):
        return {}
    try:
        low, high = int(timeout["@min"]), int(timeout["@max"])
    except (KeyError, TypeError, ValueError):
        return {}
    if high <= low:
        return {}
    return {"voip_ring_time": SettingCapability("voip_ring_time", minimum=low, maximum=high)}


def parse_values(document: Any, keys: set[str] | None = None) -> dict[str, SettingValue]:
    """The ring time of the VoIP line now."""
    if keys is not None and "voip_ring_time" not in keys:
        return {}
    priority = voip_priority(document)
    if priority is None or TIMEOUT_FIELD not in priority:
        return {}
    return {"voip_ring_time": SettingValue(TIMEOUT_FIELD, str(priority[TIMEOUT_FIELD]))}


async def read_capabilities(link: IsapiLink, channel_id: str) -> dict[str, SettingCapability]:
    """The ring time of the VoIP line, with its range (it belongs to the device)."""
    document = await link.read_json(PRIORITY_PATH, optional=True)
    if voip_priority(document) is None:
        return {}
    return parse_capabilities(document, await link.read_json(CAPS_PATH, optional=True))


async def read_values(
    link: IsapiLink, channel_id: str, keys: set[str] | None = None
) -> dict[str, SettingValue] | None:
    """The ring time of the VoIP line now, if ``keys`` (None: every one) asks for it.

    None when the device does not serve ``callPriority``; empty when no priority calls the VoIP
    line. The channel is ignored.
    """
    document = await link.read_json(PRIORITY_PATH, optional=True)
    return parse_values(document, keys) if document is not None else None


async def write(link: IsapiLink, channel_id: str, key: str, field: str, value: str) -> None:
    """Change how long the VoIP line rings and read it back; the other priorities are sent as they are."""
    document = await link.read_json(PRIORITY_PATH)
    priority = voip_priority(document)
    if priority is None:
        raise Unsupported(f"{PRIORITY_PATH} has no priority that calls the VoIP line")
    priority[TIMEOUT_FIELD] = int(value)
    await link.call("PUT", PRIORITY_PATH, body=json.dumps(document), content_type="application/json")
    kept = voip_priority(await link.read_json(PRIORITY_PATH))
    actual = kept.get(TIMEOUT_FIELD) if kept is not None else None
    if str(actual) != value:
        raise VerifyMismatch(
            f"{TIMEOUT_FIELD} reads back as {actual!r} instead of {value!r}",
            200,
            "verify",
            element=TIMEOUT_FIELD,
        )
