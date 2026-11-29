"""G.711 with audioop: the same codes as the reference encoders, and back."""

from __future__ import annotations

import hashlib
import struct

import pytest

from aiohikvision.media.g711 import PCMA, PCMU, decode, encode, frames, tone

EVERY_SAMPLE = struct.pack("<65536h", *range(-32768, 32768))


def test_every_sample_as_the_reference() -> None:
    """The codes of every 16-bit sample: the hashes the card's tests pin too."""
    assert hashlib.sha256(encode(EVERY_SAMPLE, PCMU)).hexdigest() == (
        "81d633c9e6972a18c74a58720b96cb8ca0bdd096d4060b646dd708c3b846019a"
    )
    assert hashlib.sha256(encode(EVERY_SAMPLE, PCMA)).hexdigest() == (
        "38488f6fd710f4686360edc4d38639f96c491595ef93f8eb8d62d5e07ca6ce7b"
    )


def test_encode() -> None:
    """PCM in, one code per sample out; zero is each law's silence; an odd last byte is left out."""
    pcm = struct.pack("<3h", 0, 32767, -32768) + b"\x01"
    assert encode(pcm) == bytes([0xFF, 0x80, 0x00])
    assert encode(pcm, PCMA) == bytes([0xD5, 0xAA, 0x2A])


@pytest.mark.parametrize("payload_type", [PCMU, PCMA])
def test_decode(payload_type: int) -> None:
    """Back to PCM: each code to its sample, close to what was encoded."""
    pcm = struct.pack("<3h", 0, 1000, -1000)
    samples = struct.unpack("<3h", decode(encode(pcm, payload_type), payload_type))
    assert [abs(back - sample) <= 32 for back, sample in zip(samples, (0, 1000, -1000), strict=True)] == [
        True
    ] * 3


def test_tone() -> None:
    """A second of tone is 8000 samples, within the amplitude."""
    pcm = tone(1000, 1.0, 6000)
    samples = struct.unpack(f"<{len(pcm) // 2}h", pcm)
    assert len(samples) == 8000
    assert max(samples) <= 6000
    assert min(samples) >= -6000


@pytest.mark.parametrize(("payload_type", "silence"), [(PCMU, 0xFF), (PCMA, 0xD5)])
def test_frames(payload_type: int, silence: int) -> None:
    """20 ms frames, the last one padded with the law's silence."""
    chunks = frames(bytes(330), payload_type)
    assert [len(c) for c in chunks] == [160, 160, 160]
    assert chunks[2] == bytes(10) + bytes([silence]) * 150
    assert frames(b"") == []
