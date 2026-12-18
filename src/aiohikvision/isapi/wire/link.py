# Copyright (c) 2026 yannik2480, MIT License
"""A single authenticated connection to one ISAPI endpoint."""

from __future__ import annotations

import asyncio
import ipaddress
import json
import ssl
import time
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager, suppress
from contextvars import ContextVar
from dataclasses import dataclass, field
from http import HTTPStatus
from typing import Any, TypedDict
from urllib.parse import quote

import aiohttp
from aiohttp.http_exceptions import BadStatusLine
from multidict import CIMultiDictProxy
from yarl import URL

from aiohikvision.auth.digest import (
    BasicSigner,
    DigestSigner,
    Signer,
    build_signer,
    parse_challenges,
    pick,
)
from aiohikvision.auth.session import (
    SESSION_CAPABILITIES,
    SESSION_LOGIN,
    SessionChallenge,
    SessionSigner,
    login_document,
    session_cookie,
)
from aiohikvision.cgi.documents import STREAMS, CgiDialect
from aiohikvision.cgi.paths import CGI_PROBE_PATH
from aiohikvision.errors import CONFIRM_URL, HikvisionError
from aiohikvision.isapi.wire.faults import (
    AuthHiccup,
    BadCredentials,
    DeviceRejected,
    DeviceStatus,
    Forbidden,
    InsecureAuth,
    LockedOut,
    NameNotResolved,
    NotIsapi,
    TlsUntrusted,
    Unavailable,
    Unreachable,
    Unsupported,
    classify,
    detail,
    is_lock,
    may_work_later,
    read_status,
    refused_now,
)
from aiohikvision.isapi.wire.scrub import LOG_SCRUBBER, scrubbed_logger
from aiohikvision.isapi.wire.xmlview import XmlError, XmlNode, decode, parse

_LOGGER = scrubbed_logger(__name__)

PROBE_PATH = "/ISAPI/System/deviceInfo"
_AS_WRITTEN: ContextVar[bool] = ContextVar("as_written", default=False)
"""Whether the requests of this task go by their path as written (:func:`as_written`)."""
CGI_TRIED_WRITES = "/MotionDetection/"
"""What was written by CGI on real devices: the switch of the motion detection."""
# One request at a time: digest nonce counts then reach the device in order.
MAX_PARALLEL = 1
# How long a command that waits for a person keeps its turn: enough to reach the device, signed
# again if it must be, before the next request is signed. Seconds.
HANDED_OVER_WITHIN = 1.0
# Devices refuse a valid digest now and then, e.g. when another client of the same account
# makes them issue a new nonce. Credentials that worked before therefore get a second chance:
# the first refused call pauses the link, the next refused call blocks it. A real password
# change costs at most three failed logins, below the device's login lock.
HICCUPS_BEFORE_BLOCK = 2
HICCUP_PAUSE = 20.0
# Failed logins left to the person who types the password: once the device says only this
# many remain before it locks the account, the link stops at once instead of retrying.
LOGIN_ATTEMPTS_KEPT = 2
# Seconds before each new try of a document a connection needs, while the device says it is
# busy: long enough for a picture or a restarting service to end, short next to the minute Home
# Assistant gives a setup. No device was measured.
BUSY_WAITS = (0.5, 1.0, 2.0)
# Seconds a lockout holds when the device does not say how long.
LOCK_FALLBACK = 1800.0


@contextmanager
def as_written() -> Iterator[None]:
    """Send the requests of this task by their path as written, whatever the device was found to speak.

    An ISAPI path is not given its CGI name on a device of before ISAPI, nor its answer turned into
    ISAPI's, and a device without ISAPI is not tried in CGI instead: what a path answers is what the
    device answers to it. For a tool that maps a device (``aiohikvision api``), never for a user of the
    library. The other tasks keep the link as it is.
    """
    token = _AS_WRITTEN.set(True)
    try:
        yield
    finally:
        _AS_WRITTEN.reset(token)


def _unreadable_reply(err: aiohttp.ClientResponseError) -> HikvisionError:
    """The fault of an answer aiohttp could not parse: a refusal, or a device out of reach.

    Old DVRs refuse a request they do not know with ``HTTP/1.1 -1 Custom error``: what aiohttp's
    parser says of that line is one of the causes of its error, at no fixed depth.
    """
    cause: BaseException | None = err
    while cause is not None:
        if isinstance(cause, BadStatusLine):
            return DeviceRejected("bad status line", err.status)
        cause = cause.__cause__
    return Unreachable(f"{type(err).__name__}: {err}")


def _describe_challenges(headers: list[str]) -> str:
    """The authentication a device offers, without nonces or other values."""
    offered = [
        " ".join(
            part
            for part in (
                challenge.scheme,
                challenge.params.get("algorithm"),
                f"qop={challenge.params['qop']}" if "qop" in challenge.params else None,
                "opaque" if "opaque" in challenge.params else None,
                "stale" if challenge.stale else None,
            )
            if part
        )
        for challenge in parse_challenges(headers)
    ]
    return ", ".join(offered) or "no challenge"


def _describe_signer(signer: Signer | None) -> str:
    """The authentication a request was sent with, for the warning of a refused login."""
    if isinstance(signer, DigestSigner):
        return f"digest {signer.algorithm or 'without algorithm'}"
    if isinstance(signer, SessionSigner):
        return "a web session"
    return signer.scheme if signer is not None else "an unsigned request"


def _session_challenge(payload: bytes) -> SessionChallenge | None:
    """The challenge of a ``SessionLoginCap``; None when the answer is not one."""
    try:
        root = parse(payload)
    except XmlError:
        return None
    session_id = root.text("sessionID")
    challenge = root.text("challenge")
    if root.name != "SessionLoginCap" or not session_id or not challenge:
        return None
    return SessionChallenge(
        session_id=session_id,
        challenge=challenge,
        iterations=root.numeric("iterations") or 1,
        irreversible=root.flag("isIrreversible") or False,
        salt=root.text("salt") or "",
        salt2=root.text("salt2") or "",
        version=root.text("sessionIDVersion"),
    )


