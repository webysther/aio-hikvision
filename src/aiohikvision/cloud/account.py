"""An account of Hik-Connect for Teams: its token, the pace of its requests, its devices."""

from __future__ import annotations

import asyncio
import ipaddress
import json
import time
from collections import deque
from dataclasses import dataclass
from http import HTTPStatus
from typing import TYPE_CHECKING, Any, Final, Self

import aiohttp
from yarl import URL

from aiohikvision.cloud.statuses import OK, TOKEN_REFUSED, RelayRefused, fault_of
from aiohikvision.isapi.wire.faults import (
    AuthHiccup,
    BadCredentials,
    DeviceRejected,
    NameNotResolved,
    NotIsapi,
    TlsUntrusted,
    Unreachable,
)
from aiohikvision.isapi.wire.scrub import LOG_SCRUBBER, scrubbed_logger
from aiohikvision.models.cloud import CloudDevice, CloudRegion
from aiohikvision.parsers._json import integer, text
from aiohikvision.parsers.cloud import parse_devices

if TYPE_CHECKING:
    from types import TracebackType

_LOGGER = scrubbed_logger(__name__)

ADDRESSES: Final[dict[CloudRegion, str]] = {
    CloudRegion.SINGAPORE: "https://isgp.hikcentralconnect.com",
    CloudRegion.EUROPE: "https://ieu.hikcentralconnect.com",
    CloudRegion.SOUTH_AMERICA: "https://isa.hikcentralconnect.com",
    CloudRegion.NORTH_AMERICA: "https://ius.hikcentralconnect.com",
    CloudRegion.RUSSIA: "https://hikcentralconnectru.com",
}
"""Where the keys of each region are answered."""
_DOMAINS: Final = ("hikcentralconnect.com", "hikcentralconnectru.com")
"""The domains of the cloud: the only ones it may send an account on to."""

TOKEN_PATH: Final = "/api/hccgw/platform/v1/token/get"  # noqa: S105  # a path
DEVICES_PATH: Final = "/api/hccgw/resource/v1/devices/get"
RELAY_PATH: Final = "/api/hccgw/proxy/v1/isapi/proxypass"

REQUESTS_A_SECOND: Final = 5
"""The most the cloud allows an account."""
PACE_WINDOW: Final = 1.1
"""Seconds those requests are spread over: a little more than one, as the way there is not even."""
RENEW_TOKEN_AFTER: Final = 24 * 3600.0
"""Seconds before a new token is asked for. One is valid for seven days, from the clock of the cloud: a
token a day needs no clock of ours to be right."""
DEVICES_A_PAGE: Final = 500
"""The most a page of the list may have."""
REQUEST_TIMEOUT: Final = 30.0
"""Seconds the cloud has to answer, the device behind it included."""


@dataclass(frozen=True, slots=True)
class _Token:
    """What the cloud knows the account by."""

    value: str
    base: str
    """The server of the account."""
    renew_at: float
    """When to ask for another, on the monotonic clock."""


class Pace:
    """Lets a number of requests go in a time, and the next ones once there is room."""

    def __init__(self, requests: int, seconds: float) -> None:
        """Allow ``requests`` in any ``seconds``."""
        self._seconds = seconds
        self._sent: deque[float] = deque(maxlen=requests)
        self._turn = asyncio.Lock()

    async def wait(self) -> None:
        """Wait for the turn of a request, in the order they came."""
        async with self._turn:
            if len(self._sent) == self._sent.maxlen:
                await asyncio.sleep(self._sent[0] + self._seconds - time.monotonic())
            self._sent.append(time.monotonic())


def address_of(region: str) -> str:
    """Return the server of a region, or the address given instead of one.

    ``ValueError`` for anything else, and for an address that would send the keys readable.
    """
    if region in tuple(CloudRegion):
        return ADDRESSES[CloudRegion(region)]
    url = URL(region)
    if url.host and (url.scheme == "https" or (url.scheme == "http" and _is_loopback(url.host))):
        return str(url.origin())
    msg = f"a region is one of {', '.join(CloudRegion)}, or an https:// address"
    raise ValueError(msg)


def _is_loopback(host: str) -> bool:
    """Return whether an address is this machine's own."""
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


