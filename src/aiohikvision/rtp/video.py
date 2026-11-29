"""Receive H.264 RTP packets and hand on complete pictures for WebCodecs."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from aiortc.codecs.h264 import H264PayloadDescriptor
from aiortc.jitterbuffer import JitterBuffer, JitterFrame
from aiortc.rtp import RtpPacket as AiortcRtpPacket

from aiohikvision.media.webcodecs import DecoderConfig, VideoChunk, nal_units, video_codec

if TYPE_CHECKING:
    from collections.abc import Callable

VIDEO_CLOCK_RATE: Final = 90_000
VIDEO_JITTER_CAPACITY: Final = 256
H264_IDR: Final = 5
H264_VCL_TYPES: Final = frozenset({1, 2, 3, 4, H264_IDR})
H264_SPS: Final = 7
H264_PPS: Final = 8
START_CODE: Final = b"\x00\x00\x00\x01"

VideoItem = DecoderConfig | VideoChunk


class VideoFrameAssembler:
    """Turn complete Annex B H.264 access units into WebCodecs items."""

    def __init__(self) -> None:
        """Start without a decoder configuration or parameter sets."""
        self._first_timestamp: int | None = None
        self._parameter_sets: dict[int, bytes] = {}
        self._config: DecoderConfig | None = None
        self._started = False

    def reset(self) -> None:
        """Forget the state of a prior RTP source."""
        self._first_timestamp = None
        self._parameter_sets.clear()
        self._config = None
        self._started = False

    def push(self, frame: JitterFrame) -> list[VideoItem]:
        """Return a decoder config when available, followed by a complete picture."""
        units = nal_units(frame.data)
        if not units:
            return []
        present = self._remember_parameter_sets(units)
        config_changed = self._update_config(frame.data)
        keyframe = any(unit[0] & 0x1F == H264_IDR for unit in units)
        picture = any(unit[0] & 0x1F in H264_VCL_TYPES for unit in units)
        if self._config is None:
            return []
        items: list[VideoItem] = []
        if config_changed:
            items.append(self._config)
        if not picture or (not self._started and not keyframe):
            return items
        if keyframe:
            self._started = True

        data = self._picture_data(frame.data, present) if keyframe else frame.data
        first = self._first_timestamp
        if first is None:
            first = self._first_timestamp = frame.timestamp
        timestamp = ((frame.timestamp - first) & 0xFFFFFFFF) * 1_000_000 // VIDEO_CLOCK_RATE
        items.append(VideoChunk(timestamp, keyframe, data))
        return items

    def _remember_parameter_sets(self, units: list[bytes]) -> set[int]:
        """Cache SPS/PPS from this access unit and say which ones it carries."""
        present: set[int] = set()
        for unit in units:
            kind = unit[0] & 0x1F
            if kind in (H264_SPS, H264_PPS):
                self._parameter_sets[kind] = START_CODE + unit
                present.add(kind)
        return present

    def _update_config(self, data: bytes) -> bool:
        """Update the WebCodecs codec when an access unit carries a new SPS."""
        codec = video_codec("h264", data)
        if codec is None:
            return False
        config = DecoderConfig(codec)
        changed = config != self._config
        self._config = config
        if changed:
            self._started = False
        return changed

    def _picture_data(self, data: bytes, present: set[int]) -> bytes:
        """Prefix cached parameter sets that a WebCodecs decoder needs at a keyframe."""
        prefix = b"".join(
            self._parameter_sets[kind]
            for kind in (H264_SPS, H264_PPS)
            if kind not in present and kind in self._parameter_sets
        )
        return prefix + data


class H264RtpReceiver:
    """Reorder H.264 RTP and hand complete access units to a listener."""

    def __init__(
        self,
        payload_type: int,
        on_item: Callable[[VideoItem], None],
        on_keyframe: Callable[[], None],
        *,
        capacity: int = VIDEO_JITTER_CAPACITY,
    ) -> None:
        """Receive one H.264 payload type; ``on_keyframe`` sends RTCP feedback to the peer."""
        self.payload_type = payload_type
        self._on_item = on_item
        self._on_keyframe = on_keyframe
        self._jitter = JitterBuffer(capacity=capacity, prefetch=1, is_video=True)
        self._assembler = VideoFrameAssembler()
        self._ssrc: int | None = None

    @property
    def ssrc(self) -> int | None:
        """The current RTP source, once its first packet arrives."""
        return self._ssrc

    def received(self, data: bytes) -> None:
        """Parse and reorder an RTP datagram, ignoring packets of another format."""
        try:
            packet = AiortcRtpPacket.parse(data)
        except ValueError:
            return
        if packet.payload_type != self.payload_type:
            return
        if packet.ssrc != self._ssrc:
            self._ssrc = packet.ssrc
            self._jitter = JitterBuffer(capacity=self._jitter.capacity, prefetch=1, is_video=True)
            self._assembler.reset()

        try:
            _, packet._data = H264PayloadDescriptor.parse(packet.payload)  # noqa: SLF001  # consumed by aiortc's pinned jitter buffer
        except ValueError:
            return
        request_keyframe, frames = self._jitter.add(packet)
        if request_keyframe:
            self._on_keyframe()
        for frame in frames:
            for item in self._assembler.push(frame):
                self._on_item(item)

    def request_keyframe(self) -> None:
        """Ask the peer for an IDR picture when its SSRC is known."""
        if self._ssrc is not None:
            self._on_keyframe()
