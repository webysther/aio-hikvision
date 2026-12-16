"""Registrar: the door's VoIP line registers with us, refreshes, and expires."""

from __future__ import annotations

import asyncio

import pytest
from aiosipua import SipDigestAuth, SipMessage, SipRequest, SipResponse, SipUAS
from aiosipua.auth import answer_challenge

from aiohikvision import (
    CallServer,
    Extension,
    ExtensionAccount,
    ExtensionState,
    Registrar,
    Registration,
    Transport,
)
from aiohikvision.sip.challenge import NONCE_SECONDS

from .conftest import DOOR, Collector, register


class Clock:
    """A clock the test moves by hand."""

    def __init__(self) -> None:
        """Start at 1000 s."""
        self.now = 1000.0

    def __call__(self) -> float:
        """Return the time now."""
        return self.now


def request(data: bytes) -> SipRequest:
    """Parse a request, as the transport would."""
    message = SipMessage.parse(data)
    assert isinstance(message, SipRequest)
    return message


@pytest.fixture
def clock() -> Clock:
    """Give a hand-moved clock."""
    return Clock()


@pytest.fixture
def changes() -> list[tuple[Registration, bool]]:
    """Collect the registrations that came and went."""
    return []


@pytest.fixture
def registrar(clock: Clock, changes: list[tuple[Registration, bool]]) -> Registrar:
    """Build a registrar granting at most 10 minutes."""
    return Registrar(
        max_expires=600, clock=clock, on_change=lambda r, registered: changes.append((r, registered))
    )


def test_the_door_registers(registrar: Registrar, changes: list[tuple[Registration, bool]]) -> None:
    """The door gets a 200 with our tag and the time granted, and is remembered."""
    response = registrar.answer(request(register()), (DOOR, 5060))
    assert isinstance(response, SipResponse)
    assert response.status_code == 200
    assert response.get_header("to") is not None
    assert ";tag=" in (response.get_header("to") or "")
    assert response.get_header("contact") == f"<sip:100@{DOOR}:5060;line=REDACTED>;expires=600"
    assert response.get_header("expires") == "600"
    assert response.get_header("call-id") == f"1554248840@{DOOR}"
    assert response.get_header("cseq") == "1 REGISTER"
    assert (response.get_header("via") or "").startswith(f"SIP/2.0/UDP {DOOR}:5060")
    registration = registrar.registration(DOOR)
    assert registration is not None
    assert registration.user == "100"
    assert registration.contact == f"sip:100@{DOOR}:5060;line=REDACTED"
    assert registration.user_agent == "HKVS/2.0"
    assert changes == [(registration, True)]


def test_a_shorter_time_is_kept(registrar: Registrar) -> None:
    """When the door asks for less than the most we grant, it gets what it asked."""
    response = registrar.answer(request(register(expires=120)), (DOOR, 5060))
    assert response.get_header("expires") == "120"


def test_refresh_is_quiet_and_extends(
    registrar: Registrar, clock: Clock, changes: list[tuple[Registration, bool]]
) -> None:
    """Registering again moves the end, without telling anyone."""
    registrar.answer(request(register()), (DOOR, 5060))
    clock.now += 500
    registrar.answer(request(register()), (DOOR, 5060))
    clock.now += 500
    assert registrar.registration(DOOR) is not None
    assert len(changes) == 1


def test_expiry(registrar: Registrar, clock: Clock, changes: list[tuple[Registration, bool]]) -> None:
    """A door that stops registering is gone once its time runs out."""
    registrar.answer(request(register()), (DOOR, 5060))
    clock.now += 599
    assert registrar.prune() == []
    clock.now += 1
    assert registrar.registration(DOOR) is None
    expired = registrar.prune()
    assert [r.user for r in expired] == ["100"]
    assert changes[-1] == (expired[0], False)
    assert registrar.prune() == []


def test_unregister(registrar: Registrar, changes: list[tuple[Registration, bool]]) -> None:
    """Expires 0 removes the line."""
    registrar.answer(request(register()), (DOOR, 5060))
    response = registrar.answer(request(register(expires=0)), (DOOR, 5060))
    assert response.status_code == 200
    assert response.get_header("expires") == "0"
    assert response.get_header("contact") is None
    assert registrar.registration(DOOR) is None
    assert [registered for _, registered in changes] == [True, False]


def test_unregister_unknown_line_is_quiet(
    registrar: Registrar, changes: list[tuple[Registration, bool]]
) -> None:
    """Removing a line we never had still gets a 200."""
    response = registrar.answer(request(register(expires=0)), (DOOR, 5060))
    assert response.status_code == 200
    assert changes == []


def test_contact_expires_wins(registrar: Registrar) -> None:
    """The Contact's expires parameter comes before the Expires header (RFC 3261 203.0.113.1)."""
    data = register().replace(b";line=REDACTED>", b";line=REDACTED>;expires=60")
    response = registrar.answer(request(data), (DOOR, 5060))
    assert response.get_header("expires") == "60"


