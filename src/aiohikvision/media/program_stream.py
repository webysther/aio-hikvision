# Copyright (c) 2026 yannik2480, MIT License
"""The program stream (MPEG-PS) of a downloaded recording: what it holds, and how FFmpeg reads it.

A Hikvision recording starts with a 40-byte file header (``IMKH``), sometimes after 24 more
bytes when it is downloaded by time; then MPEG-2 program stream packs. The header tells FFmpeg
that the audio is G.711, which it otherwise takes for MPEG audio.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

HEADER_MAGIC: Final = b"IMKH"
PACK_START: Final = b"\x00\x00\x01\xba"
VIDEO_PES: Final = b"\x00\x00\x01\xe0"
_HEVC_PARAMETER_SETS: Final = (32, 33, 34, 35)
_H264_PARAMETER_SETS: Final = (7, 8, 9)
_PES_HEADER: Final = 9
_PTS_BYTES: Final = 5
_MPEG2_PES: Final = 0x80
"""The two high bits of the PES flags of MPEG-2 (``10``)."""
_HAS_PTS: Final = 0x80
_LOOKED_AT: Final = 8
"""Video packets looked at for the codec and the scrambling."""


@dataclass(frozen=True, slots=True)
class MediaHead:
    """What the first bytes of a download tell about it."""

    header: bool
    """Whether it starts with Hikvision's file header (``IMKH``), which FFmpeg needs to know the sound is
    G.711."""
    codec: str | None
    """The video codec, as FFmpeg names it: ``h264`` or ``hevc``; None when no parameter set was seen in the
    first packets."""
    scrambled: bool
    """Whether its video packets are encrypted (their PES scrambling bits set):
    :mod:`aiohikvision.services.crypto` undoes it."""


def inspect_head(data: bytes) -> MediaHead:
    """Look at the first video packets: codec and whether the payload is scrambled.

    Devices with stream encryption on set the PES scrambling bits of encrypted packets;
    ``services.crypto`` undoes it with the device's verification code.
    """
    header = HEADER_MAGIC in data[:64]
    codec = None
    scrambled = False
    position = data.find(VIDEO_PES)
    checked = 0
    while position >= 0 and checked < _LOOKED_AT and position + _PES_HEADER < len(data):
        flags = data[position + 6]
        if flags & 0xC0 == _MPEG2_PES:
            scrambled = scrambled or bool(flags & 0x30)
            start = position + _PES_HEADER + data[position + 8]
            payload = data[start : start + 64]
            nal = payload.find(b"\x00\x00\x01")
            if codec is None and 0 <= nal < len(payload) - 1:
                first = payload[nal + 3]
                if (first >> 1) & 0x3F in _HEVC_PARAMETER_SETS:
                    codec = "hevc"
                elif first & 0x1F in _H264_PARAMETER_SETS:
                    codec = "h264"
        checked += 1
        position = data.find(VIDEO_PES, position + 4)
    return MediaHead(header, codec, scrambled)


def first_pts(data: bytes) -> int | None:
    """Return the time stamp (90 kHz) of the first video packet that has one."""
    position = data.find(VIDEO_PES)
    while position >= 0 and position + _PES_HEADER + _PTS_BYTES <= len(data):
        if data[position + 6] & 0xC0 == _MPEG2_PES and data[position + 7] & _HAS_PTS:
            raw = data[position + _PES_HEADER : position + _PES_HEADER + _PTS_BYTES]
            return (
                ((raw[0] >> 1) & 0x07) << 30 | raw[1] << 22 | (raw[2] >> 1) << 15 | raw[3] << 7 | raw[4] >> 1
            )
        position = data.find(VIDEO_PES, position + 4)
    return None


def strip_header(data: bytes) -> bytes:
    """Drop the file header; downloads by time put another 24 bytes in front of it."""
    first_pack = data.find(PACK_START, 0, 1024)
    return data[first_pack:] if first_pack > 0 and HEADER_MAGIC in data[:64] else data


def file_header(data: bytes) -> bytes:
    """Return the file header at the start of ``data`` without the bytes before it; b"" if none.

    FFmpeg needs it first in its input: it tells FFmpeg that the audio is G.711, which it
    otherwise takes for MPEG audio, cannot decode and then waits for until the end.
    """
    at = data.find(HEADER_MAGIC, 0, 64)
    first_pack = data.find(PACK_START, 0, 1024)
    return data[at:first_pack] if 0 <= at < first_pack else b""


def for_ffmpeg(data: bytes) -> bytes:
    """Return the start of a download as FFmpeg reads it: from the file header on."""
    return file_header(data) + strip_header(data)
