"""What the CGI tests share: the fake device of the ISAPI tests, as a camera of before ISAPI."""

from __future__ import annotations

from typing import TYPE_CHECKING

import aiohttp
import pytest

from aiohikvision.isapi.wire.link import PROBE_PATH, Endpoint, IsapiLink
from tests.fakes import FakeIsapiDevice
from tests.isapi.conftest import serve

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

__all__ = ["serve"]


@pytest.fixture
def fake() -> FakeIsapiDevice:
    """Return a camera that has no ISAPI: a test adds the documents it needs, by their CGI path."""
    return FakeIsapiDevice("camera_g2").only_cgi()


@pytest.fixture
async def link(
    fake: FakeIsapiDevice, serve: Callable[[FakeIsapiDevice], Awaitable[TestServer]]
) -> AsyncIterator[IsapiLink]:
    """Return a link to it that already knows it speaks CGI."""
    server = await serve(fake)
    assert server.port is not None
    async with aiohttp.ClientSession() as session:
        link = IsapiLink(session, Endpoint("127.0.0.1", server.port), fake.username, fake.password)
        await link.read_xml(PROBE_PATH)
        assert link.cgi
        yield link
