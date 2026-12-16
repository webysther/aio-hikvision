# Copyright (c) 2026 yannik2480, MIT License
"""Speaker and microphone volume of a camera (two-way audio channel 1)."""

from __future__ import annotations

from aiohikvision.isapi.wire.link import IsapiLink
from aiohikvision.isapi.wire.xmlview import XmlNode
from aiohikvision.models.settings import SettingCapability, SettingKind, SettingSpec, SettingValue
from aiohikvision.services.write import patch_and_verify

PATH = "/ISAPI/System/TwoWayAudio/channels/1"

SETTINGS: tuple[SettingSpec, ...] = (
    SettingSpec(
        "speaker_volume",
        SettingKind.NUMBER,
        "",
        "",
        ("speakerVolume",),
        enabled_default=True,
        source="speaker",
    ),
    SettingSpec(
        "microphone_volume",
        SettingKind.NUMBER,
        "",
        "",
        ("microphoneVolume",),
        enabled_default=True,
        source="speaker",
    ),
)


def _span(caps: XmlNode | None, field: str) -> tuple[int, int]:
    """Range from the capabilities; volumes are 0-100 where a device does not say."""
    node = caps.first(field) if caps is not None else None
    try:
        low = int(node.attrs["min"]) if node is not None else 0
        high = int(node.attrs["max"]) if node is not None else 100
    except (KeyError, ValueError):
        return 0, 100
    return (low, high) if high > low else (0, 100)


def parse_capabilities(document: XmlNode | None, caps: XmlNode | None) -> dict[str, SettingCapability]:
    """The volumes the two-way audio document has, with their ranges; nothing without the document.

    ``caps`` is the capabilities document, whose ``min`` and ``max`` give the ranges; without it
    a volume goes from 0 to 100.
    """
    if document is None:
        return {}
    found: dict[str, SettingCapability] = {}
    for setting in SETTINGS:
        field = setting.fields[0]
        if document.text(field) is None:
            continue
        low, high = _span(caps, field)
        found[setting.key] = SettingCapability(setting.key, minimum=low, maximum=high)
    return found


def parse_values(document: XmlNode | None, keys: set[str] | None = None) -> dict[str, SettingValue]:
    """The volumes of ``keys`` (None: every one) in the two-way audio document; nothing without it."""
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
    """The volumes a camera offers (``/ISAPI/System/TwoWayAudio/channels/1``).

    Nothing when the device does not serve the resource. The channel is ignored: a camera has
    one two-way audio channel.
    """
    document = await link.read_xml(PATH, optional=True)
    if document is None:
        return {}
    caps = await link.read_xml(f"{PATH}/capabilities", optional=True)
    return parse_capabilities(document, caps)


async def read_values(
    link: IsapiLink, channel_id: str, keys: set[str] | None = None
) -> dict[str, SettingValue] | None:
    """The volumes now, of ``keys`` (None: every one); None when the device does not serve the resource.

    The channel is ignored, as in :func:`read_capabilities`.
    """
    document = await link.read_xml(PATH, optional=True)
    return parse_values(document, keys) if document is not None else None


async def write(link: IsapiLink, channel_id: str, key: str, field: str, value: str) -> None:
    """Change one volume and read it back (``VerifyMismatch`` when it did not stick).

    The channel is ignored.
    """
    await patch_and_verify(link, PATH, {field: value})
