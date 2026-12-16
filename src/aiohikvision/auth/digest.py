# Copyright (c) 2026 yannik2480, MIT License
"""HTTP authentication for ISAPI devices (RFC 7616 digest, basic as last resort).

Lockout protection lives here: the signer is never asked to guess. A challenge is always
obtained without credentials first, digest is used whenever offered, and the caller stops
all traffic after one rejection of a fresh challenge.

aiohttp's ``DigestAuthMiddleware`` cannot replace this policy: it retries a 401 before the caller can
inspect Hikvision's ``retries_left`` body, including a non-stale refusal that must not consume another
login attempt. Keep this signer until the middleware can safely expose the first refusal to the link.
"""

from __future__ import annotations

import base64
import hashlib
import re
import secrets
import time
from dataclasses import dataclass, field

_PARAM = re.compile(r'(?P<key>[A-Za-z][\w-]*)\s*=\s*(?:"(?P<quoted>(?:[^"\\]|\\.)*)"|(?P<token>[^\s,]+))')


@dataclass(frozen=True, slots=True)
class Challenge:
    """One parsed ``WWW-Authenticate`` challenge."""

    scheme: str
    """The scheme in lower case: ``digest``, ``basic`` or ``bearer``."""
    params: dict[str, str] = field(default_factory=dict)
    """Its parameters (``realm``, ``nonce``, ``qop``, ``algorithm``…), keys in lower case, values unquoted."""

    @property
    def stale(self) -> bool:
        """Tell whether the device marked the challenge ``stale``: the nonce expired, not the password.

        A stale refusal costs no login attempt, so the request is signed again with the new nonce.
        """
        return self.params.get("stale", "").lower() == "true"


def parse_challenges(headers: list[str]) -> list[Challenge]:
    """Parse all challenges from the given ``WWW-Authenticate`` header values."""
    found: list[Challenge] = []
    for header in headers:
        # A header may carry several challenges; split on scheme names at token starts.
        for chunk in re.split(r",\s*(?=(?:Digest|Basic|Bearer)\s)", header.strip()):
            scheme, _, rest = chunk.strip().partition(" ")
            if not scheme:
                continue
            params = {
                m["key"].lower(): (m["quoted"] if m["quoted"] is not None else m["token"])
                for m in _PARAM.finditer(rest)
            }
            found.append(Challenge(scheme.lower(), params))
    return found


def pick(challenges: list[Challenge]) -> Challenge | None:
    """Prefer digest (strongest algorithm first); basic only if nothing else is offered."""
    digests = [c for c in challenges if c.scheme == "digest"]
    if digests:
        return max(digests, key=lambda c: c.params.get("algorithm", "MD5").upper().startswith("SHA-256"))
    basics = [c for c in challenges if c.scheme == "basic"]
    return basics[0] if basics else None


class Signer:
    """Produces the value of the header that signs a request, ``Authorization`` by default."""

    scheme = ""
    header = "Authorization"

    def authorization(self, method: str, uri: str) -> str:
        """Return the ``Authorization`` header value for a request of ``method`` to ``uri``."""
        raise NotImplementedError

    def accept(self, challenge: Challenge) -> None:
        """Take over a new challenge (nonce refresh)."""

    @property
    def proven(self) -> bool:
        """True once the current credentials were accepted at least once."""
        return False

    def mark_success(self) -> None:
        """Record that the last header was accepted."""


class BasicSigner(Signer):
    """Basic authentication: the account in every request, used only when no digest is offered."""

    scheme = "basic"

    def __init__(self, username: str, password: str) -> None:
        """Encode the account once; the header never changes."""
        token = base64.b64encode(f"{username}:{password}".encode()).decode()
        self._value = f"Basic {token}"
        self._proven = False

    def authorization(self, method: str, uri: str) -> str:
        """Return the same ``Basic`` header for any request."""
        return self._value

    @property
    def proven(self) -> bool:
        """True once the device accepted the account."""
        return self._proven

    def mark_success(self) -> None:
        """Record that the device accepted the account."""
        self._proven = True


