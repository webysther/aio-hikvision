"""The choices of a SIP call's video, apart from what receives it (``sip.video``).

They need neither PyAV nor aiortc, so a :class:`~aiohikvision.sip.calls.CallServer` that
receives no video imports neither.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Protocol

from aiohikvision._extras import installed


class VideoAnswer(StrEnum):
    """Whether a SIP call answer receives the door's video."""

    NONE = "none"
    """The answer refuses the video: the picture comes over RTSP."""
    RECEIVE = "receive"
    """The answer takes the door's H.264 video when the offer carries it, read by a :class:`VideoSource`."""


class VideoSource(StrEnum):
    """The implementation that receives video from a SIP call (a strategy).

    Its values are plain strings, so an application can store the choice (an option of its
    configuration) and give it back with ``VideoSource(value)``.
    """

    AIORTC = "aiortc"
    """aiortc reorders the RTP itself (``sip.video``): it needs ``[video]``."""
    PYAV = "pyav"
    """FFmpeg's SDP demuxer reads the RTP (``sip.video_pyav``): it needs PyAV only, ``[rtsp]``."""

    @property
    def extra(self) -> str:
        """The extra that installs what this implementation needs."""
        return "video" if self is VideoSource.AIORTC else "rtsp"

    @property
    def installed(self) -> bool:
        """Whether what this implementation needs is installed (found, not imported)."""
        return installed(self.extra)


class VideoCallSession(Protocol):
    """The media lifecycle shared by the call's selectable video sources."""

    @property
    def local_rtp_port(self) -> int:
        """The port to advertise for incoming RTP."""

    @property
    def local_rtcp_port(self) -> int:
        """The port to advertise for RTCP feedback."""

    async def start(self) -> None:
        """Open the media source before accepting the SIP call."""

    async def close(self) -> None:
        """Stop the source and release its sockets."""

    def request_keyframe(self) -> None:
        """Request a new IDR picture from the peer."""
