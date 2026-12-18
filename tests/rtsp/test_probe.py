"""What the RTSP report says of a stream, from its packets: no device, no FFmpeg."""

from __future__ import annotations

from typing import TYPE_CHECKING

from aiohikvision.media.webcodecs import AudioConfig
from aiohikvision.probe import read_stream, summarize
from aiohikvision.rtsp.source import Opened, Packet, RtspError

if TYPE_CHECKING:
    import threading
    from collections.abc import Callable

    import pytest

OPENED = Opened("h264", b"\x00\x00\x00\x01\x67", AudioConfig("ulaw", 8000, 1))
"""A door station's stream: H.264 and G.711 µ-law."""


def _picture(index: int, *, every: int = 50) -> Packet:
    """Return the ``index``-th picture of a 25 frames a second stream, a key picture every ``every``."""
    return Packet(video=True, keyframe=index % every == 0, time_us=index * 40_000, data=bytes(1000 + index))


def _sound(index: int) -> Packet:
    """Return the ``index``-th 40 ms G.711 packet."""
    return Packet(video=False, keyframe=True, time_us=index * 40_000, data=bytes(320))


def test_a_stream_is_summed_up() -> None:
    """Four seconds of a door station's stream: its rate, its key pictures, its 40 ms sound packets."""
    came: list[tuple[float, Opened | Packet]] = [(0.2, OPENED)]
    came += [(0.5 + index * 0.04, _picture(index)) for index in range(101)]
    came += [(0.5 + index * 0.04, _sound(index)) for index in range(10)]
    summary = summarize(came)
    assert summary["outcome"] == "answered"
    assert summary["video_codec"] == "h264"
    assert summary["audio"] == {"codec": "ulaw", "sample_rate": 8000, "channels": 1}
    assert summary["seconds_to_first_picture"] == 0.5
    assert summary["seconds_to_first_key_picture"] == 0.5
    assert summary["key_pictures"] == 3
    assert summary["frames_per_second"] == 25.0
    assert summary["pictures_between_key_pictures"] == 50
    assert summary["picture_bytes"] == {"min": 1000, "median": 1050, "max": 1100}
    assert summary["sound_packets"] == 10
    assert summary["sound_packet_ms"] == 40.0
    assert summary["sound_packet_bytes"] == {"min": 320, "median": 320, "max": 320}


def test_a_stream_that_says_little() -> None:
    """No answer, no sound, a single picture: what cannot be measured is None."""
    assert summarize([]) == {"outcome": "no answer"}
    silent = summarize([(0.1, Opened("hevc", b"", None)), (0.3, _picture(1))])
    assert silent["audio"] is None
    assert silent["seconds_to_first_key_picture"] is None
    assert silent["frames_per_second"] is None
    assert silent["pictures_between_key_pictures"] is None
    assert silent["sound_packet_ms"] is None
    assert silent["sound_packet_bytes"] is None
    assert summarize([(0.1, OPENED)])["seconds_to_first_picture"] is None


async def test_a_stream_is_read_for_its_seconds(monkeypatch: pytest.MonkeyPatch) -> None:
    """The stream is read until its seconds are over, then let go."""

    def read(_: str, deliver: Callable[[Opened | Packet], None], stop: threading.Event) -> None:
        deliver(OPENED)
        index = 0
        while not stop.is_set():
            deliver(_picture(index))
            index += 1
            stop.wait(0.005)

    monkeypatch.setattr("aiohikvision.rtsp.source.read", read)
    summary = await read_stream("rtsp://192.0.2.1/Streaming/channels/101", seconds=0.05)
    assert summary["outcome"] == "answered"
    assert summary["pictures"] > 1


async def test_a_stream_that_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    """A stream that cannot be read says why."""

    def read(*_: object) -> None:
        message = "Connection refused"
        raise RtspError(message)

    monkeypatch.setattr("aiohikvision.rtsp.source.read", read)
    assert await read_stream("rtsp://192.0.2.1/x") == {
        "outcome": "failed",
        "error": "RtspError: Connection refused",
    }
