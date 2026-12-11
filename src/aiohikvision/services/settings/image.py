"""Image settings of a channel (day/night, supplement light, colour, WDR, ...).

The device describes what it supports in ``/ISAPI/Image/channels/<ch>/capabilities``: ``opt``
lists for choices and ``min``/``max`` for levels. Current values come from the channel's image
document, which only contains the settings of the active modes; a setting whose element is
missing there is not adjustable right now. Writes go to the sub-resource of one section, so
only that section is sent back to the device.
"""

from __future__ import annotations

import re
from typing import Any

from aiohikvision.isapi.wire.link import IsapiLink
from aiohikvision.isapi.wire.xmlview import XmlNode
from aiohikvision.models.settings import SettingCapability, SettingKind, SettingSpec, SettingValue
from aiohikvision.parsers.ids import seg
from aiohikvision.parsers.media import limits, number
from aiohikvision.services.write import patch_and_verify

CAPS_PATH = "/ISAPI/Image/channels/{ch}/capabilities"
IMAGE_PATH = "/ISAPI/Image/channels/{ch}"


def _s(key: str, platform: SettingKind, section: str, resource: str, *fields: str, **kw: Any) -> SettingSpec:
    """Shorthand for a :class:`SettingSpec` of this source, its element paths given in line."""
    return SettingSpec(key, platform, section, resource, fields, **kw)


SETTINGS: tuple[SettingSpec, ...] = (
    _s(
        "day_night", SettingKind.SELECT, "IrcutFilter", "IrcutFilter", "IrcutFilterType", enabled_default=True
    ),
    _s("day_night_sensitivity", SettingKind.NUMBER, "IrcutFilter", "IrcutFilter", "nightToDayFilterLevel"),
    _s(
        "day_night_delay",
        SettingKind.NUMBER,
        "IrcutFilter",
        "IrcutFilter",
        "nightToDayFilterTime",
        seconds=True,
    ),
    _s(
        "supplement_light",
        SettingKind.SELECT,
        "SupplementLight",
        "supplementLight",
        "supplementLightMode",
        enabled_default=True,
    ),
    _s(
        "light_brightness_control",
        SettingKind.SELECT,
        "SupplementLight",
        "supplementLight",
        "EventIntelligenceModeCfg/brightnessRegulatMode",
        "mixedLightBrightnessRegulatMode",
    ),
    _s(
        "white_light_brightness",
        SettingKind.NUMBER,
        "SupplementLight",
        "supplementLight",
        "EventIntelligenceModeCfg/whiteLightBrightness",
        "whiteLightBrightness",
        enabled_default=True,
    ),
    _s(
        "ir_light_brightness",
        SettingKind.NUMBER,
        "SupplementLight",
        "supplementLight",
        "EventIntelligenceModeCfg/irLightBrightness",
        "irLightBrightness",
        enabled_default=True,
    ),
    _s(
        "white_light_duration",
        SettingKind.NUMBER,
        "SupplementLight",
        "supplementLight",
        "EventIntelligenceModeCfg/whiteLightTime",
        seconds=True,
    ),
    _s("brightness", SettingKind.NUMBER, "Color", "color", "brightnessLevel", enabled_default=True),
    _s("contrast", SettingKind.NUMBER, "Color", "color", "contrastLevel", enabled_default=True),
    _s("saturation", SettingKind.NUMBER, "Color", "color", "saturationLevel", enabled_default=True),
    _s("sharpness", SettingKind.NUMBER, "Sharpness", "sharpness", "SharpnessLevel", enabled_default=True),
    _s("wdr", SettingKind.SELECT, "WDR", "WDR", "mode", enabled_default=True),
    _s("wdr_level", SettingKind.NUMBER, "WDR", "WDR", "WDRLevel"),
    _s("blc", SettingKind.SWITCH, "BLC", "BLC", "enabled"),
    _s("blc_area", SettingKind.SELECT, "BLC", "BLC", "BLCMode"),
    _s("hlc", SettingKind.SWITCH, "HLC", "HLC", "enabled"),
    _s("hlc_level", SettingKind.NUMBER, "HLC", "HLC", "HLCLevel"),
    _s("noise_reduction", SettingKind.SELECT, "NoiseReduce", "noiseReduce", "mode"),
    _s("noise_reduction_level", SettingKind.NUMBER, "NoiseReduce", "noiseReduce", "GeneralMode/generalLevel"),
    _s("defog", SettingKind.SELECT, "Dehaze", "dehaze", "DehazeMode"),
    _s("defog_level", SettingKind.NUMBER, "Dehaze", "dehaze", "DehazeLevel"),
    _s("white_balance", SettingKind.SELECT, "WhiteBalance", "whiteBalance", "WhiteBalanceStyle"),
    _s("white_balance_red", SettingKind.NUMBER, "WhiteBalance", "whiteBalance", "WhiteBalanceRed"),
    _s("white_balance_blue", SettingKind.NUMBER, "WhiteBalance", "whiteBalance", "WhiteBalanceBlue"),
    _s("exposure_mode", SettingKind.SELECT, "Exposure", "exposure", "ExposureType"),
    _s("overexposure_suppression", SettingKind.SWITCH, "Exposure", "exposure", "OverexposeSuppress/enabled"),
    _s("shutter", SettingKind.SELECT, "Shutter", "shutter", "ShutterLevel"),
    _s("gain_limit", SettingKind.NUMBER, "Gain", "gain", "GainLimit"),
    _s(
        "power_line_frequency",
        SettingKind.SELECT,
        "powerLineFrequency",
        "powerLineFrequency",
        "powerLineFrequencyMode",
    ),
    _s("image_flip", SettingKind.SWITCH, "ImageFlip", "imageFlip", "enabled"),
    _s("flip_direction", SettingKind.SELECT, "ImageFlip", "imageFlip", "ImageFlipStyle"),
    _s("stabilization", SettingKind.SWITCH, "EIS", "EIS", "enabled"),
    _s(
        "lens_correction",
        SettingKind.SWITCH,
        "LensDistortionCorrection",
        "lensDistortionCorrection",
        "enabled",
    ),
)
BY_KEY = {setting.key: setting for setting in SETTINGS}


