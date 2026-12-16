# Copyright (c) Tomas Bedrich and the hikconnect contributors, MIT License
"""Video a device encrypted itself ("Image and Video Encryption"), read with its verification code. No I/O.

AES-ECB over the start of each NAL unit, after its header in H.265 and from it on in H.264. The most
common kind has three rounds of AES-128, over 16 bytes only. Recordings are encrypted otherwise
(:mod:`aiohikvision.services.crypto`).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from aiohikvision._aes import BLOCK, decrypt_block
from aiohikvision.media.webcodecs import H264_SPS, HEVC_VPS, nal_units
from aiohikvision.services.crypto import ENCRYPTED_PREFIX, H264_PROFILES

KEY_BYTES: Final = 32
_AES_128: Final = 16
_ROUNDS: Final = 3
_FIRST_BLOCK: Final = 1
_WHOLE_128: Final = 2
_WHOLE_256: Final = 3
_DESCRIPTOR: Final = 8
_DESCRIPTOR_BODY: Final = 6
_HEVC_HEADER: Final = 2
_START: Final = b"\x00\x00\x01"
_VPS_RESERVED: Final = slice(4, 6)
"""The 16 bits of an H.265 video parameter set that are all ones (ITU-T H.265, 7.3.2.1)."""


@dataclass(frozen=True, slots=True)
class Encryption:
    """How a device encrypts its video."""

    kind: int
    """1 for the first block of each unit, with three rounds of AES-128; 2 and 3 for its first 4096 bytes,
    with AES-128 and AES-256."""
    has_lengths: bool = False
    """Whether each unit carries its length, before its payload."""


def cipher_key(code: str) -> bytes:
    """Return the key of a verification code, filled up with zeros."""
    return code.encode()[:_AES_128].ljust(KEY_BYTES, b"\0")


def read_encryption(descriptor: bytes) -> Encryption | None:
    """Read how the video is encrypted (``80 06 00 01``, then the algorithm); None when it is not."""
    if len(descriptor) < _DESCRIPTOR or descriptor[1] < _DESCRIPTOR_BODY:
        return None
    algorithm, key_size, kind = descriptor[4] & 0x0F, descriptor[5] & 0x0F, descriptor[5] >> 4
    if algorithm == 1 and key_size == _WHOLE_256 and kind in (_WHOLE_128, _WHOLE_256):
        kind = _WHOLE_256
    elif kind not in (_FIRST_BLOCK, _WHOLE_128):
        return None
    return Encryption(kind, has_lengths=descriptor[4] >> 4 == 3)  # noqa: PLR2004  # the format's number


def _decrypt(payload: bytes, length: int, kind: int, key: bytes) -> bytes:
    """Decrypt the start of a payload, in whole blocks; what is after it is in clear."""
    size = min(length, ENCRYPTED_PREFIX, len(payload)) // BLOCK * BLOCK
    if kind == _FIRST_BLOCK:
        size = min(size, BLOCK)
        plain = decrypt_block(payload[:BLOCK], key[:_AES_128], _ROUNDS) if size else b""
    else:
        cipher = algorithms.AES(key if kind == _WHOLE_256 else key[:_AES_128])
        # ECB is what the devices use; this only reads their format
        plain = Cipher(cipher, modes.ECB()).decryptor().update(payload[:size])  # noqa: S305
    return plain + payload[size:]


def _unit_end(picture: bytes, after: int) -> int:
    """Return where a NAL unit ends: before the next start code, whose first zero may be a fourth byte."""
    found = picture.find(_START, after)
    if found < 0:
        return len(picture)
    return found - 1 if found > after and picture[found - 1] == 0 else found


def decrypt_picture(codec: str, picture: bytes, encryption: Encryption, key: bytes) -> bytes:
    """Decrypt the NAL units of a picture (Annex B)."""
    header = _HEVC_HEADER if codec == "hevc" else 0
    plain = bytearray()
    at = 0
    while picture[at : at + 3] in (b"\x00\x00\x00", _START):
        head = at + (3 if picture[at + 2] else 4) + header
        if head >= len(picture):
            break
        payload = head
        length = None
        if encryption.has_lengths:
            size = 1 + (picture[head] >> 6)
            length = int.from_bytes(picture[head : head + size]) & ((1 << (8 * size - 2)) - 1)
            payload += size + 1  # its flags
        # What is encrypted may look like a start code: a length is trusted
        end = _unit_end(picture, max(at + 4, min(head + (length or 0), len(picture))))
        unit = picture[payload:end]
        plain += picture[at:head] + _decrypt(
            unit, len(unit) if length is None else length, encryption.kind, key
        )
        at = end
    return bytes(plain + picture[at:])


def key_fits(codec: str, picture: bytes) -> bool | None:
    """Tell from a decrypted key picture whether the key was right; None without a parameter set."""
    for unit in nal_units(picture):
        if codec == "hevc" and unit[0] >> 1 == HEVC_VPS:
            return unit[_VPS_RESERVED] == b"\xff\xff"
        if codec == "h264" and unit[0] & 0x1F == H264_SPS:
            return len(unit) > 1 and unit[1] in H264_PROFILES
    return None
