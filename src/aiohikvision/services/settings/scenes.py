"""Where a camera is mounted, and target enhancement: settings with a resource of their own.

Neither is named by the capabilities of the channel's picture, so a camera has to be asked for
each (one request each, refused by a camera without it):

- ``mounting_scenario``: the conditions the picture is tuned for (``MountingScenario/mode``:
  ``indoor``, ``outdoor``, ``backlight``, ``road``…, as the camera lists them).
- ``target_enhancement``: whether targets stand out of the picture (``TargetEnhancement/enabled``).

They are kept apart from the image settings so that reading those asks a camera nothing more.
"""

from __future__ import annotations

from typing import Final

from aiohikvision.isapi.wire.link import IsapiLink
from aiohikvision.models.settings import SettingCapability, SettingKind, SettingSpec, SettingValue
from aiohikvision.parsers.ids import seg
from aiohikvision.services.settings.image import capability_of, value_of
from aiohikvision.services.write import patch_and_verify

PATH: Final = "/ISAPI/Image/channels/{ch}/{resource}"

SETTINGS: Final[tuple[SettingSpec, ...]] = (
    SettingSpec(
        "mounting_scenario",
        SettingKind.SELECT,
        "",
        "mountingScenario",
        ("mode",),
        source="scenes",
        tried=False,
    ),
    SettingSpec(
        "target_enhancement",
        SettingKind.SWITCH,
        "",
        "targetEnhancement",
        ("enabled",),
        source="scenes",
        tried=False,
    ),
)
BY_KEY: Final = {setting.key: setting for setting in SETTINGS}


def _path(setting: SettingSpec, channel_id: str) -> str:
    """Return the resource of a setting of a channel."""
    return PATH.format(ch=seg(channel_id), resource=setting.resource)


async def read_capabilities(link: IsapiLink, channel_id: str) -> dict[str, SettingCapability]:
    """Read which of these settings a channel offers; empty when it has none."""
    found: dict[str, SettingCapability] = {}
    for setting in SETTINGS:
        document = await link.read_xml(f"{_path(setting, channel_id)}/capabilities", optional=True)
        node = document.first(setting.fields[0]) if document is not None else None
        capability = capability_of(setting, node, own=True) if node is not None else None
        if capability is not None:
            found[setting.key] = capability
    return found


async def read_values(
    link: IsapiLink, channel_id: str, keys: set[str] | None = None
) -> dict[str, SettingValue] | None:
    """Read the values of the settings of ``keys`` (None: both); None when the camera answers neither."""
    values: dict[str, SettingValue] = {}
    for setting in SETTINGS:
        if keys is None or setting.key in keys:
            value = value_of(setting, await link.read_xml(_path(setting, channel_id), optional=True))
            if value is not None:
                values[setting.key] = value
    return values or None


async def write(link: IsapiLink, channel_id: str, key: str, field: str, value: str) -> None:
    """Change one of these settings and read it back (``VerifyMismatch`` when it is not kept)."""
    await patch_and_verify(link, _path(BY_KEY[key], channel_id), {field: value})