def option_key(option: str) -> str:
    """Translatable form of a device option (``colorVuWhiteLight`` -> ``colorvuwhitelight``).

    Values that cannot be translation keys (shutter times like ``1/25``) stay as they are.
    """
    return option.lower() if re.fullmatch(r"[A-Za-z0-9_]+", option) else option


def _capability(setting: SettingSpec, node: XmlNode) -> SettingCapability | None:
    """Return what an element of the capabilities allows a setting; None when it is not adjustable.

    A number without ``min`` and ``max`` takes its range from the numbers among its options.
    A choice of a single option, or a range that is empty, is nothing to adjust.
    """
    low, high, options = limits(node)
    if setting.kind == "switch":
        lowered = {o.lower() for o in options}
        return SettingCapability(setting.key) if {"true", "false"} <= lowered else None
    if setting.kind == "select":
        return SettingCapability(setting.key, options=options) if len(options) > 1 else None
    if low is None and options:
        numbers = [n for n in (number(o) for o in options) if n is not None]
        if numbers:
            low, high = min(numbers), max(numbers)
    if low is None or high is None or high <= low:
        return None
    return SettingCapability(setting.key, minimum=low, maximum=high)


def parse_capabilities(document: XmlNode | None) -> dict[str, SettingCapability]:
    """Return the settings a channel's image capabilities offer, by key; empty without a document."""
    if document is None:
        return {}
    found: dict[str, SettingCapability] = {}
    for setting in SETTINGS:
        for field in setting.fields:
            node = document.first(f"{setting.section}/{field}")
            if node is None:
                continue
            capability = _capability(setting, node)
            if capability is not None:
                found[setting.key] = capability
            break
    return found


def parse_values(document: XmlNode | None, keys: set[str] | None = None) -> dict[str, SettingValue]:
    """Return the values of the settings of ``keys`` (None: every one) in a channel's image document.

    A setting whose element the document lacks is left out: its mode is not the active one.
    """
    if document is None:
        return {}
    values: dict[str, SettingValue] = {}
    for setting in SETTINGS:
        if keys is not None and setting.key not in keys:
            continue
        for field in setting.fields:
            text = document.text(f"{setting.section}/{field}")
            if text is not None:
                values[setting.key] = SettingValue(field, text)
                break
    return values


async def read_capabilities(link: IsapiLink, channel_id: str) -> dict[str, SettingCapability]:
    """Read the image settings a channel offers (``/ISAPI/Image/channels/<ch>/capabilities``).

    Empty when the device does not serve the resource.
    """
    return parse_capabilities(await link.read_xml(CAPS_PATH.format(ch=seg(channel_id)), optional=True))


async def read_values(
    link: IsapiLink, channel_id: str, keys: set[str] | None = None
) -> dict[str, SettingValue] | None:
    """Read the image settings of a channel now (``/ISAPI/Image/channels/<ch>``), by key.

    ``keys`` None reads every setting; None when the device does not serve the resource.
    """
    document = await link.read_xml(IMAGE_PATH.format(ch=seg(channel_id)), optional=True)
    return parse_values(document, keys) if document is not None else None


async def write(link: IsapiLink, channel_id: str, key: str, field: str, value: str) -> None:
    """Change one element in the sub-resource of its section and read it back."""
    setting = BY_KEY[key]
    await patch_and_verify(
        link,
        f"{IMAGE_PATH.format(ch=seg(channel_id))}/{setting.resource}",
        {field: value},
    )
