# Copyright (c) 2026 yannik2480, MIT License
"""Image settings of a channel (day/night, supplement light, colour, WDR, ...).

The device describes what it supports in ``/ISAPI/Image/channels/<ch>/capabilities``: ``opt``
lists for choices and ``min``/``max`` for levels. Current values come from the channel's image
document, which only contains the settings of the active modes; a setting whose element is
missing there is not adjustable right now.

Some sections are only named there, by a flag (``isSupportHdr``) or an empty element: what they
take is asked of a resource of their own (``.../channels/1/hdr/capabilities``), and so is their
value when the image document lacks them (:data:`SECTION_CAPABILITIES`). A device that names none
is asked nothing more.

A change (:func:`change`) goes to the resource of its own section (``.../channels/1/WDR``), so
that only that section is sent back; a device that does not serve the section, or refuses it,
is sent the whole image document instead. A change the device refuses because another feature
is in the way (WDR against HLC, BLC and defog) switches off what the refusal names
(``parsers.image_conflicts``) and is tried again; a choice that is one control with its
section's switch (BLC's area) is written with it. What else changed is returned.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any, Final

from aiohikvision.errors import HikvisionError
from aiohikvision.isapi.wire.codes import sub_status_of
from aiohikvision.isapi.wire.faults import DeviceRejected, Unsupported
from aiohikvision.isapi.wire.link import IsapiLink
from aiohikvision.isapi.wire.xmlview import RawDocument, XmlNode
from aiohikvision.models.settings import SettingCapability, SettingKind, SettingSpec, SettingValue
from aiohikvision.parsers.ids import seg
from aiohikvision.parsers.image_conflicts import FEATURES, Feature, blockers, flag_of, linked_edits
from aiohikvision.parsers.media import image_resource, limits, number, step_of
from aiohikvision.services._untried import say_untried
from aiohikvision.services.write import read_back

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping, Sequence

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


_TRIED: Final[tuple[SettingSpec, ...]] = (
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
    # Whether the light is dimmed by itself (auto, under its limit below) or set by hand (manual, at its
    # brightness). A DS-2CD2347G3-LIS2UY/SL (V5.11.1) holds it twice, in the smart mode's block and directly
    # under SupplementLight, and its own web page changes both together: so does a change of it
    # (TWIN_ELEMENTS).
    _s(
        "light_brightness_control",
        SettingKind.SELECT,
        "SupplementLight",
        "supplementLight",
        "EventIntelligenceModeCfg/brightnessRegulatMode",
        "mixedLightBrightnessRegulatMode",
    ),
    # The brightness of each light while the control is manual. That camera keeps one for the white
    # light's and the infrared's modes, directly under SupplementLight as documented, and another for the
    # smart mode, in its block: its user found the camera lit by the first in the white light's and the
    # infrared's modes (aiohikvision #1), so each is a setting of its own, as the limits are.
    _s(
        "white_light_brightness",
        SettingKind.NUMBER,
        "SupplementLight",
        "supplementLight",
        "whiteLightBrightness",
        enabled_default=True,
    ),
    _s(
        "ir_light_brightness",
        SettingKind.NUMBER,
        "SupplementLight",
        "supplementLight",
        "irLightBrightness",
        enabled_default=True,
    ),
    _s(
        "smart_white_light_brightness",
        SettingKind.NUMBER,
        "SupplementLight",
        "supplementLight",
        "EventIntelligenceModeCfg/whiteLightBrightness",
        enabled_default=True,
    ),
    _s(
        "smart_ir_light_brightness",
        SettingKind.NUMBER,
        "SupplementLight",
        "supplementLight",
        "EventIntelligenceModeCfg/irLightBrightness",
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
    # The limit of each light, which dims it while light_brightness_control is auto (the brightness above
    # acts while it is manual). A DS-2CD2347G3-LIS2UY/SL (V5.11.1) keeps one per light mode, in its own
    # block, and its document holds every block at once, each with its own value whatever the mode on:
    # so each mode's limit is a setting of its own, read and written in its block alone. Its user read
    # and wrote them, and the camera keeps each when the mode changes. The white light's and the
    # infrared's modes also take the documented spelling, directly under SupplementLight; the smart
    # mode (eventIntelligence) has none. A SettingSpec has no condition, so all are offered whatever
    # the mode and the control: a consumer may show those that act.
    _s(
        "white_light_brightness_limit",
        SettingKind.NUMBER,
        "SupplementLight",
        "supplementLight",
        "colorVuWhiteLightModeCfg/whiteLightbrightLimit",
        "whiteLightbrightnessLimit",
        enabled_default=True,
    ),
    _s(
        "ir_light_brightness_limit",
        SettingKind.NUMBER,
        "SupplementLight",
        "supplementLight",
        "IrLightModeCfg/irLightbrightLimit",
        "irLightbrightnessLimit",
        enabled_default=True,
    ),
    _s(
        "smart_white_light_brightness_limit",
        SettingKind.NUMBER,
        "SupplementLight",
        "supplementLight",
        "EventIntelligenceModeCfg/whiteLightbrightLimit",
        enabled_default=True,
    ),
    _s(
        "smart_ir_light_brightness_limit",
        SettingKind.NUMBER,
        "SupplementLight",
        "supplementLight",
        "EventIntelligenceModeCfg/irLightbrightLimit",
        enabled_default=True,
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
"""Those other projects and Hikvision Bridge change on real cameras, and those a user tried on their own (the
comment above each says where)."""
_UNTRIED: Final[tuple[SettingSpec, ...]] = (
    # The day and night switch, the supplement light
    _s("day_to_night_sensitivity", SettingKind.SELECT, "IrcutFilter", "IrcutFilter", "dayToNightFilterLevel"),
    _s(
        "day_to_night_delay",
        SettingKind.NUMBER,
        "IrcutFilter",
        "IrcutFilter",
        "dayToNightFilterTime",
        seconds=True,
    ),
    _s("isp_mode", SettingKind.SELECT, "ISPMode", "ISPMode", "mode"),
    _s("supplement_light_control", SettingKind.SELECT, "SupplementLight", "supplementLight", "mode"),
    _s(
        "supplement_light_brightness",
        SettingKind.NUMBER,
        "SupplementLight",
        "supplementLight",
        "brightnessLimit",
    ),
    _s(
        "supplement_light_unscheduled_brightness",
        SettingKind.NUMBER,
        "SupplementLight",
        "supplementLight",
        "unscheduledBrightness",
    ),
    _s(
        "white_light_far_brightness",
        SettingKind.NUMBER,
        "SupplementLight",
        "supplementLight",
        "highWhiteLightBrightness",
    ),
    _s(
        "white_light_near_brightness",
        SettingKind.NUMBER,
        "SupplementLight",
        "supplementLight",
        "lowWhiteLightBrightness",
    ),
    _s(
        "ir_light_far_brightness",
        SettingKind.NUMBER,
        "SupplementLight",
        "supplementLight",
        "highIrLightBrightness",
    ),
    _s(
        "ir_light_near_brightness",
        SettingKind.NUMBER,
        "SupplementLight",
        "supplementLight",
        "lowIrLightBrightness",
    ),
    # Color and detail
    _s("hue", SettingKind.NUMBER, "Color", "color", "hueLevel"),
    _s("gray_scale", SettingKind.SELECT, "Color", "color", "grayScale/grayScaleMode"),
    _s("gray_range", SettingKind.SELECT, "GrayRange", "grayRange", "grayValueType"),
    _s("sharpness_mode", SettingKind.SELECT, "Sharpness", "sharpness", "SharpnessMode"),
    _s(
        "gamma_correction", SettingKind.SWITCH, "gammaCorrection", "gammaCorrection", "gammaCorrectionEnabled"
    ),
    _s(
        "gamma_correction_level",
        SettingKind.NUMBER,
        "gammaCorrection",
        "gammaCorrection",
        "gammaCorrectionLevel",
    ),
    _s("auto_contrast", SettingKind.SWITCH, "AutoContrast", "autoContrast", "enable"),
    _s("auto_contrast_level", SettingKind.NUMBER, "AutoContrast", "autoContrast", "level"),
    _s("local_contrast", SettingKind.SWITCH, "Svce", "svce", "enabled"),
    _s("local_contrast_level", SettingKind.NUMBER, "Svce", "svce", "svceLevel"),
    _s("contrast_enhancement_level", SettingKind.NUMBER, "LSE", "lse", "lseLevel"),
    _s("contrast_enhancement_halo_level", SettingKind.NUMBER, "LSE", "lse", "lseHaloLevel"),
    _s("contrast_enhancement_trigger", SettingKind.SELECT, "LSE", "lse", "switchMode"),
    _s("contrast_enhancement_trigger_brightness", SettingKind.NUMBER, "LSE", "lse", "lightLevel"),
    _s("detail_enhancement", SettingKind.SWITCH, "LSEDetail", "LSEDetail", "enabled"),
    _s("detail_enhancement_level", SettingKind.NUMBER, "LSEDetail", "LSEDetail", "LSEDetailLevel"),
    _s("memory_color_enhancement", SettingKind.SWITCH, "MCE", "mce", "enabled"),
    _s("memory_color_enhancement_level", SettingKind.NUMBER, "MCE", "mce", "mceLevel"),
    _s(
        "noise_reduction_spatial_level",
        SettingKind.NUMBER,
        "NoiseReduce",
        "noiseReduce",
        "AdvancedMode/FrameNoiseReduceLevel",
    ),
    _s(
        "noise_reduction_temporal_level",
        SettingKind.NUMBER,
        "NoiseReduce",
        "noiseReduce",
        "AdvancedMode/InterFrameNoiseReduceLevel",
    ),
    _s("noise_reduction_2d", SettingKind.SWITCH, "NoiseReduce2D", "NoiseReduce2D", "noiseReduce2DEnable"),
    _s(
        "noise_reduction_2d_level", SettingKind.NUMBER, "NoiseReduce2D", "NoiseReduce2D", "noiseReduce2DLevel"
    ),
    # Scenes of strong or little light
    _s("wdr_contrast_level", SettingKind.NUMBER, "WDR", "WDR", "WDRContrastLevel"),
    _s("blc_level", SettingKind.NUMBER, "BLC", "BLC", "BLCLevel"),
    _s("hdr", SettingKind.SELECT, "Hdr", "hdr", "hdrMode"),
    _s("hdr_level", SettingKind.SELECT, "Hdr", "hdr", "hdrLevel"),
    _s("hdr_trigger", SettingKind.SELECT, "Hdr", "hdr", "HdrSwitch/hdrSwitchMode"),
    _s("dark_enhancement", SettingKind.SWITCH, "DarkEnhance", "DarkEnhance", "darkEnhanceEnabled"),
    _s("dark_enhancement_level", SettingKind.NUMBER, "DarkEnhance", "DarkEnhance", "darkEnhanceLevel"),
    _s("bright_enhancement", SettingKind.SWITCH, "BrightEnhance", "brightEnhance", "brightEnhanceEnabled"),
    _s(
        "bright_enhancement_level", SettingKind.NUMBER, "BrightEnhance", "brightEnhance", "brightEnhanceLevel"
    ),
    _s("electronic_defog", SettingKind.SWITCH, "Defog", "defog", "enabled"),
    _s("plate_brightness", SettingKind.SWITCH, "PlateBright", "plateBright", "plateBrightEnabled"),
    _s(
        "plate_brightness_sensitivity",
        SettingKind.NUMBER,
        "PlateBright",
        "plateBright",
        "plateBrightSensitivity",
    ),
    _s(
        "plate_brightness_correction",
        SettingKind.SWITCH,
        "PlateBright",
        "plateBright",
        "correctFactorEnabled",
    ),
    _s(
        "plate_brightness_correction_factor",
        SettingKind.NUMBER,
        "PlateBright",
        "plateBright",
        "correctFactor",
    ),
    # Exposure
    _s("exposure_level", SettingKind.NUMBER, "Exposure", "exposure", "exposureLevel"),
    _s("auto_iris_level", SettingKind.NUMBER, "Exposure", "exposure", "autoIrisLevel"),
    _s("iris_control", SettingKind.SELECT, "Exposure", "exposure", "pIris/pIrisType"),
    # One of the two, by the exposure mode: pIris-General has a level of its own.
    _s("iris_level", SettingKind.NUMBER, "Exposure", "exposure", "pIris/IrisLevel", "PIrisGeneral/irisLevel"),
    _s(
        "overexposure_suppression_control",
        SettingKind.SELECT,
        "Exposure",
        "exposure",
        "OverexposeSuppress/Type",
    ),
    _s(
        "overexposure_suppression_distance",
        SettingKind.NUMBER,
        "Exposure",
        "exposure",
        "OverexposeSuppress/DistanceLevel",
    ),
    _s(
        "overexposure_suppression_near_ir_distance",
        SettingKind.NUMBER,
        "Exposure",
        "exposure",
        "OverexposeSuppress/shortIRDistanceLevel",
    ),
    _s(
        "overexposure_suppression_far_ir_distance",
        SettingKind.NUMBER,
        "Exposure",
        "exposure",
        "OverexposeSuppress/longIRDistanceLevel",
    ),
    _s("face_exposure", SettingKind.SWITCH, "Exposure", "exposure", "faceExposure/enabled"),
    _s("face_exposure_sensitivity", SettingKind.NUMBER, "Exposure", "exposure", "faceExposure/sensitivity"),
    _s("gain", SettingKind.NUMBER, "Gain", "gain", "GainLevel"),
    _s("slow_shutter", SettingKind.SWITCH, "DSS", "DSS", "enabled"),
    _s("slow_shutter_mode", SettingKind.SELECT, "DSS", "DSS", "mode"),
    _s("slow_shutter_factor", SettingKind.SELECT, "DSS", "DSS", "DSSLevel"),
    _s("slow_shutter_level", SettingKind.NUMBER, "DSS", "DSS", "slowShutterLevel"),
    # How the picture is turned, mounted and cut
    _s("scene", SettingKind.SELECT, "Scene", "scene", "mode"),
    _s("capture_mode", SettingKind.SELECT, "CaptureMode", "capturemode", "mode"),
    _s("flip_angle", SettingKind.SELECT, "ImageFlip", "imageFlip", "flipAngle"),
    _s("corridor_mode", SettingKind.SWITCH, "corridor", "corridor", "enabled"),
    _s("corridor_mirror", SettingKind.SELECT, "corridor", "corridor", "mirror"),
    _s("eptz", SettingKind.SWITCH, "EPTZ", "EPTZ", "enabled"),
    _s("eptz_stream", SettingKind.SELECT, "EPTZ", "EPTZ", "streamType"),
    # The lens
    _s("focus_mode", SettingKind.SELECT, "FocusConfiguration", "focusConfiguration", "focusStyle"),
    _s(
        "focus_minimum_distance",
        SettingKind.SELECT,
        "FocusConfiguration",
        "focusConfiguration",
        "focusLimited",
    ),
    _s("focus_speed", SettingKind.NUMBER, "FocusConfiguration", "focusConfiguration", "focusSpeed"),
    _s(
        "focus_sensitivity",
        SettingKind.NUMBER,
        "FocusConfiguration",
        "focusConfiguration",
        "focusSensitivity",
    ),
    _s(
        "relative_focus_position",
        SettingKind.NUMBER,
        "FocusConfiguration",
        "focusConfiguration",
        "relativeFocusPos",
    ),
    _s(
        "focus_temperature_compensation",
        SettingKind.SWITCH,
        "FocusConfiguration",
        "focusConfiguration",
        "temperatureChangeAdaptEnabled",
    ),
    _s(
        "focus_high_temperature_priority",
        SettingKind.SWITCH,
        "FocusConfiguration",
        "focusConfiguration",
        "highTemperaturePriority",
    ),
    _s(
        "lens_correction_level",
        SettingKind.SELECT,
        "LensDistortionCorrection",
        "lensDistortionCorrection",
        "level",
    ),
    _s(
        "lens_correction_strength",
        SettingKind.NUMBER,
        "LensDistortionCorrection",
        "lensDistortionCorrection",
        "accurateLevel",
    ),
    _s(
        "lens_correction_zoom",
        SettingKind.NUMBER,
        "LensDistortionCorrection",
        "lensDistortionCorrection",
        "zoomedInDistantViewLevel",
    ),
    _s(
        "lens_correction_horizontal_view",
        SettingKind.NUMBER,
        "LensDistortionCorrection",
        "lensDistortionCorrection",
        "horizontalFOV",
    ),
    _s(
        "lens_correction_vertical_view",
        SettingKind.NUMBER,
        "LensDistortionCorrection",
        "lensDistortionCorrection",
        "verticalFOV",
    ),
    # Thermal pictures (the limits of the temperature range: services.settings.temperature_range)
    _s("palette", SettingKind.SELECT, "Palettes", "Palettes", "mode"),
    _s("temperature_range_mode", SettingKind.SELECT, "TempRange", "tempRange", "mode"),
    # Pictures taken: their largest size, in KB
    _s("jpeg_size", SettingKind.NUMBER, "JPEGParam", "JPEGParam", "JPEGSize"),
)
"""Those nobody is known to have changed on a real camera yet."""
SETTINGS: tuple[SettingSpec, ...] = (*_TRIED, *(replace(setting, tried=False) for setting in _UNTRIED))
BY_KEY = {setting.key: setting for setting in SETTINGS}
_UNTRIED_PATHS: Final = {
    f"{setting.section}/{field}".lower(): setting.key for setting in _UNTRIED for field in setting.fields
}
TWIN_ELEMENTS: Final[tuple[tuple[str, ...], ...]] = (
    (
        "SupplementLight/EventIntelligenceModeCfg/brightnessRegulatMode",
        "SupplementLight/mixedLightBrightnessRegulatMode",
    ),
)
"""Elements a camera holds twice for one control, ``Section/element``: a DS-2CD2347G3-LIS2UY/SL
(V5.11.1) keeps the light's control in both, and its own web page changes them together. A change
of one writes the others too, where the document holds them."""


def twins_of(path: str) -> tuple[str, ...]:
    """Return the elements that are one control with ``path`` (``TWIN_ELEMENTS``); empty for most."""
    lowered = path.lower()
    return tuple(
        twin
        for group in TWIN_ELEMENTS
        if lowered in (each.lower() for each in group)
        for twin in group
        if twin.lower() != lowered
    )


@dataclass(frozen=True, slots=True)
class OwnCapabilities:
    """Where what a section takes is described, when the channel's capabilities only name it."""

    flags: tuple[str, ...] = ()
    """The flags that name it; none: an empty element of the section itself does."""
    path: str = "/capabilities"
    """The document that describes it, after the section's resource; empty: the resource itself
    carries the ranges beside its values."""


