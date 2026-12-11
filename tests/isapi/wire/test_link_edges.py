"""IsapiLink at its edges: TLS and name faults, parallel requests, odd refusals, raw uploads."""

from __future__ import annotations

import asyncio
import datetime as dt
import ipaddress
import re
import socket
import ssl
from unittest.mock import MagicMock

import aiohttp
import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

from aiohikvision.isapi.wire import faults
from aiohikvision.isapi.wire import link as link_module
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink, Reply
from tests.fakes.isapi import FakeIsapiDevice

UPLOAD = "/ISAPI/System/TwoWayAudio/channels/1/audioData"
NOT_SUPPORTED = (
    "<ResponseStatus><statusCode>4</statusCode><subStatusCode>notSupport</subStatusCode></ResponseStatus>"
)


@pytest.fixture
async def sessions():
    """Client sessions closed after the test."""
    opened: list[aiohttp.ClientSession] = []

    def make() -> aiohttp.ClientSession:
        session = aiohttp.ClientSession()
        opened.append(session)
        return session

    yield make
    for session in opened:
        await session.close()


@pytest.fixture
async def raw_servers():
    """Plain TCP servers on loopback, answering as a handler says; closed after the test."""
    started: list[asyncio.Server] = []

    async def start(handler, tls: ssl.SSLContext | None = None) -> int:
        server = await asyncio.start_server(handler, "127.0.0.1", 0, ssl=tls)
        started.append(server)
        return int(server.sockets[0].getsockname()[1])

    yield start
    for server in started:
        server.close()
        await server.wait_closed()


def _self_signed(tmp_path) -> ssl.SSLContext:
    """A server TLS context with a certificate nobody trusts, for 127.0.0.1."""
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "door station")])
    now = dt.datetime.now(dt.UTC)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - dt.timedelta(days=1))
        .not_valid_after(now + dt.timedelta(days=1))
        .add_extension(
            x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]), False
        )
        .sign(key, hashes.SHA256())
    )
    cert_file, key_file = tmp_path / "cert.pem", tmp_path / "key.pem"
    cert_file.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
    key_file.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
        )
    )
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(cert_file, key_file)
    return context


