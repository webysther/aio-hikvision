"""A real device from ``.env`` (see ``.env.example``), and a guard that keeps the tests read-only.

The tests here run only with ``pytest -m device``, and are skipped without ``DEVICE_HOST`` and
``DEVICE_PASSWORD``. Every request they make is a GET, or a POST that only searches recordings:
any other request fails the test before it leaves, so a real device is never changed.
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest
from dotenv import load_dotenv

import aiohikvision
from aiohikvision.isapi.wire.link import IsapiLink, Reply

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

load_dotenv(Path(__file__).parents[2] / ".env")

READ_ONLY_POSTS = (
    "/ISAPI/ContentMgmt/search",
    "/ISAPI/ContentMgmt/record/tracks/",
    "/ISAPI/AccessControl/UserInfo/Search",
    "/ISAPI/AccessControl/CardInfo/Search",
)
"""POSTs that only read: a search of recordings, the days that have some, a search of a door
station's persons and of their cards."""


@dataclass(frozen=True, slots=True)
class Account:
    """Where the device is, and the account to read it with."""

    host: str
    username: str
    password: str
    port: int | None
    https: bool


@pytest.fixture(scope="session")
def account() -> Account:
    """Return the device of ``.env``; skip without one."""
    host, password = os.environ.get("DEVICE_HOST"), os.environ.get("DEVICE_PASSWORD")
    if not host or not password:
        pytest.skip("no device: fill DEVICE_HOST and DEVICE_PASSWORD in .env (see .env.example)")
    port = os.environ.get("DEVICE_PORT") or None
    return Account(
        host,
        os.environ.get("DEVICE_USERNAME") or "admin",
        password,
        int(port) if port else None,
        (os.environ.get("DEVICE_HTTPS") or "").lower() in {"1", "true", "yes"},
    )


def _allowed(method: str, path: str) -> bool:
    return method == "GET" or (method == "POST" and path.startswith(READ_ONLY_POSTS))


@pytest.fixture(autouse=True)
def read_only(monkeypatch: pytest.MonkeyPatch) -> None:
    """Refuse, before it leaves, any request that could change the device."""
    call, open_stream = IsapiLink.call, IsapiLink.open_stream

    async def guarded_call(
        self: IsapiLink,
        method: str,
        path: str,
        *,
        body: bytes | str | None = None,
        content_type: str = "application/xml; charset=UTF-8",
    ) -> Reply:
        assert _allowed(method, path), f"device tests only read: {method} {path} refused"
        return await call(self, method, path, body=body, content_type=content_type)

    @asynccontextmanager
    async def guarded_stream(self: IsapiLink, path: str, **kwargs: Any) -> AsyncIterator[object]:  # noqa: ANN401  # IsapiLink.open_stream's options
        method = kwargs.get("method", "GET")
        assert _allowed(method, path), f"device tests only read: {method} {path} refused"
        async with open_stream(self, path, **kwargs) as stream:
            yield stream

    async def refused_upload(self: IsapiLink, path: str, **kwargs: object) -> None:  # noqa: ARG001
        msg = f"device tests only read: upload to {path} refused"
        raise AssertionError(msg)

    monkeypatch.setattr(IsapiLink, "call", guarded_call)
    monkeypatch.setattr(IsapiLink, "open_stream", guarded_stream)
    monkeypatch.setattr(IsapiLink, "open_upload", refused_upload)


@pytest.fixture
async def hik(account: Account) -> AsyncIterator[aiohikvision.Hikvision]:
    """Connect to the device of ``.env``."""
    async with aiohikvision.connect(
        account.host, account.username, account.password, port=account.port, https=account.https
    ) as device:
        yield device