def _describe_status(status: DeviceStatus) -> str:
    """What the device said in the body of a refusal, without the fields it left out."""
    said = {
        "status": status.status_string,
        "sub status": status.sub_status,
        "lock": status.lock_state,
        "logins left": status.retries_left,
        "unlock in": status.unlock_seconds,
    }
    return ", ".join(f"{key} {value}" for key, value in said.items() if value is not None) or ("nothing more")


class TlsOptions(TypedDict, total=False):
    """The TLS argument of a request: absent, the session's own settings apply."""

    ssl: ssl.SSLContext
    """The TLS context of the link's HTTPS requests."""


@dataclass(frozen=True, slots=True)
class Endpoint:
    """Where a device is reached."""

    host: str
    """A host name or an IPv4 or IPv6 address, without brackets."""
    port: int
    """The TCP port of its web server (80, 443 or another the device was set to)."""
    scheme: str = "http"
    """``http`` or ``https``."""

    @property
    def base(self) -> str:
        """The URL every path is appended to: ``http://192.0.2.10:80``, IPv6 hosts in brackets."""
        host = self.host
        try:
            if ipaddress.ip_address(host).version == 6:
                host = f"[{host}]"
        except ValueError:
            pass
        return f"{self.scheme}://{host}:{self.port}"


@dataclass(slots=True)
class Reply:
    """The answer of a device to one request, read in full."""

    status: int
    """The HTTP status, a success (2xx): :meth:`IsapiLink.call` raises a fault for any other."""
    content_type: str
    """The ``Content-Type`` header; empty when the device sent none."""
    body: bytes
    """The whole body, as it came."""
    elapsed_ms: float
    """Milliseconds from the first attempt to the answer, a retry after a stale nonce included."""

    @property
    def text(self) -> str:
        """The body as text, decoded as :func:`~aiohikvision.isapi.wire.xmlview.decode` does."""
        return decode(self.body)

    def xml(self) -> XmlNode:
        """Parse the body as XML; raise :class:`~aiohikvision.isapi.wire.xmlview.XmlError` when it is not."""
        return parse(self.body)

    def json(self) -> Any:
        """Parse the body as JSON; raise :class:`ValueError` when it is not."""
        return json.loads(self.text)


@dataclass(slots=True)
class LinkStats:
    """Counters of an :class:`IsapiLink`, for diagnostics."""

    requests: int = 0
    """Requests sent through :meth:`IsapiLink.call`, whatever their answer."""
    failures: int = 0
    """Requests that failed to get an answer or were refused for their authentication."""
    last_success: float | None = None
    """When a request was last answered, on the :func:`time.monotonic` clock; None before the first."""
    last_error: str | None = None
    """The class name of the last fault (``Unreachable``, ``BadCredentials``…); None before the first."""
    latency_ms: dict[str, float] = field(default_factory=dict)
    """The milliseconds the last answer of each path took, by path without its query."""


