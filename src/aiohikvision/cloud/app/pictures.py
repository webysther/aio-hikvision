# Copyright (c) Tomas Bedrich and the hikconnect contributors, MIT License
"""The pictures of a device with "Image and Video Encryption": how they are read. No I/O."""

from __future__ import annotations

from typing import Final

from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from aiohikvision.cloud.statuses import VerificationCodeNeeded

ENCRYPTED_MAGIC: Final = b"hikencode"
"""What an encrypted picture starts with."""
JPEG_START: Final = b"\xff\xd8"
_HEADER: Final = 48
"""Bytes before the encrypted ones."""
_KEY: Final = 16
BLOCK_BITS: Final = 128
IV: Final = b"01234567".ljust(16, b"\0")
"""The one of everything this cloud encrypts with AES-CBC."""


def read_picture(picture: bytes, verification_code: str | None) -> bytes:
    """Return a picture as a JPEG, decrypted when the device encrypted it.

    AES-128-CBC, by the verification code of the device filled up with zeros.
    """
    if not picture.startswith(ENCRYPTED_MAGIC):
        return picture
    if not verification_code:
        msg = "the device encrypts its pictures: give its verification code"
        raise VerificationCodeNeeded(msg)
    key = verification_code.encode()[:_KEY].ljust(_KEY, b"\0")
    decryptor = Cipher(algorithms.AES(key), modes.CBC(IV)).decryptor()
    unpadder = padding.PKCS7(BLOCK_BITS).unpadder()
    try:
        padded = decryptor.update(picture[_HEADER:]) + decryptor.finalize()
        plain = unpadder.update(padded) + unpadder.finalize()
    except ValueError:
        plain = b""
    if not plain.startswith(JPEG_START):
        msg = "the picture cannot be read with the verification code given"
        raise VerificationCodeNeeded(msg)
    return plain
