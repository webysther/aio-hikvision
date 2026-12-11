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
"""The NAL unit type of an H.264 sequence parameter set (ITU-T H.264, table 7-1)."""
H264_PPS: Final = 8
"""The NAL unit type of an H.264 picture parameter set (ITU-T H.264, table 7-1)."""
HEVC_VPS: Final = 32
"""The NAL unit type of an H.265 video parameter set (ITU-T H.265, table 7-1)."""
HEVC_SPS: Final = 33
"""The NAL unit type of an H.265 sequence parameter set (ITU-T H.265, table 7-1)."""
HEVC_PPS: Final = 34
"""The NAL unit type of an H.265 picture parameter set (ITU-T H.265, table 7-1)."""
PARAMETER_SETS: Final = {
    "h264": frozenset({H264_SPS, H264_PPS}),
    "hevc": frozenset({HEVC_VPS, HEVC_SPS, HEVC_PPS}),
}
"""The parameter sets a decoder needs before a key picture, by FFmpeg's name of the codec."""
_H264_NAL_TYPE: Final = 0x1F
"""The type of an H.264 NAL unit: the low 5 bits of its header's byte."""
_HEVC_NAL_TYPE: Final = 0x3F
"""The type of an H.265 NAL unit: 6 bits of its header's first byte, after the forbidden bit."""
_H264_SPS_BYTES: Final = 4
"""The NAL header (1), the profile (1), its constraints (1) and the level (1) of an H.264 SPS."""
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
    """Samples per second, as the stream says (8000 for G.711)."""
    channels: int
    """How many channels, as the stream says; 1 when it does not."""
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
    """The encoded sound, as the stream carries it."""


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
    the trailing zero ones. A SPS too short for these raises ``ValueError``.
    """
    rbsp = _rbsp(sps)
    if len(rbsp) < _HEVC_SPS_BYTES:
        msg = f"an H.265 SPS of {len(rbsp)} bytes, fewer than the {_HEVC_SPS_BYTES} of its profile and level"
        raise ValueError(msg)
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


def _rbsp(nal: bytes) -> bytes:
    """Return a NAL unit without its emulation prevention bytes: the fields as they were written."""
    return _EMULATION_PREVENTION.sub(b"\x00\x00", nal)


def _nal_type(codec: str, nal: bytes) -> int:
    """Return the type of a NAL unit of H.264 or H.265."""
    return (nal[0] >> 1) & _HEVC_NAL_TYPE if codec == "hevc" else nal[0] & _H264_NAL_TYPE


def video_codec(codec: str, data: bytes) -> str | None:
    """Return the codec string of a stream from a key picture (or its parameter sets); None without an SPS.

    An SPS cut short (fewer bytes than its profile and level) is no SPS.
    """
    if codec == "mjpeg":
        return JPEG
    for nal in nal_units(data):
        if codec == "h264" and _nal_type(codec, nal) == H264_SPS and len(nal) >= _H264_SPS_BYTES:
            return h264_codec(nal)
        if codec == "hevc" and _nal_type(codec, nal) == HEVC_SPS and len(_rbsp(nal)) >= _HEVC_SPS_BYTES:
            return hevc_codec(nal)
    return None


def has_parameter_sets(codec: str, data: bytes) -> bool:
    """Return whether a key picture carries every parameter set a decoder without ``description`` needs.

    The SPS and the PPS of H.264; the VPS, SPS and PPS of H.265. A picture without one of them
    gets those of the stream's description before it.
    """
    needed = PARAMETER_SETS.get(codec)
    if needed is None or video_codec(codec, data) is None:
        return False
    return needed <= {_nal_type(codec, nal) for nal in nal_units(data)}
