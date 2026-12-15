"""The web session login of ISAPI devices: a SHA-256 answer to a challenge, then a cookie.

It is how a device's own web page logs in, and it never sends the password: the device
gives a session id, a challenge, a salt and a number of iterations, and the client answers
with the password hashed with them. The device then hands out a session cookie that signs
every later request, until the session expires and the client logs in again.

The link uses it when the device offers no HTTP authentication it can use safely (none at
all, or basic over plain HTTP), or when asked to (an alarm panel's web login).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import override
from xml.sax.saxutils import escape

from aiohikvision.auth.digest import Signer

SESSION_CAPABILITIES = "/ISAPI/Security/sessionLogin/capabilities"
SESSION_LOGIN = "/ISAPI/Security/sessionLogin"
# The session id version whose irreversible answer never takes a second salt, whatever the
# device sends: the web page treats it apart.
_VERSION_WITHOUT_SALT2 = "2"


@dataclass(frozen=True, slots=True)
class SessionChallenge:
    """What a device asks a session login to answer (its ``SessionLoginCap``)."""

    session_id: str
    """The id of the session the answer opens; sent back with the answer."""
    challenge: str
    """A value of this login alone: the answer is hashed with it."""
    iterations: int
    """How many times the answer is hashed in all."""
    irreversible: bool = False
    """The device keeps only a salted hash of the password: the answer starts from it."""
    salt: str = ""
    """The salt of that stored hash."""
    salt2: str = ""
    """A second salt some devices add over the first; empty when absent."""
    version: str | None = None
    """``sessionIDVersion``, sent back as the device gave it; None when it gave none."""


def _sha256(text: str) -> str:
    """Return the lowercase hexadecimal SHA-256 of a text in UTF-8, as the web page computes it."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def session_password(username: str, password: str, challenge: SessionChallenge) -> str:
    """Answer a challenge: hash the password as the device's web page hashes it.

    An irreversible device stores ``sha256(username + salt + password)``: the answer starts
    there, takes the second salt when there is one, adds the challenge and is hashed again
    until it was hashed ``iterations`` times. Any other device stores ``sha256(password)``.
    """
    if challenge.irreversible:
        answer = _sha256(f"{username}{challenge.salt}{password}")
        if challenge.salt2 and challenge.version != _VERSION_WITHOUT_SALT2:
            answer = _sha256(f"{username}{challenge.salt2}{answer}")
        answer = _sha256(f"{answer}{challenge.challenge}")
        # The salted hash and the challenge's count as two of the iterations; the second
        # salt's, when there is one, does not.
        for _ in range(2, challenge.iterations):
            answer = _sha256(answer)
        return answer
    answer = f"{_sha256(password)}{challenge.challenge}"
    # The password's hash counts as the first iteration.
    for _ in range(1, challenge.iterations):
        answer = _sha256(answer)
    return answer


def login_document(username: str, password: str, challenge: SessionChallenge) -> str:
    """Return the ``SessionLogin`` document that answers a challenge, the password never in it."""
    parts = [
        f"<sessionID>{escape(challenge.session_id)}</sessionID>",
        f"<userName>{escape(username)}</userName>",
        f"<password>{session_password(username, password, challenge)}</password>",
    ]
    if challenge.version is not None:
        parts.append(f"<sessionIDVersion>{escape(challenge.version)}</sessionIDVersion>")
    return "<SessionLogin>" + "".join(parts) + "</SessionLogin>"


def session_cookie(set_cookies: list[str], session_id: str | None) -> str | None:
    """Return the cookie a login handed out: its ``name=value``, without its attributes.

    A device that sets no cookie gives the session id in the answer's body instead, which
    the web page sends as ``WebSession``.
    """
    pairs = [header.split(";", maxsplit=1)[0].strip() for header in set_cookies]
    pairs = [pair for pair in pairs if "=" in pair]
    for pair in pairs:
        if pair.lower().startswith("websession"):
            return pair
    if pairs:
        return pairs[0]
    return f"WebSession={session_id}" if session_id else None


class SessionSigner(Signer):
    """Signs requests with the cookie of a web session; the link logs in again when it expires."""

    scheme = "session"
    header = "Cookie"

    def __init__(self, cookie: str) -> None:
        """Keep the session cookie, ``name=value``."""
        self._cookie = cookie
        self._proven = False

    @override
    def authorization(self, method: str, uri: str) -> str:
        """Return the same cookie for any request of the session."""
        return self._cookie

    @property
    @override
    def proven(self) -> bool:
        """True once the device answered a request of this session."""
        return self._proven

    @override
    def mark_success(self) -> None:
        """Record that the device answered a request of this session."""
        self._proven = True
