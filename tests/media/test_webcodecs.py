"""What WebCodecs decoders take: the codec string, the avcC record, and the time of the chunks."""

from __future__ import annotations

import pytest

from aiohikvision import DecoderConfig
from aiohikvision.media.webcodecs import RtpClock
from tests.fakes.rtsp import PPS, SPS


def test_the_configuration_of_a_stream() -> None:
    """``avc1.`` and the profile, constraints and level in hex; avcC with one SPS and one PPS."""
    config = DecoderConfig.of(SPS, PPS)
    assert config.codec == "avc1.4d401f"
    assert config.description == (
        bytes([1, 0x4D, 0x40, 0x1F, 0xFF, 0xE1])
        + len(SPS).to_bytes(2)
        + SPS
        + bytes([1])
        + len(PPS).to_bytes(2)
        + PPS
    )


def test_an_sps_too_short() -> None:
    """An SPS without its profile and level is no SPS."""
    with pytest.raises(ValueError, match="SPS"):
        DecoderConfig.of(b"\x67\x4d", PPS)


def test_the_clock_counts_from_the_first_timestamp() -> None:
    """Microseconds from the first timestamp: 90 kHz video, across the wrap, and a step back."""
    clock = RtpClock(90000)
    assert clock.micros(0xFFFF_FF00) == 0
    assert clock.micros(0xFFFF_FF00 + 3000 - (1 << 32)) == 33_333  # wrapped
    assert clock.micros(0xFFFF_FF00 + 1500 - (1 << 32)) == 16_666  # a step back, not a wrap
    audio = RtpClock(8000)
    audio.micros(5)
    assert audio.micros(165) == 20_000
