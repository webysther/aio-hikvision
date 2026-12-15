"""An ISAPI link whose requests travel through port 8000 (:mod:`aiohikvision.sdk`)."""

from __future__ import annotations

import dataclasses
import re
from contextlib import asynccontextmanager, nullcontext
from http import HTTPStatus
from typing import TYPE_CHECKING, Any, Final, NoReturn

from multidict import CIMultiDict, CIMultiDictProxy

from aiohikvision.errors import ISSUE_URL, HikvisionError
from aiohikvision.isapi.wire.faults import (
    BadCredentials,
    DeviceRejected,
    DeviceStatus,
    LockedOut,
    NotIsapi,
    Unreachable,
    Unsupported,
    detail,
)
from aiohikvision.isapi.wire.link import LOGIN_ATTEMPTS_KEPT, IsapiLink, Upload
from aiohikvision.isapi.wire.scrub import scrubbed_logger
from aiohikvision.sdk.frames import (
    USERNAME_SIZE,
    Command,
    Login,
    Refusal,
    Status,
    isapi_document,
    isapi_request,
    picture_request,
)
from aiohikvision.sdk.session import (
    NOT_THE_PORT,
    Channel,
    LoginRefused,
    log_in,
    open_channel,
    send_command,
)
from aiohikvision.sdk.statuses import fault_of

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    import aiohttp

_LOGGER = scrubbed_logger(__name__)

SDK_PORT: Final = 8000
"""The port a device serves Hikvision's SDK on, unless its settings say another."""
LOG_OUT_WITHIN: Final = 5.0
"""Seconds the device has to answer a logout: closing must not wait for one that is gone."""
_SENT: Final = "a login through port 8000"
_HTTP_STATUS: Final[dict[int, int]] = {
    Status.OK: HTTPStatus.OK,
    Status.BUSY: HTTPStatus.SERVICE_UNAVAILABLE,
    Status.ISAPI_BUSY: HTTPStatus.SERVICE_UNAVAILABLE,
    Status.DEVICE_ERROR: HTTPStatus.INTERNAL_SERVER_ERROR,
}
"""The HTTP status an answer stands for; every other status refuses the request (400)."""
_METHODS: Final = ("GET", "PUT", "POST", "DELETE")
"""The methods that have a command."""
_CARRIED: Final = ("application/xml", "application/json", "text/")
"""The documents a command carries: it has no place for a content type."""

_PICTURE_PATH: Final = re.compile(r"/ISAPI/Streaming/channels/(\d+)/picture")
"""Where ISAPI has the picture of a stream, ``101`` the first of channel 1: the port has a command for it."""
_STREAMS_PER_CHANNEL: Final = 100
_JPEG_START: Final = b"\xff\xd8"

_said_untried: Final[set[str]] = set()
"""What the log already said, once each."""


def _content_type(document: bytes) -> str:
    """Tell the type of a document from its first bytes: the port does not say it."""
    start = document.lstrip()[:1]
    if not start:
        return ""
    if start == b"<":
        return "application/xml"
    return "application/json" if start in b"{[" else "application/octet-stream"


def _headers(content_type: str) -> CIMultiDictProxy[str]:
    """Make the headers of an answer, as HTTP would have them."""
    return CIMultiDictProxy(CIMultiDict({"Content-Type": content_type}))


def _say_untried(method: str) -> None:
    """Say in the log, once for each method or command, that it was never sent to a real device this way."""
    if method in _said_untried:
        return
    _said_untried.add(method)
    _LOGGER.warning(
        "%s through port 8000 was never tried on a real device, only against a test double: check on the "
        "device that it did what you asked, and tell us whether it worked (%s)",
        method,
        ISSUE_URL,
    )


