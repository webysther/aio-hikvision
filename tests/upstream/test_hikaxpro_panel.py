"""The fake alarm panel, logged in to as its web page does, read and armed by this library as by hikaxpro.

No AX PRO was measured: the fake panel is a camera's fixtures with a capabilities document that says
it is an alarm panel, and the made-up status answers of the library's own alarm panel tests. hikaxpro
always logs in to the panel's web session (``sessionLogin``) and sends every request with its cookie,
as the library does with ``connect(..., session_login=True)``. Logged in so to the same fake panel,
hikaxpro reads and sends what is pinned below, except the MAC address: it reads the first network
interface's, which the fixtures anonymized separately from ``deviceInfo``'s.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Final

from aiohikvision.auth.session import SessionChallenge, session_password
from aiohikvision.models.alarm_panel import Arming, PeripheralKind
from aiohikvision.parsers.alarm_panel import ZONES_PATH
from tests.fakes.isapi import SESSION_CHALLENGE, SESSION_ID, SESSION_ITERATIONS, SESSION_SALT
from tests.fakes.served import connect
from tests.isapi.test_alarm_panel import PARTITIONS, PERIPHERALS, ZONES, panel_of

if TYPE_CHECKING:
    from tests.fakes import FakeIsapiDevice
    from tests.upstream.conftest import Serve

SESSION_ANSWER: Final = "da3b734df8dcb7ae1faa28a17bcde7406266a4da41459ec360719584fecfa6bb"
"""The answer to the fake panel's challenge for its account, the hash hikaxpro sends too."""
PANEL_MAC: Final = "00:00:5e:00:53:14"
"""The MAC address of the fake panel's ``deviceInfo``."""
CODE: Final = "1234"
"""A made-up operation code."""
OPERATE: Final = {"Operate": {"moduleOperateCode": CODE}}
"""The body that carries the code, as the panel reads it."""
TARGETS: Final[tuple[tuple[int | None, str | None], ...]] = ((1, None), (None, None), (2, CODE))
"""The partition of each command (None: every one) and its code: one, every one, one with a code."""
COOKIE_ONLY: Final = (1, 0, 0)
"""One web session, no login refused, no digest challenge: every request after the login carried its cookie.

The fake panel challenges for digest any request without a cookie it handed out. hikaxpro's login and
requests leave the same counts.
"""


def panel() -> FakeIsapiDevice:
    """Return the fake alarm panel, which logs in as its web page does: the only way hikaxpro logs in."""
    fake = panel_of(partitions=PARTITIONS, zones=ZONES, peripherals=PERIPHERALS)
    fake.session_login = True
    return fake


def authentication(fake: FakeIsapiDevice) -> tuple[int, int, int]:
    """Return the web sessions the fake panel handed out, the logins it refused and its digest challenges."""
    return len(fake.sessions), fake.failed_logins, fake.challenges_sent


def test_the_answer_to_the_panels_challenge() -> None:
    """The fake panel's challenge (version 2, irreversible, 100 iterations), answered for its account.

    hikaxpro answers it with the same hash. The fake panel checks an answer with the library's own
    function: only this value holds the hash to another implementation of it.
    """
    challenge = SessionChallenge(
        SESSION_ID, SESSION_CHALLENGE, SESSION_ITERATIONS, irreversible=True, salt=SESSION_SALT, version="2"
    )
    fake = panel()
    assert session_password(fake.username, fake.password, challenge) == SESSION_ANSWER


async def test_the_web_session_login(serve: Serve) -> None:
    """``connect(..., session_login=True)`` logs in once and signs every request after with the cookie.

    The panel hands out one web session, refuses no login and never challenges for digest, as it
    answers hikaxpro's login. The device is then an alarm panel, and its MAC address is
    ``deviceInfo``'s, where hikaxpro reads the first network interface's.
    """
    fake = panel()
    server = await serve(fake)
    async with connect(fake, server, session_login=True) as hik:
        assert hik.device.link.auth_scheme == "session"
        assert hik.alarm_panel is not None
        assert hik.device.identity.mac == PANEL_MAC
    assert authentication(fake) == COOKIE_ONLY


