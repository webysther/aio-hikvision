"""A device read and changed through its port 8000, on a double of it."""

from __future__ import annotations

import asyncio
import struct
import time
from typing import TYPE_CHECKING

import aiohttp
import pytest

import aiohikvision
from aiohikvision import (
    BadCredentials,
    DeviceRejected,
    HikvisionClient,
    LockedOut,
    NotIsapi,
    Unreachable,
    Unsupported,
)
from aiohikvision.__main__ import PASSWORD_VARIABLE, main
from aiohikvision.isapi.wire.faults import AuthHiccup, NameNotResolved
from aiohikvision.isapi.wire.feed import stream_missing
from aiohikvision.isapi.wire.link import PROBE_PATH, Endpoint
from aiohikvision.sdk import link as sdk_link
from aiohikvision.sdk.frames import Command, PortIdentity, Status
from aiohikvision.sdk.link import SdkLink
from aiohikvision.sdk.voice_frames import VoiceCommand
from tests.fakes import FakeIsapiDevice, FakeSdkDevice
from tests.fakes.sdk import USER_ID

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable
    from pathlib import Path

    from aiohttp.test_utils import TestServer

PATH = "/ISAPI/X/1"
XML = "application/xml"
WRONG = {"password": "wrong"}


@pytest.fixture(autouse=True)
def _nothing_said(monkeypatch: pytest.MonkeyPatch) -> None:
    """Let each test see what the log says once."""
    monkeypatch.setattr(sdk_link, "_said_untried", set())


@pytest.fixture
async def device() -> AsyncIterator[FakeSdkDevice]:
    """Yield the port 8000 of a door station."""
    async with FakeSdkDevice(FakeIsapiDevice("door_station")) as fake:
        yield fake


@pytest.fixture
async def make_link(device: FakeSdkDevice) -> AsyncIterator[Callable[..., SdkLink]]:
    """Yield what makes a link to the device, closed after the test."""
    links: list[SdkLink] = []
    async with aiohttp.ClientSession() as session:

        def make(**options: object) -> SdkLink:
            account = {"username": device.isapi.username, "password": device.isapi.password}
            endpoint = Endpoint("127.0.0.1", device.port)
            links.append(SdkLink(session, endpoint, **(account | options)))
            return links[-1]

        yield make
        for link in links:
            await link.close()


# ---------------------------------------------------------------- the library


async def test_a_door_station_is_the_same_as_over_http(device: FakeSdkDevice) -> None:
    """The same documents give the same device; its session ends when it is closed."""
    fake = device.isapi
    async with aiohikvision.connect(
        "127.0.0.1", fake.username, fake.password, port=device.port, sdk=True
    ) as hik:
        assert hik.model == "DS-KD8003-IME1(B)"
        assert hik.door_station is not None
        assert device.open
        assert device.logins == 1
    assert not device.open
    assert device.commands[-1] == Command.LOG_OUT
    assert set(device.commands[:-1]) == {Command.GET, VoiceCommand.CODEC}  # connecting only reads


async def test_connecting_that_fails_leaves_no_session(device: FakeSdkDevice) -> None:
    """The session ends on the device when who it is cannot be read."""
    device.answers[PROBE_PATH] = (Status.DEVICE_ERROR, b"")
    async with HikvisionClient() as client:
        with pytest.raises(DeviceRejected, match="status 0x21"):
            await client.connect(
                "127.0.0.1", device.isapi.username, device.isapi.password, port=device.port, sdk=True
            )
        assert not device.open


