"""Image settings of a channel (day/night, supplement light, colour, WDR, ...).

The device describes what it supports in ``/ISAPI/Image/channels/<ch>/capabilities``: ``opt``
lists for choices and ``min``/``max`` for levels. Current values come from the channel's image
document, which only contains the settings of the active modes; a setting whose element is
missing there is not adjustable right now.

A change (:func:`change`) goes to the resource of its own section (``.../channels/1/WDR``), so
that only that section is sent back; a device that does not serve the section, or refuses it,
is sent the whole image document instead. A change the device refuses because another feature
is in the way (WDR against HLC, BLC and defog) switches off what the refusal names
(``parsers.image_conflicts``) and is tried again; a choice that is one control with its
section's switch (BLC's area) is written with it. What else changed is returned.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any, Final

from aiohikvision.errors import HikvisionError
from aiohikvision.isapi.wire.codes import sub_status_of
from aiohikvision.isapi.wire.faults import DeviceRejected, Unsupported
from aiohikvision.isapi.wire.link import IsapiLink
from aiohikvision.isapi.wire.xmlview import RawDocument, XmlNode
from aiohikvision.models.settings import SettingCapability, SettingKind, SettingSpec, SettingValue
from aiohikvision.parsers.ids import seg
from aiohikvision.parsers.image_conflicts import FEATURES, Feature, blockers, flag_of, linked_edits
from aiohikvision.parsers.media import image_resource, limits, number
from aiohikvision.services.write import read_back

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Sequence

    Edit = Callable[[RawDocument, str], dict[str, str] | None]
    """Changes a document read from the device, its paths below ``prefix`` (``""`` in the
    resource of the section, ``"WDR/"`` in the whole document); returns what it changed, as
    ``Section/element`` paths, or None when the document lacks what it needs."""

CAPS_PATH = "/ISAPI/Image/channels/{ch}/capabilities"
IMAGE_PATH = "/ISAPI/Image/channels/{ch}"
CONFLICT_ROUNDS: Final = 2
"""How many times a refused change is tried again after switching off what blocked it. Turning
WDR on can be refused for BLC and HLC (``MutexWithWDR``), and on firmware with a code per pair
for HLC again: two rounds clear every chain of ``CONFLICTS`` (pyHik retries twice as well). A
third refusal is not one switching something off resolves."""


class ImageConflict(DeviceRejected):
    """The device refused a change for another feature in the way, and switching off what it named did not help.

    ``changed`` holds what was switched off meanwhile (``Section/element`` -> value written),
    which stays so: the caller reads it to show the device as it is.
    """

    translation_key = "image_conflict"

    def __init__(self, refused: DeviceRejected, changed: dict[str, str]) -> None:
        """Keep the device's last refusal, and what was switched off before it."""
        super().__init__(
            str(refused),
            refused.status,
            refused.sub_status,
            status_code=refused.status_code,
            error_code=refused.error_code,
        )
        self.changed = dict(changed)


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


async def write(link: IsapiLink, channel_id: str, key: str, field: str, value: str) -> tuple[str, ...]:
    """Change one element of a setting, read it back, and return the keys of the others it changed.

    Through :func:`change`: the others are those switched off to make room for it, and the
    switch written with a choice; a caller reads them again.
    """
    setting = BY_KEY[key]
    changed = await change(
        link, (IMAGE_PATH.format(ch=seg(channel_id)),), f"{setting.section}/{field}", value, verify=True
    )
    return keys_of(changed)


def keys_of(paths: Iterable[str]) -> tuple[str, ...]:
    """Return the keys of the settings at these ``Section/element`` paths; a path of none is left out."""
    found: list[str] = []
    for path in paths:
        section, _, element = path.partition("/")
        found.extend(
            setting.key
            for setting in SETTINGS
            if setting.section.lower() == section.lower()
            and element.lower() in (field.lower() for field in setting.fields)
        )
    return tuple(dict.fromkeys(found))


