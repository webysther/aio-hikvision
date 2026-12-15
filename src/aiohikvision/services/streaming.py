"""The streams of a device: what each one carries, its picture, and its RTSP address."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Final

from yarl import URL

from aiohikvision.isapi.wire.faults import DeviceRejected, Unsupported, read_status
from aiohikvision.isapi.wire.scrub import scrubbed_logger
from aiohikvision.models.streaming import Stream, StreamId
from aiohikvision.parsers.streaming import (
    STREAM_ENCRYPTION,
    STREAMING_CHANNELS,
    VIDEO_ENCRYPTION,
    parse_rtsp_port,
    parse_stream_encryption,
    parse_streams,
    parse_video_encryption,
)
from aiohikvision.services.health import read_session_count
from aiohikvision.uncovered import not_yet

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink, Reply

_LOGGER = scrubbed_logger(__name__)

MAIN: Final = StreamId(1, 1)
"""The main stream of the first channel: the camera of a door station, or of a camera."""

JPEG_START: Final = b"\xff\xd8"
"""How a JPEG picture begins (its SOI marker): a device that fails may answer 200 with XML."""

SNAPSHOT_RETRY_STATUS_CODE: Final = 3
"""``statusCode`` a device can return while it is momentarily unable to take a picture."""

SNAPSHOT_RETRY_DELAY: Final = 0.3
"""Seconds before asking for the picture again after ``statusCode`` 3 ("Device Error").