SECTION_CAPABILITIES: Final[dict[str, OwnCapabilities]] = {
    "AutoContrast": OwnCapabilities(("isSupportAutoContrast",)),
    "BrightEnhance": OwnCapabilities(("isSupportBrightEnhance",), ""),
    "Color": OwnCapabilities(),
    "DarkEnhance": OwnCapabilities(("isSupportDarkEnhance",)),
    "Defog": OwnCapabilities(("isSupportDefog",), ""),
    "FocusConfiguration": OwnCapabilities(),
    "GrayRange": OwnCapabilities(("isSupportGrayRange",)),
    "Hdr": OwnCapabilities(("isSupportHdr",)),
    "JPEGParam": OwnCapabilities(("isSupportJPEGParam",)),
    "LSE": OwnCapabilities(("isSupportLse",)),
    "LSEDetail": OwnCapabilities(("isSupportLSEDetail",)),
    "LensDistortionCorrection": OwnCapabilities(),
    "MCE": OwnCapabilities(("isSupportMce",)),
    "PlateBright": OwnCapabilities(("isSupportPlateBright",)),
    "SupplementLight": OwnCapabilities(),
    # The flag of svce is spelled both ways.
    "Svce": OwnCapabilities(("isSupportScve", "isSupportSvce")),
    "TempRange": OwnCapabilities(),
}
"""The sections a device may describe in a resource of their own instead of the channel's
capabilities. Only those the capabilities name are asked for."""


