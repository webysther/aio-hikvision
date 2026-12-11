"""Decrypting recordings made with stream encryption."""

from __future__ import annotations

import importlib
import random
import sys

import pytest
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from aiohikvision.services import crypto
from aiohikvision.services.crypto import (
    ProgramStream,
)

CODE = "ABCDEF"
VPS = b"\x40\x01" + b"\x0c\x01\xff\xff\x01\x60" + bytes(range(1, 16))  # 21 byte body
SPS = b"\x42\x01" + bytes(range(1, 60))


def _body(rnd: random.Random, size: int) -> bytes:
    """Slice data without zero bytes, so it holds no start codes."""
    return bytes(rnd.randint(1, 255) for _ in range(size))


def _encrypt(nal: bytes, header: int = 2) -> bytes:
    body = nal[header:]
    count = min(len(body), crypto.ENCRYPTED_PREFIX) // 16 * 16
    aes = Cipher(algorithms.AES(crypto.cipher_key(CODE)), modes.ECB()).encryptor()
    return nal[:header] + aes.update(body[:count]) + body[count:]


def _pts(value: int) -> bytes:
    return bytes(
        [
            0x21 | ((value >> 29) & 0x0E),
            (value >> 22) & 0xFF,
            ((value >> 14) & 0xFE) | 1,
            (value >> 7) & 0xFF,
            ((value << 1) & 0xFE) | 1,
        ]
    )


def _packets(frame: bytes, scrambled: bool, pts: int, size: int = 3000) -> bytes:
    """One frame in video PES packets of at most ``size`` payload bytes."""
    out = b""
    for at in range(0, len(frame), size):
        part = frame[at : at + size]
        header = _pts(pts) if at == 0 else b""
        flags = 0x80 | (0x20 if scrambled else 0)
        length = 3 + len(header) + len(part)
        out += (
            b"\x00\x00\x01\xe0"
            + length.to_bytes(2, "big")
            + bytes([flags, 0x80 if header else 0, len(header)])
            + header
            + part
        )
    return out


PACK = b"\x00\x00\x01\xba\x44\x00\x04\x00\x04\x01\x01\x89\xc3\xf8"


def recording(*, encrypted: bool, frames: int = 6) -> bytes:
    """Key frame (parameter sets and a long slice), then P-frames; every 3rd encrypted."""
    rnd = random.Random(7)
    out = b"IMKH" + bytes(36) + PACK
    for number in range(frames):
        if number == 0:
            nals = [VPS, SPS, b"\x26\x01" + _body(rnd, 9000)]
        else:
            nals = [b"\x02\x01" + _body(rnd, 1500 + 37 * number)]
        scrambled = number % 3 == 0
        if encrypted and scrambled:
            nals = [_encrypt(n) for n in nals]
        frame = b"".join(b"\x00\x00\x00\x01" + n for n in nals)
        out += PACK + _packets(frame, encrypted and scrambled, 3600 * number)
    return out


def _through(stream: ProgramStream, data: bytes, seed: int) -> bytes:
    rnd = random.Random(seed)
    out = b""
    at = 0
    while at < len(data):
        size = rnd.randint(1, 5000)
        out += stream.feed(data[at : at + size])
        at += size
    return out + stream.flush()


def test_decrypts_in_any_pieces() -> None:
    plain = recording(encrypted=False)
    encrypted = recording(encrypted=True)
    assert encrypted != plain
    for seed in range(5):
        stream = ProgramStream(crypto.cipher_key(CODE), "hevc")
        assert _through(stream, encrypted, seed) == plain
        assert stream.key_fits is True
        assert stream.seconds == 5 * 3600 / 90000


def test_wrong_key_is_noticed() -> None:
    stream = ProgramStream(crypto.cipher_key("WRONG1"), "hevc")
    _through(stream, recording(encrypted=True), 0)
    assert stream.key_fits is False


def test_passes_clear_streams_unchanged() -> None:
    plain = recording(encrypted=False)
    stream = ProgramStream()
    assert _through(stream, plain, 1) == plain
    assert stream.key_fits is None
    # Without a key, encrypted streams also pass unchanged (scrambling bits kept).
    encrypted = recording(encrypted=True)
    assert _through(ProgramStream(), encrypted, 2) == encrypted


def test_codec_is_detected() -> None:
    stream = ProgramStream(crypto.cipher_key(CODE))
    assert _through(stream, recording(encrypted=True), 3) == recording(encrypted=False)
    assert stream.codec == "hevc"


def test_short_unit_keeps_partial_block() -> None:
    # 21 byte VPS body: one block encrypted, five bytes clear.
    encrypted = _encrypt(VPS)
    assert encrypted[2:18] != VPS[2:18]
    assert encrypted[18:] == VPS[18:]


