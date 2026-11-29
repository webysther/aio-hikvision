"""What a browser's WebCodecs decoders take: their configuration, and the chunks to decode.

The video goes as the camera sends it, in Annex B: each NAL unit after a start code, and the
parameter sets before each key picture. So a ``VideoDecoder`` needs only the codec string
(``avc1.4d401f`` for H.264, ``hev1.1.6.L93.B0`` for H.265, read from the SPS) and no
``description``. MJPEG goes as JPEG pictures (codec ``jpeg``), which any browser draws
(``createImageBitmap``, ``ImageDecoder``). Sound goes to an ``AudioDecoder``: G.711 as ``ulaw``
or ``alaw``, AAC as ``mp4a.40.2`` with its AudioSpecificConfig, Opus as ``opus``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final

JPEG: Final = "jpeg"
"""The codec of a stream of JPEG pictures (MJPEG): each chunk is a picture on its own."""
H264_SPS: Final = 7
HEVC_SPS: Final = 33
_START_CODE: Final = re.compile(b"\x00\x00\x01")
_EMULATION_PREVENTION: Final = re.compile(b"\x00\x00\x03")
_HEVC_SPS_BYTES: Final = 15
"""The NAL header (2), the ids (1), and profile_tier_level up to the level (12) of an H.265 SPS."""


@dataclass(frozen=True, slots=True)
class DecoderConfig:
    """How to decode the video: ``VideoDecoder.configure({codec})``, or JPEG pictures."""

    codec: str
    """``avc1.PPCCLL`` (H.264), ``hev1.…`` (H.265), or ``jpeg``."""


@dataclass(frozen=True, slots=True)
class AudioConfig:
    """How to decode the sound: ``AudioDecoder.configure({codec, sampleRate, numberOfChannels, …})``."""

    codec: str
    """``ulaw``, ``alaw``, ``mp4a.40.2`` or ``opus``."""
    sample_rate: int
    channels: int
    description: bytes | None = None
    """The AudioSpecificConfig of AAC; None for the others."""


@dataclass(frozen=True, slots=True)
class VideoChunk:
    """A picture to decode: an ``EncodedVideoChunk``."""

    timestamp_us: int
    """Its time from the first picture of the stream, in microseconds."""
    keyframe: bool
    """Whether a decoder can start here (``type: "key"``), or needs the pictures before (``"delta"``)."""
    data: bytes
    """Its NAL units in Annex B, or a JPEG picture."""


@dataclass(frozen=True, slots=True)
class AudioChunk:
    """Sound to decode: an ``EncodedAudioChunk``."""

    timestamp_us: int
    """Its time from the first sound of the stream, in microseconds."""
    data: bytes


def nal_units(data: bytes) -> list[bytes]:
    """Return the NAL units of an Annex B stream, without their start codes."""
    return [unit for unit in _START_CODE.split(data) if unit.strip(b"\x00")]


def h264_codec(sps: bytes) -> str:
    """Return the codec string of an H.264 stream from its SPS: the profile, its constraints and the level."""
    return f"avc1.{sps[1]:02x}{sps[2]:02x}{sps[3]:02x}"


def hevc_codec(sps: bytes) -> str:
    """Return the codec string of an H.265 stream from its SPS (ISO/IEC 14496-15, E.3).

    ``hev1``, then the profile (after its space, A to C, when not 0), its compatibility flags
    in reverse bit order, the tier (L or H) with the level, and the constraint bytes without
    the trailing zero ones.
    """
    rbsp = _EMULATION_PREVENTION.sub(b"\x00\x00", sps)
    space, tier, profile = rbsp[3] >> 6, (rbsp[3] >> 5) & 1, rbsp[3] & 0x1F
    compatibility = int(f"{int.from_bytes(rbsp[4:8]):032b}"[::-1], 2)
    constraints = list(rbsp[8:14])
    while constraints and constraints[-1] == 0:
        constraints.pop()
    parts = [
        "hev1",
        f"{' ABC'[space].strip()}{profile}",
        f"{compatibility:X}",
        f"{'LH'[tier]}{rbsp[14]}",
        *(f"{byte:X}" for byte in constraints),
    ]
    return ".".join(parts)


def video_codec(codec: str, data: bytes) -> str | None:
    """Return the codec string of a stream from a key picture (or its parameter sets); None without an SPS."""
    if codec == "mjpeg":
        return JPEG
    for nal in nal_units(data):
        if codec == "h264" and nal[0] & 0x1F == H264_SPS and len(nal) >= 4:  # noqa: PLR2004  # header, profile, constraints, level
            return h264_codec(nal)
        if codec == "hevc" and (nal[0] >> 1) & 0x3F == HEVC_SPS and len(nal) >= _HEVC_SPS_BYTES:
            return hevc_codec(nal)
    return None


def has_parameter_sets(codec: str, data: bytes) -> bool:
    """Return whether a key picture carries its SPS, as a decoder without ``description`` needs."""
    return video_codec(codec, data) is not None