def option_key(option: str) -> str:
    """Translatable form of a device option (``colorVuWhiteLight`` -> ``colorvuwhitelight``).

    Values that cannot be translation keys (shutter times like ``1/25``) stay as they are.
    """
    return option.lower() if re.fullmatch(r"[A-Za-z0-9_]+", option) else option


def capability_of(setting: SettingSpec, node: XmlNode, *, own: bool = False) -> SettingCapability | None:
    """Return what an element of the capabilities allows a setting; None when it is not adjustable.

    A number without ``min`` and ``max`` takes its range from the numbers among its options.
    A choice of a single option, or a range that is empty, is nothing to adjust. ``own`` says
    that the document describes one section alone: there, a switch that lists no options is a
    plain on and off.
    """
    low, high, options = limits(node)
    if setting.kind == "switch":
        lowered = {o.lower() for o in options}
        offered = {"true", "false"} <= lowered or (own and not options)
        return SettingCapability(setting.key) if offered else None
    if setting.kind == "select":
        return SettingCapability(setting.key, options=options) if len(options) > 1 else None
    if low is None and options:
        numbers = [n for n in (number(o) for o in options) if n is not None]
        if numbers:
            low, high = min(numbers), max(numbers)
    if low is None or high is None or high <= low:
        return None
    return SettingCapability(setting.key, minimum=low, maximum=high, step=step_of(node))


