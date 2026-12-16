# Copyright (c) Tomas Bedrich and the hikconnect contributors, MIT License
"""The login of the Hik-Connect app: what it sends, and what the answers mean. No I/O."""

from __future__ import annotations

import binascii
import hashlib
import json
import time
from base64 import b64decode, b64encode, urlsafe_b64decode
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.padding import PKCS1v15
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey

from aiohikvision.cloud.statuses import CaptchaNeeded
from aiohikvision.isapi.wire.faults import BadCredentials, NotIsapi
from aiohikvision.parsers._json import integer, text
from aiohikvision.parsers.cloud import block

if TYPE_CHECKING:
    from collections.abc import Mapping

CLIENT_TYPE: Final = "55"
"""The number of the Android app."""
APP_ID: Final = "HikConnect2022"
LANGUAGE: Final = "en-US"
"""The language of the texts the cloud sends."""
CLIENT_HEADERS: Final[dict[str, str]] = {
    "clientType": CLIENT_TYPE,
    "clientVersion": "7.0.220.1028",
    "osVersion": "14",
    "netType": "WIFI",
    "clientNo": "",
    "appChannel": "googlePlay",
    "customno": "1000002",
    "lang": LANGUAGE,
    "appId": APP_ID,
}
"""What the app says of itself in every request, in its version 7.0.220."""
PUSH_REGISTRATION: Final[dict[str, str]] = {
    "pushRegisterJson": '[{"channel":99}]',
    "pushExtJson": '{"language":"default"}',
}
"""What makes the cloud send the account its messages: a login and a renewal carry it."""

OK: Final = 200
OTHER_REGION: Final = 1100
"""The account lives on another server, which the answer names (``loginArea``)."""
_WRONG: Final = frozenset({1013, 1014, 1226})
"""No such account, or not its password."""
_CAPTCHA: Final = 1015
"""A captcha is wanted; with one given, the account or the password is wrong."""
_WRONG_CAPTCHA: Final = frozenset({1011, 1101})
_NEW_TERMINAL: Final = 6002
"""The account has terminal binding on, and does not know this terminal."""
KNOWN_CODES: Final = frozenset({*_WRONG, *_WRONG_CAPTCHA, _CAPTCHA, _NEW_TERMINAL, OTHER_REGION})
"""The answers the older login would give too."""

RENEW_BEFORE: Final = 3600.0
"""Seconds before its end a session is renewed."""
UNKNOWN_LASTS: Final = 1800.0
"""Seconds a session that does not say when it ends is kept."""


@dataclass(frozen=True, slots=True)
class Session:
    """What the cloud knows the account by, once it is in."""

    value: str
    renewal: str
    """What renews it, once."""
    renew_at: float
    """When to renew it, on the monotonic clock."""
    user_id: str
    handler: str
    """The user name, which the commands of a call carry: the account may have logged in by e-mail."""
    gets_messages: bool
    """Whether it was registered for the messages of the cloud."""


def hashed(value: str) -> str:
    """Return the MD5 of a text, as the app writes passwords and the name of its terminal."""
    return hashlib.md5(value.encode(), usedforsecurity=False).hexdigest()


def seal_password(public_key: object, password: str) -> str:
    """Encrypt a password, with the time, for the key the cloud gave (base64 of its DER)."""
    try:
        key = serialization.load_der_public_key(b64decode(text(public_key) or ""))
    except ValueError:
        key = None
    if not isinstance(key, RSAPublicKey):
        msg = "the cloud gave no key to encrypt the password with"
        raise NotIsapi(msg)
    sealed = key.encrypt(f"{hashed(password)},{int(time.time())}".encode(), PKCS1v15())
    return b64encode(sealed).decode()


def code_of(answer: Mapping[str, Any]) -> int | None:
    """Return the code of an answer (``meta``)."""
    return integer(block(answer, "meta").get("code"))


def refusal_of(code: int | None, *, with_captcha: bool) -> BadCredentials | None:
    """Return what a login was refused with; None for a code that says nothing of the credentials."""
    if code in _WRONG or (code == _CAPTCHA and with_captcha):
        return BadCredentials(f"no such account of Hik-Connect, or not its password ({code})")
    if code == _CAPTCHA:
        return CaptchaNeeded("the login waits for the code of a captcha")
    if code in _WRONG_CAPTCHA:
        return CaptchaNeeded("that was not the code of the captcha: ask for another one")
    if code == _NEW_TERMINAL:
        return BadCredentials(
            "the account has terminal binding on, and does not know this terminal: turn it off in the "
            "Hik-Connect app"
        )
    return None


def lifetime_of(session: str) -> float:
    """Return how many seconds a session may be used, from the times written in it (a JWT).

    Their difference is taken, so a clock of ours that is wrong changes nothing.
    """
    try:
        claims = json.loads(urlsafe_b64decode(session.split(".")[1] + "=="))
        return max(float(claims["exp"]) - float(claims["iat"]) - RENEW_BEFORE, 0.0)
    except (IndexError, KeyError, TypeError, ValueError, binascii.Error):
        return UNKNOWN_LASTS


def session_of(answer: Mapping[str, Any], username: str, *, gets_messages: bool) -> Session | None:
    """Return the session a login gave; None when it gave none."""
    given = block(answer, "loginSession")
    value, renewal = text(given.get("sessionId")), text(given.get("rfSessionId"))
    if value is None or renewal is None:
        return None
    user = block(answer, "loginUser")
    return Session(
        value,
        renewal,
        time.monotonic() + lifetime_of(value),
        user_id=text(user.get("userId")) or "",
        handler=text(user.get("username")) or username,
        gets_messages=gets_messages,
    )