def test_without_expires_the_most_is_granted(registrar: Registrar) -> None:
    """A REGISTER that asks for no time gets the most we grant."""
    data = register().replace(b"Expires: 3600\r\n", b"")
    response = registrar.answer(request(data), (DOOR, 5060))
    assert response.get_header("expires") == "600"


def test_a_register_without_user_is_refused(registrar: Registrar) -> None:
    """There is no line to register without a user in To."""
    data = register().replace(b"To: REDACTED <sip:100@", b"To: REDACTED <sip:")
    response = registrar.answer(request(data), (DOOR, 5060))
    assert response.status_code == 400
    assert registrar.registration(DOOR) is None


def test_lines_of_a_door(registrar: Registrar) -> None:
    """A door's two lines are kept apart."""
    registrar.answer(request(register()), (DOOR, 5060))
    second = register().replace(b"sip:100@", b"sip:101@")
    registrar.answer(request(second), (DOOR, 5060))
    first = registrar.registration(DOOR, "100")
    other = registrar.registration(DOOR, "101")
    assert first is not None
    assert other is not None
    assert first.user == "100"
    assert other.user == "101"
    assert registrar.registration(DOOR, "102") is None
    assert registrar.registration("192.0.2.99") is None


async def test_over_udp() -> None:
    """A real UAS on loopback answers the door's REGISTER and ignores its keepalive."""
    loop = asyncio.get_running_loop()
    transport = Transport(local_addr=("127.0.0.1", 0), allowed_hosts={"127.0.0.1"})
    uas = SipUAS(transport)
    registrar = Registrar()
    registrar.attach(uas)
    await uas.start()
    door, protocol = await loop.create_datagram_endpoint(Collector, local_addr=("127.0.0.1", 0))
    try:
        assert transport._udp_transport is not None
        server = transport._udp_transport.get_extra_info("sockname")[:2]
        port = door.get_extra_info("sockname")[1]
        door.sendto(b"jaK\x00", server)
        door.sendto(register(door="127.0.0.1", port=port), server)
        await asyncio.wait_for(protocol.arrived.wait(), 30)
        response = SipMessage.parse(protocol.received[0][1])
        assert isinstance(response, SipResponse)
        assert response.status_code == 200
        assert transport.keepalives == 1
        assert registrar.registration("127.0.0.1") is not None
    finally:
        door.close()
        await uas.stop()


def test_a_contact_without_angle_brackets(registrar: Registrar) -> None:
    """A bare Contact URI is kept without its parameters."""
    data = register().replace(
        f"Contact: <sip:100@{DOOR}:5060;line=REDACTED>".encode(), f"Contact: sip:100@{DOOR}:5060".encode()
    )
    response = registrar.answer(request(data), (DOOR, 5060))
    assert response.status_code == 200
    registration = registrar.registration(DOOR)
    assert registration is not None
    assert registration.contact == f"sip:100@{DOOR}:5060"


def test_a_wildcard_contact_removes_the_line(
    registrar: Registrar, changes: list[tuple[Registration, bool]]
) -> None:
    """``Contact: *`` with ``Expires: 0`` removes every binding of the line (RFC 3261 10.2.2)."""
    registrar.answer(request(register()), (DOOR, 5060))
    data = register(expires=0).replace(
        f"Contact: <sip:100@{DOOR}:5060;line=REDACTED>".encode(), b"Contact: *"
    )
    response = registrar.answer(request(data), (DOOR, 5060))
    assert response.status_code == 200
    assert response.get_header("expires") == "0"
    assert registrar.registration(DOOR) is None
    assert [registered for _, registered in changes] == [True, False]


PASSWORD = "s3cret-pass"  # noqa: S105 (a test double's password)


@pytest.fixture
def guarded(clock: Clock) -> Registrar:
    """Build a registrar that asks line 100 for its password."""
    return Registrar(clock=clock, passwords={"100": PASSWORD})


def signed(response: SipResponse, password: str = PASSWORD, *, name: str = "100") -> bytes:
    """Answer a 401 with a password, as a SIP phone does."""
    line = request(register())
    answered = answer_challenge(SipDigestAuth(name, password), response, 401, "REGISTER", line.uri)
    assert answered is not None
    return with_header(*answered)


def with_header(name: str, value: str) -> bytes:
    """Return the door's REGISTER with one more header."""
    return register().replace(b"Expires:", f"{name}: {value}\r\nExpires:".encode(), 1)


def test_a_line_is_asked_for_its_password(guarded: Registrar) -> None:
    """The first REGISTER gets a 401; the same one with the password, a 200."""
    asked = guarded.answer(request(register()), (DOOR, 5060))
    assert asked.status_code == 401
    challenge = asked.get_header("www-authenticate") or ""
    assert challenge.startswith('Digest realm="aiohikvision", nonce="')
    assert "stale" not in challenge
    assert guarded.registration(DOOR) is None
    assert guarded.answer(request(signed(asked)), (DOOR, 5060)).status_code == 200
    assert guarded.registration(DOOR) is not None


