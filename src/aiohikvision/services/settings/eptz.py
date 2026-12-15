"""What the electronic PTZ of a camera does (``/ISAPI/Image/channels/<ch>/EPTZ/mode``, JSON).

A camera with e-PTZ turns and zooms inside its picture. Whether it is on, and for which stream,
are image settings (``eptz``, ``eptz_stream``); here is what moves it:

- ``eptz_mode``: ``cruise`` (moved by commands, presets and patrols) or ``autoTrack`` (it
  follows what moves).
- ``eptz_tracking_sensitivity``: how easily it follows; only there while it tracks.

The rules of the tracking (its regions, sizes and targets) are sent back as the camera has them.
"""

from __future__ import annotations

from typing import Any, Final

from aiohikvision.isapi.wire.link import IsapiLink
from aiohikvision.models.settings import SettingCapability, SettingKind, SettingSpec, SettingValue
from aiohikvision.parsers.ids import seg
from aiohikvision.parsers.media import number
from aiohikvision.services.write import patch_json_and_verify

MODE_PATH: Final = "/ISAPI/Image/channels/{ch}/EPTZ/mode?format=json"
CAPS_PATH: Final = "/ISAPI/Image/channels/{ch}/EPTZ/mode/capabilities?format=json"
MODE_ROOT: Final = "EPTZMode"
CAPS_ROOT: Final = "EPTZModeCap"
MODE_FIELD: Final = "mode"
SENSITIVITY_FIELD: Final = "AutoTrack/sensitivity"
TRACKING_CAPS: Final = "AutoTrackCap"

SETTINGS: Final[tuple[SettingSpec, ...]] = (
    SettingSpec("eptz_mode", SettingKind.SELECT, "", "", (MODE_FIELD,), source="eptz", tried=False),
    SettingSpec(
        "eptz_tracking_sensitivity",
        SettingKind.NUMBER,
        "",
        "",
        (SENSITIVITY_FIELD,),
        source="eptz",
        tried=False,
    ),
)


def _member(document: Any, *names: str) -> Any:
    """Return the member of a JSON document at a path; None when a step of it is missing."""
    for name in names:
        document = document.get(name) if isinstance(document, dict) else None
    return document


def parse_capabilities(document: Any) -> dict[str, SettingCapability]:
    """Return the modes a camera lists, when more than one, and the range of its sensitivity."""
    found: dict[str, SettingCapability] = {}
    options = _member(document, CAPS_ROOT, MODE_FIELD, "@opt")
    if isinstance(options, list) and len(options) > 1:
        found["eptz_mode"] = SettingCapability("eptz_mode", options=tuple(str(each) for each in options))
    sensitivity = _member(document, CAPS_ROOT, TRACKING_CAPS, "sensitivity")
    low, high = (_whole(_member(sensitivity, bound)) for bound in ("@min", "@max"))
    if low is not None and high is not None and high > low:
        key = "eptz_tracking_sensitivity"
        found[key] = SettingCapability(key, minimum=low, maximum=high)
    return found


def _whole(written: Any) -> int | None:
    """Return a whole number, written as one or as a text; None for anything else."""
    return None if written is None else number(str(written))


def parse_values(document: Any, keys: set[str] | None = None) -> dict[str, SettingValue]:
    """Return the values of the settings of ``keys`` (None: both); one the camera lacks is left out."""
    values: dict[str, SettingValue] = {}
    for setting in SETTINGS:
        field = setting.fields[0]
        value = _member(document, MODE_ROOT, *field.split("/"))
        if (keys is None or setting.key in keys) and isinstance(value, str | int) and value != "":
            values[setting.key] = SettingValue(field, str(value))
    return values


async def read_capabilities(link: IsapiLink, channel_id: str) -> dict[str, SettingCapability]:
    """Read what the e-PTZ of a channel can do; empty without e-PTZ."""
    return parse_capabilities(await link.read_json(CAPS_PATH.format(ch=seg(channel_id)), optional=True))


async def read_values(
    link: IsapiLink, channel_id: str, keys: set[str] | None = None
) -> dict[str, SettingValue] | None:
    """Read what the e-PTZ of a channel does now; None when the camera does not answer it."""
    document = await link.read_json(MODE_PATH.format(ch=seg(channel_id)), optional=True)
    return parse_values(document, keys) if document is not None else None


async def write(link: IsapiLink, channel_id: str, key: str, field: str, value: str) -> None:
    """Change one of these settings, the rest as the camera has it, and read it back."""
    written = int(value) if field == SENSITIVITY_FIELD else value
    await patch_json_and_verify(link, MODE_PATH.format(ch=seg(channel_id)), MODE_ROOT, {field: written})
