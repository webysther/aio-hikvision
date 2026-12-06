"""How often a stream sends a whole picture (``/ISAPI/Streaming/channels/<id>``, ``Video/GovLength``).

The I-frame interval (``GovLength``), in frames: a viewer that joins a stream waits for its
next whole picture (an I-frame) before it shows anything, and a lost picture is mended at the
next one. A DS-KD8003 (V3.7.3) sends one every 60 frames (2 s at 30 frames a second) and takes
1 to 400; a shorter interval starts the video sooner and costs bandwidth. The range comes
from the capabilities of the stream (``min`` and ``max``); a stream without them offers
nothing. The channel of this setting is the stream's id (``101``, ``102``).
"""

from __future__ import annotations

from aiohikvision.isapi.wire.link import IsapiLink
from aiohikvision.isapi.wire.xmlview import XmlNode
from aiohikvision.models.settings import SettingCapability, SettingKind, SettingSpec, SettingValue
from aiohikvision.parsers.ids import seg
from aiohikvision.services.write import patch_and_verify

STREAM_PATH = "/ISAPI/Streaming/channels/{stream}"
INTERVAL_FIELD = "Video/GovLength"

SETTINGS: tuple[SettingSpec, ...] = (
    SettingSpec(
        "keyframe_interval",
        SettingKind.NUMBER,
        "",
        "",
        (INTERVAL_FIELD,),
        enabled_default=False,
        source="stream",
    ),
)


def _path(stream: str) -> str:
    return STREAM_PATH.format(stream=seg(stream))


def parse_capabilities(document: XmlNode | None) -> dict[str, SettingCapability]:
    """The range of the I-frame interval, when the capabilities of the stream give one."""
    node = document.first(INTERVAL_FIELD) if document is not None else None
    if node is None:
        return {}
    try:
        low, high = int(node.attrs["min"]), int(node.attrs["max"])
    except (KeyError, ValueError):
        return {}
    if high <= low:
        return {}
    return {"keyframe_interval": SettingCapability("keyframe_interval", minimum=low, maximum=high)}


def parse_values(document: XmlNode | None, keys: set[str] | None = None) -> dict[str, SettingValue]:
    """The I-frame interval of the stream now."""
    if document is None or (keys is not None and "keyframe_interval" not in keys):
        return {}
    text = document.text(INTERVAL_FIELD)
    return {"keyframe_interval": SettingValue(INTERVAL_FIELD, text)} if text is not None else {}


async def read_capabilities(link: IsapiLink, channel_id: str) -> dict[str, SettingCapability]:
    """The I-frame interval of a stream, with its range."""
    return parse_capabilities(await link.read_xml(f"{_path(channel_id)}/capabilities", optional=True))


async def read_values(
    link: IsapiLink, channel_id: str, keys: set[str] | None = None
) -> dict[str, SettingValue] | None:
    document = await link.read_xml(_path(channel_id), optional=True)
    return parse_values(document, keys) if document is not None else None


async def write(link: IsapiLink, channel_id: str, key: str, field: str, value: str) -> None:
    """Change the I-frame interval of a stream and read it back; the rest is sent as it is."""
    await patch_and_verify(link, _path(channel_id), {field: value})