def parse_capabilities(
    document: XmlNode | None, sections: Mapping[str, XmlNode] | None = None
) -> dict[str, SettingCapability]:
    """Return the settings a channel's image capabilities offer, by key; empty without a document.

    ``sections`` are the sections described in a document of their own, by name: they are read
    from it.
    """
    if document is None:
        return {}
    found: dict[str, SettingCapability] = {}
    for setting in SETTINGS:
        own = (sections or {}).get(setting.section)
        described = own if own is not None else document.first(setting.section)
        if described is None:
            continue
        node = next((each for field in setting.fields if (each := described.first(field)) is not None), None)
        capability = capability_of(setting, node, own=own is not None) if node is not None else None
        if capability is not None:
            found[setting.key] = capability
    return found


def value_of(setting: SettingSpec, section: XmlNode | None) -> SettingValue | None:
    """Return the value of a setting in its section, from the first of its elements there."""
    if section is None:
        return None
    for field in setting.fields:
        text = section.text(field)
        if text is not None:
            return SettingValue(field, text)
    return None


def parse_values(document: XmlNode | None, keys: set[str] | None = None) -> dict[str, SettingValue]:
    """Return the values of the settings of ``keys`` (None: every one) in a channel's image document.

    A setting whose element the document lacks is left out: its mode is not the active one.
    """
    if document is None:
        return {}
    return {
        setting.key: value
        for setting in SETTINGS
        if (keys is None or setting.key in keys)
        and (value := value_of(setting, document.first(setting.section))) is not None
    }


