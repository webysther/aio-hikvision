"""Synthetic video and sound for the tests, encoded with PyAV: no camera, no recording.

The pictures are flat colours that change each frame, encoded as a camera would send them
(H.264 or H.265 in Annex B, a key picture every ``gop`` pictures, the parameter sets before
each key picture), or written to a small file with sound for the codecs RTSP is not needed for.
"""

from __future__ import annotations

import functools
import re
from fractions import Fraction
from typing import TYPE_CHECKING

import av
from av.video.codeccontext import VideoCodecContext

if TYPE_CHECKING:
    from pathlib import Path

WIDTH, HEIGHT, RATE = 64, 48, 30
_START_CODE = re.compile(b"\x00\x00\x01")


def _picture(index: int) -> av.VideoFrame:
    frame = av.VideoFrame(WIDTH, HEIGHT, "yuv420p")
    for plane, value in zip(frame.planes, (index * 7 % 256, 128, 128), strict=True):
        plane.update(bytes([value]) * plane.buffer_size)
    frame.pts = index
    frame.time_base = Fraction(1, RATE)
    return frame


def nal_units(data: bytes) -> list[bytes]:
    """Return the NAL units of an Annex B stream, without their start codes."""
    return [unit.rstrip(b"\x00") for unit in _START_CODE.split(data) if unit.strip(b"\x00")]


@functools.cache
def encoded(
    codec: str = "libx264", count: int = 40, gop: int = 10
) -> tuple[tuple[bool, tuple[bytes, ...]], ...]:
    """Return ``count`` pictures encoded: whether each is a key picture, and its NAL units."""
    context = av.CodecContext.create(codec, "w")
    assert isinstance(context, VideoCodecContext)
    context.width, context.height, context.pix_fmt = WIDTH, HEIGHT, "yuv420p"
    context.time_base = Fraction(1, RATE)
    context.framerate = Fraction(RATE)
    context.gop_size = gop
    if codec == "libx264":
        context.options = {
            "tune": "zerolatency",
            "preset": "ultrafast",
            "x264-params": f"keyint={gop}:min-keyint={gop}:scenecut=0:repeat-headers=1",
        }
    else:
        context.options = {
            "preset": "ultrafast",
            "x265-params": f"keyint={gop}:min-keyint={gop}:scenecut=0:repeat-headers=1:log-level=none",
        }
    packets = [packet for index in range(count) for packet in context.encode(_picture(index))]
    packets += context.encode(None)
    return tuple((packet.is_keyframe, tuple(nal_units(bytes(packet)))) for packet in packets[:count])


def write_file(path: Path, video: str, audio: str | None = None, *, count: int = 12) -> Path:
    """Write ``count`` pictures (and as much sound) of ``video`` and ``audio`` to a NUT file."""
    with av.open(str(path), "w", format="nut") as container:
        picture = container.add_stream(video, rate=RATE)
        assert isinstance(picture, av.VideoStream)
        # On the codec's context: PyAV 19.1 deprecates these on the stream
        picture.codec_context.width, picture.codec_context.height, picture.codec_context.pix_fmt = (
            WIDTH,
            HEIGHT,
            "yuvj420p" if video == "mjpeg" else "yuv420p",
        )
        sound: av.AudioStream | None = None
        if audio is not None:
            added = container.add_stream(audio, rate=48000 if audio == "libopus" else 8000, layout="mono")
            assert isinstance(added, av.AudioStream)
            sound = added
            if audio == "g726":
                sound.codec_context.bit_rate = 32000
        for index in range(count):
            container.mux(picture.encode(_picture(index)))
            if sound is not None:
                frame = av.AudioFrame(
                    format="s16", layout="mono", samples=sound.codec_context.frame_size or 160
                )
                frame.planes[0].update(bytes(frame.planes[0].buffer_size))
                frame.sample_rate = sound.codec_context.sample_rate
                frame.pts = None
                container.mux(sound.encode(frame))
        container.mux(picture.encode(None))
        if sound is not None:
            container.mux(sound.encode(None))
    return path