async def test_a_raw_request(serve: Serve) -> None:
    """``link.call()`` sends a request with the web session's cookie and returns the answer as it came.

    hikaxpro's ``make_request`` gets the same status and the same bytes.
    """
    fake = panel()
    server = await serve(fake)
    async with connect(fake, server, session_login=True) as hik:
        reply = await hik.device.link.call("GET", ZONES_PATH)
    assert (reply.status, reply.body) == (200, json.dumps(ZONES).encode())
    assert authentication(fake) == COOKIE_ONLY


async def test_arming_and_disarming(serve: Serve) -> None:
    """Arm away, arm stay (hikaxpro's arm home) and disarm: one partition, every one, one with a code.

    The requests hikaxpro sends for the same commands, each with the web session's cookie: every
    partition is ``0xffffffff``, and a code goes in a JSON body, without one there is none (bodies
    compared as JSON, as the panel reads them).
    """
    fake = panel()
    server = await serve(fake)
    async with connect(fake, server, session_login=True) as hik:
        alarm_panel = hik.alarm_panel
        assert alarm_panel is not None
        for command in (alarm_panel.arm_away, alarm_panel.arm_stay, alarm_panel.disarm):
            for partition, code in TARGETS:
                await command(partition, code=code)
    assert authentication(fake) == COOKIE_ONLY
    sent = [(method, path, json.loads(body) if body else None) for method, path, body in fake.writes]
    assert sent == [
        ("PUT", "/ISAPI/SecurityCP/control/arm/1?ways=away&format=json", None),
        ("PUT", "/ISAPI/SecurityCP/control/arm/0xffffffff?ways=away&format=json", None),
        ("PUT", "/ISAPI/SecurityCP/control/arm/2?ways=away&format=json", OPERATE),
        ("PUT", "/ISAPI/SecurityCP/control/arm/1?ways=stay&format=json", None),
        ("PUT", "/ISAPI/SecurityCP/control/arm/0xffffffff?ways=stay&format=json", None),
        ("PUT", "/ISAPI/SecurityCP/control/arm/2?ways=stay&format=json", OPERATE),
        ("PUT", "/ISAPI/SecurityCP/control/disarm/1?format=json", None),
        ("PUT", "/ISAPI/SecurityCP/control/disarm/0xffffffff?format=json", None),
        ("PUT", "/ISAPI/SecurityCP/control/disarm/2?format=json", OPERATE),
    ]


async def test_the_partitions_zones_and_peripherals(serve: Serve) -> None:
    """Each list read on its own over the web session, with the entries hikaxpro lists from the same answers.

    hikaxpro returns each answer's JSON as it came; read for its entries with an id, it lists the
    same partitions, each with how it is armed (the third ``nightMode``, a mode this library does not
    know); the same zones, bypassed where the panel says ``true`` (the third has no ``bypassed``:
    None here); and the same peripherals, one of each kind, each numbered 1.
    """
    fake = panel()
    server = await serve(fake)
    async with connect(fake, server, session_login=True) as hik:
        alarm_panel = hik.alarm_panel
        assert alarm_panel is not None
        partitions = [(partition.id, partition.arming) for partition in await alarm_panel.partitions()]
        zones = [(zone.id, zone.bypassed) for zone in await alarm_panel.zones()]
        peripherals = [(peripheral.kind, peripheral.id) for peripheral in await alarm_panel.peripherals()]
    assert authentication(fake) == COOKIE_ONLY
    assert partitions == [(1, Arming.AWAY), (2, Arming.DISARMED), (3, Arming.OTHER)]
    assert zones == [(1, False), (2, True), (3, None)]
    assert peripherals == [
        (PeripheralKind.SIREN, 1),
        (PeripheralKind.KEYPAD, 1),
        (PeripheralKind.REPEATER, 1),
        (PeripheralKind.OUTPUT, 1),
        (PeripheralKind.OUTPUT_MODULE, 1),
        (PeripheralKind.CARD_READER, 1),
        (PeripheralKind.EXTENSION_MODULE, 1),
        (PeripheralKind.REMOTE, 1),
        (PeripheralKind.TRANSMITTER, 1),
    ]
