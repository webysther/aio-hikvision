"""The bytes of port 8000, against fixed vectors.

The code was first compared with the frames Hikvision's SDK (6.1) sends on loopback, with the same
challenge and an invented account: equal, byte for byte. The vectors below are its frames with the
documentation's MAC address, so that a change of a single byte shows.
"""

from __future__ import annotations

import struct

import pytest

from aiohikvision._aes import encrypt_block
from aiohikvision.sdk.frames import (
    Answer,
    Challenge,
    Command,
    Login,
    PortIdentity,
    Refusal,
    Status,
    answer_challenge,
    ask_for_challenge,
    build_command,
    checksum,
    isapi_document,
    isapi_request,
    picture_request,
    read_answer,
    read_identity,
    read_refusal,
    read_user_id,
)
from tests.fakes.sdk import FIRST_NUMBER, RANDOM, SALT, SECOND_NUMBER, USER_ID

CHALLENGE = Challenge(RANDOM, SALT, FIRST_NUMBER)
LOGIN = Login(USER_ID, CHALLENGE, SECOND_NUMBER, started=100.0)


def test_ten_rounds_are_the_standard_aes() -> None:
    """With ten rounds the block is the one of FIPS 197, appendix C.1."""
    block = encrypt_block(bytes.fromhex("00112233445566778899aabbccddeeff"), bytes(range(16)), 10)
    assert block.hex() == "69c4e0d86a7b0430d8cdb78070b4c55a"


def test_the_first_frame_of_a_login() -> None:
    """The header, the user's name in its field, and the public key."""
    frame = ask_for_challenge(b"oracle", b"KEY")
    header = "00000057 5a000000 00000000 00010000 05013d4b 00000101 0100007f 00005e00 5301 6f00"
    assert frame == bytes.fromhex(header) + b"oracle".ljust(32, b"\0") + bytes(16) + b"KEY"


def test_the_second_frame_of_a_login() -> None:
    """The proofs of the name and of the password, and nothing of the password itself."""
    frame = answer_challenge(b"oracle", b"not-real-pw1", CHALLENGE)
    assert len(frame) == 32 + 4 + 48
    assert frame[36:52].hex() == "0133827bd1fadd240f7aeb61d0eda87b"
    assert frame[52:68] == bytes(16)
    assert frame[68:].hex() == "fe40245d3b96443311eb24446c0fe245"
    assert b"not-real-pw1" not in frame


@pytest.mark.parametrize(
    ("command", "adds_second_number", "expected"),
    [
        (Command.GET, False, "e277b31d"),
        (Command.LOG_OUT, False, "45207efa"),
        (Command.GET, True, "944d62af"),
    ],
)
def test_the_checksum_of_a_command(command: int, adds_second_number: bool, expected: str) -> None:
    """It depends on the command and, for a recorder, on the login's second number."""
    login = Login(USER_ID, CHALLENGE, SECOND_NUMBER, 100.0, adds_second_number=adds_second_number)
    assert f"{checksum(login, command, 100.0):08x}" == expected
    assert checksum(login, command, 107.9) == checksum(login, command, 100.0) + 7  # whole seconds


def test_a_command() -> None:
    """The header of a command, then its body."""
    frame = build_command(LOGIN, Command.GET, b"BODY", 100.0)
    header = "00000024 63000000 e277b31d 00117000 0100007f 00345678 00005e005301 0000"
    assert frame == bytes.fromhex(header) + b"BODY"


def test_an_isapi_request() -> None:
    """The request's line is a part with its lengths; a document is a second one."""
    line = b"GET /ISAPI/System/deviceInfo\r\n"
    head = struct.pack(">IIII", 0, 0, len(line) + 12, len(line)) + b"\1\0\0\0"
    assert isapi_request("GET", "/ISAPI/System/deviceInfo", None) == head + line
    put = isapi_request("PUT", "/ISAPI/X/1", b"<X/>")
    assert put.endswith(b"PUT /ISAPI/X/1\r\n" + struct.pack(">II", 16, 4) + b"\1\0\0\0<X/>")


def test_a_picture_request() -> None:
    """The channel, its own size and the best quality, as the SDK writes them."""
    assert picture_request(258).hex() == "0000010200ff0000"


def test_an_answer() -> None:
    """The header of an answer, and the document after its prefix."""
    answer = read_answer(struct.pack(">IIII", 32, 7, 1, 0x01000000) + bytes(12) + b"<A/>")
    assert answer == Answer(7, 1, encrypted=True, body=bytes(12) + b"<A/>")
    assert isapi_document(answer.body) == b"<A/>"
    assert isapi_document(b"") == b""


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        (b"", (None, None)),
        (bytes(0x5C), (None, None)),  # without the flag the device says nothing
        (bytes(0x56) + struct.pack(">BBI", 4, 3, 0), (3, 0)),
        (bytes(0x56) + struct.pack(">BBI", 4, 0, 1800), (0, 1800)),
        (bytes(0x56) + struct.pack("<BBI", 4, 0, 1800), (0, 1800)),  # the other byte order
    ],
)
def test_a_refused_login(body: bytes, expected: tuple[int | None, int | None]) -> None:
    """The tries left and the seconds of the lock, when the device says them."""
    answer = Answer(0, Status.WRONG_ACCOUNT, encrypted=False, body=body)
    assert read_refusal(answer) == Refusal(Status.WRONG_ACCOUNT, *expected)


def test_the_user_id_of_a_login() -> None:
    """The first number of the body; None when there is none."""
    assert read_user_id(Answer(0, 1, encrypted=False, body=b"\0\0\1\2rest")) == 0x102
    assert read_user_id(Answer(0, 1, encrypted=False, body=b"\0")) is None


def login_body(old_type: int, new_type: int) -> bytes:
    """Build the body of an accepted login: the user, the serial number, the type in its two places."""
    body = bytearray(96)
    body[4:24] = b"DS-KD0000-0000000001"
    body[52] = old_type
    body[66:68] = new_type.to_bytes(2, "big")
    return bytes(body)


@pytest.mark.parametrize(("old_type", "new_type", "expected"), [(0, 603, 603), (31, 0, 31), (31, 603, 31)])
def test_who_logs_us_in(old_type: int, new_type: int, expected: int) -> None:
    """The type is where the SDK reads it: the single byte first, unless it is 0."""
    identity = read_identity(Answer(0, 1, encrypted=False, body=login_body(old_type, new_type)))
    assert identity == PortIdentity("DS-KD0000-0000000001", expected)
    assert "0000000001" not in repr(identity)


def test_a_login_that_does_not_say_who_it_is() -> None:
    """Its body ends before the type."""
    assert read_identity(Answer(0, 1, encrypted=False, body=login_body(0, 603)[:67])) is None
