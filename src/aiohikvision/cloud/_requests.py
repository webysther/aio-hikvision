"""What every way through the cloud shares: the pace of its requests, and how one fails."""

from __future__ import annotations

import asyncio
import ipaddress
import time
from collections import deque
from typing import TYPE_CHECKING, Any, Final

import aiohttp
from yarl import URL

from aiohikvision.isapi.wire.faults import NameNotResolved, TlsUntrusted, Unreachable

if TYPE_CHECKING:
    from collections.abc import Mapping

REQUEST_TIMEOUT: Final = 30.0
"""Seconds the cloud has to answer, the device behind it included."""
REQUESTS_A_SECOND: Final = 5
"""The most the cloud allows an account of Hik-Connect for Teams. Nobody says what it allows one of the
app: it is kept to the same."""
PACE_WINDOW: Final = 1.1
"""Seconds those requests are spread over: a little more than one, as the way there is not even."""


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


def safe_address(address: str) -> str | None:
    """Return the origin of an address credentials may be sent to; None for one they would be readable on.

    Plain HTTP is for this machine only.
    """
    try:
        url = URL(address)
        if url.host and (url.scheme == "https" or (url.scheme == "http" and _is_loopback(url.host))):
            return str(url.origin())
    except ValueError:
        pass
    return None


def _is_loopback(host: str) -> bool:
    """Return whether an address is this machine's own."""
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


async def send(
    session: aiohttp.ClientSession,
    method: str,
    url: URL,
    *,
    limits: aiohttp.ClientTimeout | None = None,
    headers: Mapping[str, str] | None = None,
    **content: Any,  # noqa: ANN401  # params, data or json, as aiohttp takes them
) -> tuple[int, bytes]:
    """Send a request; return its HTTP status and what came, or raise why nothing did."""
    try:
        async with session.request(
            method,
            url,
            headers=headers,
            timeout=limits or aiohttp.ClientTimeout(total=REQUEST_TIMEOUT),
            allow_redirects=False,
            **content,
        ) as response:
            return response.status, await response.read()
    except aiohttp.ClientConnectorCertificateError as err:
        raise TlsUntrusted(str(err)) from err
    except aiohttp.ClientConnectorDNSError as err:
        raise NameNotResolved(url.host or "") from err
    except (aiohttp.ClientError, TimeoutError, OSError) as err:
        msg = f"{type(err).__name__}: {err}"
        raise Unreachable(msg) from err