async def change(
    link: IsapiLink, roots: Sequence[str], path: str, value: str, *, verify: bool = False
) -> dict[str, str]:
    """Change the image setting at ``path`` (``Section/element``); return what else changed.

    ``roots`` are the image documents of the channel to try, in order (a camera's, then the one a
    recorder relays). A choice that is one control with its section's switch is written with it
    (``linked_edits``). When the device refuses the change for a feature in the way, the
    features its refusal names are switched off, each in a write of its own (the device checks
    against what is on now), and the change is tried again, up to ``CONFLICT_ROUNDS`` times.
    With ``verify`` each write is read back (``VerifyMismatch``).

    Returns the other elements written, ``Section/element`` -> value as written: the switch of a
    choice and what was switched off. Raises ``Unsupported`` when no document holds the setting,
    the device's refusal when it is no conflict known, and :class:`ImageConflict` when switching
    off did not make room. An error raised after something was switched off carries a note
    naming it.
    """
    switched_off: dict[str, str] = {}
    rounds = 0
    try:
        while True:
            try:
                written = await _write(link, roots, path, _setting(path, value), verify=verify)
                if written is None:
                    msg = f"no image document of {', '.join(roots)} holds {path}"
                    raise Unsupported(msg)
            except DeviceRejected as refused:
                features = blockers(refused.sub_status or sub_status_of(refused.error_code) or "", path)
                if features is None:
                    raise
                if rounds == CONFLICT_ROUNDS or not await _switch_off(
                    link, roots, features, switched_off, verify=verify
                ):
                    raise ImageConflict(refused, switched_off) from refused
                rounds += 1
                continue
            return {
                **{each: v for each, v in written.items() if each.lower() != path.lower()},
                **switched_off,
            }
    except HikvisionError as err:
        if switched_off and not isinstance(err, ImageConflict):
            err.add_note(f"switched off to make room, and left so: {switched_off}")
        raise


async def _switch_off(
    link: IsapiLink,
    roots: Sequence[str],
    features: Iterable[Feature],
    switched: dict[str, str],
    *,
    verify: bool,
) -> bool:
    """Switch off each feature that is on, adding each write to ``switched`` as it is made.

    A feature the device lacks, or that is off already, is skipped. Returns whether anything was
    switched off: when nothing was, trying the change again would fail the same way.
    """
    before = len(switched)
    for feature in features:
        toggle = FEATURES[feature]
        written = await _write(link, roots, toggle.path, _off(toggle.path, toggle.off), verify=verify)
        switched.update(written or {})
    return len(switched) > before


def _setting(path: str, value: str) -> Edit:
    """Return the edit that sets ``path`` to ``value``, its linked switch with it."""
    element = path.partition("/")[2]
    flag = flag_of(path)
    flag_element = flag.partition("/")[2] if flag is not None else None

    def edit(document: RawDocument, prefix: str) -> dict[str, str] | None:
        flag_now = document.get(prefix + flag_element) if flag_element is not None else None
        edits = linked_edits(path, value, document.get(prefix + element), flag_now)
        if edits is None:
            return None
        for each, written in edits.items():
            here = prefix + each.partition("/")[2]
            if not document.set(here, written) and flag_element is not None:
                # A choice left out while its switch was off: it goes after its switch.
                document.insert_after(prefix + flag_element, here.rpartition("/")[2], written)
        return edits

    return edit


def _off(path: str, off: str) -> Edit:
    """Return the edit that switches a feature off; nothing to change when it is off already."""
    element = path.partition("/")[2]

    def edit(document: RawDocument, prefix: str) -> dict[str, str] | None:
        now = document.get(prefix + element)
        if now is None:
            return None
        if now.strip().lower() == off.lower():
            return {}
        document.set(prefix + element, off)
        return {path: off}

    return edit


async def _write(
    link: IsapiLink,
    roots: Sequence[str],
    path: str,
    edit: Edit,
    *,
    verify: bool,
) -> dict[str, str] | None:
    """Apply ``edit`` to the first document of ``path``'s section that holds it, and write it back.

    For each root the resource of the section first, then the whole image document: a device that
    does not serve one, refuses it as unsupported, or lacks the element in it, is tried on the next.
    Returns what was written (empty: nothing to change, nothing sent); None when no document
    holds it.
    """
    section = path.partition("/")[0]
    for root in roots:
        for target, prefix in ((f"{root}/{image_resource(section)}", ""), (root, f"{section}/")):
            text = await link.read_text(target, optional=True)
            if text is None:
                continue
            document = RawDocument(text)
            edits = edit(document, prefix)
            if edits is None:
                continue
            if not edits:
                return edits
            try:
                await link.write_xml(target, document.text)
            except Unsupported:
                continue
            if verify:
                await read_back(
                    link, target, {prefix + each.partition("/")[2]: v for each, v in edits.items()}
                )
            return edits
    return None