class SdkLink(IsapiLink):
    """Sends the ISAPI requests of a device through its port 8000, in one session it logs in to.

    The picture of a stream is asked for with the port's own command: a DS-KD8003 (V3.7.3) refuses
    the ISAPI one there. What the port does not carry raises
    :class:`~aiohikvision.isapi.wire.faults.Unsupported`: the event stream, downloads, files and the
    two-way audio of ISAPI (the port has a voice of its own: :mod:`aiohikvision.sdk.voice`). The link
    must be closed (:meth:`close`), or its session stays on the device until that ends it.
    """

    speaks_sdk = True
    carries_streams = False

    def __init__(self, *args: Any, **kwargs: Any) -> None:  # noqa: ANN401  # those of IsapiLink
        """Take what :class:`~aiohikvision.isapi.wire.link.IsapiLink` takes."""
        super().__init__(*args, **kwargs)
        self._login: Login | None = None
        # Whether the device wants the second number in the checksum: kept between logins.
        self._adds_second_number = False
        self._closed = False

    @property
    def auth_scheme(self) -> str | None:
        """``sdk`` while logged in, else None."""
        return "sdk" if self._login is not None else None

    async def close(self) -> None:
        """End the session on the device. The link sends nothing after this."""
        async with self._establish_lock:
            self._closed = True
            await self._log_out()

    # ------------------------------------------------------------- session

    async def _establish(self) -> None:
        """Log in, unless a session is open; one that is left over is ended first."""
        async with self._establish_lock:
            if self._auth_checked:
                return
            if self._closed:
                msg = "the link is closed"
                raise Unreachable(msg)
            await self._log_out()
            self._login = await self._log_in()
            self._auth_checked = True

    async def _log_in(self) -> Login:
        """Log in once; a refusal counts towards the device's lock, as any other login of the link."""
        if len(self._username.encode()) > USERNAME_SIZE:
            msg = f"port 8000 takes user names of {USERNAME_SIZE} bytes at most"
            raise BadCredentials(msg)
        limits = self._read_timeout
        try:
            login = await log_in(
                self.endpoint, self._username, self._password, connect=limits.connect, total=limits.total
            )
        except LoginRefused as err:
            raise self._fault_of(err.refusal) from err
        self._worked = True
        self._hiccups = 0
        return dataclasses.replace(login, adds_second_number=self._adds_second_number)

    def _fault_of(self, refusal: Refusal) -> HikvisionError:
        """Say what a refused login means, and stop or pause the link as for HTTP."""
        if refusal.status == Status.LOCKED:
            return self._lock(LockedOut("device reports a lock", refusal.lock_seconds))
        if refusal.status != Status.WRONG_ACCOUNT:
            return DeviceRejected(f"login refused with status {refusal.status:#x}", HTTPStatus.BAD_REQUEST)
        said = DeviceStatus(retries_left=refusal.tries_left)
        if refusal.tries_left is not None and refusal.tries_left <= LOGIN_ATTEMPTS_KEPT:
            return self._refuse_credentials(_SENT, _SENT, said)
        return self._refused_login(_SENT, _SENT, said)

    async def _log_out(self) -> None:
        """End the session, if there is one; a device that does not answer ends it by itself."""
        login, self._login = self._login, None
        self._auth_checked = False
        if login is None:
            return
        try:
            await send_command(
                self.endpoint, login, Command.LOG_OUT, connect=LOG_OUT_WITHIN, total=LOG_OUT_WITHIN
            )
        except HikvisionError as err:
            _LOGGER.debug("%s did not answer the logout: %s", self.endpoint.host, detail(err))

    # ------------------------------------------------------------ requests

    async def _raw(
        self,
        method: str,
        path: str,
        headers: dict[str, str],
        body: bytes | None,
        limits: aiohttp.ClientTimeout,
    ) -> tuple[int, CIMultiDictProxy[str], bytes]:
        """Send one request inside a command, and give its answer the HTTP status it stands for."""
        if method not in _METHODS:
            self._refuse_to_carry(method)
        kind = headers.get("Content-Type", "")
        if body is not None and not kind.startswith(_CARRIED):
            self._refuse_to_carry(kind)
        if method != "GET":
            _say_untried(method)
        if method == "GET" and (found := _PICTURE_PATH.fullmatch(path.partition("?")[0])):
            picture = await self._picture(int(found[1]) // _STREAMS_PER_CHANNEL, limits)
            if picture is not None:
                return HTTPStatus.OK, _headers("image/jpeg"), picture
        status, answer = await self._in_session(Command[method], isapi_request(method, path, body), limits)
        document = isapi_document(answer)
        http_status = _HTTP_STATUS.get(status, HTTPStatus.BAD_REQUEST)
        if http_status != HTTPStatus.OK and not document:
            raise fault_of(status) or NotIsapi(NOT_THE_PORT)
        return http_status, _headers(_content_type(document)), document

    async def _picture(self, channel: int, limits: aiohttp.ClientTimeout) -> bytes | None:
        """Take a picture of a channel with the port's command; None when the device refuses.

        ISAPI is then asked: a recorder numbers its network cameras otherwise for this command.
        """
        status, picture = await self._in_session(Command.PICTURE, picture_request(channel), limits)
        return picture if status == Status.OK and picture.startswith(_JPEG_START) else None

    async def _in_session(
        self, command: int, request: bytes, limits: aiohttp.ClientTimeout
    ) -> tuple[int, bytes]:
        """Send a command, once more when the device only wants another session or checksum."""
        status, answer = await self._command(command, request, limits)
        if await self._renewed(status):
            status, answer = await self._command(command, request, limits)
        return status, answer

    async def _renewed(self, status: int) -> bool:
        """Get the session or the checksum a refusal asks for; False when it is about something else.

        The device did nothing with a command it answers so: sending it once more is safe.
        """
        if status == Status.NO_SESSION:
            self._login = None
            self._auth_checked = False
            await self._establish()
            return True
        if status == Status.BAD_CHECKSUM and self._login is not None:
            self._adds_second_number = not self._adds_second_number
            self._login = dataclasses.replace(self._login, adds_second_number=self._adds_second_number)
            return True
        return False

    def _logged_in(self) -> Login:
        """Return the session of the link."""
        if self._login is None:
            msg = "the link was closed while the request waited"
            raise Unreachable(msg)
        return self._login

    async def _command(
        self, command: int, request: bytes, limits: aiohttp.ClientTimeout
    ) -> tuple[int, bytes]:
        """Send a command in the session of the link."""
        return await send_command(
            self.endpoint, self._logged_in(), command, request, connect=limits.connect, total=limits.total
        )

    @asynccontextmanager
    async def _turn(self, command: int, *, changes: bool) -> AsyncIterator[None]:
        """Wait for the turn of a command of the port, and log in if need be; writes go one at a time."""
        self.raise_if_blocked()
        if changes:
            _say_untried(f"The command {command:#010x}")
        async with self._gate, self._write_lock if changes else nullcontext():
            self._check_open()
            await self._establish()
            yield

    async def command(self, command: int, body: bytes = b"", *, changes: bool = False) -> tuple[int, bytes]:
        """Send a command of the port that is not ISAPI; return the status of its answer, and its body.

        ``changes``: it does something on the device, so it waits for the other writes.
        """
        limits = self._write_timeout if changes else self._read_timeout
        async with self._turn(command, changes=changes):
            return await self._in_session(command, body, limits)

    async def open_channel(
        self, command: int, body: bytes = b"", *, changes: bool = False
    ) -> tuple[int, bytes, Channel]:
        """Send a command whose connection stays open; return its answer's status and body, and the channel.

        The caller closes the channel, whatever the status.
        """
        limits = self._read_timeout
        async with self._turn(command, changes=changes):
            for attempt in range(2):  # pragma: no branch  # the second attempt always leaves it
                status, answer, channel = await open_channel(
                    self.endpoint,
                    self._logged_in(),
                    command,
                    body,
                    connect=limits.connect,
                    total=limits.total,
                )
                if attempt or status not in (Status.NO_SESSION, Status.BAD_CHECKSUM):
                    break
                channel.close()
                await self._renewed(status)
        return status, answer, channel

    def _refuse_to_carry(self, what: str) -> NoReturn:
        """Say what the port does not carry."""
        msg = f"port 8000 does not carry {what}: connect over HTTP for it"
        raise Unsupported(msg)

    @asynccontextmanager
    async def open_stream(
        self,
        path: str,
        *,
        method: str = "GET",  # noqa: ARG002  # the signature of IsapiLink's
        body: str | None = None,  # noqa: ARG002
        content_type: str = "application/xml; charset=UTF-8",  # noqa: ARG002
    ) -> AsyncIterator[aiohttp.ClientResponse]:
        """Refuse: a command has one answer, of a known length."""
        self._refuse_to_carry(f"the stream of {path}")
        yield  # pragma: no cover  # makes it the generator the caller enters

    async def open_upload(
        self,
        path: str,
        *,
        content_type: str = "application/octet-stream",  # noqa: ARG002
    ) -> Upload:
        """Refuse: the two-way audio is sent for as long as it lasts."""
        self._refuse_to_carry(f"the upload to {path}")
