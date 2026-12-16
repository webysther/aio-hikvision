"""The official way: the API of Hik-Connect for Teams, by the keys of an account of that product.

It relays documents only: no event stream, no live video, no two-way audio. The cloud allows an
account five requests a second, which every device of it shares: a device takes several seconds to
connect. Written from what Hikvision documents; nobody is known to have used it here with a real account.
"""

from __future__ import annotations

import asyncio
import json
import time
from dataclasses import dataclass
from http import HTTPStatus
from typing import TYPE_CHECKING, Any, Final

from yarl import URL

from aiohikvision.cloud._requests import safe_address, send
from aiohikvision.cloud.routes import CloudRoute
from aiohikvision.cloud.statuses import OK, TOKEN_REFUSED, RelayRefused, fault_of
from aiohikvision.isapi.wire.faults import AuthHiccup, BadCredentials, NotIsapi, Unreachable
from aiohikvision.isapi.wire.scrub import LOG_SCRUBBER, scrubbed_logger
from aiohikvision.models.cloud import CloudDevice, CloudRegion
from aiohikvision.parsers._json import integer, text
from aiohikvision.parsers.cloud import parse_devices

if TYPE_CHECKING:
    import aiohttp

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

RENEW_TOKEN_AFTER: Final = 24 * 3600.0
"""Seconds before a new token is asked for. One is valid for seven days, from the clock of the cloud: a
token a day needs no clock of ours to be right."""
DEVICES_A_PAGE: Final = 500
"""The most a page of the list may have."""


@dataclass(frozen=True, slots=True)
class _Token:
    """What the cloud knows the account by."""

    value: str
    base: str
    """The server of the account."""
    renew_at: float
    """When to ask for another, on the monotonic clock."""


def address_of(region: str) -> str:
    """Return the server of a region, or the address given instead of one.

    ``ValueError`` for anything else, and for an address that would send the keys readable.
    """
    if region in tuple(CloudRegion):
        return ADDRESSES[CloudRegion(region)]
    if (address := safe_address(region)) is not None:
        return address
    msg = f"a region is one of {', '.join(CloudRegion)}, or an https:// address"
    raise ValueError(msg)


class HikConnectTeams(CloudRoute):
    """Through the API of Hik-Connect for Teams, with the ``appKey`` and ``secretKey`` of an account.

    ``CloudAccount(app_key, secret_key, HikConnectTeams(CloudRegion.EUROPE))``.
    """

    title = "Hik-Connect for Teams"
    untried = True

    def __init__(self, region: CloudRegion | str) -> None:
        """Take the region the account was made in; ``region`` may be the address of a server instead."""
        super().__init__()
        self._base = address_of(region)
        self._token: _Token | None = None
        self._token_lock = asyncio.Lock()

    @property
    def address(self) -> URL:
        """The server of its region."""
        return URL(self._base)

    def forget(self) -> None:
        """Forget the token."""
        self._token = None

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

    async def relay(
        self,
        device: CloudDevice,
        method: str,
        path: str,
        *,
        content_type: str,
        body: str = "",
        limits: aiohttp.ClientTimeout | None = None,
        channel: int = 1,  # noqa: ARG002  # this cloud does not ask for it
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
            self.account.raise_if_refused()
            token = self._token
            if token is None or token is refused or time.monotonic() >= token.renew_at:
                token = self._token = await self._new_token()
            return token

    async def _new_token(self) -> _Token:
        """Ask for a token with the keys."""
        app_key, secret_key = self.account.secrets
        answer = await self._post(self._base, TOKEN_PATH, {"appKey": app_key, "secretKey": secret_key})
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
        keys = self.account.secrets
        await self.pace.wait()
        status, payload = await send(
            self.account.session,
            "POST",
            URL(base + path, encoded=True),
            json=document,
            headers={"Token": token} if token is not None else None,
            limits=limits,
        )
        try:
            return _data_of(status, payload)
        except BadCredentials as err:
            self.account.refuse(keys, err)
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