async def test_a_report_through_the_port(
    device: FakeSdkDevice, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``python -m aiohikvision report --sdk`` reads the device so."""
    monkeypatch.setenv(PASSWORD_VARIABLE, device.isapi.password)
    output = tmp_path / "report.json"
    account = ["--port", str(device.port), "--username", device.isapi.username]
    argv = ["report", "127.0.0.1", "--sdk", *account, "--output", str(output)]
    assert await asyncio.to_thread(main, argv) == 0
    assert "DS-KD8003-IME1(B)" in output.read_text()
    assert not device.open


# ----------------------------------------------------------------- requests


async def test_a_change_is_sent_and_said_untried(
    device: FakeSdkDevice, make_link: Callable[..., SdkLink], caplog: pytest.LogCaptureFixture
) -> None:
    """A PUT carries its document; the log says once that nobody tried it on a real device."""
    link = make_link()
    for _ in range(2):
        reply = await link.write_xml(PATH, "<X><y>1</y></X>")
    assert reply.status == 200
    assert reply.content_type == XML
    await link.call("DELETE", PATH)
    assert device.isapi.writes == [("PUT", PATH, "<X><y>1</y></X>")] * 2 + [("DELETE", PATH, "")]
    said = [record.getMessage() for record in caplog.records if "never tried" in record.getMessage()]
    assert [message.split()[0] for message in said] == ["PUT", "DELETE"]


async def test_a_search_is_not_said_untried(
    device: FakeSdkDevice, make_link: Callable[..., SdkLink], caplog: pytest.LogCaptureFixture
) -> None:
    """A POST carried a search of the access log of a DS-KD8003, so the port is known to take one."""
    await make_link().call("POST", PATH, body="{}", content_type="application/json")
    assert device.isapi.writes == [("POST", PATH, "{}")]
    assert "never tried" not in caplog.text


@pytest.mark.parametrize(
    ("document", "content_type"),
    [
        (b"<A/>", XML),
        (b'{"a": 1}', "application/json"),
        (b"\xff\xd8\xff\xe0", "application/octet-stream"),
        (b"", ""),
    ],
)
async def test_the_type_of_an_answer(
    device: FakeSdkDevice,
    make_link: Callable[..., SdkLink],
    document: bytes,
    content_type: str,
) -> None:
    """The port does not say the type of a document: its first bytes do."""
    device.answers[PATH] = (Status.OK, document)
    reply = await make_link().call("GET", PATH)
    assert (reply.body, reply.content_type) == (document, content_type)


@pytest.mark.parametrize(
    ("status", "sub_status", "fault", "http"),
    [
        (0x0D, "notSupport", Unsupported, None),
        (Status.BUSY, "deviceBusy", DeviceRejected, 503),
        (Status.DEVICE_ERROR, "deviceError", DeviceRejected, 500),
        (0x0D, "badParameters", DeviceRejected, 400),
    ],
)
async def test_a_refused_request(
    device: FakeSdkDevice,
    make_link: Callable[..., SdkLink],
    status: int,
    sub_status: str,
    fault: type[Exception],
    http: int | None,
) -> None:
    """What the device says becomes the fault it is over HTTP."""
    said = f"<statusCode>3</statusCode><subStatusCode>{sub_status}</subStatusCode>"
    device.answers[PATH] = (status, f"<ResponseStatus>{said}</ResponseStatus>".encode())
    with pytest.raises(fault) as caught:
        await make_link().call("GET", PATH)
    if isinstance(caught.value, DeviceRejected):
        assert caught.value.status == http
        assert caught.value.retryable == (status == Status.BUSY)


async def test_an_optional_json_document_the_device_fails_to_make(
    device: FakeSdkDevice, make_link: Callable[..., SdkLink]
) -> None:
    """A DS-KD8003 (V3.7.3) answers "deviceError" to one path of its screen: the others are read on."""
    device.answers[PATH] = (Status.DEVICE_ERROR, b'{"statusCode": 3, "subStatusCode": "deviceError"}')
    link = make_link()
    with pytest.raises(DeviceRejected):
        await link.read_json(PATH)
    assert await link.read_json(PATH, optional=True) is None
    assert PATH in link.unsupported


async def test_a_picture_takes_the_command_of_the_port(device: FakeSdkDevice) -> None:
    """A door station refuses its ISAPI picture on this port: the port's own command gives it."""
    account = (device.isapi.username, device.isapi.password)
    async with aiohikvision.connect("127.0.0.1", *account, port=device.port, sdk=True) as hik:
        assert hik.camera is not None
        device.commands.clear()
        assert await hik.camera.snapshot() == device.picture
        assert hik.device.streaming is not None
        # A size is a wish: the picture comes at its own
        assert await hik.device.streaming.snapshot(width=640, height=360) == device.picture
        assert device.commands == [Command.PICTURE] * 2


@pytest.mark.parametrize(("path", "refused"), [("101", True), ("101", False), ("3301", False)])
async def test_a_picture_the_command_does_not_give(
    device: FakeSdkDevice, make_link: Callable[..., SdkLink], path: str, refused: bool
) -> None:
    """ISAPI is asked when the device refuses the command, or answers it with something else."""
    device.picture = None if refused else b"no picture"
    picture = f"/ISAPI/Streaming/channels/{path}/picture"
    device.answers[picture] = (Status.OK, b"\xff\xd8ISAPI's")
    assert (await make_link().call("GET", picture)).body == b"\xff\xd8ISAPI's"
    assert device.commands == [Command.PICTURE, Command.GET]


async def test_encrypted_answers(device: FakeSdkDevice, make_link: Callable[..., SdkLink]) -> None:
    """A device that encrypts its answers is read as the others."""
    device.encrypts = True
    device.answers[PATH] = (Status.OK, b"<A>longer than a block</A>")
    assert (await make_link().call("GET", PATH)).text == "<A>longer than a block</A>"


async def test_what_the_port_does_not_carry(device: FakeSdkDevice, make_link: Callable[..., SdkLink]) -> None:
    """Streams, uploads, files and other methods say so, and send nothing."""
    link = make_link()
    with pytest.raises(Unsupported, match="the stream of /ISAPI/Event"):
        async with link.open_stream("/ISAPI/Event/notification/alertStream"):
            pass
    assert await stream_missing(link)
    with pytest.raises(Unsupported, match="the upload to"):
        await link.open_upload(PATH)
    with pytest.raises(Unsupported, match="image/jpeg"):
        await link.call("PUT", PATH, body=b"\xff\xd8", content_type="image/jpeg")
    with pytest.raises(Unsupported, match="PATCH"):
        await link.call("PATCH", PATH)
    assert device.isapi.requests == []


# ------------------------------------------------------------------ session


async def test_one_session_for_every_request(
    device: FakeSdkDevice, make_link: Callable[..., SdkLink]
) -> None:
    """The link logs in once, with the first request."""
    link = make_link()
    assert link.auth_scheme is None
    await asyncio.gather(*(link.call("GET", PROBE_PATH) for _ in range(3)))
    assert link.auth_scheme == "sdk"
    assert device.logins == 1
    await asyncio.gather(link._establish(), link._establish())
    assert device.logins == 1


async def test_a_session_that_ended(device: FakeSdkDevice, make_link: Callable[..., SdkLink]) -> None:
    """A device that forgot the session is logged in to again, and the request sent once more."""
    link = make_link()
    await link.call("GET", PROBE_PATH)
    device.end_session()
    assert (await link.call("GET", PROBE_PATH)).status == 200
    assert device.logins == 2
    assert Command.LOG_OUT not in device.commands


async def test_a_device_that_wants_the_second_number(
    device: FakeSdkDevice, make_link: Callable[..., SdkLink]
) -> None:
    """A refused checksum is computed the other way, from then on."""
    device.adds_second_number = True
    link = make_link()
    await link.call("GET", PROBE_PATH)
    await link.call("GET", PROBE_PATH)
    assert device.commands == [Command.GET] * 3
    device.end_session()
    await link.call("GET", PROBE_PATH)  # kept for the next login
    assert device.commands == [Command.GET] * 5


async def test_new_credentials_end_the_session_of_the_old_ones(
    device: FakeSdkDevice, make_link: Callable[..., SdkLink]
) -> None:
    """The session of the old account is not left on the device."""
    link = make_link()
    await link.call("GET", PROBE_PATH)
    link.replace_credentials(device.isapi.username, device.isapi.password)
    await link.call("GET", PROBE_PATH)
    assert device.commands == [Command.GET, Command.LOG_OUT, Command.GET]


async def test_a_closed_link_sends_nothing(device: FakeSdkDevice, make_link: Callable[..., SdkLink]) -> None:
    """Nothing opens a session that nobody would end."""
    link = make_link()
    await link.call("GET", PROBE_PATH)
    await link.close()
    with pytest.raises(Unreachable, match="closed"):
        await link.call("GET", PROBE_PATH)
    with pytest.raises(Unreachable, match="closed while"):
        await link._raw("GET", PROBE_PATH, {}, None, link._read_timeout)
    assert device.logins == 1


async def test_closing_does_not_wait_for_a_silent_device(
    device: FakeSdkDevice, make_link: Callable[..., SdkLink], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A device that does not answer the logout ends the session by itself."""
    monkeypatch.setattr(sdk_link, "LOG_OUT_WITHIN", 0.05)
    link = make_link()
    await link.call("GET", PROBE_PATH)
    device.silent = True
    started = time.monotonic()
    await link.close()
    assert time.monotonic() - started < 2


# ------------------------------------------------- the port's own commands

OTHER = 0x00020000
"""A command that is not ISAPI."""


async def test_a_command_of_the_port(device: FakeSdkDevice, make_link: Callable[..., SdkLink]) -> None:
    """It goes in the link's session, and its answer comes as it is."""
    device.handlers[OTHER] = lambda body: (Status.BUSY, body[::-1])
    link = make_link()
    assert await link.command(OTHER, b"abc") == (Status.BUSY, b"cba")
    assert await link.command(OTHER, b"abc", changes=True) == (Status.BUSY, b"cba")
    assert device.logins == 1


async def _echo(body: bytes, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    """Answer with the body, then give back the first thing that comes, cut in two."""
    writer.write(FakeSdkDevice.frame(Status.OK, body))
    frame = await reader.readexactly(8)
    writer.write(frame[:4])
    await writer.drain()
    await asyncio.sleep(0.1)
    writer.write(frame[4:])


async def test_a_channel_stays_open(device: FakeSdkDevice, make_link: Callable[..., SdkLink]) -> None:
    """Both sides write on it after the answer, and a wait that ends loses nothing."""
    device.channels[OTHER] = _echo
    status, answer, channel = await make_link().open_channel(OTHER, b"abc")
    assert (status, answer) == (Status.OK, b"abc")
    async with channel:
        await channel.send(b"\0\0\0\x08ping")
        with pytest.raises(TimeoutError):
            await channel.receive(within=0.05)
        assert await channel.receive() == b"\0\0\0\x08ping"
        with pytest.raises(Unreachable):  # the device closed it
            await channel.receive()


@pytest.mark.parametrize("ended", [True, False])
async def test_a_channel_gets_the_session_it_needs(
    device: FakeSdkDevice, make_link: Callable[..., SdkLink], ended: bool
) -> None:
    """An ended session, or a checksum computed the other way, opens it again."""
    device.channels[OTHER] = _echo
    link = make_link()
    await link.call("GET", PROBE_PATH)
    if ended:
        device.end_session()
    else:
        device.adds_second_number = True
    status, _, channel = await link.open_channel(OTHER, changes=True)
    channel.close()
    assert status == Status.OK
    assert device.commands[-2:] == [OTHER] * 2


async def test_a_channel_that_is_not_one(device: FakeSdkDevice, make_link: Callable[..., SdkLink]) -> None:
    """A device that closes instead of answering, or writes no frame, is said so."""

    async def closes(*_args: object) -> None:
        """Close at once."""

    async def mumbles(_body: bytes, _reader: object, writer: asyncio.StreamWriter) -> None:
        writer.write(FakeSdkDevice.frame(Status.OK) + b"\0\0\0\1")

    link = make_link()
    device.channels[OTHER] = closes
    with pytest.raises(Unreachable):
        await link.open_channel(OTHER)
    device.channels[OTHER] = mumbles
    _, _, channel = await link.open_channel(OTHER)
    async with channel:
        with pytest.raises(NotIsapi):
            await channel.receive()


# ------------------------------------------------------------------- logins


async def test_a_wrong_password(device: FakeSdkDevice, make_link: Callable[..., SdkLink]) -> None:
    """It is tried once, then every request stops."""
    device.isapi.report_retries = True
    link = make_link(**WRONG)
    for _ in range(2):
        with pytest.raises(BadCredentials):
            await link.call("GET", PROBE_PATH)
    assert device.isapi.failed_logins == 1
    assert isinstance(link.blocked, BadCredentials)


async def test_a_password_that_worked_before(make_link: Callable[..., SdkLink]) -> None:
    """One refusal pauses a link whose account is known to work."""
    link = make_link(**WRONG, trusted=True)
    with pytest.raises(AuthHiccup):
        await link.call("GET", PROBE_PATH)
    assert link.blocked is None


async def test_an_account_close_to_its_lock(device: FakeSdkDevice, make_link: Callable[..., SdkLink]) -> None:
    """The last tries are left to the person, even for an account that worked before."""
    device.isapi.report_retries = True
    device.isapi.failed_logins = 2
    with pytest.raises(BadCredentials) as caught:
        await make_link(**WRONG, trusted=True).call("GET", PROBE_PATH)
    assert caught.value.retries_left == 2


async def test_a_locked_account(device: FakeSdkDevice, make_link: Callable[..., SdkLink]) -> None:
    """The seconds of the lock are the device's."""
    device.refusal = (Status.LOCKED, bytes(0x56) + struct.pack(">BBI", 4, 0, 1800))
    link = make_link()
    with pytest.raises(LockedOut) as caught:
        await link.call("GET", PROBE_PATH)
    assert caught.value.retry_after == 1800
    assert link.blocked is caught.value


async def test_a_login_refused_for_another_reason(
    device: FakeSdkDevice, make_link: Callable[..., SdkLink]
) -> None:
    """Its status is said, and the account is not blamed."""
    device.refusal = (0x34, b"")
    link = make_link()
    with pytest.raises(DeviceRejected, match="0x34"):
        await link.call("GET", PROBE_PATH)
    assert link.blocked is None


async def test_a_user_name_too_long(device: FakeSdkDevice, make_link: Callable[..., SdkLink]) -> None:
    """It does not fit in the login: nothing is sent."""
    with pytest.raises(BadCredentials, match="32 bytes"):
        await make_link(username="n" * 33).call("GET", PROBE_PATH)
    assert device.isapi.failed_logins == 0


# ----------------------------------------------------------- another protocol


def _frame(body: bytes) -> bytes:
    return struct.pack(">IIII", 16 + len(body), 0, Status.CHALLENGE, 0) + body


@pytest.mark.parametrize(
    "first_answer",
    [
        b"HTTP/1.1 400 Bad Request\r\n\r\n",  # a web server: its first bytes are no length
        _frame(b""),
        _frame(bytes(128 + 64)),  # nothing the key decrypts
        _frame(b"\xff" * (128 + 64)),  # nor can take in
    ],
)
async def test_a_port_of_another_protocol(
    device: FakeSdkDevice, make_link: Callable[..., SdkLink], first_answer: bytes
) -> None:
    """It is said at once, and the account is never proved to it."""
    device.first_answer = first_answer
    with pytest.raises(NotIsapi, match="port 8000"):
        await make_link().call("GET", PROBE_PATH)


async def test_answers_of_another_shape(device: FakeSdkDevice, make_link: Callable[..., SdkLink]) -> None:
    """A challenge of another length, or a login without a user id, is not the protocol."""
    device.challenge = b"short"
    with pytest.raises(NotIsapi):
        await make_link().call("GET", PROBE_PATH)
    device.challenge = b"00112233445566778899aabbccddeeff"
    device.last_answer = b""
    with pytest.raises(NotIsapi):
        await make_link().call("GET", PROBE_PATH)


async def test_a_device_that_is_not_there(
    device: FakeSdkDevice, serve_http: TestServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No answer, a name nobody has and a web server are told apart."""
    async with HikvisionClient() as client:
        with pytest.raises(NotIsapi):
            await client.connect("127.0.0.1", "admin", "x", port=serve_http.port, sdk=True)
        with pytest.raises(Unreachable):
            await client.connect("127.0.0.1", "admin", "x", port=1, sdk=True)

        async def unknown(*_args: object) -> None:
            import socket  # noqa: PLC0415

            raise socket.gaierror

        monkeypatch.setattr(asyncio, "open_connection", unknown)
        with pytest.raises(NameNotResolved):
            await client.connect("door.invalid", "admin", "x", sdk=True)
    assert device.logins == 0


@pytest.fixture
async def serve_http() -> AsyncIterator[TestServer]:
    """Yield a device's web server."""
    from aiohttp.test_utils import TestServer  # noqa: PLC0415

    server = TestServer(FakeIsapiDevice("door_station").app())
    await server.start_server()
    yield server
    await server.close()


async def test_who_the_device_is(device: FakeSdkDevice, make_link: Callable[..., SdkLink]) -> None:
    """The login says it: no command is sent, and one login is enough."""
    body = bytearray(96)
    body[:4], body[4:13], body[66:68] = USER_ID.to_bytes(4, "big"), b"DS-KD0000", (602).to_bytes(2, "big")
    device.last_answer = bytes(body)
    link = make_link()
    assert await link.read_identity() == PortIdentity("DS-KD0000", 602)
    assert await link.read_identity() is not None
    assert (device.logins, device.commands) == (1, [])