async def _ignore(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    """Close the connection: only a client that trusts the certificate gets this far."""
    writer.close()


async def _plain_http(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    """Answer in plain HTTP whatever comes, a TLS handshake included."""
    await reader.read(1)
    writer.write(b"HTTP/1.1 400 Bad Request\r\nContent-Length: 0\r\n\r\n")
    await writer.drain()
    writer.close()


def _free_port() -> int:
    """A loopback port nothing listens on."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def _checked(link: IsapiLink) -> IsapiLink:
    """The link as after a probe that found an open device: requests go out unsigned."""
    link._auth_checked = True
    return link


# ----------------------------------------------------------------- small pieces


def test_ipv6_hosts_are_bracketed_and_names_kept() -> None:
    assert Endpoint("2001:db8::10", 80).base == "http://[2001:db8::10]:80"
    assert Endpoint("door.example", 443, "https").base == "https://door.example:443"
    assert Endpoint("192.0.2.10", 80).base == "http://192.0.2.10:80"


def test_reply_as_json() -> None:
    assert Reply(200, "application/json", b'{"enabled": true}', 1.0).json() == {"enabled": True}


# ----------------------------------------------------------- transport faults


async def test_untrusted_certificate(sessions, raw_servers, tmp_path) -> None:
    port = await raw_servers(_ignore, _self_signed(tmp_path))
    link = IsapiLink(sessions(), Endpoint("127.0.0.1", port, "https"), "u", "p")
    with pytest.raises(faults.TlsUntrusted):
        await link.read_xml("/ISAPI/System/deviceInfo")
    with pytest.raises(faults.TlsUntrusted):
        async with _checked(link).open_stream("/ISAPI/Event/notification/alertStream"):
            pass
    with pytest.raises(faults.TlsUntrusted):
        await link.open_upload(UPLOAD)


async def test_https_to_a_plain_http_port(sessions, raw_servers) -> None:
    port = await raw_servers(_plain_http)
    link = IsapiLink(sessions(), Endpoint("127.0.0.1", port, "https"), "u", "p")
    with pytest.raises(faults.Unreachable, match="TLS handshake failed"):
        await link.read_xml("/ISAPI/System/deviceInfo")
    with pytest.raises(faults.Unreachable, match="TLS handshake failed"):
        await _checked(link).open_upload(UPLOAD)


async def test_a_name_that_does_not_resolve() -> None:
    # Resolving a name would ask a DNS server: the session fails as aiohttp's resolver does
    session = MagicMock(spec=aiohttp.ClientSession)
    session.request.side_effect = aiohttp.ClientConnectorDNSError(MagicMock(), OSError("no such name"))
    link = _checked(IsapiLink(session, Endpoint("door.invalid", 80), "u", "p"))
    with pytest.raises(faults.NameNotResolved):
        await link.read_xml("/ISAPI/System/deviceInfo")


async def test_stream_from_a_device_that_does_not_answer(sessions) -> None:
    link = _checked(IsapiLink(sessions(), Endpoint("127.0.0.1", _free_port()), "u", "p"))
    with pytest.raises(faults.Unreachable):
        async with link.open_stream("/ISAPI/Event/notification/alertStream"):
            pass


async def test_stream_with_a_bad_status_line(sessions, raw_servers) -> None:
    # Old DVRs answer what they do not support with this status line
    async def custom_error(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        await reader.readuntil(b"\r\n\r\n")
        writer.write(b"HTTP/1.1 -1 Custom error\r\nContent-Length: 0\r\n\r\n")
        await writer.drain()
        writer.close()

    port = await raw_servers(custom_error)
    link = _checked(IsapiLink(sessions(), Endpoint("127.0.0.1", port), "u", "p"))
    with pytest.raises(faults.DeviceRejected):
        async with link.open_stream("/ISAPI/Event/notification/alertStream"):
            pass


# -------------------------------------------------------- authentication paths


async def test_parallel_first_requests_probe_once(sessions, serve, monkeypatch) -> None:
    monkeypatch.setattr(link_module, "MAX_PARALLEL", 2)
    device = FakeIsapiDevice(strict_count=False)
    server = await serve(device)
    link = IsapiLink(sessions(), Endpoint(server.host, server.port), device.username, device.password)
    results = await asyncio.gather(
        link.read_xml("/ISAPI/System/deviceInfo"), link.read_xml("/ISAPI/Event/triggers")
    )
    assert all(result is not None for result in results)
    # One unauthenticated probe, then each request signed
    assert device.challenges_sent == 1


class NonceSwitch:
    """A device that holds one request while another one makes it change its nonce.

    ``/slow`` waits for ``release``, then answers each of its requests from ``slow_answers``;
    ``/fast`` refuses the first nonce as stale and accepts the second.
    """

    def __init__(self, slow_answers: list[int]) -> None:
        self.slow_answers = slow_answers
        self.slow_arrived = asyncio.Event()
        self.release = asyncio.Event()
        self.slow_nonces: list[str] = []

    async def handle(self, request: web.Request) -> web.Response:
        found = re.search(r'nonce="([^"]+)"', request.headers.get("Authorization", ""))
        if found is None:
            return web.Response(status=401, headers={"WWW-Authenticate": self._challenge("n1")})
        nonce = found[1]
        if request.path == "/slow":
            self.slow_nonces.append(nonce)
            self.slow_arrived.set()
            await self.release.wait()
            status = self.slow_answers.pop(0)
            return web.Response(status=status, text="<ok/>" if status == 200 else "")
        if nonce == "n1":
            return web.Response(status=401, headers={"WWW-Authenticate": self._challenge("n2", stale=True)})
        return web.Response(text="<ok/>", content_type="application/xml")

    @staticmethod
    def _challenge(nonce: str, *, stale: bool = False) -> str:
        return f'Digest qop="auth", realm="r", nonce="{nonce}", stale="{"TRUE" if stale else "FALSE"}"'


async def _switch_nonce_during_slow_request(device: NonceSwitch, sessions, monkeypatch) -> object:
    monkeypatch.setattr(link_module, "MAX_PARALLEL", 2)
    app = web.Application()
    app.router.add_route("*", "/{tail:.*}", device.handle)
    server = TestServer(app)
    await server.start_server()
    try:
        link = IsapiLink(sessions(), Endpoint(server.host, server.port), "u", "pw-123")
        slow = asyncio.create_task(link.read_xml("/slow"))
        await asyncio.wait_for(device.slow_arrived.wait(), 3)
        # The other request moves the signer to the second nonce while /slow waits
        assert await link.read_xml("/fast") is not None
        device.release.set()
        result = await slow
        assert link.blocked is None
        return result
    finally:
        await server.close()


async def test_late_answer_to_an_older_nonce(sessions, monkeypatch) -> None:
    device = NonceSwitch(slow_answers=[200])
    assert await _switch_nonce_during_slow_request(device, sessions, monkeypatch) is not None
    assert device.slow_nonces == ["n1"]


async def test_refusal_of_an_older_nonce_is_signed_again_with_the_newer(sessions, monkeypatch) -> None:
    device = NonceSwitch(slow_answers=[401, 200])
    assert await _switch_nonce_during_slow_request(device, sessions, monkeypatch) is not None
    assert device.slow_nonces == ["n1", "n2"]


async def test_open_device_that_starts_asking_for_a_login(sessions, serve, caplog) -> None:
    device = FakeIsapiDevice(require_auth=False)
    server = await serve(device)
    link = IsapiLink(sessions(), Endpoint(server.host, server.port), device.username, device.password)
    assert await link.read_xml("/ISAPI/System/deviceInfo") is not None
    device.require_auth = True
    with pytest.raises(faults.BadCredentials):
        await link.read_xml("/ISAPI/System/deviceInfo")
    assert "sent an unsigned request" in caplog.text


async def test_stream_after_an_expired_nonce(sessions, serve) -> None:
    device = FakeIsapiDevice(stream_parts=[b"--boundary\r\n"])
    server = await serve(device)
    link = IsapiLink(sessions(), Endpoint(server.host, server.port), device.username, device.password)
    await link.read_xml("/ISAPI/System/deviceInfo")
    device.expire_nonces()
    async with link.open_stream("/ISAPI/Event/notification/alertStream") as response:
        assert response.status == 200
    assert device.failed_logins == 0


async def test_a_lock_reported_outside_a_login_blocks(sessions, serve) -> None:
    path = "/ISAPI/Thing/locked"
    locked = "<ResponseStatus><subStatusCode>userLocked</subStatusCode><unlockTime>60</unlockTime></ResponseStatus>"
    device = FakeIsapiDevice(overrides={path: (403, locked)})
    server = await serve(device)
    link = IsapiLink(sessions(), Endpoint(server.host, server.port), device.username, device.password)
    with pytest.raises(faults.LockedOut) as caught:
        await link.read_xml(path)
    assert caught.value.retry_after == 60
    before = len(device.requests)
    with pytest.raises(faults.LockedOut):
        await link.read_xml("/ISAPI/System/deviceInfo")
    assert len(device.requests) == before


async def test_forbidden_required_read_raises(sessions, serve) -> None:
    path = "/ISAPI/Thing/forbidden"
    device = FakeIsapiDevice(overrides={path: (403, "")})
    server = await serve(device)
    link = IsapiLink(sessions(), Endpoint(server.host, server.port), device.username, device.password)
    with pytest.raises(faults.Forbidden):
        await link.read_xml(path)


# ------------------------------------------------------------------- uploads


async def _answer(reader: asyncio.StreamReader, writer: asyncio.StreamWriter, reply: bytes) -> None:
    await reader.readuntil(b"\r\n\r\n")
    writer.write(reply)
    await writer.drain()


async def test_upload_without_a_reply(sessions, raw_servers) -> None:
    async def hang_up(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        await reader.readuntil(b"\r\n\r\n")
        writer.close()

    port = await raw_servers(hang_up)
    link = _checked(IsapiLink(sessions(), Endpoint("127.0.0.1", port), "u", "p"))
    with pytest.raises(faults.Unreachable, match="no reply to the upload: IncompleteReadError"):
        await link.open_upload(UPLOAD)


async def test_upload_reply_without_end_of_head(sessions, raw_servers) -> None:
    done = asyncio.Event()

    async def endless_head(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        await _answer(reader, writer, b"HTTP/1.1 200 OK\r\nX-Pad: " + b"a" * (128 * 1024))
        await done.wait()
        writer.close()

    port = await raw_servers(endless_head)
    link = _checked(IsapiLink(sessions(), Endpoint("127.0.0.1", port), "u", "p"))
    try:
        with pytest.raises(faults.Unreachable, match="LimitOverrunError"):
            await link.open_upload(UPLOAD)
    finally:
        done.set()


async def test_upload_reply_that_never_comes(sessions, raw_servers) -> None:
    done = asyncio.Event()

    async def silent(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        await reader.readuntil(b"\r\n\r\n")
        await done.wait()
        writer.close()

    port = await raw_servers(silent)
    link = _checked(IsapiLink(sessions(), Endpoint("127.0.0.1", port), "u", "p", connect_timeout=0.2))
    try:
        with pytest.raises(faults.Unreachable, match="TimeoutError"):
            await link.open_upload(UPLOAD)
    finally:
        done.set()


async def test_upload_reply_that_is_not_http(sessions, raw_servers) -> None:
    async def garbage(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        await _answer(reader, writer, b"hello there\r\n\r\n")
        writer.close()

    port = await raw_servers(garbage)
    link = _checked(IsapiLink(sessions(), Endpoint("127.0.0.1", port), "u", "p"))
    with pytest.raises(faults.DeviceRejected, match="unreadable status line"):
        await link.open_upload(UPLOAD)


async def test_upload_refused_by_the_device(sessions, raw_servers) -> None:
    body = NOT_SUPPORTED.encode()

    async def refuse(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        head = b"HTTP/1.1 403 Forbidden\r\nContent-Length: %d\r\n\r\n" % len(body)
        await _answer(reader, writer, head + body)
        writer.close()

    port = await raw_servers(refuse)
    link = _checked(IsapiLink(sessions(), Endpoint("127.0.0.1", port), "u", "p"))
    with pytest.raises(faults.Unsupported):
        await link.open_upload(UPLOAD)


async def test_upload_ended_by_the_device(sessions, raw_servers) -> None:
    async def accept_then_leave(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        # Some firmwares say a word after the answer before they close
        await _answer(reader, writer, b"HTTP/1.1 200 OK\r\n\r\nbye")
        writer.close()

    port = await raw_servers(accept_then_leave)
    link = _checked(IsapiLink(sessions(), Endpoint("127.0.0.1", port), "u", "p"))
    upload = await link.open_upload(UPLOAD)
    await asyncio.wait_for(upload.wait_closed_by_device(), 3)
    assert upload.closed
    upload.close()
    assert upload.write(b"\xff" * 160) is False
