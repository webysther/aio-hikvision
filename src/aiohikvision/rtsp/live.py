"""Live video for many viewers, from one RTSP session per stream: what a browser decodes.

A device serves few RTSP sessions at a time, and each costs it CPU. So a :class:`LiveHub`
opens one session per stream (read with PyAV, ``rtsp.source``) and hands its pictures to
every :class:`LiveView` of that stream:

- **Starting at once:** a new viewer gets the pictures from the last key picture on (its group
  of pictures), so it shows the stream now instead of waiting for the next key picture.
- **A slow viewer:** one that falls behind by ``max_lag`` pictures loses what it holds and
  starts again at the next key picture; the others do not wait for it.
- **Closing:** a session without viewers ends (TEARDOWN) after ``idle`` seconds, so a viewer
  that comes back at once finds it open.

What a viewer reads is what a browser's WebCodecs decoders take (``media.webcodecs``): a
:class:`DecoderConfig` before the first picture and when the codec changes, the pictures
(:class:`VideoChunk`: H.264 or H.265 in Annex B, or JPEG), and with ``audio`` an
:class:`AudioConfig` and the sound (:class:`AudioChunk`).
"""

from __future__ import annotations

import asyncio
import logging
import threading
from collections import deque
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final, Self

from aiohikvision.errors import SessionsExhausted
from aiohikvision.media.webcodecs import (
    AudioChunk,
    AudioConfig,
    DecoderConfig,
    VideoChunk,
    has_parameter_sets,
    video_codec,
)
from aiohikvision.rtsp.source import TIMEOUT, Opened, Packet, read, video_config, without_account

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Collection
    from types import TracebackType

_LOGGER = logging.getLogger(__name__)

type LiveItem = DecoderConfig | AudioConfig | VideoChunk | AudioChunk
"""What a viewer reads: how to decode the video or the sound, a picture, or sound."""

IDLE_SECONDS: Final = 10.0
"""How long a session without viewers stays open, for a viewer that comes back."""
MAX_LAG_PICTURES: Final = 60
"""Pictures a viewer may hold unread before it starts again at a key picture (2 s at 30 fps)."""
MAX_GOP_BYTES: Final = 4 * 1024 * 1024
"""The most a group of pictures kept for new viewers may weigh; past it they wait for a key picture."""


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

    Reading ends when the stream ends or the hub closes, and raises what stopped the stream
    (:class:`~aiohikvision.rtsp.source.RtspError`, :class:`~aiohikvision.rtsp.source.UnsupportedCodec`).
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
        self._audio_config: AudioConfig | None = None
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
            self._config = self._audio_config = None
            self.skipped += 1
            return
        self._arrived.set()

    def sound(self, chunk: AudioChunk, config: AudioConfig) -> None:
        """Take sound of the stream, if the viewer reads it and shows pictures already."""
        if self.audio and not self._waiting_key:
            if config != self._audio_config:
                self._items.append(config)
                self._audio_config = config
            self._items.append(chunk)
            self._arrived.set()

    def end(self, error: BaseException | None) -> None:
        """End the reading, with what stopped the stream (None when it ended or the hub closed it)."""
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
        self.stop = threading.Event()
        self._gop_bytes = 0
        self._codec = ""
        self._parameter_sets = b""
        self._audio: AudioConfig | None = None
        self._first: dict[bool, int] = {}
        self._last: dict[bool, int] = {}
        self.task = asyncio.get_running_loop().create_task(self.run(), name=f"aiohikvision live {stream}")

    async def run(self) -> None:
        """Read the stream in a thread, handing what comes to the viewers, until it ends or stops.

        The thread is a daemon of its own, not one of the loop's executor: FFmpeg cannot be
        interrupted while it waits for a packet, and a quiet stream would hold the program's
        exit for the read timeout. It stops at the next packet, or when the timeout ends it.
        """
        loop = asyncio.get_running_loop()
        done: asyncio.Future[None] = loop.create_future()

        def call(callback: Callable[..., object], *args: object) -> None:
            try:
                loop.call_soon_threadsafe(callback, *args)
            except RuntimeError:  # the event loop closed
                self.stop.set()

        def work() -> None:
            try:
                read(self.url, lambda item: call(self.take, item), self.stop, timeout=self.timeout)
            except BaseException as err:  # noqa: BLE001  # handed to the task, which raises it
                call(_settle, done, err)
            else:
                call(_settle, done, None)

        threading.Thread(
            target=work, name=f"aiohikvision live {without_account(self.url)}", daemon=True
        ).start()
        try:
            await done
        finally:
            self.stop.set()

    def take(self, item: Opened | Packet) -> None:
        """Take what the reading thread handed on."""
        if isinstance(item, Opened):
            self._codec, self._parameter_sets, self._audio = item.codec, item.parameter_sets, item.audio
            self.config = video_config(item.codec, video_codec(item.codec, item.parameter_sets))
        elif item.video:
            self._picture(item)
        elif self._audio is not None:  # pragma: no branch  # the sound is read only with its configuration
            chunk = AudioChunk(self._time(item), item.data)
            for viewer in self.viewers:
                viewer.sound(chunk, self._audio)

    def _time(self, packet: Packet) -> int:
        """Return the time of a packet from the first of its kind; one without a time is the last.

        FFmpeg starts the times of an RTSP stream at 0 on its first packet, and gives that first
        picture no time: a first packet without one is at 0.
        """
        kind = packet.video
        if packet.time_us is None:
            self._first.setdefault(kind, 0)
            return self._last.get(kind, 0)
        first = self._first.setdefault(kind, packet.time_us)
        self._last[kind] = packet.time_us - first
        return self._last[kind]

    def _picture(self, packet: Packet) -> None:
        data = packet.data
        if packet.keyframe and self._codec != "mjpeg":
            if not has_parameter_sets(self._codec, data) and self._parameter_sets:
                # Sent only in the description: a decoder without ``description`` needs them in band
                data = self._parameter_sets + data
            self.config = video_config(self._codec, video_codec(self._codec, data)) or self.config
        if self.config is None:
            return  # nothing can decode it yet
        chunk = VideoChunk(self._time(packet), packet.keyframe, data)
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


def _settle(future: asyncio.Future[None], error: BaseException | None) -> None:
    """Settle the future of a reading thread, unless its task was cancelled meanwhile."""
    if future.done():
        return
    if error is None:
        future.set_result(None)
    else:
        future.set_exception(error)


class LiveHub:
    """The live streams of one or more devices, one RTSP session per stream, shared by viewers.

    ``budget`` caps the sessions open at once; past it a new stream raises
    :class:`SessionsExhausted`.
    """

    def __init__(
        self,
        *,
        budget: SessionBudget | None = None,
        idle: float = IDLE_SECONDS,
        timeout: float = TIMEOUT,
        max_lag: int = MAX_LAG_PICTURES,
        max_gop_bytes: int = MAX_GOP_BYTES,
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
        when the viewer enters. ``audio`` adds the stream's sound.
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
        session = self._sessions.get(viewer.stream or "")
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
        session.stop.set()
        session.task.cancel()

    def _ended(self, stream: str, session: _Session, task: asyncio.Task[None]) -> None:
        del self._sessions[stream]
        error = None if task.cancelled() else task.exception()
        _LOGGER.debug("The stream %s ended: %s", stream, error or "closed")
        for viewer in session.viewers:
            viewer.end(error)
        session.viewers.clear()
        if session.closing is not None:
            session.closing.cancel()
            session.closing = None