The device said it cannot take a picture now (its encoder busy, as when a stream starts):
asked again at once it tends to answer the same. A few hundred milliseconds is short next to
the link's timeout of a request, and a snapshot waits for it only when the device failed.
"""

STREAMING_PROXY: Final = "/ISAPI/ContentMgmt/StreamingProxy/channels"
"""The channels a recorder relays from its cameras; their picture when a channel has none of its own."""

ADMIN_ACCESSES: Final = "/ISAPI/Security/adminAccesses"
"""The protocols a device is reached by, with their ports (RTSP among them)."""


class Streaming:
    """The streams of a device."""

    def __init__(self, link: IsapiLink, *, rtsp_port: int | None = None) -> None:
        """Talk to the device through its link.

        ``rtsp_port``: the RTSP port to use instead of the one the device reports, which is
        wrong from outside when it is reached through port forwarding or a proxy.
        """
        self.link = link
        self._rtsp_port = rtsp_port
        self._described: tuple[Stream, ...] | None = None

    async def streams(self) -> tuple[Stream, ...]:
        """Return the enabled streams of every channel, in order of id."""
        streams = parse_streams(await self.link.read_xml(STREAMING_CHANNELS, optional=True))
        if streams != self._described:
            # Logged when the list changes: the first time, and after a change on the device
            self._described = streams
            _LOGGER.debug(
                "Streams of %s: %s", self.link.endpoint.host, "; ".join(map(describe, streams)) or "none"
            )
        return streams

    async def stream(self, stream: StreamId | str) -> Stream | None:
        """Return one stream; None when it is off or the device does not describe it."""
        path = f"{STREAMING_CHANNELS}/{_id(stream).isapi}"
        return next(iter(parse_streams(await self.link.read_xml(path, optional=True))), None)

    async def snapshot(
        self, stream: StreamId | str = MAIN, *, width: int | None = None, height: int | None = None
    ) -> bytes:
        """Return a JPEG of a stream now, at a size of its own unless asked for one.

        A recorder's channel without a picture of its own gives its camera's, relayed.
        """
        picture = f"{_id(stream).isapi}/picture"
        if width and height:
            picture += f"?videoResolutionWidth={width}&videoResolutionHeight={height}"
        try:
            reply = await self._picture(f"{STREAMING_CHANNELS}/{picture}")
        except (Unsupported, DeviceRejected):
            relayed = await self._relayed(f"{STREAMING_PROXY}/{picture}")
            if relayed is None:
                raise
            reply = relayed
        if not reply.body.startswith(JPEG_START):
            msg = "the device sent no picture"
            raise DeviceRejected(msg, reply.status)
        return reply.body

    async def _relayed(self, path: str) -> Reply | None:
        """Read a picture a recorder relays from its camera; None when it has none."""
        try:
            return await self._picture(path)
        except (Unsupported, DeviceRejected):
            return None

    async def _picture(self, path: str) -> Reply:
        """Read a picture, asking once more after the transient ISAPI result some cameras send.

        Some answer HTTP 200 with a ``ResponseStatus`` of ``statusCode`` 3: with a
        ``subStatusCode`` (``deviceError``) the link raises it as :class:`DeviceRejected`,
        without one it hands the document on. Either is retried here, once, and only for a
        picture: the link does not take every ``statusCode`` 3 as retryable.
        """
        try:
            reply = await self.link.read_bytes(path)
        except DeviceRejected as err:
            if err.status_code != SNAPSHOT_RETRY_STATUS_CODE:
                raise
        else:
            if read_status(reply.text).status_code != SNAPSHOT_RETRY_STATUS_CODE:
                return reply
        await asyncio.sleep(SNAPSHOT_RETRY_DELAY)
        return await self.link.read_bytes(path)

    async def rtsp_port(self) -> int:
        """Return the RTSP port: the one given by hand, else the device's (554 unless it says), read once."""
        if self._rtsp_port is None:
            self._rtsp_port = parse_rtsp_port(await self.link.read_xml(ADMIN_ACCESSES, optional=True))
        return self._rtsp_port

    async def rtsp_url(self, stream: StreamId | str = MAIN, *, credentials: bool = True) -> str:
        """Return the RTSP address of a stream, its sound with it.

        With ``credentials`` (the default) the account is in the address, as players need it:
        keep that address out of logs. It raises the link's block (``BadCredentials``,
        ``LockedOut``) instead of handing out an account the device refused: a player would
        try it again, and the device locks it after a few.
        """
        if credentials:
            self.link.raise_if_blocked()
        username, password = self.link.credentials if credentials else (None, None)
        return str(
            URL.build(
                scheme="rtsp",
                user=username,
                password=password,
                host=self.link.endpoint.host,
                port=await self.rtsp_port(),
                path=f"/Streaming/Channels/{_id(stream).isapi}",
            )
        )

    def rtsp_refused(self, error: Exception) -> None:
        """Take the refusal of the account by the device's RTSP: the link stops, as for ISAPI.

        Give it to a player of :meth:`rtsp_url` (``LiveHub.view(on_refused=...)``): from then
        on :meth:`rtsp_url` and every request raise ``BadCredentials`` until the account is
        replaced (``link.replace_credentials``).
        """
        self.link.refuse_credentials(f"RTSP refused the account: {error}")

    async def encryption(self) -> bool | None:
        """Return whether the device encrypts its streams; None when it does not say.

        An encrypted stream needs its key to be played. Asked in JSON first, then as older
        firmware answers it (XML); a device that answers neither has no such setting.
        """
        encrypted = parse_stream_encryption(await self.link.read_json(STREAM_ENCRYPTION, optional=True))
        if encrypted is None:
            encrypted = parse_video_encryption(await self.link.read_xml(VIDEO_ENCRYPTION, optional=True))
        return encrypted

    @not_yet("PUT", "/ISAPI/Streaming/encryption")
    async def set_encryption(self, *, on: bool) -> None:
        """Not implemented yet: encrypt the streams: who lacks the key sees nothing any more."""

    async def sessions(self) -> int | None:
        """Return how many clients stream from the device now; None when it does not say.

        A door station serves a few RTSP sessions at a time: each player of each stream is one.
        """
        return await read_session_count(self.link)


def _id(stream: StreamId | str) -> StreamId:
    return stream if isinstance(stream, StreamId) else StreamId.parse(stream)


def describe(stream: Stream) -> str:
    """Return a stream in a few words, for a log: "101 h264 1920x1080 30fps key 2s 4096kbps g711_ulaw"."""
    parts = [stream.id.isapi]
    video = stream.video
    if video is not None:
        parts.append(str(video.codec))
        if video.width and video.height:
            parts.append(f"{video.width}x{video.height}")
        if video.fps:
            parts.append(f"{video.fps:g}fps")
        if video.gop_seconds:
            parts.append(f"key {video.gop_seconds:g}s")
        if video.bitrate_kbps:
            parts.append(f"{video.bitrate_kbps}kbps")
    parts.append(str(stream.audio) if stream.audio else "no sound")
    return " ".join(parts)
