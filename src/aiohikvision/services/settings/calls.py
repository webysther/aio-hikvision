"""How long a door station's calls may last (``/ISAPI/VideoIntercom/operationTime``).

Three times, in seconds, from the web page's call settings:

- ``talkTime``: how long an answered call lasts before the door hangs it up (its "Max.
  Intercom Duration"); a DS-KD8003 (V3.7.3) hangs up at 90 s by default and takes up to 1800 s.
- ``maxRingTime``: how long the door rings an indoor station. A VoIP line gives up at the
  timeout of its call priority instead (60 s on a DS-KD8003: ``priority``'s
  ``voip_ring_time``), so this is not the time a SIP call rings.
- ``messageTime``: how long a visitor's message may be, when nobody answers.

The range of each comes from ``operationTime/capabilities`` (``min`` and ``max``), never from a
constant: it changes by model (talk time is 90-120 s on some door stations). A time the
capabilities give no range for is not offered. The times belong to the device: their channel
is ignored.
"""

from __future__ import annotations

from aiohikvision.isapi.wire.link import IsapiLink
from aiohikvision.isapi.wire.xmlview import XmlNode
from aiohikvision.models.settings import SettingCapability, SettingKind, SettingSpec, SettingValue
from aiohikvision.parsers.media import step_of
from aiohikvision.services.write import patch_and_verify

TIMES_PATH = "/ISAPI/VideoIntercom/operationTime"
CAPS_PATH = f"{TIMES_PATH}/capabilities"


def _s(key: str, field: str, *, enabled: bool) -> SettingSpec:
    """Shorthand for a :class:`SettingSpec` of a call time: a number of seconds in one element."""
    return SettingSpec(
        key, SettingKind.NUMBER, "", "", (field,), enabled_default=enabled, seconds=True, source="calls"
    )


SETTINGS: tuple[SettingSpec, ...] = (
    _s("talk_time", "talkTime", enabled=True),
    # Not the ring of a SIP call, and messages are not taken over SIP: off unless wanted.
    _s("max_ring_time", "maxRingTime", enabled=False),
    _s("message_time", "messageTime", enabled=False),
)


def parse_capabilities(document: XmlNode | None) -> dict[str, SettingCapability]:
    """The call times whose range the capabilities give."""
    if document is None:
        return {}
    found: dict[str, SettingCapability] = {}
    for setting in SETTINGS:
        node = document.first(setting.fields[0])
        if node is None:
            continue
        try:
            low, high = int(node.attrs["min"]), int(node.attrs["max"])
        except (KeyError, ValueError):
            continue
        if high > low:
            found[setting.key] = SettingCapability(setting.key, minimum=low, maximum=high, step=step_of(node))
    return found


def parse_values(document: XmlNode | None, keys: set[str] | None = None) -> dict[str, SettingValue]:
    """The call times now."""
    if document is None:
        return {}
    values: dict[str, SettingValue] = {}
    for setting in SETTINGS:
        if keys is not None and setting.key not in keys:
            continue
        text = document.text(setting.fields[0])
        if text is not None:
            values[setting.key] = SettingValue(setting.fields[0], text)
    return values


async def read_capabilities(link: IsapiLink, channel_id: str) -> dict[str, SettingCapability]:
    """The call times the device lets change, with their ranges (they belong to the device)."""
    return parse_capabilities(await link.read_xml(CAPS_PATH, optional=True))


async def read_values(
    link: IsapiLink, channel_id: str, keys: set[str] | None = None
) -> dict[str, SettingValue] | None:
    """The call times now, of ``keys`` (None: every one); the channel is ignored.

    None when the device does not serve ``operationTime``.
    """
    document = await link.read_xml(TIMES_PATH, optional=True)
    return parse_values(document, keys) if document is not None else None


async def write(link: IsapiLink, channel_id: str, key: str, field: str, value: str) -> None:
    """Change one call time and read it back; the other times are sent as they are."""
    await patch_and_verify(link, TIMES_PATH, {field: value})
