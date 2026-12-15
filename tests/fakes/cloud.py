"""Hikvision's cloud for Teams accounts, relaying to a fake ISAPI device.

It speaks the cloud's side of the documented API: it checks the keys, hands out tokens, lists the
devices by pages, and relays an ISAPI request to a :class:`~tests.fakes.isapi.FakeIsapiDevice`, so
that the same documents are read over HTTP and here. As the cloud, it gives the text of the
device and leaves its HTTP status out.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from http import HTTPStatus
from typing import TYPE_CHECKING, Any, Self

from aiohttp import ClientSession, web
from aiohttp.test_utils import TestServer

from aiohikvision.cloud.account import DEVICES_PATH, RELAY_PATH, TOKEN_PATH
from tests.fakes.isapi import FakeIsapiDevice

if TYPE_CHECKING:
    from types import TracebackType

DEVICE_ID = "0123456789abcdef0123456789abcdef"
SERIAL = "K00000001"
CONTENT_TYPES = ("application/xml", "application/json", "application/x-www-form-urlencoded")


def entry(device_id: str = DEVICE_ID, serial: str = SERIAL, *, online: int = 1) -> dict[str, Any]:
    """Make a device as the list has it."""
    return {
        "id": device_id,
        "name": "Entrance",
        "category": "videoIntercomDevice",
        "type": "DS-KD8003-IME1(B)",
        "serialNo": serial,
        "version": "V3.7.3 build 260915",
        "onlineStatus": online,
    }


@dataclass
class FakeCloud:
    """The cloud, with one device behind it; use it in ``async with``."""

    isapi: FakeIsapiDevice
    """The device it relays to."""
    app_key: str = "app-key-of-the-tests"
    secret_key: str = "secret-key-of-the-tests"  # noqa: S105
    devices: list[dict[str, Any]] = field(default_factory=lambda: [entry()])
    """What the account lists."""
    area_domain: str | None = None
    """Where it sends the account; itself when None."""
    refusals: dict[str, str] = field(default_factory=dict)
    """The error code some ISAPI paths, or paths of its own, are answered with."""
    answers: dict[str, object] = field(default_factory=dict)
    """The ``data`` of some ISAPI paths, instead of what the device says."""
    raw: dict[str, tuple[int, str]] = field(default_factory=dict)
    """The HTTP status and text some of its own paths are answered with."""
    tokens: set[str] = field(default_factory=set)
    """The tokens it takes."""
    tokens_given: int = 0
    """The tokens it handed out."""
    gives_dead_tokens: bool = False
    """It takes none of the tokens it hands out."""
    requests: list[tuple[str, dict[str, Any]]] = field(default_factory=list)
    """Every request it got: its path and document."""
    times: list[float] = field(default_factory=list)
    """When each came."""

    async def __aenter__(self) -> Self:
        """Listen on loopback, the device too."""
        self._device = TestServer(self.isapi.app())
        await self._device.start_server()
        application = web.Application()
        application.router.add_post("/{path:.*}", self._serve)
        self._server = TestServer(application)
        await self._server.start_server()
        self._session = ClientSession()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Stop listening."""
        await self._session.close()
        await self._server.close()
        await self._device.close()

    @property
    def address(self) -> str:
        """The address it is reached at."""
        return f"http://127.0.0.1:{self._server.port}"

    @property
    def relayed(self) -> list[tuple[str, str]]:
        """The ISAPI requests it was given: method and path."""
        return [(doc["method"], doc["url"]) for path, doc in self.requests if path == RELAY_PATH]

    async def _serve(self, request: web.Request) -> web.Response:
        """Answer a request of its API."""
        document = await request.json()
        self.requests.append((request.path, document))
        self.times.append(time.monotonic())
        if request.path in self.raw:
            status, text = self.raw[request.path]
            return web.Response(status=status, text=text)
        if request.path in self.refusals:
            return _refuse(self.refusals[request.path])
        if request.path == TOKEN_PATH:
            return self._give_token(document)
        if request.headers.get("Token") not in self.tokens:
            return _refuse("OPEN000006")
        if request.path == DEVICES_PATH:
            first = (document["pageIndex"] - 1) * document["pageSize"]
            page = self.devices[first : first + document["pageSize"]]
            return _answer({"totalCount": len(self.devices), "device": page})
        return await self._relay(document)

    def _give_token(self, keys: dict[str, str]) -> web.Response:
        """Hand out a token for the keys of the account."""
        if keys != {"appKey": self.app_key, "secretKey": self.secret_key}:
            return _refuse("OPEN000001" if keys["appKey"] != self.app_key else "OPEN300002")
        self.tokens_given += 1
        token = f"hcc.token-{self.tokens_given}"
        if not self.gives_dead_tokens:
            self.tokens.add(token)
        return _answer({"accessToken": token, "areaDomain": self.area_domain or self.address})

    async def _relay(self, asked: dict[str, str]) -> web.Response:
        """Ask the device, and give its text back without its status."""
        if asked["id"] not in [device["id"] for device in self.devices]:
            return _refuse("OPEN000501")
        assert asked["contentType"] in CONTENT_TYPES
        url = asked["url"]
        if url in self.refusals:
            return _refuse(self.refusals[url])
        if url in self.answers:
            return _answer(self.answers[url])
        self.isapi.require_auth = False  # the cloud is let in by the device in a way of its own
        async with self._session.request(
            asked["method"],
            f"http://127.0.0.1:{self._device.port}{url}",
            data=asked["body"].encode() or None,
            headers={"Content-Type": asked["contentType"]},
        ) as response:
            return _answer((await response.read()).decode("utf-8", "replace"))


def _answer(data: object) -> web.Response:
    """Answer a request that was done."""
    return web.json_response({"errorCode": "0", "data": data})


def _refuse(code: str) -> web.Response:
    """Answer a request that was not."""
    return web.Response(
        status=HTTPStatus.OK,
        text=json.dumps({"errorCode": code, "message": f"REFUSED{{{code}}}"}),
        content_type="application/json",
    )
