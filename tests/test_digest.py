"""The signers of HTTP authentication: digest as RFC 7616 has it, basic as a last resort."""

from __future__ import annotations

import base64
import hashlib
import re

import pytest

from aiohikvision.auth.digest import (
    BasicSigner,
    Challenge,
    DigestSigner,
    Signer,
    build_signer,
    parse_challenges,
)

URI = "/ISAPI/System/deviceInfo"


def _params(header: str) -> dict[str, str]:
    """Return the parameters of an Authorization header, unquoted."""
    return {m[1]: m[2] or m[3] for m in re.finditer(r'(\w+)=(?:"([^"]*)"|([^\s,]+))', header)}


def test_empty_header_values_carry_no_challenge() -> None:
    """A blank WWW-Authenticate, or a trailing comma, is skipped rather than read as a scheme."""
    assert parse_challenges(["", "   "]) == []
    assert parse_challenges(['Basic realm="r", , Digest realm="r", nonce="n"'])[0].scheme == "basic"


def test_the_base_signer_signs_nothing() -> None:
    """A signer of no scheme: never proven, and it has no header to give."""
    signer = Signer()
    signer.accept(Challenge("digest"))
    signer.mark_success()
    assert not signer.proven
    with pytest.raises(NotImplementedError):
        signer.authorization("GET", URI)


def test_basic_sends_the_account_in_every_request() -> None:
    """Basic, when the device offers nothing else: one header, proven once it is accepted."""
    signer = build_signer("u", "p", Challenge("basic", {"realm": "r"}))
    assert isinstance(signer, BasicSigner)
    expected = "Basic " + base64.b64encode(b"u:p").decode()
    assert signer.authorization("GET", URI) == expected
    assert signer.authorization("PUT", "/ISAPI/Other") == expected
    assert not signer.proven
    signer.mark_success()
    assert signer.proven


def test_digest_is_proven_once_accepted_and_a_new_nonce_is_not() -> None:
    """The account stays proven across nonces; the nonce itself is proven again for each one."""
    signer = build_signer("u", "p", Challenge("digest", {"realm": "r", "nonce": "n1"}))
    assert isinstance(signer, DigestSigner)
    assert not signer.proven
    signer.mark_success()
    assert signer.proven
    assert signer.nonce_proven
    signer.accept(Challenge("digest", {"realm": "r", "nonce": "n2"}))
    assert signer.proven
    assert not signer.nonce_proven
    assert signer.generation == 1


def test_digest_with_sha256_sess_and_opaque() -> None:
    """SHA-256 with ``-sess``: HA1 bound to the nonce and cnonce; the opaque and algorithm echoed."""
    challenge = Challenge(
        "digest",
        {"realm": "r", "nonce": "n", "qop": "auth-int, auth", "algorithm": "SHA-256-sess", "opaque": "o"},
    )
    signer = DigestSigner("u", "p", challenge)
    params = _params(signer.authorization("GET", URI))

    def sha256(text: str) -> str:
        return hashlib.sha256(text.encode()).hexdigest()

    ha1 = sha256(f"{sha256('u:r:p')}:n:{params['cnonce']}")
    ha2 = sha256(f"GET:{URI}")
    assert params["response"] == sha256(f"{ha1}:n:00000001:{params['cnonce']}:auth:{ha2}")
    assert (params["algorithm"], params["opaque"], params["qop"]) == ("SHA-256-sess", "o", "auth")
    assert signer.algorithm == "SHA-256-sess"


def test_digest_without_qop_as_rfc_2069() -> None:
    """A device that offers no ``qop``: the response leaves the counts out, and so does the header."""
    signer = DigestSigner("u", "p", Challenge("digest", {"realm": "r", "nonce": "n", "algorithm": "MD5"}))
    header = signer.authorization("GET", URI)
    params = _params(header)

    def md5(text: str) -> str:
        return hashlib.md5(text.encode(), usedforsecurity=False).hexdigest()

    assert params["response"] == md5(f"{md5('u:r:p')}:n:{md5(f'GET:{URI}')}")
    assert params["algorithm"] == "MD5"
    assert not {"qop", "nc", "cnonce", "opaque"} & params.keys()