class CloudAccount:
    """An account of Hik-Connect for Teams, by the keys of its API.

    Keep one for each account: the devices reached through it share its token and the five
    requests a second the cloud allows. Give it the session of your application; without one it
    opens its own, closed with :meth:`close` (or ``async with``).
    """

    def __init__(
        self,
        app_key: str,
        secret_key: str,
        region: CloudRegion | str,
        *,
        session: aiohttp.ClientSession | None = None,
    ) -> None:
        """Hold the keys; nothing is sent yet. ``region`` may be the address of a server instead."""
        self._base = address_of(region)
        self._session = session
        self._own_session = session is None
        self._token: _Token | None = None
        self._token_lock = asyncio.Lock()
        self._pace = Pace(REQUESTS_A_SECOND, PACE_WINDOW)
        self._refused: BadCredentials | None = None
        self.replace_keys(app_key, secret_key)

    @property
    def session(self) -> aiohttp.ClientSession:
        """Return the session of the account, opening one when it has none."""
        if self._session is None:
            self._session = aiohttp.ClientSession()
        return self._session

    @property
    def address(self) -> URL:
        """Return the server of its region."""
        return URL(self._base)

    @property
    def refused(self) -> BadCredentials | None:
        """The refusal of its keys, which stopped every request; None while there is none."""
        return self._refused

    @property
    def secrets(self) -> tuple[str, str]:
        """Its keys, to keep out of what is shown."""
        return self._app_key, self._secret_key

    def replace_keys(self, app_key: str, secret_key: str) -> None:
        """Install other keys, and start again."""
        LOG_SCRUBBER.remember(app_key, secret_key)
        self._app_key = app_key
        self._secret_key = secret_key
        self._token = None
        self._refused = None

    async def log_in(self) -> None:
        """Get the token of the account, unless it has one that holds."""
        await self._valid_token()

    async def devices(self) -> tuple[CloudDevice, ...]:
        """Return the devices of the account, online or not."""
        found: list[CloudDevice] = []
        page, seen = 1, 0
        while True:
            answer = await self._ask(DEVICES_PATH, {"pageIndex": page, "pageSize": DEVICES_A_PAGE})
            data = answer if isinstance(answer, dict) else {}
            found.extend(parse_devices(data))
            listed = data.get("device")
            here = len(listed) if isinstance(listed, list) else 0
            seen += here
            if not here or seen >= (integer(data.get("totalCount")) or 0):
                return tuple(found)
            page += 1

    async def find(self, wanted: str) -> CloudDevice:
        """Return the device of a serial number (the short one or the one ISAPI gives) or an id.

        ``DeviceRejected`` when the account has none.
        """
        devices = await self.devices()
        for device in devices:
            if device.is_called(wanted):
                return device
        msg = f"none of the {len(devices)} devices of the account has this serial number or id"
        raise DeviceRejected(msg, HTTPStatus.NOT_FOUND)

    async def relay(
        self,
        device: CloudDevice,
        method: str,
        path: str,
        *,
        content_type: str,
        body: str = "",
        limits: aiohttp.ClientTimeout | None = None,
    ) -> str:
        """Send an ISAPI request to a device of the account; return its answer, whatever it says."""
        answer = await self._ask(
            RELAY_PATH,
            {"method": method, "url": path, "id": device.id, "contentType": content_type, "body": body},
            limits,
        )
        if answer is None:
            return ""
        return answer if isinstance(answer, str) else json.dumps(answer)

    async def close(self) -> None:
        """Close the session the account opened; one it was given stays open."""
        if self._own_session and self._session is not None:
            await self._session.close()
            self._session = None

    async def __aenter__(self) -> Self:
        """Use the account in ``async with``."""
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Close the session the account opened."""
        await self.close()

    def __repr__(self) -> str:
        """Show where the account lives, never its keys."""
        return f"<CloudAccount {self.address.host}>"

    # --------------------------------------------------------------- requests

    async def _ask(
        self, path: str, document: dict[str, Any], limits: aiohttp.ClientTimeout | None = None
    ) -> object:
        """Send a request of the account, once more when only its token was refused.

        The cloud did nothing with a request it refuses so: sending it again is safe.
        """
        token = await self._valid_token()
        try:
            return await self._post(token.base, path, document, limits, token=token.value)
        except RelayRefused as err:
            if err.code not in TOKEN_REFUSED:
                raise
        token = await self._valid_token(refused=token)
        try:
            return await self._post(token.base, path, document, limits, token=token.value)
        except RelayRefused as err:
            if err.code not in TOKEN_REFUSED:
                raise
            msg = "the cloud refuses the token it has just given"
            raise AuthHiccup(msg) from err

    async def _valid_token(self, refused: _Token | None = None) -> _Token:
        """Return the token, asking for one when there is none, it is old, or it is the one ``refused``."""
        async with self._token_lock:
            if self._refused is not None:
                raise self._refused
            token = self._token
            if token is None or token is refused or time.monotonic() >= token.renew_at:
                token = self._token = await self._new_token()
            return token

    async def _new_token(self) -> _Token:
        """Ask for a token with the keys."""
        keys = {"appKey": self._app_key, "secretKey": self._secret_key}
        answer = await self._post(self._base, TOKEN_PATH, keys)
        data = answer if isinstance(answer, dict) else {}
        value = text(data.get("accessToken"))
        if value is None:
            msg = "the cloud gave no token"
            raise NotIsapi(msg)
        LOG_SCRUBBER.remember(value)
        server = self._server(text(data.get("areaDomain")))
        _LOGGER.debug("Logged in to %s, served by %s", self.address.host, URL(server).host)
        return _Token(value, server, time.monotonic() + RENEW_TOKEN_AFTER)

    def _server(self, sent_to: str | None) -> str:
        """Return the server the cloud sends the account to, when it is one of the cloud's own.

        The token and the documents of the devices go there: no answer may send them elsewhere.
        """
        if sent_to is None:
            return self._base
        try:
            url = URL(sent_to).origin()
        except ValueError:
            url = URL()
        host = url.host or ""
        ours = url.scheme == "https" and any(host == own or host.endswith(f".{own}") for own in _DOMAINS)
        if not ours and url != self.address:
            msg = "the cloud sends the account to a server that is not its own"
            raise NotIsapi(msg)
        return str(url)

    async def _post(
        self,
        base: str,
        path: str,
        document: dict[str, Any],
        limits: aiohttp.ClientTimeout | None = None,
        *,
        token: str | None = None,
    ) -> object:
        """Send a request in its turn; return the ``data`` of its answer, or raise what it was refused with.

        Refused keys stop the account until they are replaced.
        """
        keys = self.secrets
        await self._pace.wait()
        try:
            async with self.session.post(
                URL(base + path, encoded=True),
                json=document,
                headers={"Token": token} if token is not None else None,
                timeout=limits or aiohttp.ClientTimeout(total=REQUEST_TIMEOUT),
                allow_redirects=False,
            ) as response:
                status, payload = response.status, await response.read()
        except aiohttp.ClientConnectorCertificateError as err:
            raise TlsUntrusted(str(err)) from err
        except aiohttp.ClientConnectorDNSError as err:
            raise NameNotResolved(URL(base).host or "") from err
        except (aiohttp.ClientError, TimeoutError, OSError) as err:
            msg = f"{type(err).__name__}: {err}"
            raise Unreachable(msg) from err
        try:
            return _data_of(status, payload)
        except BadCredentials as err:
            if keys == self.secrets:  # not replaced meanwhile
                self._refused = err
                _LOGGER.warning(
                    "%s refused the keys of the account (%s); its requests stop until they are replaced",
                    self.address.host,
                    err,
                )
            raise


def _data_of(status: int, payload: bytes) -> object:
    """Return the ``data`` of an answer of the cloud, or raise the fault it is."""
    try:
        answer = json.loads(payload)
    except ValueError:
        answer = None
    code = text(answer.get("errorCode")) if isinstance(answer, dict) else None
    if code is None:
        msg = f"HTTP {status} from the cloud"
        if status == HTTPStatus.TOO_MANY_REQUESTS or status >= HTTPStatus.INTERNAL_SERVER_ERROR:
            raise Unreachable(msg)
        raise NotIsapi(msg)
    if code != OK:
        raise fault_of(code, text(answer.get("message")))
    return answer.get("data")
