"""The video of an answered SIP call for many viewers: what a :class:`LiveHub` is for a stream.

A call carries one video stream, whichever implementation receives it (``VideoSource``). Each
viewer (``call.watch()``) reads it as it reads a stream of the hub: a :class:`LiveView`, which
starts from the last key picture, and starts again at the next one when it falls behind. A viewer
that joins before any key picture is kept asks the door for one.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from aiohikvision.media.webcodecs import DecoderConfig
from aiohikvision.rtsp.live import MAX_GOP_BYTES

if TYPE_CHECKING:
    from collections.abc import Callable

    from aiohikvision.media.webcodecs import VideoChunk
    from aiohikvision.rtp.video import VideoItem
    from aiohikvision.rtsp.live import LiveView


class CallVideo:
    """The pictures of a call's video, handed to its viewers (a :class:`~aiohikvision.rtsp.live.Channel`)."""

    def __init__(self, request_keyframe: Callable[[], None], *, max_gop_bytes: int = MAX_GOP_BYTES) -> None:
        """Hand on a call's video; ``request_keyframe`` asks the door for a key picture."""
        self.viewers: set[LiveView] = set()
        self.config: DecoderConfig | None = None
        self.gop: list[VideoChunk] = []
        self.ended = False
        self._gop_bytes = 0
        self._max_gop_bytes = max_gop_bytes
        self._request_keyframe = request_keyframe

    def take(self, item: VideoItem) -> None:
        """Take what the call's receiver gives: how to decode the video, or a picture."""
        if isinstance(item, DecoderConfig):
            self.config = item
            return
        if self.config is None:
            return  # nothing can decode it yet
        if item.keyframe:
            self.gop, self._gop_bytes = [item], len(item.data)
        elif self.gop:
            self.gop.append(item)
            self._gop_bytes += len(item.data)
            if self._gop_bytes > self._max_gop_bytes:
                # Too much to replay: new viewers wait for the next key picture
                self.gop, self._gop_bytes = [], 0
        for viewer in list(self.viewers):
            viewer.picture(item, self.config)

    def join(self, viewer: LiveView, url: str) -> None:  # noqa: ARG002  # one stream: the call's
        """Add a viewer: it starts from the last key picture, or asks for one."""
        if self.ended:
            viewer.end(None)
            return
        self.viewers.add(viewer)
        viewer.start(self.gop, self.config)
        if not self.gop:
            self._request_keyframe()

    def leave(self, viewer: LiveView) -> None:
        """Take a viewer out."""
        self.viewers.discard(viewer)

    def end(self) -> None:
        """Stop its viewers reading: the call is over."""
        self.ended = True
        for viewer in self.viewers:
            viewer.end(None)
        self.viewers.clear()