class IsapiLink:
    """Serialises access to one device and owns its authentication state."""

    speaks_sdk = False
    """Whether it goes through port 8000, whose own commands do more than ISAPI (:mod:`aiohikvision.sdk`)."""
    carries_streams = True
    """Whether :meth:`open_stream` and :meth:`open_upload` reach the device: not through port 8000
    (:mod:`aiohikvision.sdk`) nor the cloud (:mod:`aiohikvision.cloud`)."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        endpoint: Endpoint,
        username: str,
        password: str,
        *,
        request_timeout: float = 15,
        write_timeout: float = 20,
        connect_timeout: float = 10,
        trusted: bool = False,
        ssl_context: ssl.SSLContext | None = None,
        session_login: bool = False,
        allow_basic_over_http: bool = False,
    ) -> None:
        """Reach the device at ``endpoint`` through ``session``, with an account of the device.

        ``trusted``: the credentials are stored ones that worked before, not a new login. A refusal
        of theirs may then be passing, and gets the second chance a mistyped password does not.

        ``ssl_context``: the TLS context of an HTTPS endpoint, in place of the TLS settings of the
        session. Without it those apply as they are, so a session made not to verify the
        self-signed certificates of devices keeps working. Over plain HTTP it says nothing.

        ``session_login``: log in as the device's web page does (:mod:`aiohikvision.auth.session`)
        even when it offers digest. Without it, the link logs in so only when the device offers
        no HTTP authentication it can use safely.

        ``allow_basic_over_http``: send basic authentication over plain HTTP to a device that
        offers nothing else, not even a web session login, instead of refusing it with
        :class:`InsecureAuth`. The password then travels readable: a warning says so, once. Digest
        and the web session login still come first, and a link that proved digest never sends it.
        """
        self._session = session
        self.endpoint = endpoint
        # Left empty rather than given a default: any value would replace the session's settings.
        self._tls: TlsOptions = {}
        if ssl_context is not None and endpoint.scheme == "https":
            self._tls["ssl"] = ssl_context
        self._username = username
        self._password = password
        self._signer: Signer | None = None
        # Scheme of the first accepted signature; a later challenge may not weaken it.
        self._pinned: str | None = None
        self._auth_checked = False
        self._session_login = session_login
        self._allow_basic_over_http = allow_basic_over_http
        self._warned_basic_over_http = False
        # A device of before ISAPI: what CGI names its own way goes and comes by those names.
        self._cgi: CgiDialect | None = None
        self._said_untried_by_cgi = False
        self._blocked: HikvisionError | None = None
        # Monotonic time a lockout lifts (None: the block is permanent, like bad credentials).
        self._blocked_until: float | None = None
        self._worked = trusted
        self._hiccups = 0
        self._quiet_until = 0.0
        self._gate = asyncio.Semaphore(MAX_PARALLEL)
        self._write_lock = asyncio.Lock()
        self._establish_lock = asyncio.Lock()
        self._read_timeout = aiohttp.ClientTimeout(total=request_timeout, connect=connect_timeout)
        self._write_timeout = aiohttp.ClientTimeout(total=write_timeout, connect=connect_timeout)
        self._connect_timeout = connect_timeout
        self.unsupported: set[str] = set()
        # Optional paths that answered 503 twice in a row: asked once a read from then on.
        self._unavailable: set[str] = set()
        # The requests failing now, each logged once (see _note_failure)
        self._failing: set[str] = set()
        # Paths that answered a GET once: a later refusal there is a hiccup, not "unsupported".
        self.served: set[str] = set()
        self.stats = LinkStats()
        LOG_SCRUBBER.remember(username, password)

    # ----------------------------------------------------------------- state

    @property
    def blocked(self) -> HikvisionError | None:
        """The fault that stopped all traffic (bad credentials, lockout), if any."""
        return self._blocked

    @property
    def credentials(self) -> tuple[str, str]:
        """The account of the device: for its RTSP address, or a change that asks for its password.

        Raises :class:`Unsupported` on a link that has none (:mod:`aiohikvision.cloud`).
        """
        return self._username, self._password

    @property
    def secrets(self) -> tuple[str, ...]:
        """What a report of the device must not show: its address and its account."""
        return self.endpoint.host, self._username, self._password

    @property
    def auth_scheme(self) -> str | None:
        """``digest``, ``basic``, ``session``, ``sdk`` or ``cloud``; None before the first request or when the device asks for none."""
        return self._signer.scheme if self._signer else None

    @property
    def cgi(self) -> bool:
        """Whether the device has no ISAPI, and is spoken to by Hikvision's CGI (:mod:`aiohikvision.cgi`)."""
        return self._cgi is not None

    def _announce_cgi(self) -> None:
        """Say once that the link speaks CGI."""
        _LOGGER.info(
            "%s has no ISAPI, only Hikvision's older CGI: what ISAPI added later is missing."
            " A newer firmware may bring it",
            self.endpoint.host,
        )

    def _say_untried_by_cgi(self, path: str) -> None:
        """Say once that what is written by CGI was never tried on a real device.

        The switch of the motion detection was: the project ``hikvision`` has sent it for years.
        """
        if self._said_untried_by_cgi or self.sent_path(path).startswith(CGI_TRIED_WRITES):
            return
        self._said_untried_by_cgi = True
        _LOGGER.warning(
            "Changing a device of before ISAPI (%s) was never tried on a real one, it follows what Hikvision"
            " documents: check on the device that it did what you asked, and tell us whether it worked (%s)",
            path,
            CONFIRM_URL,
        )

    def replace_credentials(self, username: str, password: str) -> None:
        """Install new credentials and lift a credential block."""
        LOG_SCRUBBER.remember(username, password)
        self._username = username
        self._password = password
        self._signer = None
        self._pinned = None
        self._auth_checked = False
        self._blocked = None
        self._blocked_until = None
        self._worked = False
        self._hiccups = 0
        self._quiet_until = 0.0

    def _lock(self, fault: LockedOut) -> LockedOut:
        """Block the link until the lockout should have lifted."""
        wait = fault.retry_after if fault.retry_after and fault.retry_after > 0 else LOCK_FALLBACK
        self._blocked = fault
        self._blocked_until = time.monotonic() + wait
        return fault

    def raise_if_blocked(self) -> None:
        """Raise the standing block; an expired lockout is cleared for one new attempt.

        Also for the other protocols of the device that log in with the link's account (RTSP):
        a device counts their failed logins with those of ISAPI before it locks the account.
        """
        if self._blocked is None:
            return
        if self._blocked_until is not None and time.monotonic() >= self._blocked_until:
            self._blocked = None
            self._blocked_until = None
            self._signer = None
            self._auth_checked = False
            return
        raise self._blocked

    def _check_open(self) -> None:
        """Raise instead of sending while the link is blocked or pausing after a refusal."""
        self.raise_if_blocked()
        if time.monotonic() < self._quiet_until:
            raise AuthHiccup("pausing after a refused request")

    # ------------------------------------------------------------ transport

    def sent_path(self, path: str) -> str:
        """Return the path a request goes by: its CGI name on a device of before ISAPI."""
        dialect = self._dialect()
        return dialect.path(path) if dialect else path

    def _dialect(self) -> CgiDialect | None:
        """Return how the device is spoken to: CGI's dialect, or None (ISAPI, or a path as written)."""
        return None if _AS_WRITTEN.get() else self._cgi

    def _url(self, path: str) -> URL:
        """The URL of a path, kept as written: ids in it are already escaped (``parsers.ids``)."""
        return URL(self.endpoint.base + path, encoded=True)

    async def _raw(
        self,
        method: str,
        path: str,
        headers: dict[str, str],
        body: bytes | None,
        limits: aiohttp.ClientTimeout,
    ) -> tuple[int, CIMultiDictProxy[str], bytes]:
        """Send one request as it is; the status, headers and body of the answer.

        The errors of aiohttp become the library's faults, so callers tell an untrusted certificate,
        an unknown name and a device that does not answer apart.
        """
        try:
            async with self._session.request(
                method,
                self._url(path),
                headers=headers,
                data=body,
                timeout=limits,
                allow_redirects=False,
                **self._tls,
            ) as response:
                payload = await response.read()
                return response.status, response.headers, payload
        except aiohttp.ClientConnectorCertificateError as err:
            raise TlsUntrusted(str(err)) from err
        except aiohttp.ClientSSLError as err:
            # A handshake failure without a certificate verdict (e.g. HTTPS sent to an HTTP
            # port) says nothing about trust: the address does not speak TLS.
            raise Unreachable(f"TLS handshake failed: {err}") from err
        except aiohttp.ClientConnectorDNSError as err:
            raise NameNotResolved(self.endpoint.host) from err
        except aiohttp.ClientResponseError as err:
            raise _unreadable_reply(err) from err
        except (aiohttp.ClientError, TimeoutError, OSError) as err:
            raise Unreachable(f"{type(err).__name__}: {err}") from err

    async def _establish(self) -> None:
        """Learn the authentication scheme with one unauthenticated request."""
        async with self._establish_lock:
            if self._auth_checked:
                return
            if self._session_login:
                await self._log_in_to_session()
                self._auth_checked = True
                return
            status, headers, payload = await self._raw("GET", PROBE_PATH, {}, None, self._read_timeout)
            if status == 404:
                cgi = await self._raw("GET", CGI_PROBE_PATH, {}, None, self._read_timeout)
                if cgi[0] in (200, 401):
                    self._cgi = CgiDialect()
                    self._announce_cgi()
                    status, headers, payload = cgi
            ctype = headers.get("Content-Type", "")
            if status == 200:
                head = payload.lstrip()[:64].lower()
                looks_xml = "xml" in ctype or head.startswith(b"<?xml")
                if "html" in ctype or head.startswith((b"<html", b"<!doctype")) or not looks_xml:
                    raise NotIsapi(f"unexpected content type {ctype}")
                _LOGGER.warning(
                    "%s answers without authentication; consider enabling it on the device",
                    self.endpoint.host,
                )
                self._signer = None
            elif status == 401:
                chosen = pick(parse_challenges(headers.getall("WWW-Authenticate", [])))
                if chosen is None:
                    status_block = read_status(decode(payload))
                    if is_lock(status_block):
                        raise self._lock(LockedOut("device reports a lock", status_block.unlock_seconds))
                    if not await self._log_in_to_session_instead():
                        raise NotIsapi("no usable authentication challenge")
                else:
                    self._refuse_downgrade(chosen.scheme)
                    if chosen.scheme == BasicSigner.scheme and self.endpoint.scheme != "https":
                        await self._basic_over_http()
                    else:
                        self._signer = build_signer(self._username, self._password, chosen)
            elif status in (301, 302, 307, 308):
                raise NotIsapi("redirected; try HTTPS")
            elif status == 404 or ("html" in ctype and status != HTTPStatus.SERVICE_UNAVAILABLE):
                raise NotIsapi(f"HTTP {status}")
            else:
                raise Unreachable(f"HTTP {status} during authentication probe")
            self._auth_checked = True

    def _refuse_downgrade(self, scheme: str) -> None:
        """Never leave digest once it worked, whatever the link allows."""
        if self._pinned == DigestSigner.scheme and scheme != DigestSigner.scheme:
            _LOGGER.warning(
                "%s now asks for %s although digest worked before; not sending the password",
                self.endpoint.host,
                scheme,
            )
            raise InsecureAuth(f"{scheme} offered after digest worked")

    async def _basic_over_http(self) -> None:
        """Answer a device that offers only basic over plain HTTP, which sends the password readable.

        Its web session login comes first (the password never travels); basic itself only when
        the link was allowed to send it, else :class:`InsecureAuth`.
        """
        if await self._log_in_to_session_instead():
            return
        if not self._allow_basic_over_http:
            _LOGGER.warning(
                "%s only offers basic authentication over plain HTTP, which would send the "
                "password unencrypted; use HTTPS or set the device's web authentication to digest",
                self.endpoint.host,
            )
            raise InsecureAuth("basic authentication over plain HTTP")
        if not self._warned_basic_over_http:
            self._warned_basic_over_http = True
            _LOGGER.warning(
                "%s only offers basic authentication over plain HTTP: the password travels "
                "readable to anyone on the network; use HTTPS or set the device's web "
                "authentication to digest",
                self.endpoint.host,
            )
        signer = BasicSigner(self._username, self._password)
        # The header encodes the account without hiding it: masked as the password is.
        LOG_SCRUBBER.remember(signer.authorization("GET", PROBE_PATH).removeprefix("Basic "))
        self._signer = signer

    async def _log_in_to_session_instead(self) -> bool:
        """Log in as the web page does, for a device that offers no usable HTTP authentication.

        False when the device has no web session login either. Never after digest worked: the
        link does not leave digest for anything else.
        """
        if self._pinned not in (None, SessionSigner.scheme):
            return False
        return await self._log_in_to_session(required=False)

    async def _log_in_to_session(self, *, required: bool = True) -> bool:
        """Answer the device's session challenge and keep the cookie it hands out.

        The challenge is asked for without credentials; the answer is the password hashed
        with it, never the password. A refused answer counts as a failed login, so it blocks
        the link as a refused digest does. ``required``: a device without a session login is
        a fault, else False.
        """
        query = f"?username={quote(self._username, safe='')}"
        status, _, payload = await self._raw(
            "GET", SESSION_CAPABILITIES + query, {}, None, self._read_timeout
        )
        challenge = _session_challenge(payload) if status == 200 else None
        if challenge is None:
            if required:
                raise NotIsapi("no web session login")
            return False
        _LOGGER.debug("%s: logging in to a web session", self.endpoint.host)
        document = login_document(self._username, self._password, challenge)
        status, headers, payload = await self._raw(
            "POST",
            f"{SESSION_LOGIN}?timeStamp={int(time.time())}",
            {"Accept": "*/*", "Content-Type": "application/xml; charset=UTF-8"},
            document.encode("utf-8"),
            self._write_timeout,
        )
        if status == 401:
            refusal = read_status(decode(payload))
            if is_lock(refusal):
                raise self._lock(LockedOut("device reports a lock", refusal.unlock_seconds))
            sent = offered = "a web session login"
            if refusal.retries_left is not None and refusal.retries_left <= LOGIN_ATTEMPTS_KEPT:
                raise self._refuse_credentials(sent, offered, refusal)
            raise self._refused_login(sent, offered, refusal)
        fault = classify(status, decode(payload))
        if fault is not None:
            raise fault
        session_id = None
        with suppress(XmlError):
            session_id = parse(payload).text("sessionID")
        cookie = session_cookie(headers.getall("Set-Cookie", []), session_id)
        if cookie is None:
            raise NotIsapi("the web session login handed out no session")
        LOG_SCRUBBER.remember(cookie.partition("=")[2])
        self._signer = SessionSigner(cookie)
        return True

    async def call(
        self,
        method: str,
        path: str,
        *,
        body: bytes | str | None = None,
        content_type: str = "application/xml; charset=UTF-8",
        answer_within: float | None = None,
        waits_for_someone: bool = False,
    ) -> Reply:
        """Send one request, handling digest nonce refresh. Raises a HikvisionError on errors.

        ``answer_within`` (seconds) replaces the link's own timeout for a request the device
        takes long to answer, such as a picture it processes before it answers.
        ``waits_for_someone`` lets the other requests pass meanwhile: a command that changes
        nothing and only waits for a person (a finger on the reader) must not keep a door shut.
        """
        self.raise_if_blocked()
        payload = body.encode("utf-8") if isinstance(body, str) else body
        limits = self._write_timeout if method != "GET" else self._read_timeout
        if answer_within is not None:
            limits = aiohttp.ClientTimeout(total=answer_within, connect=self._connect_timeout)
        dialect = self._dialect()
        if dialect:
            await self._prepare_cgi(dialect, method, path)

        try:
            try:
                reply = await self._send(
                    method, path, payload, content_type, limits, alone=not waits_for_someone
                )
            except Unsupported as err:
                if (
                    method != "GET"
                    or path != PROBE_PATH
                    or self._cgi
                    or _AS_WRITTEN.get()
                    or isinstance(err, Unavailable)
                ):
                    raise
                cgi = await self._cgi_instead(payload, content_type, limits)
                if cgi is None:
                    raise  # the ISAPI path's absence stands
                reply = cgi
        except HikvisionError as err:
            self._note_failure(method, path, err)
            raise
        self._note_answer(method, path)
        return reply

    async def _prepare_cgi(self, cgi: CgiDialect, method: str, path: str) -> None:
        """Learn how the device numbers its streams before one is named; say what was never tried."""
        if cgi.needs_streams(path):
            try:
                await self.call("GET", STREAMS)
            except Unsupported:
                cgi.streams_known = True  # it has no list: they go by ISAPI's numbers
        if method != "GET":
            self._say_untried_by_cgi(path)

    async def _send(
        self,
        method: str,
        path: str,
        payload: bytes | None,
        content_type: str,
        limits: aiohttp.ClientTimeout,
        *,
        alone: bool = True,
    ) -> Reply:
        """Send one request in its turn: through the gate, and the write lock for a write.

        One not sent ``alone`` gives its turn up once the device has it (``HANDED_OVER_WITHIN``).
        """
        if not alone:
            async with self._gate:
                sent = asyncio.create_task(self._authorized(method, path, payload, content_type, limits))
                try:
                    await asyncio.wait({sent}, timeout=HANDED_OVER_WITHIN)
                except asyncio.CancelledError:
                    sent.cancel()
                    raise
            return await sent
        async with self._gate:
            if method == "GET":
                return await self._authorized(method, path, payload, content_type, limits)
            async with self._write_lock:
                return await self._authorized(method, path, payload, content_type, limits)

    async def _cgi_instead(
        self, payload: bytes | None, content_type: str, limits: aiohttp.ClientTimeout
    ) -> Reply | None:
        """Ask who the device is by CGI, after the ISAPI path was missing.

        A device that asks for authentication before it looks the path up answers the probe
        with a challenge, so the missing ISAPI path shows only now. When CGI answers, the
        link keeps to it; else None, and nothing changes.
        """
        self._cgi = CgiDialect()
        try:
            reply = await self._send("GET", PROBE_PATH, payload, content_type, limits)
        except HikvisionError as err:
            self._cgi = None
            _LOGGER.debug("No CGI either: %s", detail(err))
            return None
        self.unsupported.discard(PROBE_PATH)
        self._announce_cgi()
        return reply

    def _note_failure(self, method: str, path: str, err: HikvisionError) -> None:
        """Log the first failure of a request, once until it answers again: a lean debug log.

        Refused logins and lockouts are warned about where they are decided.
        """
        key = f"{method} {path.split('?', maxsplit=1)[0]}"
        if isinstance(err, BadCredentials | LockedOut) or key in self._failing:
            return
        self._failing.add(key)
        _LOGGER.debug(
            "%s on %s: %s (said once, until it answers again)", key, self.endpoint.host, detail(err)
        )

    def _note_answer(self, method: str, path: str) -> None:
        """Log a request that answers again after failing."""
        key = f"{method} {path.split('?', maxsplit=1)[0]}"
        if key in self._failing:
            self._failing.discard(key)
            _LOGGER.debug("%s on %s answers again", key, self.endpoint.host)

    async def _authorized(
        self,
        method: str,
        path: str,
        payload: bytes | None,
        content_type: str,
        limits: aiohttp.ClientTimeout,
    ) -> Reply:
        """Send a request signed, and once more when :meth:`_after_refusal` says it is safe."""
        started = time.monotonic()
        self.stats.requests += 1
        for attempt in range(2):
            # Checked inside the request slot: an earlier request may have blocked the link
            # or reset authentication while this one was waiting.
            self._check_open()
            if not self._auth_checked:
                await self._establish()
            headers = {"Accept": "*/*"}
            if payload is not None:
                headers["Content-Type"] = content_type
            signed = self._signed_state()
            # Sent by its CGI name, but known (served, unsupported, timed) by its own.
            sent = self.sent_path(path)
            dialect = self._dialect()
            body = dialect.body(path, payload) if dialect and payload else payload
            if self._signer is not None:
                headers[self._signer.header] = self._signer.authorization(method, sent)
            try:
                status, answer, data = await self._raw(method, sent, headers, body, limits)
            except HikvisionError as err:
                self.stats.failures += 1
                self.stats.last_error = type(err).__name__
                raise
            if status != 401:
                self._mark_success(signed)
                elapsed = (time.monotonic() - started) * 1000
                self.stats.last_success = time.monotonic()
                self.stats.latency_ms[path.split("?", maxsplit=1)[0]] = round(elapsed, 1)
                ctype = answer.get("Content-Type", "")
                if dialect and method == "GET":
                    data = dialect.answer(path, data)
                return self._finish(method, path, Reply(status, ctype, data, elapsed))
            fault = self._after_refusal(attempt, answer.getall("WWW-Authenticate", []), data, signed)
            if fault is not None:
                self.stats.failures += 1
                self.stats.last_error = type(fault).__name__
                raise fault
        # _after_refusal returns a fault on the second attempt: the loop never runs out
        raise self._blocked or BadCredentials("rejected")  # pragma: no cover

    def _signed_state(self) -> tuple[int, bool] | None:
        """Nonce generation and whether that nonce had worked, at signing time."""
        signer = self._signer
        if isinstance(signer, DigestSigner):
            return signer.generation, signer.nonce_proven
        return None

    def _mark_success(self, signed: tuple[int, bool] | None) -> None:
        """Record that a signed request was answered: the credentials work, and the scheme is pinned."""
        signer = self._signer
        if signer is None:
            return
        self._worked = True
        self._hiccups = 0
        # Digest takes the pin whenever it works, even from an earlier scheme: nothing weaker follows.
        if signer.scheme == DigestSigner.scheme or self._pinned is None:
            self._pinned = signer.scheme
        # A reply to a request signed with an older nonce says nothing about the current one.
        if isinstance(signer, DigestSigner) and signed is not None and signed[0] != signer.generation:
            return
        signer.mark_success()

    def _after_refusal(
        self,
        attempt: int,
        challenges: list[str],
        data: bytes,
        signed: tuple[int, bool] | None,
    ) -> HikvisionError | None:
        """Decide after a 401: None means one more attempt is safe, else the fault to raise."""
        status = read_status(decode(data))
        if is_lock(status):
            return self._lock(LockedOut("device reports a lock", status.unlock_seconds))
        fresh = pick(parse_challenges(challenges))
        signer = self._signer
        stale = fresh is not None and fresh.stale
        if not stale and status.retries_left is not None and status.retries_left <= LOGIN_ATTEMPTS_KEPT:
            # The device counted a failed login and is close to locking the account
            return self._refuse_credentials(
                _describe_signer(signer), _describe_challenges(challenges), status
            )
        if attempt == 0 and isinstance(signer, SessionSigner) and signer.proven:
            # The session expired (the device ends one that is idle): log in again, once.
            self._signer = None
            self._auth_checked = False
            return None
        if attempt == 0 and isinstance(signer, DigestSigner) and signed is not None:
            generation, was_proven = signed
            if generation != signer.generation:
                # Another request already adopted a newer nonce; sign again with it.
                return None
            trusted = self._worked and self._hiccups == 0
            if fresh is not None and fresh.scheme == "digest" and (fresh.stale or was_proven or trusted):
                # The nonce expired or was replaced; the credentials are known to work.
                # Exactly one retry with the fresh challenge.
                signer.accept(fresh)
                return None
            if trusted and not challenges:
                # Some door stations refuse an expired nonce so, without the next one: ask for it.
                self._auth_checked = False
                return None
        return self._refused_login(_describe_signer(signer), _describe_challenges(challenges), status)

    def _refused_login(self, sent: str, offered: str, status: DeviceStatus) -> HikvisionError:
        """The fault of a refused login: a pause for credentials that worked before, else a block.

        ``sent`` and ``offered`` describe the authentication sent and offered, for the warning.
        """
        if self._worked and self._hiccups + 1 < HICCUPS_BEFORE_BLOCK:
            # These credentials worked before: pause, then start over with a fresh challenge
            # instead of giving up on a single refusal.
            self._hiccups += 1
            self._signer = None
            self._auth_checked = False
            self._quiet_until = time.monotonic() + HICCUP_PAUSE
            _LOGGER.warning(
                "%s refused a request although the credentials worked before; trying again later",
                self.endpoint.host,
            )
            return AuthHiccup("refused after a fresh challenge")
        return self._refuse_credentials(sent, offered, status)

    def refuse_credentials(self, reason: str) -> BadCredentials:
        """Block the link because another protocol of the device refused its account (RTSP).

        The device locks the account after a few failed logins, whichever protocol they come
        from: every request stops, as after a refusal of ISAPI, until the credentials are
        replaced (:meth:`replace_credentials`).
        """
        self._blocked = BadCredentials(reason)
        _LOGGER.warning(
            "%s rejected the credentials (%s); all requests stop until they are updated",
            self.endpoint.host,
            reason,
        )
        return self._blocked

    def _refuse_credentials(self, sent: str, offered: str, status: DeviceStatus) -> BadCredentials:
        """Block the link until the credentials are replaced."""
        self._blocked = BadCredentials("credentials rejected after a fresh challenge", status.retries_left)
        # The details stay in the warning: a failed setup leaves no time to enable debug logs.
        _LOGGER.warning(
            "%s rejected the credentials; all requests stop until they are updated "
            "(sent %s; it offers %s and says %s)",
            self.endpoint.host,
            sent,
            offered,
            _describe_status(status),
        )
        return self._blocked

    def _finish(self, method: str, path: str, reply: Reply) -> Reply:
        """Return a reply that is not a fault, else remember an unsupported path or a lockout and raise."""
        fault = classify(reply.status, reply.text if reply.body else "")
        base = path.split("?", maxsplit=1)[0]
        if fault is None:
            if method == "GET":
                self.served.add(base)
            return reply
        if (
            isinstance(fault, Unsupported)
            and not isinstance(fault, Unavailable)
            and not refused_now(method, fault)
        ):
            self._remember_unsupported(path)
        if isinstance(fault, LockedOut):
            self._lock(fault)
        raise fault

    def _remember_unsupported(self, path: str) -> None:
        """Keep a path from being asked again, unless the device served it before: it only failed now.

        A path goes in with its query, which may be all the device does not support
        (``?format=json``): the resource itself, and its other queries, can still be asked for.
        """
        if path not in self.served:  # the paths there have no query
            self.unsupported.add(path)

    # ------------------------------------------------------------ helpers

    def _known_unsupported(self, path: str) -> bool:
        """Whether the path, or its resource without the query, answered unsupported."""
        return path in self.unsupported or path.split("?", maxsplit=1)[0] in self.unsupported

    def _absent(self, path: str, optional: bool) -> bool:
        """Whether an optional read may answer None, i.e. the path never worked."""
        return optional and path.split("?", maxsplit=1)[0] not in self.served

    async def _read(self, path: str, *, optional: bool, needed: bool) -> Reply:
        """GET a document, again while the device says it is busy (``BUSY_WAITS``).

        One ``needed`` is asked for until the waits run out, and then raises a
        :class:`DeviceRejected` that is ``retryable``: never an ``Unsupported``, which a caller
        would take for a device without it. An ``optional`` one is asked for once more, the
        first time only: a device may answer 503 for good of what it does not serve.
        """
        base = path.split("?", maxsplit=1)[0]
        waits = BUSY_WAITS if needed else BUSY_WAITS[:1] if optional and base not in self._unavailable else ()
        for wait in waits:
            try:
                return await self.call("GET", path)
            except (Unavailable, DeviceRejected) as err:
                if not may_work_later(err):
                    raise
            await asyncio.sleep(wait)
        try:
            return await self.call("GET", path)
        except Unavailable as err:
            if needed:
                msg = f"the device is busy: {path} answers 503"
                raise DeviceRejected(msg, HTTPStatus.SERVICE_UNAVAILABLE, "serviceUnavailable") from err
            self._unavailable.add(base)
            raise

    async def read_xml(self, path: str, *, optional: bool = False, needed: bool = False) -> XmlNode | None:
        """GET an XML document. With ``optional`` unsupported or forbidden resources return None.

        A path that answered before is not taken for unsupported later: its errors are raised.
        With ``needed`` a busy device is waited for, and raises if it stays busy: for what
        decides what the device has (:meth:`_read`).
        """
        if optional and self._known_unsupported(path):
            return None
        try:
            reply = await self._read(path, optional=optional, needed=needed)
            return reply.xml()
        except Unsupported:
            if self._absent(path, optional):
                return None
            raise
        except Forbidden:
            if self._absent(path, optional):
                self.unsupported.add(path.split("?", maxsplit=1)[0])
                return None
            raise
        except DeviceRejected as err:
            if self._absent(path, optional) and err.status in (400, 500, 501):
                self.unsupported.add(path.split("?", maxsplit=1)[0])
                return None
            raise
        except XmlError as err:
            if optional:
                return None
            raise NotIsapi(f"{path}: {err}") from err

    async def read_text(self, path: str, *, optional: bool = False) -> str | None:
        """GET a document as text. With ``optional`` unsupported or forbidden resources return None.

        As :meth:`read_xml`, a path that answered before raises its errors.
        """
        if optional and self._known_unsupported(path):
            return None
        try:
            return (await self._read(path, optional=optional, needed=False)).text
        except Unsupported:
            if self._absent(path, optional):
                return None
            raise
        except Forbidden:
            if self._absent(path, optional):
                self.unsupported.add(path.split("?", maxsplit=1)[0])
                return None
            raise
        except DeviceRejected as err:
            if self._absent(path, optional) and err.status in (400, 500, 501):
                self.unsupported.add(path.split("?", maxsplit=1)[0])
                return None
            raise

    async def read_json(self, path: str, *, optional: bool = False) -> Any:
        """GET a JSON document (a path ending in ``?format=json``), as :meth:`read_text`.

        Text that is not JSON raises :class:`~aiohikvision.isapi.wire.faults.NotIsapi`, or returns
        None with ``optional``.
        """
        text = await self.read_text(path, optional=optional)
        if text is None:
            return None
        try:
            # Only the value the text starts with: a DS-KD8003 (V3.7.3) may follow it with the
            # tail of an older answer (``{"enabled": false}ncoding="UTF-8"?>``).
            return json.JSONDecoder().raw_decode(text.lstrip())[0]
        except ValueError as err:
            if optional:
                return None
            raise NotIsapi(f"{path}: invalid JSON") from err

    async def read_bytes(self, path: str) -> Reply:
        """GET a resource whatever its type (a picture, a file), as the whole :class:`Reply`."""
        return await self.call("GET", path)

    async def write_xml(self, path: str, document: str, method: str = "PUT") -> Reply:
        """Send an XML document with ``method`` (``PUT`` by default); raise the device's fault if it refuses."""
        return await self.call(method, path, body=document)

    # ------------------------------------------------------------- streams

    @asynccontextmanager
    async def open_stream(
        self,
        path: str,
        *,
        method: str = "GET",
        body: str | None = None,
        content_type: str = "application/xml; charset=UTF-8",
    ) -> AsyncIterator[aiohttp.ClientResponse]:
        """Open a long-lived authenticated request (event stream, recording download).

        The request slot is held only until the response headers arrive.
        """
        self.raise_if_blocked()
        payload = body.encode("utf-8") if body is not None else None
        timeout = aiohttp.ClientTimeout(total=None, sock_connect=self._connect_timeout)
        for attempt in range(2):
            async with self._gate:
                self._check_open()
                if not self._auth_checked:
                    await self._establish()
                headers = {"Accept": "*/*"}
                if payload is not None:
                    headers["Content-Type"] = content_type
                signed = self._signed_state()
                sent = self.sent_path(path)
                if self._signer is not None:
                    headers[self._signer.header] = self._signer.authorization(method, sent)
                try:
                    response = await self._session.request(
                        method,
                        self._url(sent),
                        headers=headers,
                        data=payload,
                        timeout=timeout,
                        allow_redirects=False,
                        **self._tls,
                    )
                except aiohttp.ClientConnectorCertificateError as err:
                    raise TlsUntrusted(str(err)) from err
                except aiohttp.ClientResponseError as err:
                    raise _unreadable_reply(err) from err
                except (aiohttp.ClientError, TimeoutError, OSError) as err:
                    raise Unreachable(f"{type(err).__name__}: {err}") from err
                if response.status == 401:
                    challenges = response.headers.getall("WWW-Authenticate", [])
                    data = await response.read()
                    response.release()
                    fault = self._after_refusal(attempt, challenges, data, signed)
                    if fault is None:
                        continue
                    raise fault
                if response.status != 200:
                    data = await response.read()
                    response.release()
                    raise classify(response.status, decode(data)) or DeviceRejected(
                        f"HTTP {response.status}", response.status
                    )
                self._mark_success(signed)
            try:
                yield response
            finally:
                response.close()
            return
        # _after_refusal returns a fault on the second attempt: the loop never runs out
        raise self._blocked or BadCredentials("rejected")  # pragma: no cover

    async def open_upload(self, path: str, *, content_type: str = "application/octet-stream") -> Upload:
        """Open a request whose body is sent for as long as it lasts (two-way audio).

        Hikvision devices take it as ``Content-Length: 0``, answer at once and then read the
        rest of the connection as the body, which HTTP clients cannot send: this is plain
        HTTP/1.1 over a socket, signed and refused the same way as every other request.
        """
        self.raise_if_blocked()
        for attempt in range(2):
            async with self._gate:
                self._check_open()
                if not self._auth_checked:
                    await self._establish()
                signed = self._signed_state()
                sent = self.sent_path(path)
                headers = {
                    "Host": URL(self.endpoint.base).raw_authority,
                    "Accept": "*/*",
                    "Content-Type": content_type,
                    "Content-Length": "0",
                }
                if self._signer is not None:
                    headers[self._signer.header] = self._signer.authorization("PUT", sent)
                upload = await self._connect()
                try:
                    status, reply_headers, data = await upload.request("PUT", sent, headers)
                except BaseException:
                    upload.close()
                    raise
                if status == 401:
                    upload.close()
                    challenges = [v for k, v in reply_headers if k.lower() == "www-authenticate"]
                    fault = self._after_refusal(attempt, challenges, data, signed)
                    if fault is None:
                        continue
                    raise fault
                if status != 200:
                    upload.close()
                    raise classify(status, decode(data)) or DeviceRejected(f"HTTP {status}", status)
                self._mark_success(signed)
                return upload
        # _after_refusal returns a fault on the second attempt: the loop never runs out
        raise self._blocked or BadCredentials("rejected")  # pragma: no cover

    async def _connect(self) -> Upload:
        """A socket to the device, with the link's TLS settings."""
        secure = self._tls.get("ssl", self.endpoint.scheme == "https")
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(self.endpoint.host, self.endpoint.port, ssl=secure),
                self._connect_timeout,
            )
        except ssl.SSLCertVerificationError as err:
            raise TlsUntrusted(str(err)) from err
        except ssl.SSLError as err:
            raise Unreachable(f"TLS handshake failed: {err}") from err
        except (TimeoutError, OSError) as err:
            raise Unreachable(f"{type(err).__name__}: {err}") from err
        return Upload(reader, writer, self._connect_timeout)


