"""The messages of the cloud of the Hik-Connect app, with a double of their servers.

The vectors of the keys are made-up ones that pyEzvizApi published.
"""

from __future__ import annotations

import asyncio
import logging
from contextlib import aclosing
from functools import partial
from typing import TYPE_CHECKING

import pytest

from aiohikvision import (
    BadCredentials,
    CallStatus,
    CloudAccount,
    CloudMessage,
    CloudMessageKind,
    HikConnectApp,
    Unreachable,
)
from aiohikvision.cloud.app import push
from aiohikvision.cloud.app.login import hashed
from aiohikvision.cloud.app.push import read_packet
from aiohikvision.cloud.app.push_frames import connect_packet, decrypt, master_key, shared_key
from aiohikvision.parsers.cloud import parse_message
from tests.fakes import FakePushServer
from tests.fakes.app_cloud import SERIAL
from tests.fakes.app_servers import packet, unseal

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable

    from tests.fakes import FakeAppCloud

RING = {"ext": f"3,3,0,{SERIAL},1,x", "alert": "Doorbell"}
RENEWAL = "/v3/apigateway/login"
NEW, KNOWN, RENEW, BROKER = 4, 3, 7, 10


@pytest.fixture(autouse=True)
def _no_wait(monkeypatch: pytest.MonkeyPatch) -> None:
    """Connect again at once."""
    monkeypatch.setattr(push, "RETRY_STEP", 0.0)


@pytest.fixture
async def server(app_cloud: FakeAppCloud) -> AsyncIterator[FakePushServer]:
    """Yield the servers of the messages, with a ring to tell."""
    async with FakePushServer(lambda: app_cloud._valid or "") as fake:
        app_cloud.push_server = ("127.0.0.1", fake.port)
        fake.to_send = [fake.message(RING)]
        yield fake


class States(list[dict[str, str]]):
    """The states an application would keep."""


async def until(condition: Callable[[], object]) -> None:
    """Wait for something the double was told."""
    async with asyncio.timeout(30):
        while not condition():  # noqa: ASYNC110  # the double has nothing to wait on
            await asyncio.sleep(0.01)


async def listen(
    account: CloudAccount,
    count: int = 1,
    *,
    state: dict[str, str] | None = None,
    states: States | None = None,
) -> list[CloudMessage]:
    """Return the first messages."""
    read: list[CloudMessage] = []
    on_state = None if states is None else states.append
    async with asyncio.timeout(30), aclosing(account.messages(state, on_state=on_state)) as messages:
        async for message in messages:
            read.append(message)
            if len(read) == count:
                break
    return read


# --------------------------------------------------------------------- keys


def test_the_keys_of_the_handshake() -> None:
    """As the library of the app makes them."""
    shared = shared_key(b"0123456789abcdef0123456789abcdef", b"MOBILE:ys7:synthetic-user:synthetic-phone")
    assert shared == b"3DD7AAECD3B4BADF1061F42002EE6AC8"
    assert master_key(bytes.fromhex("11223344"), shared) == b"B130C5D0C2CD374E"
    for wrong in (b"", b"x", bytes(16)):
        with pytest.raises(ValueError):  # noqa: PT011  # cryptography's own words
            decrypt(b"a key of 16 byte", wrong)


# ----------------------------------------------------------------- messages


async def test_a_ring_as_it_happens(
    app_cloud: FakeAppCloud, account: CloudAccount, server: FakePushServer, caplog: pytest.LogCaptureFixture
) -> None:
    """The client is made, connects with a will, and confirms what it is told."""
    caplog.set_level(logging.DEBUG, "aiohikvision")
    states = States()
    (message,) = await listen(account, states=states)
    assert (message.kind, message.call, message.channel) == (CloudMessageKind.CALL, CallStatus.RINGING, 1)
    assert message.serial == SERIAL
    assert server.requests == [1, NEW, BROKER]
    (connection,) = server.connections
    assert connection["flags"] == 0x80 | 0x2E
    assert connection["interval"] == 30
    assert connection["client"] == server.client_id
    assert b"/firstconnect\0" in connection["rest"]
    await until(lambda: server.confirmed)
    assert server.confirmed == [b"\x00\x07"]
    assert len(app_cloud.asked("/v3/push/token")) == 1
    (state,) = states
    assert state["client_id"] == server.client_id.hex()
    assert state["client"].startswith("MOBILE:HikConnect2022:user-1:")
    assert state["master_key"] not in caplog.text


async def test_the_will(account: CloudAccount, server: FakePushServer) -> None:
    """It names the client, for the cloud to know it is gone."""
    await listen(account)
    rest = server.connections[0]["rest"]
    at = 12 + 32
    topic = rest[at + 2 : at + 2 + 128]
    assert topic.rstrip(b"\0").endswith(b"/firstconnect")
    size = int.from_bytes(rest[at + 130 : at + 132])
    assert b'"SubSerial":"MOBILE:' in unseal(server.key, rest[at + 132 : at + 132 + size])