def _holds(document: XmlNode, section: str) -> bool:
    """Whether a document has a section with something in it, not only its name."""
    node = document.first(section)
    return node is not None and any(True for _ in node.children())


def described_apart(document: XmlNode) -> tuple[str, ...]:
    """Return the sections a channel's capabilities only name: each is described by its own resource."""
    return tuple(
        section
        for section, own in SECTION_CAPABILITIES.items()
        if not _holds(document, section)
        and (document.first(section) is not None or any(document.flag(flag) for flag in own.flags))
    )


async def read_capabilities(link: IsapiLink, channel_id: str) -> dict[str, SettingCapability]:
    """Read the image settings a channel offers (``/ISAPI/Image/channels/<ch>/capabilities``).

    The sections it only names are read from their own resource, one request each. Empty when
    the device does not serve the channel's capabilities.
    """
    document = await link.read_xml(CAPS_PATH.format(ch=seg(channel_id)), optional=True)
    if document is None:
        return {}
    sections: dict[str, XmlNode] = {}
    for section in described_apart(document):
        path = f"{_section_path(channel_id, section)}{SECTION_CAPABILITIES[section].path}"
        described = await link.read_xml(path, optional=True)
        if described is not None:
            sections[section] = described
    return parse_capabilities(document, sections)


def _section_path(channel_id: str, section: str) -> str:
    """Return the resource of a section of a channel's picture."""
    return f"{IMAGE_PATH.format(ch=seg(channel_id))}/{image_resource(section)}"


