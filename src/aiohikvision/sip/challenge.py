"""The password of a line that registers with us: the digest of RFC 3261 (22), from the server's side.

The hashes are aiosipua's, which answers such a challenge as a client. A nonce is not kept: it
carries when it was made, signed with a key of this run and with the address it was given to, so it
serves nobody else and grows no table.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
from enum import Enum, auto
from typing import TYPE_CHECKING, Final

from aiosipua import SipDigestAuth
from aiosipua.auth import build_credentials
from aiosipua.headers import AuthChallenge, parse_auth

if TYPE_CHECKING:
    from collections.abc import Callable

    from aiosipua import SipRequest

NONCE_SECONDS: Final = 300.0
"""How long a nonce serves. A line that signs with an older one is given another and signs again."""
ALGORITHM: Final = "MD5"
"""What every SIP phone speaks, a door station's VoIP line (eXosip2) included; RFC 8760's SHA-256 is rarer."""
_KEY_BYTES: Final = 32


class Login(Enum):
    """What a request says of the password of its line."""

    ACCEPTED = auto()
    """It proves it knows it."""
    ASKED = auto()
    """It says nothing of it: the first request of every line."""
    STALE = auto()
    """It knows it, and signed with a nonce that ran out: it need only sign again."""
    REFUSED = auto()
    """It has another password, or the line none."""


class Challenge:
    """Asks the lines that register for their password, and checks what they answer."""

    def __init__(self, realm: str, clock: Callable[[], float]) -> None:
        """Ask in the name of ``realm``, on the registrar's clock."""
        self.realm = realm
        self._clock = clock
        self._key = secrets.token_bytes(_KEY_BYTES)

    def header(self, host: str, *, stale: bool = False) -> str:
        """Return the ``WWW-Authenticate`` of a 401 for the line of an address."""
        asked = (
            f'Digest realm="{self.realm}", nonce="{self._nonce(host, int(self._clock()))}", '
            f'algorithm={ALGORITHM}, qop="auth"'
        )
        return f"{asked}, stale=true" if stale else asked

    def check(self, request: SipRequest, host: str, password: str | None) -> Login:
        """Tell whether a request proves the password of its line; None when the line has none.

        The name it logs in with is its own business: a door station's VoIP line may have one apart from
        its number, and it only goes into the hash with the password.
        """
        written = request.get_header("authorization")
        if written is None:
            return Login.ASKED
        given = parse_auth(written)
        if given.scheme.lower() != "digest" or given.params.get("realm") != self.realm:
            return Login.ASKED
        expected = self._expected(request, given.params, password or "")
        if password is None or not hmac.compare_digest(expected, given.params.get("response", "").encode()):
            return Login.REFUSED
        return Login.ACCEPTED if self._fresh(given.params.get("nonce", ""), host) else Login.STALE

    def _expected(self, request: SipRequest, given: dict[str, str], password: str) -> bytes:
        """Return the hash the right password gives for what the request says; empty for one nothing gives."""
        if given.get("uri") != request.uri:
            return b"\0"
        asked = {"realm": self.realm, "nonce": given.get("nonce", ""), "algorithm": ALGORITHM}
        if (qop := given.get("qop")) is not None:
            asked["qop"] = qop
        try:
            count = int(given.get("nc", "1"), 16)
        except ValueError:
            return b"\0"
        signed = build_credentials(
            SipDigestAuth(given.get("username", ""), password),
            AuthChallenge("Digest", asked),
            request.method,
            request.uri,
            nonce_count=count,
            cnonce=given.get("cnonce", ""),
        )
        return signed.params["response"].encode() if signed is not None else b"\0"

    def _nonce(self, host: str, made: int) -> str:
        """Return the nonce of an address made at a time of the clock."""
        signature = hmac.new(self._key, f"{made}@{host}".encode(), hashlib.sha256).hexdigest()
        return f"{made:x}.{signature}"

    def _fresh(self, nonce: str, host: str) -> bool:
        """Tell whether a nonce is one of ours, for that address, that has not run out."""
        try:
            made = int(nonce.partition(".")[0], 16)
        except ValueError:
            return False
        ours = hmac.compare_digest(self._nonce(host, made).encode(), nonce.encode())
        return ours and self._clock() - made < NONCE_SECONDS
