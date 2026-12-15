"""ISAPI requests carried inside another protocol: what such a link has in common.

Each request is one document, and so is its answer: nothing that lasts (an event stream, a
download, the two-way audio) goes through, and the answer says neither its type nor, often, its
HTTP status.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import TYPE_CHECKING, Final, NoReturn

from multidict import CIMultiDict, CIMultiDictProxy

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.isapi.wire.link import IsapiLink, Upload

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    import aiohttp

METHODS: Final = ("GET", "PUT", "POST", "DELETE")
"""The methods a carried request may have."""


def document_type(document: bytes) -> str:
    """Tell the type of a document from its first bytes; empty for an empty one."""
    start = document.lstrip()[:1]
    if not start:
        return ""
    if start == b"<":
        return "application/xml"
    return "application/json" if start in b"{[" else "application/octet-stream"


def headers_of(content_type: str) -> CIMultiDictProxy[str]:
    """Make the headers of an answer, as HTTP would have them."""
    return CIMultiDictProxy(CIMultiDict({"Content-Type": content_type}))


class CarriedLink(IsapiLink):
    """An ISAPI link whose requests travel inside another protocol, one document at a time."""

    carries_streams = False
    carrier = "this link"
    """What carries the requests, as the refusals name it."""

    def _refuse_to_carry(self, what: str) -> NoReturn:
        """Say what does not go through."""
        msg = f"{self.carrier} does not carry {what}: connect over HTTP for it"
        raise Unsupported(msg)

    @asynccontextmanager
    async def open_stream(
        self,
        path: str,
        *,
        method: str = "GET",
        body: str | None = None,
        content_type: str = "application/xml; charset=UTF-8",
    ) -> AsyncIterator[aiohttp.ClientResponse]:
        """Refuse: a carried request has one answer, of a known length."""
        self._refuse_to_carry(f"the stream of {path}")
        yield  # pragma: no cover  # makes it the generator the caller enters

    async def open_upload(self, path: str, *, content_type: str = "application/octet-stream") -> Upload:
        """Refuse: the two-way audio is sent for as long as it lasts."""
        self._refuse_to_carry(f"the upload to {path}")
