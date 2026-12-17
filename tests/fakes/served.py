"""A fake device served on localhost, over a real socket, reached as clients reach a real one.

The fixtures that serve it (``serve``, and ``device_certificate`` for HTTPS), which the parity
and upstream tests share through their conftest; its own certificate, self-signed as devices
ship it; the library connected to it as an integration connects; the first event the library
sees on its alert stream; and what it took: its writes, and how two XML documents differ.
"""

from __future__ import annotations

import asyncio
import datetime
import ipaddress
import ssl
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest
from aiohttp.test_utils import TestServer
from defusedxml import ElementTree

import aiohikvision

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable
    from xml.etree.ElementTree import Element

    from aiohikvision import Hikvision
    from aiohikvision.models.events import EventSource, EventState
    from tests.fakes.isapi import FakeIsapiDevice

CERTIFICATE_DAYS: Final = 1
"""How long the test certificate is valid: the test's own day."""
STREAM_WAIT: Final = 30.0
"""Seconds an alert stream may take to bring its first event: only a test that hangs waits so long."""

type Serve = Callable[..., Awaitable[TestServer]]
"""The ``serve`` fixture: start a fake device on localhost (``ssl=`` a context for HTTPS)."""


@dataclass(frozen=True)
class Certificate:
    """A device's own certificate, self-signed as devices ship it, and how a client trusts it."""

    server: ssl.SSLContext
    """The device's side, for a ``serve`` fixture's ``ssl``."""
    authority: Path
    """The certificate alone, for a client to trust: requests' ``verify``, ``REQUESTS_CA_BUNDLE``."""

    def client(self) -> ssl.SSLContext:
        """Return a client context that trusts this certificate, for the library's ``ssl_context``."""
        return ssl.create_default_context(cafile=self.authority)


def self_signed_certificate(folder: Path) -> Certificate:
    """Return a device's own certificate for 127.0.0.1, self-signed, its files written in ``folder``."""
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
    authority = folder / "device.crt"
    authority.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
    private = folder / "device.key"
    private.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
        )
    )
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(authority, private)
    return Certificate(context, authority)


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


@pytest.fixture
def device_certificate(tmp_path: Path) -> Certificate:
    """Return a device's own certificate for 127.0.0.1, self-signed."""
    return self_signed_certificate(tmp_path)


def connect(
    fake: FakeIsapiDevice,
    server: TestServer,
    *,
    ssl_context: ssl.SSLContext | None = None,
    session_login: bool = False,
    allow_basic_over_http: bool = False,
    rtsp_port: int | None = None,
) -> aiohikvision.Connecting:
    """Connect the library to the fake device, as an integration does; over HTTPS with ``ssl_context``.

    ``allow_basic_over_http`` and ``rtsp_port`` are the options of :func:`aiohikvision.connect`.
    """
    return aiohikvision.connect(
        "127.0.0.1",
        fake.username,
        fake.password,
        port=server.port,
        https=ssl_context is not None,
        ssl_context=ssl_context,
        session_login=session_login,
        allow_basic_over_http=allow_basic_over_http,
        rtsp_port=rtsp_port,
    )


async def first_change(hik: Hikvision) -> tuple[EventSource, EventState]:
    """Return the first event the library sees turn on or off on the alert stream."""
    assert hik.events is not None
    events = hik.events

    async def watch() -> tuple[EventSource, EventState]:
        async for change in events.watch():
            return change
        msg = "the stream ended without a change"
        raise AssertionError(msg)

    return await asyncio.wait_for(watch(), STREAM_WAIT)


def writes(fake: FakeIsapiDevice, method: str = "PUT") -> list[tuple[str, str]]:
    """Return the path and the body of each write of ``method`` the fake device took, and forget them."""
    taken = [(path, body) for verb, path, body in fake.writes if verb == method]
    fake.writes.clear()
    fake.documents.clear()
    return taken


def _local(tag: str) -> str:
    return tag.rpartition("}")[2]


def _same(left: Element, right: Element, *, namespaces: bool, where: str) -> list[str]:
    """Return how two elements differ, by path; whitespace around the text does not count."""
    left_tag, right_tag = (left.tag, right.tag) if namespaces else (_local(left.tag), _local(right.tag))
    here = f"{where}/{_local(left.tag)}"
    if left_tag != right_tag:
        return [f"{here}: tag {left.tag} != {right.tag}"]
    differences = []
    if left.attrib != right.attrib:
        differences.append(f"{here}: attributes {left.attrib} != {right.attrib}")
    if (left.text or "").strip() != (right.text or "").strip():
        differences.append(f"{here}: text {left.text!r} != {right.text!r}")
    if len(left) != len(right):
        differences.append(f"{here}: {len(left)} children != {len(right)}")
    for first, second in zip(left, right, strict=False):
        differences += _same(first, second, namespaces=namespaces, where=here)
    return differences


def xml_differences(left: str | bytes, right: str | bytes, *, namespaces: bool = True) -> list[str]:
    """Return how two documents differ as XML: elements, attributes and text, not their spelling.

    The declaration, the prefixes and the whitespace between elements do not count; with
    ``namespaces`` False, an element is known by its local name only.
    """
    return _same(
        ElementTree.fromstring(left),
        ElementTree.fromstring(right),
        namespaces=namespaces,
        where="",
    )
