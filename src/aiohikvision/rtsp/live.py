"""Live video for many viewers, from one RTSP session per stream: what a browser decodes.

A device serves few RTSP sessions at a time (a door station, about five), and each costs it
CPU. So a :class:`LiveHub` opens one session per stream and hands its pictures to every
:class:`LiveView` of that stream:

- **Starting at once:** a new viewer gets the pictures from the last key picture on (its group
  of pictures), so it shows the stream now instead of waiting for the next key picture.
- **A slow viewer:** one that falls behind by ``max_lag`` pictures loses what it holds and
  starts again at the next key picture; the others do not wait for it.
- **Closing:** a session without viewers ends (TEARDOWN) after ``idle`` seconds, so a viewer
  that comes back at once finds it open.

What a viewer reads is what a browser's WebCodecs decoders take: a :class:`DecoderConfig`
before the first picture and whenever the parameter sets change, then :class:`VideoChunk`
pictures, and :class:`AudioChunk` G.711 sound when asked for. The video is H.264: a stream in
another codec (H.265) raises :class:`UnsupportedCodec`, and its player falls back to another.
"""

from __future__ import annotations

import asyncio
import logging
from collections import deque
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final, Self

from aiohikvision.errors import HikvisionError, SessionsExhausted
from aiohikvision.media.h264 import MAX_UNIT_BYTES, PPS, SPS, AccessUnit, H264Depacketizer, nal_type
from aiohikvision.media.webcodecs import (
    G711_CODECS,
    G711_RATE,
    AudioChunk,
    DecoderConfig,
    RtpClock,
    VideoChunk,
)
from aiohikvision.rtp.packets import RtpPacket
from aiohikvision.rtsp.client import TIMEOUT, RtspClient, without_account

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Collection
    from types import TracebackType

    from aiohikvision.media.sdp import MediaDescription

_LOGGER = logging.getLogger(__name__)

type LiveItem = DecoderConfig | VideoChunk | AudioChunk
"""What a viewer reads: a decoder's configuration, a picture, or sound."""

IDLE_SECONDS: Final = 10.0
"""How long a session without viewers stays open, for a viewer that comes back."""
MAX_LAG_PICTURES: Final = 60
"""Pictures a viewer may hold unread before it starts again at a key picture (2 s at 30 fps)."""
VIDEO_CLOCK: Final = 90000
"""The RTP clock of video (RFC 6184)."""
VIDEO_CHANNEL: Final = 0
AUDIO_CHANNEL: Final = 2


class UnsupportedCodec(HikvisionError):  # noqa: N818  # named for what the stream is
    """The stream's video is not H.264 (an H.265 stream): play it with another player."""

    translation_key = "unsupported_codec"

    def __init__(self, encoding: str) -> None:
        """Say what the stream sends instead."""
        super().__init__(f"the stream's video is {encoding or 'unknown'}, not H.264")
        self.encoding = encoding


class Admission(StrEnum):
    """What a new viewer gets: a session already open, a new one, or none."""

    SHARE = "share"
    OPEN = "open"
    REFUSE = "refuse"


@dataclass(frozen=True, slots=True)
class SessionBudget:
    """How many sessions may be open at once; None leaves it to the device to refuse."""

    limit: int | None = None

    def admit(self, open_streams: Collection[str], stream: str) -> Admission:
        """Return what a viewer of ``stream`` gets, with ``open_streams`` already open."""
        if stream in open_streams:
            return Admission.SHARE
        if self.limit is not None and len(open_streams) >= self.limit:
            return Admission.REFUSE
        return Admission.OPEN


