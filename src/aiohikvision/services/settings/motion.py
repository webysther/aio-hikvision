"""The motion detection of a camera, as settings (``/ISAPI/System/Video/inputs/channels/<n>/motionDetection``).

Whether it is on (``enabled``) and how sensitive it is (``sensitivityLevel``, 1 to 6 on a
DS-KD8003, V3.7.3), each offered when the capabilities of the channel's motion detection say
so: the choices of ``enabled`` (``opt``) and the range of ``sensitivityLevel`` (``min`` and
``max``). Switching it goes through ``Detections``, which leaves a camera that draws its area
as a polygon drawing it. The area itself (a grid) is not a setting. The channel of these
settings is the camera's.
"""

from __future__ import annotations

from aiohikvision.isapi.wire.link import IsapiLink
from aiohikvision.isapi.wire.xmlview import XmlNode
from aiohikvision.models.detections import Detection
from aiohikvision.models.settings import SettingCapability, SettingKind, SettingSpec, SettingValue
from aiohikvision.parsers.ids import seg
from aiohikvision.parsers.media import step_of
from aiohikvision.services.detections import Detections
from aiohikvision.services.write import patch_and_verify

MOTION_PATH = "/ISAPI/System/Video/inputs/channels/{channel}/motionDetection"
ENABLED_FIELD = "enabled"
SENSITIVITY_FIELD = "MotionDetectionLayout/sensitivityLevel"
REGIONS_SENSITIVITY_FIELD = "MotionDetectionRegionList/sensitivityLevel"
"""The same on a camera of before ISAPI, whose motion detection has regions and no layout."""

SETTINGS: tuple[SettingSpec, ...] = (
    SettingSpec(
        "motion_detection",
        SettingKind.SWITCH,
        "",
        "",
        (ENABLED_FIELD,),
        enabled_default=True,
        source="motion",
    ),
    SettingSpec(
        "motion_sensitivity",
        SettingKind.NUMBER,
        "",
        "",
        (SENSITIVITY_FIELD, REGIONS_SENSITIVITY_FIELD),
        enabled_default=True,
        source="motion",
    ),
)


def _path(channel: str) -> str:
    return MOTION_PATH.format(channel=seg(channel))


def parse_capabilities(document: XmlNode | None) -> dict[str, SettingCapability]:
    """The motion settings its capabilities offer: a switch with both choices, a level with a range."""
    if document is None:
        return {}
    found: dict[str, SettingCapability] = {}
    enabled = document.first(ENABLED_FIELD)
    choices = {choice.strip() for choice in (enabled.attrs.get("opt", "") if enabled else "").split(",")}
    if {"true", "false"} <= choices:
        found["motion_detection"] = SettingCapability("motion_detection")
    level = document.first(SENSITIVITY_FIELD) or document.first(REGIONS_SENSITIVITY_FIELD)
    if level is not None:
        try:
            low, high = int(level.attrs["min"]), int(level.attrs["max"])
        except (KeyError, ValueError):
            return found
        if high > low:
            found["motion_sensitivity"] = SettingCapability(
                "motion_sensitivity", minimum=low, maximum=high, step=step_of(level)
            )
    return found


def parse_values(document: XmlNode | None, keys: set[str] | None = None) -> dict[str, SettingValue]:
    """Whether motion detection is on, and its sensitivity, now."""
    if document is None:
        return {}
    values: dict[str, SettingValue] = {}
    for setting in SETTINGS:
        for field in setting.fields:
            text = document.text(field)
            if (keys is None or setting.key in keys) and text is not None:
                values[setting.key] = SettingValue(field, text)
                break
    return values


async def read_capabilities(link: IsapiLink, channel_id: str) -> dict[str, SettingCapability]:
    """The motion settings of a camera, from the capabilities of its motion detection."""
    return parse_capabilities(await link.read_xml(f"{_path(channel_id)}/capabilities", optional=True))


async def read_values(
    link: IsapiLink, channel_id: str, keys: set[str] | None = None
) -> dict[str, SettingValue] | None:
    """Whether a camera's motion detection is on, and its sensitivity, now, of ``keys`` (None: every one).

    None when the device does not serve the channel's motion detection.
    """
    document = await link.read_xml(_path(channel_id), optional=True)
    return parse_values(document, keys) if document is not None else None


async def write(link: IsapiLink, channel_id: str, key: str, field: str, value: str) -> None:
    """Switch motion detection or change its sensitivity, and read it back."""
    if key == "motion_detection":
        await Detections(link).switch(Detection.MOTION, int(channel_id), on=value == "true")
    else:
        await patch_and_verify(link, _path(channel_id), {field: value})
