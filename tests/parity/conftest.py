"""What the parity tests share: the fake device served on localhost, over a real socket."""

from __future__ import annotations

import datetime
import ipaddress
import ssl
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest
from aiohttp.test_utils import TestServer

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from tests.fakes.isapi import FakeIsapiDevice

type Serve = Callable[..., Awaitable[TestServer]]

CERTIFICATE_DAYS: Final = 1
"""How long the test certificate is valid: the test's own day."""


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Let the projects leave their own sockets to the garbage collector, as they do outside tests."""
    for item in items:
        if item.path.is_relative_to(Path(__file__).parent):
            item.add_marker(pytest.mark.filterwarnings("ignore::ResourceWarning"))
            item.add_marker(pytest.mark.filterwarnings("ignore::pytest.PytestUnraisableExceptionWarning"))


@pytest.fixture
async def serve() -> AsyncIterator[Serve]:
    """Start fake devices on localhost (``ssl=`` a context for HTTPS), and stop them after the test."""
    servers: list[TestServer] = []

    async def start(device: FakeIsapiDevice, ssl: ssl.SSLContext | None = None) -> TestServer:
        server = TestServer(device.app())
        await server.start_server(ssl=ssl)
        servers.append(server)
        return server

    yield start
    for server in servers:
        await server.close()


@dataclass(frozen=True)
class Certificate:
    """A device's own certificate, self-signed as devices ship it, and how a client trusts it."""

    server: ssl.SSLContext
    """The device's side, for :func:`serve`."""
    authority: Path
    """The certificate alone, for a client to trust: requests' ``verify``, ``REQUESTS_CA_BUNDLE``."""

    def client(self) -> ssl.SSLContext:
        """Return a client context that trusts this certificate, for the library's ``ssl_context``."""
        return ssl.create_default_context(cafile=self.authority)


@pytest.fixture
def device_certificate(tmp_path: Path) -> Certificate:
    """Return a device's own certificate for 127.0.0.1, self-signed."""
    crypto = pytest.importorskip("cryptography.x509")
    from cryptography.hazmat.primitives import hashes, serialization  # noqa: PLC0415  # after the skip
    from cryptography.hazmat.primitives.asymmetric import ec  # noqa: PLC0415

    key = ec.generate_private_key(ec.SECP256R1())
    name = crypto.Name([crypto.NameAttribute(crypto.oid.NameOID.COMMON_NAME, "127.0.0.1")])
    now = datetime.datetime.now(datetime.UTC)
    certificate = (
        crypto.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(crypto.random_serial_number())
        .not_valid_before(now - datetime.timedelta(minutes=1))
        .not_valid_after(now + datetime.timedelta(days=CERTIFICATE_DAYS))
        .add_extension(
            crypto.SubjectAlternativeName([crypto.IPAddress(ipaddress.ip_address("127.0.0.1"))]),
            critical=False,
        )
        .add_extension(crypto.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )
    authority = tmp_path / "device.crt"
    authority.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
    private = tmp_path / "device.key"
    private.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
        )
    )
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(authority, private)
    return Certificate(context, authority)
