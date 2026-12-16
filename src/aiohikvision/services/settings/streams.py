"""The video and sound of a door station's streams (``/ISAPI/Streaming/channels/<id>``).

Each stream (``101`` the main one, ``102`` the sub stream: the channel of these settings is
the stream's id) has its own:

- ``video_codec``: how its pictures are compressed (``Video/videoCodecType``; a DS-KD8003,
  V3.7.3, offers ``H.264``, ``MJPEG`` and ``H.265``).
- ``resolution``: its picture size, written ``<width>x<height>`` (``1920x1080``): the device
  keeps the width and the height apart (``videoResolutionWidth``, ``videoResolutionHeight``),
  each with its options, paired in order.
- ``frame_rate``: its most pictures a second (``Video/maxFrameRate``), which the device writes
  in hundredths (``3000`` is ``30``): offered as pictures a second (``15``, ``30``; ``0.5``
  for ``50``).
- ``bitrate_control``: ``VBR`` (variable: the bitrate follows the picture, up to its maximum)
  or ``CBR`` (constant), ``Video/videoQualityControlType``.
- ``video_quality``: the quality of a variable bitrate (``Video/fixedQuality``: ``1``, ``20``,
  ``40``, ``60``, ``80``, ``100``, from the lowest to the highest).
- ``max_bitrate``: in kbit/s, the cap of a variable bitrate (``Video/vbrUpperCap``) or the
  rate of a constant one (``Video/constantBitRate``): the element follows the bitrate control
  the stream has when it is read or written.
- ``keyframe_interval``: how often it sends a whole picture (``Video/GovLength``), in frames.
  A viewer that joins a stream waits for its next whole picture (an I-frame) before it shows
  anything, and a lost picture is mended at the next one. A DS-KD8003 sends one every 60
  frames (2 s at 30 frames a second) and takes 1 to 400; a shorter interval starts the video
  sooner and costs bandwidth.
- ``audio_codec``: how its sound is compressed (``Audio/audioCompressionType``: ``G.711ulaw``
  or ``G.711alaw``).

Options and ranges come from the capabilities of the stream (``opt``, ``min`` and ``max``):
a setting they give no choice for is not offered. Choices are the device's own values, but
the resolution and the frame rate, written as above.
"""

from __future__ import annotations

from typing import Final

from aiohikvision.isapi.wire.link import IsapiLink
from aiohikvision.isapi.wire.xmlview import XmlNode
from aiohikvision.models.settings import SettingCapability, SettingKind, SettingSpec, SettingValue
from aiohikvision.parsers.ids import seg
from aiohikvision.parsers.media import limits, step_of
from aiohikvision.services.write import patch_and_verify

STREAM_PATH = "/ISAPI/Streaming/channels/{stream}"
CODEC_FIELD: Final = "Video/videoCodecType"
WIDTH_FIELD: Final = "Video/videoResolutionWidth"
HEIGHT_FIELD: Final = "Video/videoResolutionHeight"
FRAME_RATE_FIELD: Final = "Video/maxFrameRate"
CONTROL_FIELD: Final = "Video/videoQualityControlType"
QUALITY_FIELD: Final = "Video/fixedQuality"
VARIABLE_CAP_FIELD: Final = "Video/vbrUpperCap"
CONSTANT_RATE_FIELD: Final = "Video/constantBitRate"
INTERVAL_FIELD: Final = "Video/GovLength"
AUDIO_CODEC_FIELD: Final = "Audio/audioCompressionType"
# The bitrate control whose rate is constantBitRate; any other caps a variable one.
CONSTANT: Final = "CBR"
# maxFrameRate counts hundredths of a picture a second (ISAPI: 3000 is 30 fps).
FRAME_RATE_SCALE: Final = 100
RESOLUTION_SEPARATOR: Final = "x"


def _spec(key: str, kind: SettingKind, *fields: str, enabled: bool = True) -> SettingSpec:
    """Shorthand for a :class:`SettingSpec` of a stream, from its element paths."""
    return SettingSpec(key, kind, "", "", fields, enabled_default=enabled, source="stream")


SETTINGS: tuple[SettingSpec, ...] = (
    _spec("video_codec", SettingKind.SELECT, CODEC_FIELD),
    _spec("resolution", SettingKind.SELECT, WIDTH_FIELD, HEIGHT_FIELD),
    _spec("frame_rate", SettingKind.SELECT, FRAME_RATE_FIELD),
    _spec("bitrate_control", SettingKind.SELECT, CONTROL_FIELD),
    _spec("video_quality", SettingKind.SELECT, QUALITY_FIELD),
    _spec("max_bitrate", SettingKind.NUMBER, VARIABLE_CAP_FIELD, CONSTANT_RATE_FIELD),
    _spec("keyframe_interval", SettingKind.NUMBER, INTERVAL_FIELD, enabled=False),
    _spec("audio_codec", SettingKind.SELECT, AUDIO_CODEC_FIELD),
)
# The choices offered as the device writes them, by the element of each.
PLAIN_CHOICES: Final = {
    "video_codec": CODEC_FIELD,
    "bitrate_control": CONTROL_FIELD,
    "video_quality": QUALITY_FIELD,
    "audio_codec": AUDIO_CODEC_FIELD,
}
# The levels, by the element whose range they have (the two bitrates share theirs).
LEVELS: Final = {"max_bitrate": VARIABLE_CAP_FIELD, "keyframe_interval": INTERVAL_FIELD}


