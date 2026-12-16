"""The streams of a device: what each one carries, its picture, and its RTSP address."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Final

from yarl import URL

from aiohikvision.isapi.wire.faults import (
    DeviceRejected,
    Unavailable,
    Unreachable,
    Unsupported,
    may_work_later,
    read_status,
)
from aiohikvision.isapi.wire.scrub import scrubbed_logger
from aiohikvision.models.streaming import Stream, StreamId
from aiohikvision.parsers.streaming import (
    STREAM_ENCRYPTION,
    STREAMING_CHANNELS,
    VIDEO_ENCRYPTION,
    parse_rtsp_port,
    parse_stream_encryption,
    parse_stream_rtsp_port,
    parse_streams,
    parse_video_encryption,
)
from aiohikvision.services.health import read_session_clients, read_session_count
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
"""Seconds before asking for the picture again after ``statusCode`` 3 ("Device Error"), or a
device that says it is busy (HTTP 503): it refuses a picture while it takes one for another client.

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

    def __init__(self, link: IsapiLink, *, rtsp_port: int | None = None, shown: bool = True) -> None:
        """Talk to the device through its link.

        ``rtsp_port``: the RTSP port to use instead of the one the device reports, which is
        wrong from outside when it is reached through port forwarding or a proxy.
        ``shown``: whether the device's capabilities show video; when they do not, a device that
        stays busy has no streams (it may answer so for good).
        """
        self.link = link
        self._rtsp_port = rtsp_port
        self._shown = shown
        self._described: tuple[Stream, ...] | None = None

    async def streams(self) -> tuple[Stream, ...]:
        """Return the enabled streams of every channel, in order of id.

        A device that says it is busy is waited for; one that stays so raises
        (``DeviceRejected``, ``retryable``), rather than seem to have no stream.
        """
        try:
            document = await self.link.read_xml(STREAMING_CHANNELS, optional=True, needed=True)
        except DeviceRejected as err:
            if self._shown or not err.retryable:
                raise
            document = None
        streams = parse_streams(document, numbered=self.link.cgi)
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
        document = await self.link.read_xml(path, optional=True)
        return next(iter(parse_streams(document, numbered=self.link.cgi)), None)

    async def snapshot(
        self,
        stream: StreamId | str = MAIN,
        *,
        width: int | None = None,
        height: int | None = None,
        within: float | None = None,
    ) -> bytes:
        """Return a JPEG of a stream now, at a size of its own unless asked for one.

        The size is a wish: a camera that refuses it is asked again without one, and gives the
        size it has (read it from the picture). A recorder's channel without a picture of its
        own gives its camera's, relayed. ``within`` is how many seconds to wait for it all, for a
        device that at times leaves a picture unanswered: ``Unreachable`` past them. Without it,
        each request has the time the link gives any.
        """
        if within is None:
            return await self._snapshot(stream, width, height)
        try:
            async with asyncio.timeout(within):
                return await self._snapshot(stream, width, height)
        except TimeoutError as err:
            msg = f"no picture within {within:g} seconds"
            raise Unreachable(msg) from err

    async def _snapshot(self, stream: StreamId | str, width: int | None, height: int | None) -> bytes:
        """Return a picture, the channel's own or the one a recorder relays."""
        picture = f"{_id(stream).isapi}/picture"
        size = f"?videoResolutionWidth={width}&videoResolutionHeight={height}" if width and height else ""
        try:
            return await self._sized(f"{STREAMING_CHANNELS}/{picture}", size)
        except (Unsupported, DeviceRejected):
            try:
                return await self._sized(f"{STREAMING_PROXY}/{picture}", size)
            except (Unsupported, DeviceRejected):
                pass  # no relayed picture either: what the channel itself answered says more
            raise

    async def _sized(self, path: str, size: str) -> bytes:
        """Read a picture at a size, or at the camera's own when it refuses that.

        The refusal is not remembered: a device may refuse a size for a moment only (a DS-KD8003
        did while its two-way audio was open), and the request it costs is a short one.
        """
        if size:
            try:
                return await self._picture(path + size)
            except (Unsupported, DeviceRejected) as err:
                _LOGGER.debug("No picture at %s, asking for the camera's own size: %r", size, err)
        return await self._picture(path)

    async def _picture(self, path: str) -> bytes:
        """Read a picture; ``DeviceRejected`` when the device sends something else instead."""
        reply = await self._answer(path)
        if not reply.body.startswith(JPEG_START):
            msg = "the device sent no picture"
            raise DeviceRejected(msg, reply.status, status_code=read_status(reply.text).status_code)
        return reply.body

    async def _answer(self, path: str) -> Reply:
        """Ask for a picture, once more when the device cannot take it for a moment.

        A busy one answers 503, as while it takes a picture for another client. Some answer
        HTTP 200 with a ``ResponseStatus`` of ``statusCode`` 3: with a ``subStatusCode``
        (``deviceError``) the link raises it as :class:`DeviceRejected`, without one it hands the
        document on. Each is retried here, once, and the last only for a picture: the link does
        not take every ``statusCode`` 3 as retryable.
        """
        try:
            reply = await self.link.read_bytes(path)
        except (DeviceRejected, Unavailable) as err:
            failed = isinstance(err, DeviceRejected) and err.status_code == SNAPSHOT_RETRY_STATUS_CODE
            if not failed and not may_work_later(err):
                raise
        else:
            if read_status(reply.text).status_code != SNAPSHOT_RETRY_STATUS_CODE:
                return reply
        await asyncio.sleep(SNAPSHOT_RETRY_DELAY)
        return await self.link.read_bytes(path)

    async def rtsp_port(self) -> int:
        """Return the RTSP port: the one given by hand, else the device's (554 unless it says), read once."""
        if self._rtsp_port is None:
            if self.link.cgi:
                listed = await self.link.read_xml(STREAMING_CHANNELS, optional=True)
                self._rtsp_port = parse_stream_rtsp_port(listed)
            else:
                self._rtsp_port = parse_rtsp_port(await self.link.read_xml(ADMIN_ACCESSES, optional=True))
        return self._rtsp_port

    async def rtsp_url(self, stream: StreamId | str = MAIN, *, credentials: bool = True) -> str:
        """Return the RTSP address of a stream, its sound with it.

        With ``credentials`` (the default) the account is in the address, as players need it:
        keep that address out of logs. It raises the link's block (``BadCredentials``,
        ``LockedOut``) instead of handing out an account the device refused: a player would
        try it again, and the device locks it after a few. A device reached through the cloud
        has no address to give (``Unsupported``).
        """
        if credentials:
            self.link.raise_if_blocked()
        account = self.link.credentials  # read even when left out: without one there is no address
        username, password = account if credentials else (None, None)
        if self.link.cgi and self._described is None:
            await self.streams()  # the link learns from them how the device numbers a stream
        number = self.link.sent_path(f"{STREAMING_CHANNELS}/{_id(stream).isapi}").rpartition("/")[2]
        return str(
            URL.build(
                scheme="rtsp",
                user=username,
                password=password,
                host=self.link.endpoint.host,
                port=await self.rtsp_port(),
                path=f"/Streaming/Channels/{number}",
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

    async def session_clients(self) -> tuple[str, ...] | None:
        """Return the address of who has each of those sessions; None when the device does not say.

        They are addresses of your network: keep them out of what you log or publish.
        """
        return await read_session_clients(self.link)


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