def test_a_line_may_log_in_with_another_name(guarded: Registrar) -> None:
    """The password is the line's, whatever name the door signs with."""
    asked = guarded.answer(request(register()), (DOOR, 5060))
    assert guarded.answer(request(signed(asked, name="front-door")), (DOOR, 5060)).status_code == 200


def test_a_wrong_password_is_refused(guarded: Registrar, caplog: pytest.LogCaptureFixture) -> None:
    """It gets a 403, as a line nobody gave a password; neither password is logged."""
    asked = guarded.answer(request(register()), (DOOR, 5060))
    assert guarded.answer(request(signed(asked, "other-pass")), (DOOR, 5060)).status_code == 403
    guarded.passwords = {"101": PASSWORD}
    assert guarded.answer(request(signed(asked)), (DOOR, 5060)).status_code == 403
    guarded.passwords = {}
    assert guarded.answer(request(signed(asked)), (DOOR, 5060)).status_code == 403
    assert guarded.registration(DOOR) is None
    assert "has not the password of line 100" in caplog.text
    assert PASSWORD not in caplog.text
    assert "other-pass" not in caplog.text


def test_an_old_nonce_is_stale(guarded: Registrar, clock: Clock) -> None:
    """A line that signs with a nonce that ran out is told its password is right, and signs again."""
    asked = guarded.answer(request(register()), (DOOR, 5060))
    clock.now += NONCE_SECONDS
    stale = guarded.answer(request(signed(asked)), (DOOR, 5060))
    assert stale.status_code == 401
    assert (stale.get_header("www-authenticate") or "").endswith("stale=true")
    assert guarded.answer(request(signed(stale)), (DOOR, 5060)).status_code == 200


def test_a_nonce_serves_its_address_only(guarded: Registrar) -> None:
    """What a door signed does not register another address."""
    asked = guarded.answer(request(register()), (DOOR, 5060))
    assert guarded.answer(request(signed(asked)), ("192.0.2.99", 5060)).status_code == 401
    assert guarded.registration("192.0.2.99") is None


@pytest.mark.parametrize(
    ("credentials", "status"),
    [
        ("Basic MTAwOng=", 401),
        ('Digest username="100", realm="elsewhere", nonce="1", uri="{uri}", response="0"', 401),
        ('Digest username="100", realm="aiohikvision", nonce="1", uri="sip:other", response="0"', 403),
        (
            'Digest username="100", realm="aiohikvision", nonce="1", uri="{uri}", nc=zz, qop=auth',
            403,
        ),
        ('Digest username="100", realm="aiohikvision", uri="{uri}", response="0"', 403),
        ('Digest username="100", realm="aiohikvision"', 403),
    ],
)
def test_credentials_that_prove_nothing(guarded: Registrar, credentials: str, status: int) -> None:
    """Another scheme or realm is asked again; what cannot be the password is refused."""
    written = credentials.format(uri=request(register()).uri)
    data = with_header("Authorization", written)
    assert guarded.answer(request(data), (DOOR, 5060)).status_code == status
    assert guarded.registration(DOOR) is None


def test_a_made_up_nonce_is_stale(guarded: Registrar) -> None:
    """A nonce we never gave (before a restart, or no number at all) is asked again, as an old one."""
    for nonce in ("1.beef", "not-ours"):
        ours = guarded.answer(request(register()), (DOOR, 5060))
        ours.headers.set_single("WWW-Authenticate", f'Digest realm="aiohikvision", nonce="{nonce}"')
        assert guarded.answer(request(signed(ours)), (DOOR, 5060)).status_code == 401


async def test_our_own_extension_registers_with_its_password() -> None:
    """Both sides of the library over UDP: one call server asks, the other answers."""
    host = "127.0.0.1"
    registrar = Registrar(passwords={"100": PASSWORD})
    server = CallServer(
        Transport(local_addr=(host, 0), allowed_hosts={host}), advertise=host, registrar=registrar
    )
    phone = CallServer(Transport(local_addr=(host, 0)), advertise=host)
    await server.start()
    await phone.start()
    registered = asyncio.Event()

    def changed(extension: Extension) -> None:
        if extension.state is ExtensionState.REGISTERED:
            registered.set()

    try:
        udp = server.transport._udp_transport
        assert udp is not None
        port = udp.get_extra_info("sockname")[1]
        extension = phone.register(
            ExtensionAccount(server=host, port=port, number="100", password=PASSWORD),
            on_change=changed,
        )
        await asyncio.wait_for(registered.wait(), 30)
        assert extension.state is ExtensionState.REGISTERED
        assert registrar.registration(host, "100") is not None
    finally:
        await phone.stop()
        await server.stop()