# Upper bound of the head and of a refusal's body read from a raw upload.
_UPLOAD_REPLY_LIMIT = 64 * 1024
# Data queued for the device beyond this is dropped: the device stopped reading.
UPLOAD_BACKLOG = 16 * 1024


class Upload:
    """An open raw upload: write the body, close when done."""

    def __init__(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter, timeout: float) -> None:
        """Wrap an open connection; ``timeout`` bounds each wait for the device's reply, in seconds."""
        self._reader = reader
        self._writer = writer
        self._timeout = timeout

    async def request(
        self, method: str, path: str, headers: dict[str, str]
    ) -> tuple[int, list[tuple[str, str]], bytes]:
        """Send the head of the request; the status, headers and any body of the reply."""
        lines = [f"{method} {path} HTTP/1.1", *(f"{k}: {v}" for k, v in headers.items())]
        try:
            self._writer.write(("\r\n".join(lines) + "\r\n\r\n").encode())
            await self._writer.drain()
            head = await asyncio.wait_for(self._reader.readuntil(b"\r\n\r\n"), self._timeout)
        except (asyncio.IncompleteReadError, asyncio.LimitOverrunError) as err:
            raise Unreachable(f"no reply to the upload: {type(err).__name__}") from err
        except (TimeoutError, OSError) as err:
            raise Unreachable(f"{type(err).__name__}: {err}") from err
        status_line, *header_lines = head.decode("latin-1").split("\r\n")
        parts = status_line.split(" ", 2)
        if len(parts) < 2 or not parts[0].startswith("HTTP/") or not parts[1].isdigit():
            raise DeviceRejected("unreadable status line", 0)
        reply_headers = [
            (name.strip(), value.strip())
            for name, _, value in (line.partition(":") for line in header_lines if line)
        ]
        status = int(parts[1])
        data = b""
        if status != 200:
            length = next(
                (v for k, v in reply_headers if k.lower() == "content-length" and v.isdigit()),
                "0",
            )
            with suppress(asyncio.IncompleteReadError, TimeoutError, OSError):
                data = await asyncio.wait_for(
                    self._reader.readexactly(min(int(length), _UPLOAD_REPLY_LIMIT)),
                    self._timeout,
                )
        return status, reply_headers, data

    @property
    def closed(self) -> bool:
        """Whether the device ended the upload: it closed the connection."""
        return self._reader.at_eof() or self._writer.is_closing()

    async def wait_closed_by_device(self) -> None:
        """Return once the device closes the connection; anything it sends is skipped."""
        with suppress(OSError):
            while await self._reader.read(1024):
                pass

    def write(self, data: bytes) -> bool:
        """Queue data for the device; False when it was dropped because the device lags."""
        if self._writer.is_closing():
            return False
        transport = self._writer.transport
        if transport.get_write_buffer_size() > UPLOAD_BACKLOG:
            return False
        self._writer.write(data)
        return True

    def close(self) -> None:
        """Close the connection: the device takes it as the end of the body."""
        self._writer.close()
