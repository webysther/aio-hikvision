"""An RTSP 1.0 client (RFC 2326): one stream of a device, its media on the same TCP connection.

The tracks are set up interleaved (``RTP/AVP/TCP``, RFC 2326 10.12): RTP and RTCP come on the
RTSP connection itself, each frame after ``$``, its channel and its 16-bit size. So nothing is
lost or reordered, and only port 554 has to be reachable.

The account is tried once. A request goes without it first, to get the device's challenge;
then once signed (digest, or basic when nothing else is offered). A refusal of a signed request
is not retried with the same account: a Hikvision device locks it after a few. A session is
kept alive with a request every half of its timeout.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final
from urllib.parse import unquote, urlsplit, urlunsplit

from aiohikvision.auth.digest import Signer, build_signer, parse_challenges, pick
from aiohikvision.errors import HikvisionError, SessionsExhausted
from aiohikvision.media.sdp import MediaDescription, SessionDescription, resolve_control

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, Mapping

_LOGGER = logging.getLogger(__name__)

DEFAULT_PORT: Final = 554
USER_AGENT: Final = "aiohikvision"
TIMEOUT: Final = 10.0
"""Seconds to wait for an answer, or for media once playing."""
SESSION_TIMEOUT: Final = 60
"""The timeout of a session whose ``Session`` header gives none (RFC 2326 12.37)."""
UNAUTHORIZED: Final = 401
SESSION_NOT_FOUND: Final = 454
OUT_OF_SESSIONS: Final = frozenset({453, 503})
"""Not Enough Bandwidth (RFC 2326 11.3.5), Service Unavailable: no room for another session."""
INTERLEAVED: Final = b"$"
_INTERLEAVED_CHANNELS: Final = re.compile(r"interleaved=(\d+)(?:-(\d+))?")
_SUCCESS: Final = range(200, 300)


def without_account(url: str) -> str:
    """Return an RTSP address without the account it may carry: one to log, or to compare."""
    parts = urlsplit(url)
    host = parts.hostname or ""
    netloc = host if ":" not in host else f"[{host}]"
    if parts.port:
        netloc += f":{parts.port}"
    return urlunsplit((parts.scheme, netloc, parts.path, parts.query, ""))


class RtspError(HikvisionError):
    """The device refused a request, or the stream stopped."""

    translation_key = "rtsp_failed"

    def __init__(self, message: str, status: int | None = None) -> None:
        """Say what failed, with the status the device answered, if it answered."""
        super().__init__(message)
        self.status = status


class RtspAuthFailed(RtspError):  # noqa: N818  # named as the other refusals of the account
    """The device refused the account: it is not tried again."""

    translation_key = "bad_credentials"

    def __init__(self) -> None:
        """Say that the account was refused (401)."""
        super().__init__("the device refused the account", UNAUTHORIZED)


@dataclass(frozen=True, slots=True)
class RtspResponse:
    """A response of the device: its status, its headers (by lower-case name) and its body."""

    status: int
    reason: str
    headers: tuple[tuple[str, str], ...]
    body: bytes = b""

    def header(self, name: str) -> str | None:
        """Return the first value of a header, None when it is not there."""
        return next((value for key, value in self.headers if key == name), None)

    def headers_named(self, name: str) -> list[str]:
        """Return every value of a header (a device may offer several challenges)."""
        return [value for key, value in self.headers if key == name]


@dataclass(frozen=True, slots=True)
class Interleaved:
    """A frame of the media on the RTSP connection: its channel (RTP even, RTCP odd) and data."""

    channel: int
    data: bytes


class RtspClient:
    """A session of one stream: describe it, set its tracks up, play it, read its frames.

    ``url`` may carry the account (``rtsp://user:password@host/...``, as
    ``Streaming.rtsp_url`` gives it); it is taken out of the requests.
    """

    def __init__(
        self,
        url: str,
        *,
        username: str | None = None,
        password: str | None = None,
        timeout: float = TIMEOUT,
    ) -> None:
        """Prepare a session of the stream at ``url``; nothing is sent before :meth:`connect`."""
        parts = urlsplit(url)
        self.host = parts.hostname or ""
        self.port = parts.port or DEFAULT_PORT
        self.url = without_account(url)
        """The address of the stream, without the account."""
        self._username = username if username is not None else unquote(parts.username or "")
        self._password = password if password is not None else unquote(parts.password or "")
        self.timeout = timeout
        self.base = self.url
        """Where the controls of the tracks are relative to: the device's ``Content-Base``."""
        self.session: str | None = None
        self.session_timeout = SESSION_TIMEOUT
        self._signer: Signer | None = None
        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._sequence = 0
        self._keepalive_method = "OPTIONS"

    async def connect(self) -> None:
        """Open the connection, and ask what the device supports (OPTIONS)."""
        self._reader, self._writer = await asyncio.wait_for(
            asyncio.open_connection(self.host, self.port), self.timeout
        )
        options = await self.request("OPTIONS", self.url)
        public = {method.strip().upper() for method in (options.header("public") or "").split(",")}
        if "GET_PARAMETER" in public:
            self._keepalive_method = "GET_PARAMETER"

    async def describe(self) -> SessionDescription:
        """Return the tracks of the stream (DESCRIBE)."""
        response = await self.request("DESCRIBE", self.url, {"Accept": "application/sdp"})
        self.base = response.header("content-base") or response.header("content-location") or self.url
        return SessionDescription.parse(response.body.decode("utf-8", "replace"))

    async def setup(self, track: MediaDescription, channel: int) -> int:
        """Set a track up on two channels from ``channel`` (RTP, then RTCP); return its RTP channel.

        The device may pick other channels: the one it says is returned.
        """
        headers = {"Transport": f"RTP/AVP/TCP;unicast;interleaved={channel}-{channel + 1}"}
        response = await self.request("SETUP", resolve_control(self.base, track.control), headers)
        if self.session is None:
            self._take_session(response.header("session"))
        found = _INTERLEAVED_CHANNELS.search(response.header("transport") or "")
        return int(found.group(1)) if found else channel

    async def play(self, control: str | None = None) -> None:
        """Start the media of the tracks set up (PLAY), from the session's control."""
        await self.request("PLAY", resolve_control(self.base, control), {"Range": "npt=0.000-"})

    async def frames(self) -> AsyncGenerator[Interleaved]:
        """Yield the frames of the media as they come, keeping the session alive meanwhile.

        Raises :class:`RtspError` when the connection closes, or nothing comes for ``timeout``.
        """
        keepalive = asyncio.get_running_loop().create_task(
            self._keep_alive(), name="aiohikvision rtsp keepalive"
        )
        renewed = False
        try:
            while True:
                try:
                    message = await asyncio.wait_for(self._read_message(), self.timeout)
                except TimeoutError as err:
                    msg = f"no media from {self.host} for {self.timeout:g} s"
                    raise RtspError(msg) from err
                if isinstance(message, Interleaved):
                    yield message
                    continue
                if message.status == UNAUTHORIZED and not renewed and self._renew(message):
                    # The nonce of the keepalive expired: ask again, once, with the new one
                    renewed = True
                    await self._send(self._keepalive_method, self.url, {})
                elif message.status == UNAUTHORIZED:
                    raise RtspAuthFailed
                elif message.status == SESSION_NOT_FOUND:
                    msg = f"the session on {self.host} ended"
                    raise RtspError(msg, message.status)
                elif message.status in _SUCCESS:
                    renewed = False
        finally:
            keepalive.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await keepalive

    async def close(self) -> None:
        """End the session (TEARDOWN) and close the connection; the device frees its session."""
        writer, self._writer = self._writer, None
        if writer is None:
            return
        if self.session is not None:
            with contextlib.suppress(OSError, TimeoutError):
                writer.write(self._message("TEARDOWN", self.url, {}))
                await asyncio.wait_for(writer.drain(), 1)
        writer.close()
        with contextlib.suppress(OSError, TimeoutError):
            await asyncio.wait_for(writer.wait_closed(), 1)

    async def request(self, method: str, uri: str, headers: Mapping[str, str] | None = None) -> RtspResponse:
        """Send a request and return its response; the media that comes meanwhile is skipped.

        A 401 is answered once, with the challenge it brings; a second one raises
        :class:`RtspAuthFailed`.
        """
        headers = dict(headers or {})
        response = await self._exchange(method, uri, headers)
        if response.status == UNAUTHORIZED and self._renew(response):
            response = await self._exchange(method, uri, headers)
        if response.status == UNAUTHORIZED:
            raise RtspAuthFailed
        if response.status in OUT_OF_SESSIONS:
            msg = f"{self.host} serves no more sessions ({response.status} {response.reason})"
            raise SessionsExhausted(msg)
        if response.status not in _SUCCESS:
            msg = f"{method} refused by {self.host}: {response.status} {response.reason}"
            raise RtspError(msg, response.status)
        if self._signer is not None:
            self._signer.mark_success()
        return response

    def _renew(self, response: RtspResponse) -> bool:
        """Take the challenge of a 401; False when there is no account, or no challenge."""
        challenge = pick(parse_challenges(response.headers_named("www-authenticate")))
        if challenge is None or not self._username:
            return False
        if self._signer is None or self._signer.scheme != challenge.scheme:
            self._signer = build_signer(self._username, self._password, challenge)
        else:
            self._signer.accept(challenge)
        return True

    async def _exchange(self, method: str, uri: str, headers: dict[str, str]) -> RtspResponse:
        sequence = await self._send(method, uri, headers)
        while True:
            message = await asyncio.wait_for(self._read_message(), self.timeout)
            if isinstance(message, RtspResponse) and message.header("cseq") == str(sequence):
                return message

    async def _send(self, method: str, uri: str, headers: dict[str, str]) -> int:
        if self._writer is None:
            msg = f"not connected to {self.host}"
            raise RtspError(msg)
        self._writer.write(self._message(method, uri, headers))
        await self._writer.drain()
        return self._sequence

    def _message(self, method: str, uri: str, headers: dict[str, str]) -> bytes:
        self._sequence += 1
        lines = [f"{method} {uri} RTSP/1.0", f"CSeq: {self._sequence}", f"User-Agent: {USER_AGENT}"]
        if self.session is not None:
            lines.append(f"Session: {self.session}")
        if self._signer is not None:
            lines.append(f"Authorization: {self._signer.authorization(method, uri)}")
        lines.extend(f"{name}: {value}" for name, value in headers.items())
        return ("\r\n".join(lines) + "\r\n\r\n").encode()

    def _take_session(self, header: str | None) -> None:
        if not header:
            return
        session, *parameters = (part.strip() for part in header.split(";"))
        self.session = session
        for parameter in parameters:
            name, _, value = parameter.partition("=")
            if name.lower() == "timeout" and value.isdigit():
                self.session_timeout = int(value)

    async def _keep_alive(self) -> None:
        while True:
            await asyncio.sleep(self.session_timeout / 2)
            await self._send(self._keepalive_method, self.url, {})

    async def _read_message(self) -> RtspResponse | Interleaved:
        """Read a frame of media, or a message of the device (a response, or a request)."""
        if self._reader is None:
            msg = f"not connected to {self.host}"
            raise RtspError(msg)
        try:
            first = await self._reader.readexactly(1)
            if first == INTERLEAVED:
                header = await self._reader.readexactly(3)
                return Interleaved(header[0], await self._reader.readexactly(int.from_bytes(header[1:])))
            head = first + await self._reader.readuntil(b"\r\n\r\n")
        except (asyncio.IncompleteReadError, asyncio.LimitOverrunError, ConnectionError) as err:
            msg = f"the connection to {self.host} closed"
            raise RtspError(msg) from err
        start, *lines = head.decode("utf-8", "replace").split("\r\n")
        headers = tuple(
            (name.strip().lower(), value.strip())
            for name, sep, value in (line.partition(":") for line in lines)
            if sep
        )
        length = next(
            (int(value) for name, value in headers if name == "content-length" and value.isdigit()), 0
        )
        body = await self._reader.readexactly(length) if length else b""
        version, _, rest = start.partition(" ")
        code, _, reason = rest.partition(" ")
        if not version.startswith("RTSP/") or not code.isdigit():
            # A request of the device (ANNOUNCE, SET_PARAMETER): no answer is expected of a player
            _LOGGER.debug("Ignored a request of %s: %s", self.host, start)
            return RtspResponse(0, start, headers, body)
        return RtspResponse(int(code), reason, headers, body)