async def test_a_state_kept_before(account: CloudAccount, server: FakePushServer) -> None:
    """The same client goes on: no new one is made, nor the account proved again."""
    states = States()
    await listen(account, states=states)
    server.requests.clear()
    await listen(account, state=states[-1], states=states)
    assert server.requests == [RENEW, BROKER]
    assert len(states) == 1
    for change in ({"made_at": "0"}, {"session": "another"}, {"master_key": ""}):
        server.requests.clear()
        await listen(account, state=states[0] | change, states=states)
        assert server.requests == [1, KNOWN, BROKER]
    for change in ({"client": "somebody else"}, {"client_id": "spoilt"}):
        server.requests.clear()
        await listen(account, state=states[0] | change)
        assert server.requests == [1, NEW, BROKER]


async def test_a_client_the_server_forgot(account: CloudAccount, server: FakePushServer) -> None:
    """What it does not take any more is asked for again."""
    states = States()
    await listen(account, states=states)
    server.requests.clear()
    server.refuses = [10]
    await listen(account, state=states[-1], states=states)
    assert server.requests == [RENEW, 1, KNOWN, BROKER]
    server.requests.clear()
    server.refuses = [4]
    await listen(account, state=states[-1], states=states)
    assert server.requests == [RENEW, 1, NEW, BROKER]


async def test_a_server_that_wants_lower_case(account: CloudAccount, server: FakePushServer) -> None:
    """The other way of making the key is tried after a refusal."""
    server.lower = True
    assert await listen(account)
    assert server.requests == [1, 1, NEW, BROKER]


async def test_a_connection_that_is_lost(
    account: CloudAccount, server: FakePushServer, caplog: pytest.LogCaptureFixture
) -> None:
    """It is opened again, and the next one says it was cut; a few failures in a row are told once."""
    server.to_send += [packet(0x40, b"\0\1"), server.message({}, "1000/3")]
    assert len(await listen(account, 2)) == 2
    assert b"/breakconnect\0" in server.connections[1]["rest"]
    assert "stopped" not in caplog.text
    server.refuses = [99] * 4
    assert await listen(account)
    assert caplog.text.count("3 in a row") == 1


async def test_a_connection_the_server_still_has(account: CloudAccount, server: FakePushServer) -> None:
    """It goes on with it, without a will."""
    server.connection_codes = [4]
    assert await listen(account)
    assert [connection["flags"] for connection in server.connections] == [0xAE, 0x80]


def _asked(server: FakePushServer, request: int, times: int) -> bool:
    return server.requests.count(request) >= times


async def test_servers_that_do_something_else(account: CloudAccount, server: FakePushServer) -> None:
    """Each failure is followed by another try, until it works."""
    server.lies = True
    server.subscription = 0x80
    server.broker = {}
    heard = asyncio.create_task(listen(account))
    for name, value, asked in (("lies", False, 1), ("broker", None, BROKER), ("subscription", 0, BROKER)):
        # Asked twice more: the first try failed with the server as it is now
        await until(partial(_asked, server, asked, server.requests.count(asked) + 2))
        assert not heard.done()
        setattr(server, name, value)
    assert await heard


