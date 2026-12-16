# Copyright (c) 2026 yannik2480, MIT License
"""The link never sends the password readable unless allowed: no basic over HTTP, no downgrade after digest."""

from __future__ import annotations

import base64
import logging

import aiohttp
import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

from aiohikvision.isapi.wire import faults
from aiohikvision.isapi.wire import link as link_module
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.scrub import LOG_SCRUBBER

INFO = b'<?xml version="1.0"?><DeviceInfo><deviceName>x</deviceName></DeviceInfo>'
DIGEST = 'Digest qop="auth", realm="r", nonce="n1"'
BASIC = 'Basic realm="r"'
USER = "admin"
PASSWORD = "pw-123"
TOKEN = base64.b64encode(f"{USER}:{PASSWORD}".encode()).decode()
READABLE = "the password travels readable"


class Impostor:
    """Accepts any digest header, and the right basic one; has no web session login."""

    def __init__(self, challenge: str) -> None:
        self.challenge = challenge
        self.accept_digest = True
        self.accept_basic = True
        self.refuse_next = 0
        self.seen: list[str] = []

    async def handle(self, request: web.Request) -> web.Response:
        auth = request.headers.get("Authorization", "")
        self.seen.append(auth)
        if self.refuse_next and auth:
            self.refuse_next -= 1
        elif (auth.startswith("Digest") and self.accept_digest) or (
            auth == f"Basic {TOKEN}" and self.accept_basic
        ):
            return web.Response(body=INFO, content_type="application/xml")
        return web.Response(status=401, headers={"WWW-Authenticate": self.challenge})

    def basics(self) -> int:
        return sum(header.startswith("Basic") for header in self.seen)


@pytest.fixture
async def rig():
    opened = []

    async def make(device: Impostor, **options: bool) -> IsapiLink:
        app = web.Application()
        app.router.add_route("*", "/{tail:.*}", device.handle)
        server = TestServer(app)
        await server.start_server()
        session = aiohttp.ClientSession()
        opened.append((server, session))
        return IsapiLink(session, Endpoint(server.host, server.port, "http"), USER, PASSWORD, **options)

    yield make
    for server, session in opened:
        await session.close()
        await server.close()


async def test_basic_over_http_is_refused(rig) -> None:
    device = Impostor(BASIC)
    link = await rig(device)
    with pytest.raises(faults.InsecureAuth):
        await link.call("GET", "/ISAPI/System/deviceInfo")
    assert not any(h.startswith("Basic") for h in device.seen)


async def test_link_that_proved_digest_never_sends_basic(rig, monkeypatch) -> None:
    monkeypatch.setattr(link_module, "HICCUP_PAUSE", 0.0)
    device = Impostor(DIGEST)
    link = await rig(device)
    await link.call("GET", "/ISAPI/System/deviceInfo")
    device.accept_digest = False
    device.challenge = 'Basic realm="r"'
    for _ in range(3):
        with pytest.raises(faults.HikvisionError):
            await link.call("GET", "/ISAPI/System/deviceInfo")
    assert not any(h.startswith("Basic") for h in device.seen)


async def test_link_allowed_basic_that_proved_digest_never_sends_basic(rig, monkeypatch) -> None:
    """Allowing basic over HTTP does not lift the pin: digest worked, so basic is never sent."""
    monkeypatch.setattr(link_module, "HICCUP_PAUSE", 0.0)
    device = Impostor(DIGEST)
    link = await rig(device, allow_basic_over_http=True)
    await link.call("GET", "/ISAPI/System/deviceInfo")
    device.accept_digest = False
    device.challenge = BASIC
    for _ in range(3):
        with pytest.raises(faults.HikvisionError):
            await link.call("GET", "/ISAPI/System/deviceInfo")
    assert device.basics() == 0


async def test_allowed_basic_over_http_is_sent_with_one_warning(rig, monkeypatch, caplog) -> None:
    """Allowed, basic is sent to a device that offers nothing else; the warning comes once per link."""
    monkeypatch.setattr(link_module, "HICCUP_PAUSE", 0.0)
    device = Impostor(BASIC)
    link = await rig(device, allow_basic_over_http=True)
    with caplog.at_level(logging.WARNING, logger=link_module.__name__):
        assert (await link.read_xml("/ISAPI/System/deviceInfo")).text("deviceName") == "x"
        assert link.auth_scheme == "basic"
        # A refusal of credentials that worked pauses, then the link starts over: basic again
        device.refuse_next = 1
        with pytest.raises(faults.AuthHiccup):
            await link.call("GET", "/ISAPI/System/deviceInfo")
        await link.call("GET", "/ISAPI/System/deviceInfo")
    assert link.auth_scheme == "basic"
    warnings = [record.getMessage() for record in caplog.records if READABLE in record.getMessage()]
    assert len(warnings) == 1
    assert "use HTTPS" in warnings[0]
    assert "digest" in warnings[0]
    assert PASSWORD not in caplog.text
    assert TOKEN not in caplog.text
    # The header carries the account readable: masked as the password is
    assert TOKEN in LOG_SCRUBBER._secrets
    record = logging.LogRecord("x", logging.WARNING, __file__, 1, "sent Basic %s", (TOKEN,), None)
    LOG_SCRUBBER.filter(record)
    assert TOKEN not in record.getMessage()


async def test_digest_is_preferred_to_allowed_basic(rig) -> None:
    """A device that offers digest and basic gets digest, even with basic allowed."""
    device = Impostor(f"{DIGEST}, {BASIC}")
    link = await rig(device, allow_basic_over_http=True)
    await link.call("GET", "/ISAPI/System/deviceInfo")
    assert link.auth_scheme == "digest"
    assert device.basics() == 0


async def test_allowed_basic_refused_blocks_after_one_login(rig) -> None:
    """A wrong password sent with basic blocks the link at once, as a refused digest does."""
    device = Impostor(BASIC)
    device.accept_basic = False
    link = await rig(device, allow_basic_over_http=True)
    with pytest.raises(faults.BadCredentials):
        await link.call("GET", "/ISAPI/System/deviceInfo")
    with pytest.raises(faults.BadCredentials):
        await link.call("GET", "/ISAPI/System/deviceInfo")
    assert device.basics() == 1


async def test_digest_after_allowed_basic_takes_the_pin(rig, monkeypatch) -> None:
    """Once digest worked, even after basic did, the link never goes back to basic."""
    monkeypatch.setattr(link_module, "HICCUP_PAUSE", 0.0)
    device = Impostor(BASIC)
    link = await rig(device, allow_basic_over_http=True)
    await link.call("GET", "/ISAPI/System/deviceInfo")
    device.accept_basic = False
    device.challenge = DIGEST
    with pytest.raises(faults.AuthHiccup):
        await link.call("GET", "/ISAPI/System/deviceInfo")
    await link.call("GET", "/ISAPI/System/deviceInfo")
    assert link.auth_scheme == "digest"
    sent = device.basics()
    device.accept_digest = False
    device.accept_basic = True
    device.challenge = BASIC
    for _ in range(3):
        with pytest.raises(faults.HikvisionError):
            await link.call("GET", "/ISAPI/System/deviceInfo")
    assert device.basics() == sent