class DigestSigner(Signer):
    """RFC 7616 digest authentication (MD5 or SHA-256, ``-sess`` and ``qop=auth`` when offered).

    It keeps two kinds of proof apart: whether the account ever worked (:attr:`proven`) and
    whether the current nonce did (:attr:`nonce_proven`). A refusal with a nonce that had
    worked is an expired nonce, worth one retry; a refusal of a fresh nonce is a wrong account,
    and the link stops before the device counts more failed logins.
    """

    scheme = "digest"

    def __init__(self, username: str, password: str, challenge: Challenge) -> None:
        """Sign with ``challenge`` until :meth:`accept` takes a newer one."""
        self._username = username
        self._password = password
        self._challenge = challenge
        self._count = 0
        self._nonce_proven = False
        self._ever_proven = False
        self.generation = 0
        """How many challenges were accepted after the first: a request signed with an older
        generation tells nothing about the current nonce."""
        self.adopted_at = time.monotonic()
        """When the current challenge was accepted, on the :func:`time.monotonic` clock."""

    @property
    def proven(self) -> bool:
        """True once the account was accepted with any nonce."""
        return self._ever_proven

    @property
    def algorithm(self) -> str | None:
        """The algorithm of the current challenge as the device wrote it; None when it named none (MD5)."""
        return self._challenge.params.get("algorithm")

    @property
    def nonce_proven(self) -> bool:
        """True once a request signed with the current nonce was accepted."""
        return self._nonce_proven

    def accept(self, challenge: Challenge) -> None:
        """Sign with a new challenge from now on: its nonce is not proven yet, and the count restarts."""
        self._challenge = challenge
        self._count = 0
        self._nonce_proven = False
        self.generation += 1
        self.adopted_at = time.monotonic()

    def mark_success(self) -> None:
        """Record that the current nonce, and so the account, was accepted."""
        self._nonce_proven = True
        self._ever_proven = True

    def _hash(self, data: str) -> str:
        """Hash with the challenge's algorithm: SHA-256 when it names it, MD5 otherwise (RFC 7616)."""
        algorithm = self._challenge.params.get("algorithm", "MD5").upper()
        if algorithm.startswith("SHA-256"):
            return hashlib.sha256(data.encode()).hexdigest()
        return hashlib.md5(data.encode(), usedforsecurity=False).hexdigest()

    def authorization(self, method: str, uri: str) -> str:
        """Return a ``Digest`` header for a request of ``method`` to ``uri``, with the next nonce count."""
        params = self._challenge.params
        realm = params.get("realm", "")
        nonce = params.get("nonce", "")
        algorithm = params.get("algorithm")
        qop_offered = [q.strip() for q in params.get("qop", "").split(",") if q.strip()]
        qop = "auth" if "auth" in qop_offered else None

        self._count += 1
        nc = f"{self._count:08x}"
        cnonce = secrets.token_hex(8)

        ha1 = self._hash(f"{self._username}:{realm}:{self._password}")
        if algorithm and algorithm.upper().endswith("-SESS"):
            ha1 = self._hash(f"{ha1}:{nonce}:{cnonce}")
        ha2 = self._hash(f"{method}:{uri}")
        if qop:
            response = self._hash(f"{ha1}:{nonce}:{nc}:{cnonce}:{qop}:{ha2}")
        else:
            response = self._hash(f"{ha1}:{nonce}:{ha2}")

        parts = [
            f'username="{self._username}"',
            f'realm="{realm}"',
            f'nonce="{nonce}"',
            f'uri="{uri}"',
            f'response="{response}"',
        ]
        if algorithm:
            parts.append(f"algorithm={algorithm}")
        if "opaque" in params:
            parts.append(f'opaque="{params["opaque"]}"')
        if qop:
            parts.extend((f"qop={qop}", f"nc={nc}", f'cnonce="{cnonce}"'))
        return "Digest " + ", ".join(parts)


def build_signer(username: str, password: str, challenge: Challenge) -> Signer:
    """Return the signer of the challenge :func:`pick` chose: digest, or else basic."""
    if challenge.scheme == "digest":
        return DigestSigner(username, password, challenge)
    return BasicSigner(username, password)
