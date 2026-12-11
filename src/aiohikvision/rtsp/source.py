"""A stream read with PyAV (FFmpeg): its packets as they come, not decoded.

FFmpeg opens the RTSP stream over TCP (its media interleaved on the connection), answers the
device's digest challenge once with the account of the address, keeps the session alive, and
sends TEARDOWN when closed. Its codecs come from the description (SDP), without probing the
stream, which would hold the first picture back for seconds. PyAV blocks, so a stream is read
in a thread of its own, and handed to the event loop packet by packet.

FFmpeg's messages name the address with its account: they are scrubbed before they are raised.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final
from urllib.parse import urlsplit, urlunsplit

import av
import av.error

from aiohikvision.errors import HikvisionError
from aiohikvision.media.webcodecs import JPEG, AudioConfig, DecoderConfig

if TYPE_CHECKING:
    import threading
    from collections.abc import Callable

OPEN_OPTIONS: Final = {
    "rtsp_transport": "tcp",
    # The metadata track of Hikvision cameras is neither: not set up
    "allowed_media_types": "video+audio",
    # The description says the codecs: no probing (it held the first picture back 3 s)
    "analyzeduration": "0",
    "probesize": "32",
}
TIMEOUT: Final = 10.0
"""Seconds to wait for the device to answer, or for the next packet."""
VIDEO_CODECS: Final = frozenset({"h264", "hevc", "mjpeg"})
"""What a browser decodes: H.264 and H.265 with WebCodecs, MJPEG as JPEG pictures."""
AUDIO_CODECS: Final = {"pcm_mulaw": "ulaw", "pcm_alaw": "alaw", "aac": "mp4a.40.2", "opus": "opus"}
"""The sound WebCodecs decodes, by FFmpeg's name; G.722, G.726 and MP2 are left out."""
_ACCOUNT: Final = re.compile(r"(?<=://)[^/\s]*@")
"""The account of an address: everything from ``://`` to the last ``@`` before its path.

Greedy, and blind to quotes: FFmpeg's messages quote the address with ``'``, or with ``"``
when it holds a ``'`` (Python's ``repr``), and a password may hold either, or an ``@`` of
its own when the address was not percent-encoded. Only a ``/`` or a space ends it, as they end
the host of an address."""


class RtspError(HikvisionError):
    """The stream could not be opened, or stopped: the device refused it, or went away."""

    translation_key = "rtsp_failed"


class RtspAuthFailed(RtspError):  # noqa: N818  # named as the other refusals of the account
    """The device refused the account: it is not tried again (a device locks it after a few)."""

    translation_key = "bad_credentials"


class UnsupportedCodec(HikvisionError):  # noqa: N818  # named for what the stream is
    """The stream's video is none a browser decodes (H.264, H.265, MJPEG)."""

    translation_key = "unsupported_codec"

    def __init__(self, codec: str) -> None:
        """Say what the stream sends instead."""
        super().__init__(f"the stream's video is {codec or 'missing'}")
        self.codec = codec


@dataclass(frozen=True, slots=True)
class Opened:
    """What the stream carries: its video codec (FFmpeg's name), its parameter sets, its sound."""

    codec: str
    """FFmpeg's name of the video codec: ``h264``, ``hevc`` or ``mjpeg``."""
    parameter_sets: bytes
    """The parameter sets of the description, in Annex B (``sprop-parameter-sets``); may be empty."""
    audio: AudioConfig | None
    """How to decode the stream's sound; None when it has none WebCodecs decodes (:data:`AUDIO_CODECS`)."""


@dataclass(frozen=True, slots=True)
class Packet:
    """A packet of the stream: video or sound, its time in microseconds (None when unknown)."""

    video: bool
    """True for a picture of the video, False for sound."""
    keyframe: bool
    """Whether the picture is a key picture, which a decoder can start from."""
    time_us: int | None
    """Its presentation time (its decoding time when it has none), in microseconds; None when
    FFmpeg gives neither."""
    data: bytes
    """The coded picture or sound, as FFmpeg read it."""


def without_account(url: str) -> str:
    """Return an address without the account it may carry: one to log, or to compare."""
    parts = urlsplit(url)
    if not parts.netloc:
        return url
    host = parts.hostname or ""
    netloc = host if ":" not in host else f"[{host}]"
    if parts.port:
        netloc += f":{parts.port}"
    return urlunsplit((parts.scheme, netloc, parts.path, parts.query, ""))


def scrub(message: str) -> str:
    """Take every account out of the addresses in a message.

    Whatever the password holds (quotes, ``@``, ``:``, escapes), up to the last ``@`` before the
    host; a password with a raw ``/`` or space is no address FFmpeg opens.
    """
    return _ACCOUNT.sub("", message)


def read(
    url: str, deliver: Callable[[Opened | Packet], None], stop: threading.Event, *, timeout: float = TIMEOUT
) -> None:
    """Read a stream until it ends or ``stop`` is set, handing each packet on (blocks: run it in a thread)."""
    try:
        container = av.open(url, options=dict(OPEN_OPTIONS), timeout=(timeout, timeout))
    except av.error.HTTPUnauthorizedError:
        msg = f"{without_account(url)} refused the account"
        raise RtspAuthFailed(msg) from None
    except av.FFmpegError as err:
        raise RtspError(scrub(str(err))) from None
    with container:
        video = next(iter(container.streams.video), None)
        codec = video.codec_context.name if video is not None else ""
        if video is None or codec not in VIDEO_CODECS:
            raise UnsupportedCodec(codec)
        audio = next((s for s in container.streams.audio if s.codec_context.name in AUDIO_CODECS), None)
        deliver(Opened(codec, bytes(video.codec_context.extradata or b""), _audio_config(audio)))
        streams = [video] if audio is None else [video, audio]
        try:
            for packet in container.demux(*streams):
                if stop.is_set():
                    return
                if packet.size == 0:
                    continue  # the empty packets that end the demuxing
                deliver(_packet(packet, video))
        except av.FFmpegError as err:
            raise RtspError(scrub(str(err))) from None


def _packet(packet: av.Packet[av.stream.Stream], video: av.VideoStream) -> Packet:
    """Return a packet with its time in microseconds, None when FFmpeg gives it none."""
    when = packet.pts if packet.pts is not None else packet.dts
    time_us = None if when is None or packet.time_base is None else int(when * packet.time_base * 1_000_000)
    return Packet(packet.stream is video, packet.is_keyframe, time_us, bytes(packet))


def _audio_config(stream: av.audio.stream.AudioStream | None) -> AudioConfig | None:
    """Return how WebCodecs decodes a sound stream; AAC needs its ``AudioSpecificConfig``."""
    if stream is None:
        return None
    context = stream.codec_context
    codec = AUDIO_CODECS[context.name]
    description = bytes(context.extradata) if codec.startswith("mp4a") and context.extradata else None
    return AudioConfig(codec, context.sample_rate, context.channels or 1, description)


def video_config(codec: str, codec_string: str | None) -> DecoderConfig | None:
    """Return the configuration of a decoder, once the codec string is known."""
    if codec == "mjpeg":
        return DecoderConfig(JPEG)
    return DecoderConfig(codec_string) if codec_string else None
