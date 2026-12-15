"""AES-128 with a chosen number of rounds, one block at a time.

Port 8000 signs a command with four rounds of AES, and a device may encrypt the start of its
pictures with three, where AES has ten: the established libraries (``cryptography`` among them)
offer the standard cipher only, so these rounds are written here. They read what the devices
write, and hide nothing: what has to stay secret goes through ``cryptography``.
"""

from __future__ import annotations

from typing import Final

BLOCK: Final = 16
"""Bytes of a block, and of the key."""
_COLUMN: Final = 4
_BYTE: Final = 0xFF
_HIGH_BIT: Final = 0x80
_REDUCTION: Final = 0x1B
"""The polynomial of AES's field, without the bit that falls out (FIPS 197, 4.2)."""
_AFFINE: Final = 0x63
"""The constant of the S-box's affine transformation (FIPS 197, 5.1.1)."""


def _double(value: int) -> int:
    """Multiply by 2 in AES's field."""
    return ((value << 1) ^ (_REDUCTION if value & _HIGH_BIT else 0)) & _BYTE


def _multiply(left: int, right: int) -> int:
    """Multiply two values in AES's field."""
    product = 0
    while right:
        if right & 1:
            product ^= left
        left = _double(left)
        right >>= 1
    return product


def _rotate(value: int, bits: int) -> int:
    """Rotate a byte to the left."""
    return ((value << bits) | (value >> (8 - bits))) & _BYTE


def _inverse(value: int) -> int:
    """Invert a value in AES's field, where it is the value to the power of 254; 0 stays 0."""
    inverse, power = 1, value
    for _ in range(7):  # 254 is 2 + 4 + 8 + … + 128
        power = _multiply(power, power)
        inverse = _multiply(inverse, power)
    return inverse


def _substitute(value: int) -> int:
    """Compute a value of the S-box: the inverse, then the affine transformation."""
    inverse = _inverse(value)
    turned = _rotate(inverse, 1) ^ _rotate(inverse, 2) ^ _rotate(inverse, 3) ^ _rotate(inverse, 4)
    return inverse ^ turned ^ _AFFINE


_SBOX: Final = bytes(_substitute(value) for value in range(256))
_INVERSE_SBOX: Final = bytes(_SBOX.index(value) for value in range(256))


def _xor(left: bytes, right: bytes) -> bytes:
    return bytes(a ^ b for a, b in zip(left, right, strict=True))


def _round_keys(key: bytes, rounds: int) -> list[bytes]:
    """Expand the key into one for each round, and the one before the first."""
    words = [key[start : start + _COLUMN] for start in range(0, BLOCK, _COLUMN)]
    constant = 1
    for index in range(_COLUMN, _COLUMN * (rounds + 1)):
        word = words[-1]
        if index % _COLUMN == 0:
            word = bytes(_SBOX[value] for value in word[1:] + word[:1])
            word = bytes((word[0] ^ constant,)) + word[1:]
            constant = _double(constant)
        words.append(_xor(words[index - _COLUMN], word))
    return [b"".join(words[start : start + _COLUMN]) for start in range(0, len(words), _COLUMN)]


def _mix(column: bytes) -> bytes:
    """Mix the four values of a column (FIPS 197, 5.1.3)."""
    parity = column[0] ^ column[1] ^ column[2] ^ column[3]
    return bytes(
        value ^ parity ^ _double(value ^ column[(row + 1) % _COLUMN]) for row, value in enumerate(column)
    )


def _unmix(column: bytes) -> bytes:
    """Undo :func:`_mix`: mixing is undone by mixing again what is corrected first (FIPS 197, 5.3.3)."""
    even = _double(_double(column[0] ^ column[2]))
    odd = _double(_double(column[1] ^ column[3]))
    return _mix(bytes((column[0] ^ even, column[1] ^ odd, column[2] ^ even, column[3] ^ odd)))


def encrypt_block(block: bytes, key: bytes, rounds: int) -> bytes:
    """Encrypt one block of 16 bytes with a key of 16; ten rounds are AES-128 as FIPS 197 has it."""
    first, *keys = _round_keys(key, rounds)
    state = _xor(block, first)
    for number, round_key in enumerate(keys, start=1):
        # Each value's substitute, its row moved left by as many columns as the row's number
        state = bytes(_SBOX[state[(at + _COLUMN * (at % _COLUMN)) % BLOCK]] for at in range(BLOCK))
        if number < rounds:
            state = b"".join(_mix(state[start : start + _COLUMN]) for start in range(0, BLOCK, _COLUMN))
        state = _xor(state, round_key)
    return state


def decrypt_block(block: bytes, key: bytes, rounds: int) -> bytes:
    """Undo :func:`encrypt_block`, with the same key and number of rounds."""
    first, *keys = _round_keys(key, rounds)
    state = block
    for number, round_key in reversed(list(enumerate(keys, start=1))):
        state = _xor(state, round_key)
        if number < rounds:
            state = b"".join(_unmix(state[start : start + _COLUMN]) for start in range(0, BLOCK, _COLUMN))
        state = bytes(_INVERSE_SBOX[state[(at - _COLUMN * (at % _COLUMN)) % BLOCK]] for at in range(BLOCK))
    return _xor(state, first)
