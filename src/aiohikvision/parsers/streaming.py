"""The streams of a device, from ``/ISAPI/Streaming/channels``."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from aiohikvision.models.streaming import (
    STREAMS_PER_CHANNEL,
    AudioCodec,
    Stream,
    StreamId,
    VideoCodec,
    VideoFormat,
)

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.xmlview import XmlNode

STREAMING_CHANNELS = "/ISAPI/Streaming/channels"

STREAM_ENCRYPTION: Final = "/ISAPI/Streaming/encryption?format=json"
"""Whether the device encrypts its streams (``{"enable": true}``)."""

VIDEO_ENCRYPTION: Final = "/ISAPI/Security/videoEncryption"
"""The same, as older firmware answers it (XML, ``<enabled>``): what pyHik reads."""

RTSP_PORT: Final = 554
"""The RTSP port of a device that does not say another (RFC 2326)."""

FRAME_RATE_SCALE: Final = 100
"""ISAPI writes frame rates in hundredths: ``maxFrameRate`` 3000 is 30 frames a second."""


def parse_streams(document: XmlNode | None, *, numbered: bool = False) -> tuple[Stream, ...]:
    """Return the enabled streams of a list (or of one ``StreamingChannel``), in order of id.

    A stream turned off, or without a stream id ISAPI uses, is left out. ``numbered``: an id
    may be only the stream's place (``1``), on the one channel of a camera of before ISAPI. A
    list whose every id is a place is read so too, whatever the link: a DS-2CD2132F-IS on
    V5.2.5 lists its streams 1 and 2 over ISAPI (hikvision_next #159).
    """
    if document is None:
        return ()
    nodes = [document] if document.name == "StreamingChannel" else document.all("StreamingChannel")
    numbered = numbered or (bool(nodes) and all(_place(node) is not None for node in nodes))
    streams = [stream for node in nodes if (stream := _stream(node, numbered=numbered)) is not None]
    return tuple(sorted(streams, key=lambda stream: stream.id))


def _place(node: XmlNode) -> int | None:
    """Return the id of a ``StreamingChannel`` when it is only a place in the channel (``1``, ``2``)."""
    place = node.numeric("id") or 0
    return place if 0 < place < STREAMS_PER_CHANNEL else None


def _stream(node: XmlNode, *, numbered: bool) -> Stream | None:
    """Return the stream of a ``StreamingChannel``; None when its id is no stream's or it is disabled."""
    place = _place(node)
    try:
        stream_id = (
            StreamId(1, place) if numbered and place is not None else StreamId.parse(node.text("id") or "")
        )
    except ValueError:
        return None
    if node.flag("enabled") is False:
        return None
    video = node.first("Video")
    audio = node.first("Audio")
    return Stream(
        id=stream_id,
        name=node.text("channelName"),
        video=_video(video) if video is not None and video.flag("enabled") is not False else None,
        audio=AudioCodec.of(audio.text("audioCompressionType"))
        if audio is not None and audio.flag("enabled")
        else None,
    )


def _video(video: XmlNode) -> VideoFormat:
    """Return the format of a ``Video`` element; its bitrate is the cap of a variable rate."""
    rate = video.numeric("maxFrameRate")
    variable = (video.text("videoQualityControlType") or "").upper() == "VBR"
    return VideoFormat(
        codec=VideoCodec.of(video.text("videoCodecType")),
        width=video.numeric("videoResolutionWidth"),
        height=video.numeric("videoResolutionHeight"),
        fps=rate / FRAME_RATE_SCALE if rate else None,
        gop_frames=video.numeric("GovLength"),
        # Before ISAPI a variable rate had no element of its own for its cap
        bitrate_kbps=(video.numeric("vbrUpperCap") if variable else None) or video.numeric("constantBitRate"),
    )


def parse_rtsp_port(accesses: XmlNode | None) -> int:
    """Return the RTSP port among the protocols of ``/ISAPI/Security/adminAccesses``.

    A protocol is enabled unless the device says otherwise; without RTSP among them, 554.
    """
    if accesses is None:
        return RTSP_PORT
    for node in accesses.children("AdminAccessProtocol"):
        if (node.text("protocol") or "").upper() == "RTSP" and node.flag("enabled", default=True):
            return node.numeric("portNo") or RTSP_PORT
    return RTSP_PORT


def parse_stream_rtsp_port(streams: XmlNode | None) -> int:
    """Return the RTSP port a camera of before ISAPI gives with its streams (``rtspPortNo``), else 554."""
    nodes = streams.all("StreamingChannel") if streams is not None else []
    return next((port for node in nodes if (port := node.numeric("Transport/rtspPortNo"))), RTSP_PORT)


def parse_stream_encryption(document: object) -> bool | None:
    """Return whether the streams are encrypted, from :data:`STREAM_ENCRYPTION`; None when it does not say."""
    if not isinstance(document, dict):
        return None
    value = document.get("enable")
    return value if isinstance(value, bool) else None


def parse_video_encryption(document: XmlNode | None) -> bool | None:
    """Return whether the video is encrypted, from :data:`VIDEO_ENCRYPTION`; None when it does not say."""
    if document is None:
        return None
    return document.flag("enabled")