async def test_a_server_of_another_kind(account: CloudAccount, server: FakePushServer) -> None:
    """What it says is no answer of the handshake."""
    answers = [packet(0x30, bytes(4)), packet(0x20, b""), b"\x20\xff\xff\xff\xff", b"\x20\xff\xff\xff\x7f"]
    serve = server.serve

    async def other(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        if not answers:
            await serve(reader, writer)
            return
        await read_packet(reader)
        writer.write(answers.pop())

    server.serve = other  # type: ignore[method-assign]  # a server that is not the cloud's
    assert await listen(account)


async def test_a_renewal_answered_to_another(
    account: CloudAccount, server: FakePushServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The number of the request has to come back."""
    states = States()
    await listen(account, states=states)
    server.requests.clear()
    plain = decrypt
    lies = [True]

    def swapped(key: bytes, data: bytes) -> bytes:
        read = plain(key, data)
        return b"\xff\xff" + read if lies and lies.pop() else read

    monkeypatch.setattr(push, "decrypt", swapped)
    assert await listen(account, state=states[-1])
    assert server.requests == [RENEW, RENEW, BROKER]


# ------------------------------------------------------------- registration


async def test_a_registration_the_cloud_does_not_take(
    app_cloud: FakeAppCloud, account: CloudAccount, server: FakePushServer
) -> None:
    """The session is renewed, which registers it, but not at every try."""
    app_cloud.takes_push = False
    server.connection_codes = [1, 1]
    assert await listen(account)
    assert len(app_cloud.asked(RENEWAL)) == 1


async def test_a_session_of_the_older_login(
    app_cloud: FakeAppCloud, account: CloudAccount, server: FakePushServer
) -> None:
    """It is not registered: it is renewed first."""
    app_cloud.has_new_login = False
    assert await listen(account)
    assert len(app_cloud.asked(RENEWAL)) == 1
    assert len(app_cloud.asked("/v3/push/token")) == 0
    assert server.connections


async def test_refused_credentials_stop_the_messages(app_cloud: FakeAppCloud, account: CloudAccount) -> None:
    """The one that listens has to know."""
    account.replace_credentials(app_cloud.username, "not-the-right-password")
    with pytest.raises(BadCredentials):
        await listen(account)


async def test_a_cloud_that_does_not_say_where(app_cloud: FakeAppCloud, account: CloudAccount) -> None:
    """It is asked again later."""
    assert isinstance(account.route, HikConnectApp)
    with pytest.raises(Unreachable, match="where its messages are"):
        await push.Push(account.route, None, None)._register()
    assert app_cloud.asked("/v3/configurations/system/info")


# ------------------------------------------------------------- signs of life


async def test_signs_of_life(
    account: CloudAccount, server: FakePushServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    """They go at the interval the server asks for, and two without an answer lose the connection."""
    monkeypatch.setattr(push, "INTERVAL", 0.2)
    monkeypatch.setattr(push, "connect_packet", _whole_seconds(connect_packet))
    ring = server.to_send.pop()
    waiting = asyncio.create_task(listen(account))
    await until(lambda: server.pings >= 2)
    assert len(server.connections) == 1
    server.answers_pings = False
    await until(lambda: len(server.connections) > 1)
    server.to_send = [ring]
    assert await waiting


def _whole_seconds(write: object) -> object:
    """Let a test have an interval MQTT cannot write."""
    assert callable(write)
    return lambda *args, **options: write(*args, **options | {"interval": 1})


async def test_an_interval_the_server_asks_for(account: CloudAccount, server: FakePushServer) -> None:
    """It is kept for the next connection; one that cannot be is not."""
    server.to_send = [
        server.message({"KeepAlive": {"Interval": 90}}, "1000/1", confirm=False),
        server.message({"KeepAlive": {"Interval": 0}}, "1000/1"),
        server.message({"KeepAlive": {}}, "1000/1"),
        server.message({}, "1000/3"),
    ]
    waiting = asyncio.create_task(listen(account))
    await until(lambda: len(server.connections) > 1)
    assert server.connections[1]["interval"] == 90
    server.to_send = [server.message(RING)]
    assert await waiting


async def test_messages_that_cannot_be_read(account: CloudAccount, server: FakePushServer) -> None:
    """They are confirmed and passed over; one of another kind is handed on as it came."""
    server.to_send = [
        server.message(b"no document"),
        server.message([1]),
        server.message({}, "other"),
        server.message({}, "5/5"),
        packet(0x30, b"\x00\x0e/client/9000/1" + b"not encrypted"),
        server.message({"ext": "77,1"}),
    ]
    (message,) = await listen(account)
    assert message == CloudMessage(CloudMessageKind.OTHER, content={"ext": "77,1"})


# ------------------------------------------------------- what a message says


@pytest.mark.parametrize(
    ("ext", "kind", "channel", "call"),
    [
        (f"3,4,0,{SERIAL},2", CloudMessageKind.CALL, 2, CallStatus.IDLE),
        (f"3,100,0,{SERIAL},1,x", CloudMessageKind.CALL, 1, CallStatus.ON_CALL),
        (f"14,0,{SERIAL},1,0,0,1", CloudMessageKind.CALL, 1, CallStatus.RINGING),
        (f'99,0,deviceOffline,{{"deviceSerial":"{SERIAL}","a":1}}', CloudMessageKind.OFFLINE, None, None),
    ],
)
def test_what_a_message_is_about(
    ext: str, kind: CloudMessageKind, channel: int | None, call: CallStatus | None
) -> None:
    """The fields of ``ext`` say it."""
    message = parse_message({"ext": ext})
    assert (message.kind, message.serial, message.channel, message.call) == (kind, SERIAL, channel, call)


def test_an_alarm_and_a_status() -> None:
    """Their number, their text and their topic; neither the device nor the text is shown."""
    alarm = parse_message({"ext": f"1,2026-12-15 10:00:00,{SERIAL},1,10002,x", "alert": "Motion at the gate"})
    assert (alarm.kind, alarm.alarm, alarm.text) == (CloudMessageKind.ALARM, 10002, "Motion at the gate")
    assert SERIAL not in repr(alarm)
    assert "Motion" not in repr(alarm)
    status = parse_message({"ext": f'{{"x-type": "zone", "deviceSerial": "{SERIAL}-1"}}'})
    assert (status.kind, status.serial, status.topic) == (CloudMessageKind.STATUS, SERIAL, "zone")
    assert parse_message({"ext": '{"x-type": "zone"}'}).serial is None


@pytest.mark.parametrize(
    "ext", [None, "", "{}", "1,x,y,1,alarm", "3,9,0,K1,1", "14,0,K1,1,0,0,9", "99,0,deviceOffline,{}"]
)
def test_a_message_of_another_kind(ext: str | None) -> None:
    """It is handed on as it came."""
    message = {"ext": ext, "alert": "Something"}
    assert parse_message(message) == CloudMessage(CloudMessageKind.OTHER, content=message)


def test_the_digest_of_a_text() -> None:
    """The app writes passwords so."""
    assert hashed("abc") == "900150983cd24fb0d6963f7d28e17f72"
