"""The AX PRO answers of hikaxpro (and of its fork) read by this library.

hikaxpro logs in to the panel's web session and reads its state as JSON. Its tests hold two
``SessionLoginCap`` answers (copied), the cookies its login takes, and the empty lists its
status reads return (inline below, as its tests write them).
"""

from __future__ import annotations

import json
from dataclasses import replace

import pytest

from aiohikvision.auth.session import SessionChallenge, login_document, session_cookie, session_password
from aiohikvision.isapi.wire.link import _session_challenge
from aiohikvision.parsers.alarm_panel import parse_partitions, parse_peripherals, parse_zones
from tests.upstream import fixture

PROJECT = "hikaxpro"
SALT = "22CF57B6ADE75214A4C87042B3272630C55EF5D782AB3BE4C9EC4DA1CD95AF3B"
SALT2 = "7BEB8CA39D05B89CABC4003FDCBA5AE73556CB8008BCEE3CBCA48CABC3AC201B"
"""The salts both answers give: the panel's, for its account."""
USER = "user@example.com"
PASSWORD = "pw-123"  # noqa: S105  # made up, for the hash


@pytest.mark.parametrize(
    ("name", "session_id", "challenge"),
    [
        (
            "test_hikaxpro.responseText.xml",
            "116c191b1981ca41fd110a4140e63c522c0d168a460fed22bc0b4ca84e18fe0e",
            "f0a902b12718652487db2b0cd9e83c4a",
        ),
        (
            "test_hikaxpro.sessionXml.xml",
            "2109bea576cb68f1c2fc7de994efae250de4e2d75c0856762e97429f1f8bce17",
            "ab1c5d159387de8388b097709e8fecf9",
        ),
    ],
)
def test_the_challenge_of_a_session_login(name: str, session_id: str, challenge: str) -> None:
    """The panel's challenge, read whatever the indentation (one answer puts two on a line)."""
    assert _session_challenge(fixture(PROJECT, name)) == SessionChallenge(
        session_id=session_id,
        challenge=challenge,
        iterations=100,
        irreversible=True,
        salt=SALT,
        salt2=SALT2,
        version="2.1",
    )


def test_the_answer_to_the_challenge() -> None:
    """Version 2.1 takes the second salt; version 2 never does, as the fork of hikaxpro answers it."""
    challenge = _session_challenge(fixture(PROJECT, "test_hikaxpro.responseText.xml"))
    assert challenge is not None
    with_salt2 = session_password(USER, PASSWORD, challenge)
    version_2 = replace(challenge, version="2")
    without_salt2 = replace(challenge, salt2="")
    assert session_password(USER, PASSWORD, version_2) == session_password(USER, PASSWORD, without_salt2)
    assert session_password(USER, PASSWORD, version_2) != with_salt2
    document = login_document(USER, PASSWORD, challenge)
    assert f"<sessionID>{challenge.session_id}</sessionID>" in document
    assert f"<password>{with_salt2}</password>" in document
    assert "<sessionIDVersion>2.1</sessionIDVersion>" in document
    assert PASSWORD not in document


def test_the_cookie_of_the_session() -> None:
    """The cookie of the login, without its attributes.

    hikaxpro's first test answers ``blabla;bla``, no cookie at all: the library then signs
    with the session id, as the panel's web page does, where hikaxpro would send ``blabla``.
    """
    assert session_cookie(["WebSession=abc123; Path=/; HttpOnly"], "x") == "WebSession=abc123"
    assert session_cookie(["WebSession=fresh"], "x") == "WebSession=fresh"
    assert session_cookie(["blabla;bla"], "116c191b") == "WebSession=116c191b"


def test_the_empty_states() -> None:
    """A panel without partitions, zones or peripherals, as hikaxpro's tests answer.

    Its zones come as the JSON of a JSON text, and its peripherals as a text: neither is an
    object, and the library reads none from them, without failing.
    """
    assert parse_partitions({"SubSysList": []}) == ()
    assert parse_zones(json.loads(json.dumps('{"ZoneList": []}'))) == ()
    assert parse_zones({"ZoneList": []}) == ()
    assert parse_peripherals({"ExDevStatus": "x"}) == ()
