"""The call server as an extension of another SIP server, on loopback."""

from __future__ import annotations

import asyncio
import socket
from typing import TYPE_CHECKING
from xml.etree import ElementTree as ET

import pytest
from aiosipua import SipRequest

from aiohikvision import (
    CallServer,
    CallState,
    Extension,
    ExtensionAccount,
    ExtensionState,
    RegisteredDevice,
    Transport,
    indoor_extension,
)
from aiohikvision.sip import extension as module
from tests.fakes import FakeDoorStation
from tests.fakes.sip_server import FakeSipServer
from tests.test_calls import HOST, until

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from aiosipua import SipResponse

PASSWORD = "REDACTED-1"  # noqa: S105  # an invented one


@pytest.fixture
async def sip_server() -> AsyncIterator[tuple[FakeSipServer, int]]:
    """Give a SIP server of somebody else, and its port."""
    other = FakeSipServer()
    port = await other.start()
    yield other, port
    other.stop()


@pytest.fixture
async def calls() -> AsyncIterator[CallServer]:
    """Give a started call server that knows no door station."""
    server = CallServer(Transport(local_addr=(HOST, 0)), advertise=HOST, rtp_host=HOST)
    await server.start()
    yield server
    await server.stop()


@pytest.fixture
def _quick(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make every wait short."""
    for name in (
        "ANSWER_TIMEOUT",
        "RETRY_UNREACHABLE",
        "RETRY_REFUSED",
        "SHORTEST_PAUSE",
        "GOODBYE_TIMEOUT",
    ):
        monkeypatch.setattr(module, name, 0.03)


def _account(port: int, number: str = "200", **changes: str | int) -> ExtensionAccount:
    """Return an account of the fake server."""
    return ExtensionAccount(HOST, number, port=port, **{"password": PASSWORD, **changes})  # type: ignore[arg-type]


def _address(calls: CallServer) -> tuple[str, int]:
    udp = calls.transport._udp_transport
    assert udp is not None
    return HOST, int(udp.get_extra_info("sockname")[1])


async def test_it_registers_and_takes_calls(sip_server: tuple[FakeSipServer, int], calls: CallServer) -> None:
    """The server takes its password, its calls ring here, and it leaves when it stops."""
    other, port = sip_server
    states: list[ExtensionState] = []
    extension = calls.register(_account(port), on_change=lambda changed: states.append(changed.state))
    assert extension.host == ""
    await until(lambda: extension.registered)
    assert extension.host == HOST
    assert other.contacts == {"200": f"<sip:200@{HOST}:{_address(calls)[1]}>"}
    assert other.requests[0].uri == f"sip:{HOST}:{port}"
    assert other.requests[0].body in (None, b"", "")
    assert PASSWORD not in repr(extension.account)

    # The caller is another device of that server, whose calls come from its address
    caller = FakeDoorStation(HOST)
    await caller.start(_address(calls))
    fake = caller.call("200")
    await asyncio.wait_for(fake.ringing.wait(), 30)
    call = calls.current(HOST)
    assert call is not None
    assert (call.callee, call.caller) == ("200", "100")
    await calls.answer(call.id)
    await fake.answered()
    pressed: list[tuple[str | None, str]] = []
    transport = caller.transport
    heard = transport.on_message

    def hear(message: SipRequest | SipResponse, addr: tuple[str, int]) -> None:
        if isinstance(message, SipRequest) and message.method == "INFO":
            pressed.append((message.get_header("content-type"), message.text))
        assert heard is not None
        heard(message, addr)

    transport.on_message = hear
    calls.send_digit(call.id, "#")
    await until(lambda: pressed)
    assert pressed == [("application/dtmf-relay", "Signal=#\r\nDuration=160\r\n")]
    with pytest.raises(ValueError, match="a key is one of"):
        calls.send_digit(call.id, "##")
    call._incoming = None
    calls.send_digit(call.id, "#")  # nothing to send it through
    await caller.stop()

    await calls.unregister(extension)
    assert other.contacts == {}
    assert calls.transport.servers == {}
    assert states == [ExtensionState.REGISTERING, ExtensionState.REGISTERED, ExtensionState.STOPPED]
    await extension.stop()  # nothing left to do


async def test_one_call_for_each_extension(sip_server: tuple[FakeSipServer, int], calls: CallServer) -> None:
    """Two extensions of one server ring at the same time, and one of them only once."""
    _, port = sip_server
    first = calls.register(_account(port))
    second = calls.register(_account(port, "201", user_name="200"))
    await until(lambda: first.registered and second.registered)
    caller = FakeDoorStation(HOST)
    await caller.start(_address(calls))
    for number in ("200", "201"):
        await asyncio.wait_for(caller.call(number).ringing.wait(), 30)
    with pytest.raises(RuntimeError, match="486"):
        await caller.call("200").answered()
    ringing = [call.callee for call in calls.calls.values() if call.state is CallState.RINGING]
    assert ringing == ["200", "201"]
    await caller.stop()


@pytest.mark.usefixtures("_quick")
async def test_an_indoor_station_is_told_the_device(
    sip_server: tuple[FakeSipServer, int], calls: CallServer
) -> None:
    """Each REGISTER says the serial number an indoor station looks for, and the one that leaves too."""
    other, port = sip_server
    other.user = "10000000005"
    account = indoor_extension(HOST, PASSWORD, device=RegisteredDevice("Q00000000", "A & B"))
    assert account.port == 5065
    assert indoor_extension(HOST, PASSWORD, number=7).number == "10000000007"
    assert indoor_extension(HOST, PASSWORD).device == RegisteredDevice()
    with pytest.raises(ValueError, match="1 or more"):
        indoor_extension(HOST, PASSWORD, number=0)
    extension = calls.register(_account(port, account.number, device=account.device))  # type: ignore[arg-type]
    await until(lambda: extension.registered)
    await calls.unregister(extension)
    assert other.contacts == {}
    for request in other.requests:
        assert request.get_header("content-type") == "text/xml"
        document = ET.fromstring(request.text)  # noqa: S314  # our own
        assert document.findtext("regDevSerial") == "Q00000000"
        assert document.findtext("regDevName") == "A & B"


@pytest.mark.usefixtures("_quick")
async def test_a_refused_account_is_tried_again(
    sip_server: tuple[FakeSipServer, int], calls: CallServer
) -> None:
    """A wrong password says so, and the extension registers once the server takes it."""
    other, port = sip_server
    other.password = "REDACTED-2"  # noqa: S105  # an invented one
    extension = calls.register(_account(port))
    await until(lambda: extension.state is ExtensionState.REFUSED)
    assert extension.reason == "401 Unauthorized"
    count = len(other.requests)
    await until(lambda: len(other.requests) > count + 2)
    assert not extension.registered
    other.password = PASSWORD
    await until(lambda: extension.registered)
    assert extension.reason == ""
    other.refuses = "403 Forbidden"
    other.granted = 0
    await calls.unregister(extension)
    assert extension.state is ExtensionState.STOPPED


@pytest.mark.usefixtures("_quick")
async def test_a_server_that_goes_away(sip_server: tuple[FakeSipServer, int], calls: CallServer) -> None:
    """Unanswered, it stays registered for the time it was granted, then is out of reach, and comes back."""
    other, port = sip_server
    other.granted = 1
    other.at_least = 900
    extension = calls.register(_account(port))
    await until(lambda: extension.registered)
    assert other.requests[-1].get_header("expires") == "900"
    other.silent = True
    count = len(other.requests)
    await until(lambda: len(other.requests) > count + 2)
    assert extension.registered
    await until(lambda: extension.state is ExtensionState.UNREACHABLE, timeout=30)
    other.silent = False
    await until(lambda: extension.registered)
    other.silent = True
    await calls.unregister(extension)  # it does not wait for ever


@pytest.mark.usefixtures("_quick")
async def test_a_name_nobody_knows(calls: CallServer, monkeypatch: pytest.MonkeyPatch) -> None:
    """A server whose name is not known is out of reach."""

    async def unknown(_server: str) -> str:
        raise socket.gaierror

    monkeypatch.setattr(module, "_address_of", unknown)
    extension = calls.register(ExtensionAccount("sip.example.com", "200"))
    await until(lambda: extension.state is ExtensionState.UNREACHABLE)
    assert extension._registration.aor == "sip:200@sip.example.com"
    extension.start()  # it already has
    assert isinstance(extension, Extension)


async def test_only_once_started() -> None:
    """The address to give the server is known once the call server listens."""
    server = CallServer(Transport(local_addr=(HOST, 0)), advertise=HOST)
    with pytest.raises(RuntimeError, match="start the call server"):
        server.register(ExtensionAccount(HOST, "200"))
