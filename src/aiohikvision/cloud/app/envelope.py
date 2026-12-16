# Copyright (c) Tomas Bedrich and the hikconnect contributors, MIT License
"""The encryption of the cloud's live video: ECDH, then ChaCha20 and HMAC-SHA256. No I/O.

The secret of both keys (P-256, as it is) wraps the key of the session, which a first package brings
with the public key of its sender; the ones after it have the data only. Each is signed, over the
CRC of its head and of its data.
"""

from __future__ import annotations

import hmac
import os
import struct
import zlib
from functools import cache
from typing import Final

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

_MAGIC: Final = 0x24
_FIRST: Final = 1
"""A package that brings the key of the session."""
_NEXT: Final = 2
_HEAD: Final = 11
"""Bytes of the head of a package; the first one adds the key and the public key."""
_SESSION_KEY: Final = 32
_PUBLIC_KEY: Final = 91
"""Bytes of a P-256 public key in DER."""
_SIGNATURE: Final = 32
_SIGNED: Final = 8
"""Characters of the two CRCs, written one after the other in decimal, that are signed."""


@cache
def own_key() -> ec.EllipticCurvePrivateKey:
    """Return our key, one for the whole process as the app has it.

    The device wraps the key of its video for the public key the stream was first asked with, not for
    the one of the connection the video comes on.
    """
    return ec.generate_private_key(ec.SECP256R1())


def public_bytes(key: ec.EllipticCurvePrivateKey) -> bytes:
    """Return the public key of a key, in DER."""
    return key.public_key().public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
    )


def secret_of(key: ec.EllipticCurvePrivateKey, peer: bytes) -> bytes:
    """Return the secret shared with the owner of a public key (DER); ``ValueError`` for another kind."""
    other = serialization.load_der_public_key(peer)
    if not isinstance(other, ec.EllipticCurvePublicKey):
        msg = "the cloud gave a key of another kind"
        raise ValueError(msg)  # noqa: TRY004  # what came is wrong, not the caller
    return key.exchange(ec.ECDH(), other)


def _chacha(key: bytes, sequence: int, data: bytes) -> bytes:
    """Encrypt or decrypt data: the number of its package is the nonce."""
    nonce = bytes(4) + struct.pack("<I", sequence) + bytes(8)
    return Cipher(algorithms.ChaCha20(key, nonce), None).encryptor().update(data)


def sign(key: bytes, head: bytes, sealed: bytes) -> bytes:
    """Sign a package."""
    checks = f"{zlib.crc32(head)}{zlib.crc32(sealed)}".encode()
    return hmac.digest(key, checks[:_SIGNED].ljust(_SIGNED, b"\0"), "sha256")


class Envelope:
    """One encrypted session: what is sent, and what comes.

    ``peer`` is the public key of the server, to send with; without it the other side begins.
    """

    def __init__(self, peer: bytes | None = None, version: int = 1) -> None:
        """Begin a session with our key."""
        self._key = own_key()
        self._wrap = secret_of(self._key, peer) if peer else b""
        self._version = version
        self._session = os.urandom(_SESSION_KEY)
        self._sequence = 1
        self._begun = False

    def seal(self, data: bytes) -> bytes:
        """Encrypt data into a package; those sent before the other side answers bring the key."""
        if self._begun:
            self._sequence += 1
            head = struct.pack(">BBBHHI", _MAGIC, _NEXT, 0, len(data), 0, self._sequence)
            sealed = _chacha(self._session, self._sequence, data)
            return head + sealed + sign(self._session, head, sealed)
        # The format wraps the key with ECB: it is two random blocks, sent once
        wrapped = Cipher(algorithms.AES(self._wrap), modes.ECB()).encryptor().update(self._session)  # noqa: S305
        head = (
            struct.pack(">BBBHBBI", _MAGIC, _FIRST, 0, len(data), 1, self._version, 1)
            + wrapped
            + public_bytes(self._key)
        )
        sealed = _chacha(self._session, 1, data)
        return head + sealed + sign(self._wrap, head, sealed)

    def open(self, package: bytes) -> bytes:
        """Decrypt a package; ``ValueError`` for one that is not of this session."""
        if len(package) < _HEAD:
            msg = "an encrypted package cut short"
            raise ValueError(msg)
        kind, extra = package[1], package[2]
        head = _HEAD + extra
        length, _, sequence = struct.unpack(">HHI", package[head - 8 : head])
        if kind == _FIRST:
            wrapped, head = package[head : head + _SESSION_KEY], head + _SESSION_KEY + _PUBLIC_KEY
            signer = secret_of(self._key, package[head - _PUBLIC_KEY : head])
            session = Cipher(algorithms.AES(signer), modes.ECB()).decryptor().update(wrapped)  # noqa: S305
        elif kind == _NEXT:
            signer = session = self._session
        else:
            msg = f"an encrypted package of type {kind}"
            raise ValueError(msg)
        sealed = package[head : head + length]
        signature = package[head + length : head + length + _SIGNATURE]
        if not hmac.compare_digest(sign(signer, package[:head], sealed), signature):
            msg = "an encrypted package with a wrong signature"
            raise ValueError(msg)
        self._session, self._begun = session, True
        return _chacha(session, sequence, sealed)