async def read_values(
    link: IsapiLink, channel_id: str, keys: set[str] | None = None
) -> dict[str, SettingValue] | None:
    """Read the image settings of a channel now (``/ISAPI/Image/channels/<ch>``), by key.

    ``keys`` None reads every setting of that document. A setting asked for by its key whose
    section the document leaves out, of those with capabilities of their own, is read from the
    resource of the section. None when the device does not serve the channel's document.
    """
    document = await link.read_xml(IMAGE_PATH.format(ch=seg(channel_id)), optional=True)
    if document is None:
        return None
    values = parse_values(document, keys)
    left_out: dict[str, list[SettingSpec]] = {}
    for setting in SETTINGS:
        if keys is not None and setting.key in keys and setting.section in SECTION_CAPABILITIES:
            left_out.setdefault(setting.section, []).append(setting)
    for section, settings in left_out.items():
        if _holds(document, section):
            continue
        node = await link.read_xml(_section_path(channel_id, section), optional=True)
        for setting in settings:
            value = value_of(setting, node)
            if value is not None:
                values[setting.key] = value
    return values


async def write(link: IsapiLink, channel_id: str, key: str, field: str, value: str) -> tuple[str, ...]:
    """Change one element of a setting, read it back, and return the keys of the others it changed.

    Through :func:`change`: the others are those switched off to make room for it, and the
    switch written with a choice; a caller reads them again.
    """
    setting = BY_KEY[key]
    changed = await change(
        link, (IMAGE_PATH.format(ch=seg(channel_id)),), f"{setting.section}/{field}", value, verify=True
    )
    # A twin of the element written (TWIN_ELEMENTS) is the setting itself, not another.
    return tuple(other for other in keys_of(changed) if other != key)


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
    (``linked_edits``), and an element the camera holds twice for one control with its twin
    (``TWIN_ELEMENTS``). When the device refuses the change for a feature in the way, the
    features its refusal names are switched off, each in a write of its own (the device checks
    against what is on now), and the change is tried again, up to ``CONFLICT_ROUNDS`` times.
    With ``verify`` each write is read back (``VerifyMismatch``).

    Returns the other elements written, ``Section/element`` -> value as written: the switch of a
    choice, the twins of the element, and what was switched off. Raises ``Unsupported`` when no document holds the setting,
    the device's refusal when it is no conflict known, and :class:`ImageConflict` when switching
    off did not make room. An error raised after something was switched off carries a note
    naming it.
    """
    if key := _UNTRIED_PATHS.get(path.lower()):
        say_untried(f"The setting {key}")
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
    """Return the edit that sets ``path`` to ``value``, its linked switch and its twins with it."""
    element = path.partition("/")[2]
    flag = flag_of(path)
    flag_element = flag.partition("/")[2] if flag is not None else None
    twins = twins_of(path)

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
        for twin in twins:
            here = prefix + twin.partition("/")[2]
            now = document.get(here)
            # Also when the element itself already reads the value: a twin left behind is set right.
            if now is not None and now.strip() != value:
                document.set(here, value)
                edits[twin] = value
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
