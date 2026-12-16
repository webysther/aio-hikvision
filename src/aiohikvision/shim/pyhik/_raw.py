"""Requests answered as they came, for ``ISAPIClient``: the status, the headers and the bytes.

The library turns a refusal into an error of its own; pyHik hands it on, with the body the device
explains itself in. The authentication stays the library's.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from http import HTTPStatus
from typing import TYPE_CHECKING, Final, cast
from urllib.parse import quote, urlencode

import aiohttp
from multidict import CIMultiDict

from aiohikvision.isapi.wire.faults import BadCredentials, LockedOut
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink, Reply
from aiohikvision.shim._background import Held, run, trusting

if TYPE_CHECKING:
    from multidict import CIMultiDictProxy

_KEPT_AS_WRITTEN: Final = "!#$%&'()*+,/:;=?@[]~"
"""What requests leaves as it is in an address, escapes included."""


@dataclass(slots=True)
class Answer(Reply):
    """The answer of a device, whatever its status."""

    headers: Mapping[str, str] = field(default_factory=CIMultiDict)
    """Its headers, found whatever their case."""


class _OpenLink(IsapiLink):
    """A link that hands on every answer, an error as any other."""

    last: CIMultiDictProxy[str]
    """The headers of the last answer. One request goes at a time: they are those of the answer at hand."""
    refusal: Answer | None = None
    """The last 401, body included."""

    async def _raw(
        self,
        method: str,
        path: str,
        headers: dict[str, str],
        body: bytes | None,
        limits: aiohttp.ClientTimeout,
    ) -> tuple[int, CIMultiDictProxy[str], bytes]:
        """Keep the headers, and the body of a 401: the library reads both and lets them go."""
        status, self.last, payload = answer = await super()._raw(method, path, headers, body, limits)
        if status == HTTPStatus.UNAUTHORIZED:
            self.refusal = Answer(status, self.last.get("Content-Type", ""), payload, 0.0, self.last)
        return answer

    def _finish(self, method: str, path: str, reply: Reply) -> Reply:
        """Return the answer, not the error it stands for."""
        _ = method, path
        return Answer(reply.status, reply.content_type, reply.body, reply.elapsed_ms, self.last)


class RawLink(Held):
    """A device asked from synchronous code; its session closes once nobody holds this."""

    def __init__(  # what a device is reached with
        self,
        host: str,
        port: int,
        username: str,
        password: str,
        *,
        https: bool,
        verify: bool | str,
        timeout: float,
    ) -> None:
        """Open a session; nothing is asked yet."""
        context = trusting(verify) if https else None

        async def start() -> tuple[aiohttp.ClientSession, _OpenLink]:
            session = aiohttp.ClientSession()
            return session, _OpenLink(
                session,
                Endpoint(host, port, "https" if https else "http"),
                username,
                password,
                request_timeout=timeout,
                write_timeout=timeout,
                ssl_context=context,
                allow_basic_over_http=True,
            )

        session, self._link = run(start())
        super().__init__(session.close)

    def ask(
        self, method: str, path: str, body: bytes | None = None, params: Mapping[str, object] | None = None
    ) -> Answer:
        """Send one request, and return its answer whatever its status.

        An account the device refuses answers 401, without being sent again once the link stopped: the
        device would lock it. Raises the library's errors when there is no answer.
        """
        target = quote(path, safe=_KEPT_AS_WRITTEN)
        if params:
            target += f"{'&' if '?' in target else '?'}{urlencode(params, doseq=True)}"
        try:
            return cast(
                "Answer", run(self._link.call(method, target, body=body, content_type="application/xml"))
            )
        except (BadCredentials, LockedOut):
            return self._link.refusal or Answer(int(HTTPStatus.UNAUTHORIZED), "", b"", 0.0)