def _path(stream: str) -> str:
    return STREAM_PATH.format(stream=seg(stream))


def frames_per_second(written: str) -> str:
    """The pictures a second of a ``maxFrameRate`` (``3000`` is ``30``, ``50`` is ``0.5``)."""
    try:
        return f"{int(written) / FRAME_RATE_SCALE:g}"
    except ValueError:
        return written


def frame_rate_written(shown: str) -> str:
    """The ``maxFrameRate`` of pictures a second (``30`` is ``3000``)."""
    return str(round(float(shown) * FRAME_RATE_SCALE))


def _options(document: XmlNode, field: str) -> tuple[str, ...]:
    """The options the capabilities list for an element; none when the element is absent."""
    node = document.first(field)
    return limits(node)[2] if node is not None else ()


def _resolutions(document: XmlNode) -> tuple[str, ...]:
    """The resolutions the capabilities offer, ``<width>x<height>``: widths and heights paired in order."""
    widths, heights = _options(document, WIDTH_FIELD), _options(document, HEIGHT_FIELD)
    if len(widths) != len(heights):
        return ()  # no way to tell which goes with which
    if widths and all("*" in width for width in widths):  # each already whole, before ISAPI
        return tuple(width.replace("*", RESOLUTION_SEPARATOR) for width in widths)
    return tuple(f"{w}{RESOLUTION_SEPARATOR}{h}" for w, h in zip(widths, heights, strict=True))


def parse_capabilities(document: XmlNode | None) -> dict[str, SettingCapability]:
    """The settings of a stream that its capabilities give a choice or a range for."""
    if document is None:
        return {}
    choices = {key: _options(document, field) for key, field in PLAIN_CHOICES.items()}
    choices["resolution"] = _resolutions(document)
    choices["frame_rate"] = tuple(frames_per_second(o) for o in _options(document, FRAME_RATE_FIELD))
    found = {
        key: SettingCapability(key, options=options) for key, options in choices.items() if len(options) > 1
    }
    for key, field in LEVELS.items():
        node = document.first(field)
        if node is None and key == "max_bitrate":
            node = document.first(CONSTANT_RATE_FIELD)  # the one rate there was before ISAPI
        if node is None:
            continue
        low, high, _ = limits(node)
        if low is not None and high is not None and high > low:
            found[key] = SettingCapability(key, minimum=low, maximum=high, step=step_of(node))
    return found


def _rate_field(document: XmlNode) -> str:
    """The element of the maximum bitrate under the stream's bitrate control."""
    constant = (document.text(CONTROL_FIELD) or "").upper() == CONSTANT
    if constant or document.first(VARIABLE_CAP_FIELD) is None:  # before ISAPI, both used it
        return CONSTANT_RATE_FIELD
    return VARIABLE_CAP_FIELD


def parse_values(document: XmlNode | None, keys: set[str] | None = None) -> dict[str, SettingValue]:
    """The settings of a stream now, as they are offered."""
    if document is None:
        return {}
    written = {**PLAIN_CHOICES, "keyframe_interval": INTERVAL_FIELD, "max_bitrate": _rate_field(document)}
    values = {
        key: SettingValue(field, text)
        for key, field in written.items()
        if (text := document.text(field)) is not None
    }
    width, height = document.text(WIDTH_FIELD), document.text(HEIGHT_FIELD)
    if width is not None and height is not None:
        values["resolution"] = SettingValue(WIDTH_FIELD, f"{width}{RESOLUTION_SEPARATOR}{height}")
    rate = document.text(FRAME_RATE_FIELD)
    if rate is not None:
        values["frame_rate"] = SettingValue(FRAME_RATE_FIELD, frames_per_second(rate))
    return values if keys is None else {key: value for key, value in values.items() if key in keys}


async def read_capabilities(link: IsapiLink, channel_id: str) -> dict[str, SettingCapability]:
    """The settings of a stream, with their choices and ranges."""
    return parse_capabilities(await link.read_xml(f"{_path(channel_id)}/capabilities", optional=True))


async def read_values(
    link: IsapiLink, channel_id: str, keys: set[str] | None = None
) -> dict[str, SettingValue] | None:
    """The settings of a stream now, as they are offered, of ``keys`` (None: every one).

    None when the device does not serve the stream's document.
    """
    document = await link.read_xml(_path(channel_id), optional=True)
    return parse_values(document, keys) if document is not None else None


async def write(link: IsapiLink, channel_id: str, key: str, field: str, value: str) -> None:
    """Change one setting of a stream and read it back; the rest is sent as it is.

    The maximum bitrate goes to the element of the bitrate control the stream has now,
    whatever element it was read from: the control may have changed since.
    """
    path = _path(channel_id)
    edits: dict[str, str]
    if key == "resolution":
        width, _, height = value.partition(RESOLUTION_SEPARATOR)
        edits = {WIDTH_FIELD: width, HEIGHT_FIELD: height}
    elif key == "frame_rate":
        edits = {FRAME_RATE_FIELD: frame_rate_written(value)}
    elif key == "max_bitrate":
        document = await link.read_xml(path)
        edits = {_rate_field(document) if document is not None else field: value}
    else:
        edits = {field: value}
    await patch_and_verify(link, path, edits)
