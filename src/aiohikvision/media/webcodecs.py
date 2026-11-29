"""What a browser's WebCodecs decoders take: their configuration, and the chunks to decode.

A ``VideoDecoder`` is configured once with the codec of the stream (``avc1.PPCCLL``: the
profile, its constraints and the level, from the SPS) and an avcC record that carries the
parameter sets (ISO/IEC 14496-15, 5.3.3.1). Each chunk is then one picture, its NAL units each
after a 32-bit size, with its time in microseconds and whether it is a key picture. G.711 goes
to an ``AudioDecoder`` as ``ulaw`` or ``alaw``, 8000 samples a second, one channel.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from typing import Final

G711_CODECS: Final = {0: "ulaw", 8: "alaw"}
"""The WebCodecs name of G.711 by its RTP payload type: µ-law (PCMU) and A-law (PCMA)."""
G711_RATE: Final = 8000

_AVCC_VERSION: Final = 1
_FOUR_BYTE_SIZES: Final = 0xFF
"""Six reserved bits set, and a NAL size of 4 bytes (lengthSizeMinusOne = 3)."""
_ONE_SPS: Final = 0xE1
"""Three reserved bits set, and one SPS."""
_HALF_RANGE: Final = 1 << 31
_RANGE: Final = 1 << 32
_MICROS: Final = 1_000_000


@dataclass(frozen=True, slots=True)
class DecoderConfig:
    """The configuration of a ``VideoDecoder`` for an H.264 stream: ``{codec, description}``."""

    codec: str
    """``avc1.`` and the profile, its constraints and the level of the SPS, in hex: ``avc1.4d401f``."""
    description: bytes
    """The avcC record: the SPS and the PPS, and that each NAL unit comes after a 32-bit size."""

    @classmethod
    def of(cls, sps: bytes, pps: bytes) -> DecoderConfig:
        """Return the configuration of a stream from its parameter sets (NAL units, no start code)."""
        if len(sps) < 4:  # noqa: PLR2004  # the NAL header, the profile, its constraints, the level
            msg = f"an SPS is longer than {len(sps)} bytes"
            raise ValueError(msg)
        profile, constraints, level = sps[1], sps[2], sps[3]
        description = (
            bytes([_AVCC_VERSION, profile, constraints, level, _FOUR_BYTE_SIZES, _ONE_SPS])
            + struct.pack("!H", len(sps))
            + sps
            + bytes([1])
            + struct.pack("!H", len(pps))
            + pps
        )
        return cls(f"avc1.{profile:02x}{constraints:02x}{level:02x}", description)


@dataclass(frozen=True, slots=True)
class VideoChunk:
    """A picture to decode: an ``EncodedVideoChunk``."""

    timestamp_us: int
    """Its time from the first picture of the stream, in microseconds."""
    keyframe: bool
    """Whether a decoder can start here (``type: "key"``), or needs the pictures before (``"delta"``)."""
    data: bytes
    """Its NAL units, each after a 32-bit size."""


@dataclass(frozen=True, slots=True)
class AudioChunk:
    """Sound to decode: an ``EncodedAudioChunk`` of G.711, 8000 samples a second, one channel."""

    timestamp_us: int
    """Its time from the first sound of the stream, in microseconds."""
    codec: str
    """``ulaw`` or ``alaw``."""
    data: bytes


class RtpClock:
    """The time of the RTP timestamps of a stream, in microseconds from its first one.

    The 32-bit timestamps wrap (at 90 kHz, every 13 hours); a step back less than half the range
    is a step back, not a wrap.
    """

    def __init__(self, rate: int) -> None:
        """Count timestamps of a clock of ``rate`` ticks a second (90000 for video)."""
        self.rate = rate
        self._last: int | None = None
        self._ticks = 0

    def micros(self, timestamp: int) -> int:
        """Return the time of a timestamp, in microseconds from the first one."""
        if self._last is not None:
            step = (timestamp - self._last) % _RANGE
            self._ticks += step - _RANGE if step >= _HALF_RANGE else step
        self._last = timestamp
        return self._ticks * _MICROS // self.rate
