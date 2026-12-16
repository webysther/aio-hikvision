"""Which TLS settings a link's requests go with: its own context, or the session's as they are."""

from __future__ import annotations

import datetime as dt
import ipaddress
import ssl
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock

import aiohttp
import pytest
from aiohttp.test_utils import TestServer
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

from aiohikvision.isapi.wire import faults
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from tests.fakes.isapi import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable
    from pathlib import Path

INFO = "/ISAPI/System/deviceInfo"
STREAM = "/ISAPI/Event/notification/alertStream"
UPLOAD = "/ISAPI/System/TwoWayAudio/channels/1/audioData"
LOOPBACK = "127.0.0.1"


@dataclass(frozen=True)
class SelfSigned:
    """The certificate a device made for itself, from both ends of a connection."""

    device: ssl.SSLContext
    """What the device serves with."""
    trusting: ssl.SSLContext
    """What a client told of that very certificate connects with."""


@pytest.fixture(scope="module")
def certificate(tmp_path_factory: pytest.TempPathFactory) -> SelfSigned:
    """Return a certificate for the loopback address that no authority signed."""
    folder: Path = tmp_path_factory.mktemp("certificate")
    key = ec.generate_private_key(ec.SECP256R1())
    issuer = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "a camera")])
    today = dt.datetime.now(dt.UTC)
    address = x509.IPAddress(ipaddress.ip_address(LOOPBACK))
    signed = (
        x509.CertificateBuilder(issuer, issuer, key.public_key(), x509.random_serial_number())
        .not_valid_before(today - dt.timedelta(hours=1))
        .not_valid_after(today + dt.timedelta(hours=1))
        .add_extension(x509.SubjectAlternativeName([address]), critical=False)
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )
    pem = serialization.Encoding.PEM
    public = folder / "public.pem"
    public.write_bytes(signed.public_bytes(pem))
    private = folder / "private.pem"
    private.write_bytes(
        key.private_bytes(pem, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    )
    device = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    device.load_cert_chain(public, private)
    return SelfSigned(device, ssl.create_default_context(cafile=public))


@pytest.fixture
async def device() -> AsyncIterator[Callable[[ssl.SSLContext | None], Awaitable[TestServer]]]:
    """Serve a fake device over HTTPS with a context, or over HTTP without one."""
    servers: list[TestServer] = []

    async def start(context: ssl.SSLContext | None) -> TestServer:
        server = TestServer(FakeIsapiDevice(require_auth=False, stream_parts=[b"--boundary\r\n"]).app())
        servers.append(server)
        await server.start_server(ssl=context)
        return server

    yield start
    for server in servers:
        await server.close()


def _link(session: aiohttp.ClientSession, port: int, scheme: str, **options: Any) -> IsapiLink:
    return IsapiLink(session, Endpoint(LOOPBACK, port, scheme), "operator", "pw", **options)


async def _open_stream(link: IsapiLink) -> None:
    async with link.open_stream(STREAM) as response:
        assert response.status == 200


async def _open_upload(link: IsapiLink) -> None:
    (await link.open_upload(UPLOAD)).close()


async def _read(link: IsapiLink) -> None:
    assert await link.read_xml(INFO) is not None


EVERY_WAY = [_read, _open_stream, _open_upload]


# ------------------------------------------------------------- over a connection


@pytest.mark.parametrize("ask", EVERY_WAY)
async def test_the_context_of_the_link_reaches_a_self_signed_device(device, certificate, ask) -> None:
    server = await device(certificate.device)
    async with aiohttp.ClientSession() as session:
        # A session that verifies does not take the certificate; the context of the link does
        with pytest.raises(faults.TlsUntrusted):
            await ask(_link(session, server.port, "https"))
        await ask(_link(session, server.port, "https", ssl_context=certificate.trusting))


async def test_the_context_of_the_link_replaces_a_session_that_does_not_verify(device, certificate) -> None:
    server = await device(certificate.device)
    strict = ssl.create_default_context()
    async with aiohttp.ClientSession(connector=aiohttp.TCPConnector(ssl=False)) as session:
        for ask in (_read, _open_stream):
            with pytest.raises(faults.TlsUntrusted):
                await ask(_link(session, server.port, "https", ssl_context=strict))


async def test_a_session_that_does_not_verify_goes_on_without_a_context(device, certificate) -> None:
    server = await device(certificate.device)
    async with aiohttp.ClientSession(connector=aiohttp.TCPConnector(ssl=False)) as session:
        for ask in (_read, _open_stream):
            await ask(_link(session, server.port, "https"))


@pytest.mark.parametrize("ask", EVERY_WAY)
async def test_a_context_says_nothing_over_plain_http(device, certificate, ask) -> None:
    server = await device(None)
    async with aiohttp.ClientSession() as session:
        await ask(_link(session, server.port, "http", ssl_context=certificate.trusting))


# ------------------------------------------------------------ what aiohttp is given


@pytest.mark.parametrize(
    ("scheme", "given", "named"),
    [("https", True, True), ("https", False, False), ("http", True, False), ("http", False, False)],
)
@pytest.mark.parametrize("ask", [_read, _open_stream])
async def test_a_request_names_its_tls_settings_only_when_it_has_some(ask, scheme, given, named) -> None:
    """Any value of ``ssl``, the default one too, would take the place of the session's settings."""
    context = ssl.create_default_context()
    session = MagicMock(spec=aiohttp.ClientSession)
    session.request.side_effect = aiohttp.ServerDisconnectedError()
    link = _link(session, 443, scheme, **({"ssl_context": context} if given else {}))
    link._auth_checked = True  # as after the probe: the request asked for is the first one sent
    with pytest.raises(faults.Unreachable):
        await ask(link)
    sent = session.request.call_args.kwargs
    assert ("ssl" in sent) is named
    assert sent.get("ssl") is (context if named else None)