def test_cipher_key() -> None:
    assert crypto.cipher_key("ABCDEF") == b"ABCDEF" + bytes(10)
    assert crypto.cipher_key("x" * 20) == b"x" * 16


def test_the_former_name_still_imports() -> None:
    """``services.scrambling`` gives the names of ``services.crypto`` until 0.3, with a warning."""
    sys.modules.pop("aiohikvision.services.scrambling", None)
    with pytest.warns(DeprecationWarning, match=r"services\.crypto"):
        former = importlib.import_module("aiohikvision.services.scrambling")
    assert former.ProgramStream is ProgramStream
    assert former.cipher_key is crypto.cipher_key
    assert all(getattr(former, name) is getattr(crypto, name) for name in former.__all__)


def _pes(payload: bytes, *, scrambled: bool = False, pts: int | None = None) -> bytes:
    """One video PES packet carrying ``payload`` as it is, with a time stamp when given one."""
    header = _pts(pts) if pts is not None else b""
    flags = 0x80 | (0x20 if scrambled else 0)
    length = 3 + len(header) + len(payload)
    return (
        b"\x00\x00\x01\xe0"
        + length.to_bytes(2, "big")
        + bytes([flags, 0x80 if header else 0, len(header)])
        + header
        + payload
    )


def _decrypt(data: bytes, code: str = CODE) -> bytes:
    return Cipher(algorithms.AES(crypto.cipher_key(code)), modes.ECB()).decryptor().update(data)


def test_no_time_before_a_time_stamp() -> None:
    assert ProgramStream().seconds == 0.0


@pytest.mark.parametrize("whole", [True, False], ids=["whole", "byte_by_byte"])
def test_odd_packets_pass_unchanged(whole: bool) -> None:
    """Whatever the stream holds besides whole units passes as it came.

    Bytes that are no packet, a split pack header, a start code closing a packet, a packet
    without payload and the program end.
    """
    data = (
        b"junk\x00\x00\x01\x05ab\x00\x00\x01\x06cd"  # start codes of no packet
        + PACK
        + _pes(b"\x00\x00\x00\x01\x02\x01" + b"\x07" * 20 + b"\x00\x00\x01", pts=0)  # a start code at the end
        + _pes(b"", pts=3600)  # a time stamp, nothing else
        + b"\x00\x00\x01\xb9"  # program end
        + PACK
        + b"trailing junk"
    )
    stream = ProgramStream()
    out = stream.feed(data) if whole else b"".join(stream.feed(data[at : at + 1]) for at in range(len(data)))
    assert out + stream.flush() == data
    assert stream.seconds == 3600 / 90000


def test_key_frames_are_collected() -> None:
    """Each key frame is where its pack starts, with its playing time."""
    stream = ProgramStream(crypto.cipher_key(CODE), "hevc")
    stream.key_frames = []
    _through(stream, recording(encrypted=True), 4)
    assert stream.key_frames == [(len(b"IMKH" + bytes(36) + PACK), 0.0)]


@pytest.mark.parametrize(
    ("codec", "header", "marker"),
    [
        ("hevc", b"\x26\x01", 0x80),  # forbidden bit set
        ("hevc", b"\x26\x01", 0x7E),  # a NAL type HEVC does not have
        ("h264", b"\x65", 0x80),
        ("h264", b"\x65", 0x00),  # NAL type 0, unspecified
    ],
)
def test_a_start_code_in_ciphertext_is_no_unit(codec: str, header: bytes, marker: int) -> None:
    """A start code in an encrypted prefix that is no NAL header is ciphertext: the unit goes on."""
    ciphertext = b"\x11" * 4 + b"\x00\x00\x01" + bytes([marker]) + b"\x22" * 24
    tail = b"\x33" * 5  # a partial block, in clear
    encrypted = b"\x00\x00\x00\x01" + header + ciphertext + tail
    plain = b"\x00\x00\x00\x01" + header + _decrypt(ciphertext) + tail
    stream = ProgramStream(crypto.cipher_key(CODE), codec)
    assert _through(stream, PACK + _packets(encrypted, True, 0), 5) == PACK + _packets(plain, False, 0)
    assert stream.key_fits is None  # a slice tells nothing of the key


@pytest.mark.parametrize(("code", "fits"), [(CODE, True), ("WRONG1", False)])
def test_the_key_of_an_h264_stream(code: str, fits: bool) -> None:
    """The first decrypted block of an H.264 SPS starts with a profile when the key fits."""
    sps = b"\x67" + bytes([100]) + bytes(range(1, 32))  # High profile
    encrypted = _encrypt(sps, header=1)
    assert crypto.START_CODE not in encrypted
    stream = ProgramStream(crypto.cipher_key(code))
    _through(stream, PACK + _packets(b"\x00\x00\x00\x01" + encrypted, True, 0), 6)
    assert (stream.codec, stream.key_fits) == ("h264", fits)
