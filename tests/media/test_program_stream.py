"""The program stream of a downloaded recording: its header, codec, scrambling and first time."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from aiohikvision.media.program_stream import (
    MediaHead,
    file_header,
    first_pts,
    for_ffmpeg,
    inspect_head,
    strip_header,
)
from aiohikvision.parsers.media import starting_at

HEADER = b"IMKH" + bytes(36)
PACK = b"\x00\x00\x01\xba" + bytes(10)


def pes(nal: bytes, *, scrambled: bool = False, pts: int | None = None) -> bytes:
    """Return a video PES packet (MPEG-2 header) carrying one NAL unit after a start code."""
    flags = 0x80 | (0x10 if scrambled else 0)
    if pts is None:
        return b"\x00\x00\x01\xe0\x00\x00" + bytes([flags, 0x00, 0x00]) + b"\x00\x00\x01" + nal
    stamp = bytes(
        [
            0x21 | ((pts >> 29) & 0x0E),
            (pts >> 22) & 0xFF,
            ((pts >> 14) & 0xFE) | 1,
            (pts >> 7) & 0xFF,
            ((pts << 1) & 0xFE) | 1,
        ]
    )
    return b"\x00\x00\x01\xe0\x00\x00" + bytes([flags, 0x80, len(stamp)]) + stamp + b"\x00\x00\x01" + nal


def test_what_the_head_says() -> None:
    """The file header, the codec of the first video packets, and whether they are scrambled."""
    assert inspect_head(HEADER + PACK + pes(b"\x67\x42")) == MediaHead(
        header=True, codec="h264", scrambled=False
    )
    assert inspect_head(PACK + pes(b"\x40\x01", scrambled=True)) == MediaHead(
        header=False, codec="hevc", scrambled=True
    )
    # An SEI is neither codec's parameter sets; an MPEG-1 packet and one without a NAL tell nothing
    assert inspect_head(PACK + pes(b"\x06\x05")) == MediaHead(header=False, codec=None, scrambled=False)
    mpeg1 = b"\x00\x00\x01\xe0\x00\x00\x0f" + bytes(10)
    no_nal = b"\x00\x00\x01\xe0\x00\x00\x80\x00\x00" + bytes(10)
    assert inspect_head(PACK + mpeg1 + no_nal) == MediaHead(header=False, codec=None, scrambled=False)


def test_the_first_time_stamp() -> None:
    """The 90 kHz time stamp of the first video packet that has one."""
    assert first_pts(PACK + pes(b"\x41") + pes(b"\x41", pts=123_456_789)) == 123_456_789
    assert first_pts(PACK + pes(b"\x41")) is None


def test_ffmpeg_reads_from_the_file_header() -> None:
    """The bytes before the header go; the header stays first, then the packs."""
    by_time = bytes(24) + HEADER + PACK
    assert strip_header(by_time) == PACK
    assert file_header(by_time) == HEADER
    assert for_ffmpeg(by_time) == HEADER + PACK
    assert strip_header(PACK) == PACK
    assert file_header(PACK) == b""


def test_playback_from_a_moment() -> None:
    """The start of a playback address moves to the moment, on the device's clock."""
    uri = "rtsp://192.0.2.10/Streaming/tracks/101/?starttime=20260101T000000Z&endtime=20260101T010000Z"
    moment = datetime(2026, 1, 1, 0, 30, tzinfo=UTC)
    assert starting_at(uri, moment, timedelta(hours=1)) == uri.replace("20260101T000000Z", "20260101T013000Z")
    assert starting_at("rtsp://192.0.2.10/Streaming/tracks/101/", moment, timedelta(0)) is None