class LiveView:
    """A viewer of a stream: use it in ``async with``, and read it with ``async for``.

    Reading ends when the hub closes, and raises what ended the stream (the device refused,
    the connection closed: :class:`~aiohikvision.rtsp.client.RtspError`, :class:`SessionsExhausted`).
    """

    def __init__(
        self, hub: LiveHub, url: str | Callable[[], Awaitable[str]], *, audio: bool, max_lag: int
    ) -> None:
        """Watch the stream at ``url`` (or the address a coroutine gives, read on entering)."""
        self.audio = audio
        """Whether the viewer reads the stream's sound too."""
        self.max_lag = max_lag
        self.skipped = 0
        """Times the viewer fell behind and started again at a key picture."""
        self.stream: str | None = None
        """The address of the stream, without the account, once entered."""
        self._hub = hub
        self._url = url
        self._items: deque[LiveItem] = deque()
        self._pictures = 0
        self._arrived = asyncio.Event()
        self._waiting_key = True
        self._config: DecoderConfig | None = None
        self._ended = False
        self._error: BaseException | None = None

    async def __aenter__(self) -> Self:
        """Join the session of the stream, opening it if no other viewer has."""
        url = self._url if isinstance(self._url, str) else await self._url()
        self.stream = without_account(url)
        self._hub.join(self, url)
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Leave the session; it ends once no viewer is left for a while."""
        self._hub.leave(self)

    def __aiter__(self) -> Self:
        """Read what the stream sends."""
        return self

    async def __anext__(self) -> LiveItem:
        """Return the next item, waiting for one."""
        while not self._items:
            if self._ended:
                if self._error is not None:
                    raise self._error
                raise StopAsyncIteration
            self._arrived.clear()
            await self._arrived.wait()
        item = self._items.popleft()
        if isinstance(item, VideoChunk):
            self._pictures -= 1
        return item

    def start(self, pictures: list[VideoChunk], config: DecoderConfig | None) -> None:
        """Take the pictures from the last key picture on, to show the stream at once."""
        if pictures and config is not None:
            self._items.append(config)
            self._config = config
            self._items.extend(pictures)
            self._pictures += len(pictures)
            self._waiting_key = False
            self._arrived.set()

    def picture(self, chunk: VideoChunk, config: DecoderConfig) -> None:
        """Take a picture of the stream, with the configuration it is decoded with."""
        if self._waiting_key:
            if not chunk.keyframe:
                return
            self._waiting_key = False
        if config != self._config:
            self._items.append(config)
            self._config = config
        self._items.append(chunk)
        self._pictures += 1
        if self._pictures > self.max_lag:
            # Behind: what it holds is dropped, and it starts again at the next key picture
            self._items.clear()
            self._pictures = 0
            self._waiting_key = True
            self._config = None
            self.skipped += 1
            return
        self._arrived.set()

    def sound(self, chunk: AudioChunk) -> None:
        """Take sound of the stream, if the viewer reads it and shows pictures already."""
        if self.audio and not self._waiting_key:
            self._items.append(chunk)
            self._arrived.set()

    def end(self, error: BaseException | None) -> None:
        """End the reading, with what ended the stream (None when the hub closed it)."""
        self._ended = True
        self._error = error
        self._arrived.set()


class _Session:
    """One RTSP session of a stream, and its viewers."""

    def __init__(self, url: str, stream: str, *, timeout: float, max_gop_bytes: int) -> None:
        """Open the session at once: its task plays it."""
        self.url = url
        self.timeout = timeout
        self.max_gop_bytes = max_gop_bytes
        self.viewers: set[LiveView] = set()
        self.config: DecoderConfig | None = None
        self.gop: list[VideoChunk] = []
        self.closing: asyncio.TimerHandle | None = None
        self._gop_bytes = 0
        self._video_clock = RtpClock(VIDEO_CLOCK)
        self._audio_clock = RtpClock(G711_RATE)
        self.task = asyncio.get_running_loop().create_task(self.run(), name=f"aiohikvision live {stream}")

    async def run(self) -> None:
        """Play the stream, handing what comes to the viewers, until cancelled or it fails."""
        client = RtspClient(self.url, timeout=self.timeout)
        try:
            await client.connect()
            description = await client.describe()
            video = description.first("video", ("H264",))
            if video is None:
                other = next((m.encoding for m in description.media if m.kind == "video"), "")
                raise UnsupportedCodec(other)
            self._seed(video)
            tracks = {await client.setup(video, VIDEO_CHANNEL): video}
            audio = description.first("audio", ("PCMU", "PCMA"))
            if audio is not None:
                tracks[await client.setup(audio, AUDIO_CHANNEL)] = audio
            await client.play(description.control)
            _LOGGER.debug("Playing %s", client.url)
            depacketizer = H264Depacketizer()
            async for frame in client.frames():
                track = tracks.get(frame.channel)
                packet = RtpPacket.parse(frame.data)
                if track is None or packet is None or packet.payload_type != track.payload_type:
                    continue  # RTCP, or what is not the track's media
                if track is video:
                    self._unit(depacketizer.push(packet))
                else:
                    self._sound(packet)
        finally:
            await client.close()

    def _unit(self, unit: AccessUnit | None) -> None:
        if unit is None:
            return
        sps, pps = unit.parameter_sets()
        if sps is not None and pps is not None:
            self.config = DecoderConfig.of(sps, pps)
        self._picture(VideoChunk(self._video_clock.micros(unit.timestamp), unit.keyframe, unit.avcc()))

    def _sound(self, packet: RtpPacket) -> None:
        chunk = AudioChunk(
            self._audio_clock.micros(packet.timestamp), G711_CODECS[packet.payload_type], packet.payload
        )
        for viewer in self.viewers:
            viewer.sound(chunk)

    def _seed(self, video: MediaDescription) -> None:
        """Configure the decoders from the description, for streams that send no parameter sets."""
        sets = {nal_type(nal): nal for nal in video.parameter_sets()}
        if SPS in sets and PPS in sets:
            self.config = DecoderConfig.of(sets[SPS], sets[PPS])

    def _picture(self, chunk: VideoChunk) -> None:
        if self.config is None:
            return  # nothing can decode it yet
        if chunk.keyframe:
            self.gop, self._gop_bytes = [chunk], len(chunk.data)
        elif self.gop:
            self.gop.append(chunk)
            self._gop_bytes += len(chunk.data)
            if self._gop_bytes > self.max_gop_bytes:
                # Too much to replay: new viewers wait for the next key picture
                self.gop, self._gop_bytes = [], 0
        for viewer in self.viewers:
            viewer.picture(chunk, self.config)


class LiveHub:
    """The live streams of one or more devices, one RTSP session per stream, shared by viewers.

    ``budget`` caps the sessions open at once; past it a new stream raises
    :class:`SessionsExhausted` (the device refusing one raises it too).
    """

    def __init__(
        self,
        *,
        budget: SessionBudget | None = None,
        idle: float = IDLE_SECONDS,
        timeout: float = TIMEOUT,
        max_lag: int = MAX_LAG_PICTURES,
        max_gop_bytes: int = MAX_UNIT_BYTES,
    ) -> None:
        """Serve viewers; sessions open as they come."""
        self.budget = budget or SessionBudget()
        self.idle = idle
        self.timeout = timeout
        self.max_lag = max_lag
        self.max_gop_bytes = max_gop_bytes
        self._sessions: dict[str, _Session] = {}

    @property
    def streams(self) -> tuple[str, ...]:
        """Return the streams with a session open, without their account."""
        return tuple(self._sessions)

    def view(self, url: str | Callable[[], Awaitable[str]], *, audio: bool = False) -> LiveView:
        """Return a viewer of the stream at ``url``: enter it, then read it.

        ``url`` may be a coroutine function giving the address (``Streaming.rtsp_url``), read
        when the viewer enters. ``audio`` adds the stream's G.711 sound.
        """
        return LiveView(self, url, audio=audio, max_lag=self.max_lag)

    def join(self, viewer: LiveView, url: str) -> None:
        """Add a viewer to the session of its stream, opening one if needed."""
        stream = without_account(url)
        session = self._sessions.get(stream)
        if self.budget.admit(self._sessions.keys(), stream) is Admission.REFUSE:
            msg = f"{len(self._sessions)} streams are open already, the most allowed"
            raise SessionsExhausted(msg)
        if session is None:
            session = _Session(url, stream, timeout=self.timeout, max_gop_bytes=self.max_gop_bytes)
            self._sessions[stream] = session
            session.task.add_done_callback(lambda task: self._ended(stream, session, task))
        if session.closing is not None:
            session.closing.cancel()
            session.closing = None
        session.viewers.add(viewer)
        viewer.start(session.gop, session.config)

    def leave(self, viewer: LiveView) -> None:
        """Take a viewer out; its session ends after ``idle`` seconds without viewers."""
        stream = viewer.stream or ""
        session = self._sessions.get(stream)
        if session is None or viewer not in session.viewers:
            return
        session.viewers.discard(viewer)
        if not session.viewers:
            session.closing = asyncio.get_running_loop().call_later(self.idle, self._stop, session)

    async def close(self) -> None:
        """End every session; their viewers stop reading."""
        sessions = list(self._sessions.values())
        for session in sessions:
            self._stop(session)
        await asyncio.gather(*(session.task for session in sessions), return_exceptions=True)

    def _stop(self, session: _Session) -> None:
        if session.closing is not None:
            session.closing.cancel()
            session.closing = None
        session.task.cancel()

    def _ended(self, stream: str, session: _Session, task: asyncio.Task[None]) -> None:
        # It plays until cancelled (by the hub) or until it fails: never ends otherwise
        del self._sessions[stream]
        error = None if task.cancelled() else task.exception()
        _LOGGER.debug("The stream %s ended: %s", stream, error or "closed")
        for viewer in session.viewers:
            viewer.end(error)
        session.viewers.clear()
        if session.closing is not None:
            session.closing.cancel()
            session.closing = None
