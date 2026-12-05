"""What WebCodecs decoders take: the codec strings, read from the parameter sets."""

from __future__ import annotations

import pytest

from aiohikvision.media.webcodecs import (
    JPEG,
    h264_codec,
    has_parameter_sets,
    hevc_codec,
    nal_units,
    video_codec,
)
from tests.fakes.rtsp import PPS, SPS


def test_h264_codec() -> None:
    """``avc1.`` and the profile, its constraints and the level of the SPS, in hex."""
    assert h264_codec(bytes.fromhex("674d401f")) == "avc1.4d401f"


def test_hevc_codec() -> None:
    """``hev1.``, the profile, its flags reversed, tier and level, the constraints (ISO/IEC 14496-15 E.3)."""
    main = bytes.fromhex("42010101600000009000000000005d")
    assert hevc_codec(main) == "hev1.1.6.L93.90"
    # Emulation prevention bytes are not part of the fields
    escaped = bytes.fromhex("420101016000000300900000030000005d")
    assert hevc_codec(escaped) == "hev1.1.6.L93.90"
    # A profile space and the high tier, no constraint
    assert hevc_codec(bytes.fromhex("420101624000000000000000000099")) == "hev1.A2.2.H153"


def test_the_codec_of_a_key_picture() -> None:
    """From its SPS in Annex B; JPEG for MJPEG; None without an SPS."""
    annexb = b"\x00\x00\x00\x01" + SPS + b"\x00\x00\x01" + PPS
    assert nal_units(annexb) == [SPS, PPS]
    assert video_codec("h264", annexb) == h264_codec(SPS)
    assert has_parameter_sets("h264", annexb)
    assert video_codec("h264", b"\x00\x00\x01" + PPS) is None
    assert not has_parameter_sets("hevc", annexb)
    assert video_codec("mjpeg", b"\xff\xd8") == JPEG


def test_every_parameter_set_of_the_codec() -> None:
    """A key picture carries its parameter sets only with all of them: SPS and PPS; and VPS for H.265."""
    start = b"\x00\x00\x00\x01"
    assert not has_parameter_sets("h264", start + SPS)  # no PPS
    assert not has_parameter_sets("h264", start + PPS)  # no SPS
    assert has_parameter_sets("h264", start + SPS + start + PPS + start + b"\x65\x88")
    vps, pps = bytes.fromhex("40010c01"), bytes.fromhex("4401c172")
    sps = bytes.fromhex("42010101600000009000000000005d")
    idr = bytes.fromhex("2601af")
    assert has_parameter_sets("hevc", start + vps + start + sps + start + pps + start + idr)
    assert not has_parameter_sets("hevc", start + sps + start + pps + start + idr)  # no VPS
    assert not has_parameter_sets("hevc", start + vps + start + sps + start + idr)  # no PPS
    assert not has_parameter_sets("hevc", start + vps + start + pps + start + idr)  # no SPS
    assert not has_parameter_sets("mjpeg", b"\xff\xd8")


def test_an_sps_cut_short() -> None:
    """An H.265 SPS long enough only with its emulation prevention bytes is no SPS, not an IndexError."""
    short = bytes.fromhex("420101016000000300000300000300")  # 15 bytes, 12 without the 03s
    assert len(short) == 15
    assert video_codec("hevc", b"\x00\x00\x01" + short) is None
    with pytest.raises(ValueError, match=r"H\.265 SPS of 12 bytes"):
        hevc_codec(short)
    assert video_codec("h264", b"\x00\x00\x01" + SPS[:3]) is None
