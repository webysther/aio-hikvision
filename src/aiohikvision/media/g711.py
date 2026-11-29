"""G.711: the µ-law and A-law the door stations speak, with audioop (C, ``audioop-lts``).

Home Assistant installs ``audioop-lts``, which brings back the audioop of the standard library;
its lin2ulaw and lin2alaw are the encoders of ITU-T G.191, as the integration's browser
microphone has them.
"""

from __future__ import annotations

import math
import struct
from typing import Final

from aiohikvision._extras import require

require("rtp")

import audioop  # noqa: E402  # after the check of the extra that installs it

RATE: Final = 8000
FRAME_SAMPLES: Final = 160
"""20 ms, the frames the browser sends and AudioSender takes."""
PCMU: Final = 0
PCMA: Final = 8
SAMPLE_BYTES: Final = 2
"""16-bit PCM."""
SILENCE: Final = {PCMU: 0xFF, PCMA: 0xD5}
"""The code of digital silence in each law."""


def encode(pcm: bytes, payload_type: int = PCMU) -> bytes:
    """Encode 16-bit little-endian mono PCM in G.711 (PCMU 0, PCMA 8); an odd last byte is left out."""
    whole = pcm[: len(pcm) // SAMPLE_BYTES * SAMPLE_BYTES]
    return (
        audioop.lin2ulaw(whole, SAMPLE_BYTES)
        if payload_type == PCMU
        else audioop.lin2alaw(whole, SAMPLE_BYTES)
    )


def decode(codes: bytes, payload_type: int = PCMU) -> bytes:
    """Decode G.711 to 16-bit little-endian mono PCM."""
    return (
        audioop.ulaw2lin(codes, SAMPLE_BYTES)
        if payload_type == PCMU
        else audioop.alaw2lin(codes, SAMPLE_BYTES)
    )


def tone(frequency: float, seconds: float, amplitude: int = 6000) -> bytes:
    """Build a sine tone as 16-bit little-endian mono PCM at 8 kHz."""
    count = round(seconds * RATE)
    return struct.pack(
        f"<{count}h", *(round(amplitude * math.sin(2 * math.pi * frequency * n / RATE)) for n in range(count))
    )


def frames(codes: bytes, payload_type: int = PCMU) -> list[bytes]:
    """Cut G.711 into 20 ms frames, the last one padded with the law's silence."""
    silence = bytes([SILENCE[payload_type]])
    chunks = [codes[i : i + FRAME_SAMPLES] for i in range(0, len(codes), FRAME_SAMPLES)]
    if chunks and len(chunks[-1]) < FRAME_SAMPLES:
        chunks[-1] += silence * (FRAME_SAMPLES - len(chunks[-1]))
    return chunks
