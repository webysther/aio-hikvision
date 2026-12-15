"""The bytes of the cloud's live video: messages, encryption, and pictures put together. No I/O.

The vectors of the three-round AES are hikconnect's, from the reference implementation it was checked
against.
"""

from __future__ import annotations

import base64
import os
from typing import TYPE_CHECKING

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from aiohikvision._aes import decrypt_block
from aiohikvision.cloud.app import demux
from aiohikvision.cloud.app.cipher import (
    Encryption,
    cipher_key,
    decrypt_picture,
    key_fits,
    read_encryption,
)
from aiohikvision.cloud.app.demux import Demuxer, Joiner, Picture
from aiohikvision.cloud.app.envelope import Envelope, own_key, public_bytes
from aiohikvision.cloud.app.messages import (
    MediaHead,
    open_request,
    read_fields,
    read_media_head,
    result_of,
    server_of,
    text_of,
    varint,
)
from aiohikvision.cloud.statuses import VerificationCodeNeeded
from tests.fakes import video
from tests.fakes.app_servers import (
    START,
    descriptor,
    device_key,
    encryption_extension,
    first_package,
    media_head,
    next_package,
    open_first,
    program_stream,
    public_key,
    rtp,
)

if TYPE_CHECKING:
    from collections.abc import Iterable

CODE = "ABCDEF"
KEY = cipher_key(CODE)
SPS = bytes((0x67,)) + bytes(range(1, 40))
SPS_ENCRYPTED = bytes.fromhex("73c267d155fd6edc07280169dccd0727") + SPS[16:]
IDR = bytes((0x65,)) + bytes(range(0x80, 0x80 + 60))
IDR_ENCRYPTED = bytes.fromhex("c47034336aa70f5b8f78852f30a69155") + IDR[16:]
CODECS = ("h264", "hevc")


def pictures(codec: str = "h264", count: int = 4) -> list[bytes]:
    """Return encoded pictures (Annex B), the first one a key picture with its parameter sets."""
    encoder = "libx264" if codec == "h264" else "libx265"
    return [b"".join(START + unit for unit in units) for _, units in video.encoded(encoder, count)]


def packets(
    picture: bytes, timestamp: int, codec: str = "h264", *, size: int = 40, extension: bytes = b""
) -> list[bytes]:
    """Send a picture in RTP: its small units as they are, the others in fragments."""
    made = []
    for unit in video.nal_units(picture):
        if len(unit) <= size:
            made.append(rtp(unit, timestamp, extension=extension))
            continue
        head = 1 if codec == "h264" else 2
        kind = unit[0] & 0x1F if codec == "h264" else unit[0] >> 1 & 0x3F
        mark = (
            bytes((unit[0] & 0xE0 | 28,)) if codec == "h264" else bytes((unit[0] & 0x81 | 49 << 1, unit[1]))
        )
        for at in range(head, len(unit), size):
            flags = (0x80 if at == head else 0) | (0x40 if at + size >= len(unit) else 0)
            made.append(
                rtp(mark + bytes((flags | kind,)) + unit[at : at + size], timestamp, extension=extension)
            )
    return made


def read(demuxer: Demuxer, sent: Iterable[bytes], *, in_chunks: bool = False) -> list[Picture]:
    """Return the pictures some packets make."""
    return [picture for packet in sent for picture in demuxer.feed(packet, in_chunks=in_chunks)]


# ----------------------------------------------------------------- messages


def test_a_request_is_written_as_the_app_does() -> None:
    """The client says what it is twice."""
    fields = read_fields(open_request("ysproto://x", b"key"))
    assert (text_of(fields, 1), text_of(fields, 2)) == (b"ysproto://x", b"key")
    assert text_of(fields, 3) == text_of(fields, 6)
    assert fields[4] == [0]
    assert 2 not in read_fields(open_request("ysproto://x"))
    assert varint(300) == b"\xac\x02"


def test_messages_that_are_none() -> None:
    """One cut short, or of another kind, is refused."""
    for broken in (b"\x08", b"\x80", b"\x0d\x01"):
        with pytest.raises(ValueError, match="a message"):
            read_fields(broken)
    with pytest.raises(ValueError, match="a number where"):
        text_of({3: [1]}, 3)
    assert result_of({}) == 0
    assert result_of({1: [b"x"]}) == -1
    assert server_of(b"ysproto://192.0.2.1:8554/live?x") == ("192.0.2.1", 8554)
    with pytest.raises(ValueError, match="without a host or a port"):
        server_of(b"ysproto://192.0.2.1/live")


def test_the_head_of_a_stream() -> None:
    """It says the container and the codec, or nothing."""
    assert read_media_head(media_head()) == MediaHead("rtp", "h264")
    assert read_media_head(media_head(2, 5)) == MediaHead("ps", "hevc")
    assert read_media_head(media_head(9, 9)) == MediaHead()
    for other in (b"", b"x", base64.b64encode(b"IMKH"), base64.b64encode(bytes(40))):
        assert read_media_head(other) == MediaHead()


# ----------------------------------------------------------------- envelope


def test_what_the_library_encrypts() -> None:
    """The other side opens its first package, and the library the answers."""
    envelope = Envelope(public_key(), 3)
    package = envelope.seal(b"hello")
    assert package[6] == 3
    peer, session, data = open_first(package)
    assert (peer, data) == (public_bytes(own_key()), b"hello")
    assert open_first(envelope.seal(b"again"))[2] == b"again"  # nothing came yet: it brings the key too
    assert envelope.open(next_package(session, 2, b"answer")) == b"answer"
    third = envelope.seal(b"third")
    assert third == next_package(session, 2, b"third")


def test_a_session_the_other_side_begins() -> None:
    """Its key comes with the first package, which may have more in its head."""
    session = os.urandom(32)
    for extra in (b"", b"more"):
        envelope = Envelope()
        assert envelope.open(first_package(public_bytes(own_key()), session, b"\0", extra=extra)) == b"\0"
        assert envelope.open(next_package(session, 2, b"media")) == b"media"


def test_packages_that_are_refused() -> None:
    """One cut short, changed, of another kind or with a key that is none."""
    good = next_package(bytes(32), 2, b"media")
    envelope = Envelope()
    for broken in (
        good[:5],
        good,
        b"\x24\x07" + good[2:],
        first_package(public_bytes(own_key()), bytes(32), b"x")[:-1],
    ):
        with pytest.raises(ValueError, match="an encrypted package"):
            envelope.open(broken)
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048).public_key()
    der = other.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    with pytest.raises(ValueError, match="another kind"):
        Envelope(der)
    assert device_key() is not own_key()


# ------------------------------------------------------------------- cipher


def test_the_cipher_of_the_devices() -> None:
    """Three rounds of AES-128, and all ten of them (FIPS 197, C.1)."""
    assert decrypt_block(SPS_ENCRYPTED[:16], KEY[:16], 3) == SPS[:16]
    assert decrypt_block(IDR_ENCRYPTED[:16], KEY[:16], 3) == IDR[:16]
    cipher = bytes.fromhex("69c4e0d86a7b0430d8cdb78070b4c55a")
    assert decrypt_block(cipher, bytes(range(16)), 10) == bytes.fromhex("00112233445566778899aabbccddeeff")


@pytest.mark.parametrize(
    ("written", "read_as"),
    [
        (descriptor(), Encryption(1)),
        (descriptor(kind=2), Encryption(2)),
        (descriptor(kind=2, size=3), Encryption(3)),
        (descriptor(kind=3, size=3), Encryption(3)),
        (descriptor(lengths=True), Encryption(1, has_lengths=True)),
        (descriptor(kind=0), None),
        (descriptor()[:7], None),
        (b"\x80\x05" + descriptor()[2:], None),
    ],
)
def test_how_a_device_encrypts(written: bytes, read_as: Encryption | None) -> None:
    """The description names the cipher and how much of a unit it covers."""
    assert read_encryption(written) == read_as


def encrypt(data: bytes, kind: int) -> bytes:
    """Encrypt the first 4096 bytes of a payload, in whole blocks."""
    size = min(len(data), 4096) // 16 * 16
    cipher = Cipher(algorithms.AES(KEY[:16] if kind == 2 else KEY), modes.ECB())  # noqa: S305
    return cipher.encryptor().update(data[:size]) + data[size:]


def test_the_first_block_of_each_unit() -> None:
    """What is after it, and a unit shorter than a block, are in clear."""
    sent = START + SPS_ENCRYPTED + START + b"short" + b"\x00\x00\x01" + IDR_ENCRYPTED
    assert decrypt_picture("h264", sent, Encryption(1), KEY) == (
        START + SPS + START + b"short" + b"\x00\x00\x01" + IDR
    )
    assert decrypt_picture("h264", START, Encryption(1), KEY) == START
    assert decrypt_picture("h264", b"no unit", Encryption(1), KEY) == b"no unit"


@pytest.mark.parametrize("kind", [2, 3])
def test_the_start_of_each_unit(kind: int) -> None:
    """H.265 keeps the header of the unit in clear."""
    body = bytes(range(1, 251)) * 20
    sent = START + b"\x26\x01" + encrypt(body, kind)
    assert decrypt_picture("hevc", sent, Encryption(kind), KEY) == START + b"\x26\x01" + body


@pytest.mark.parametrize("length", [40, 200])
def test_units_that_carry_their_length(length: int) -> None:
    """It is trusted: what is encrypted may look like a start code."""
    sealed = START + bytes(range(1, length - 3))  # of a body whose encrypted bytes are these
    size = length // 16 * 16
    body = Cipher(algorithms.AES(KEY[:16]), modes.ECB()).decryptor().update(sealed[:size]) + sealed[size:]  # noqa: S305
    written = bytes((length,)) if length < 64 else (length | 0x4000).to_bytes(2)
    sent = (START + written + b"\x00" + sealed) * 2
    expected = (START + body) * 2
    assert decrypt_picture("h264", sent, Encryption(2, has_lengths=True), KEY) == expected


def test_whether_a_key_fits() -> None:
    """A parameter set tells, when the picture has one."""
    for codec in CODECS:
        key_picture = pictures(codec)[0]
        assert key_fits(codec, key_picture) is True
        assert key_fits(codec, START + b"\x01\x01") is None
    assert key_fits("h264", START + b"\x67\x01") is False
    assert key_fits("hevc", START + b"\x40\x01\x0c\x01\x00\x00") is False


# ----------------------------------------------------------------- pictures


@pytest.mark.parametrize("codec", CODECS)
@pytest.mark.parametrize("told", [True, False])
def test_rtp(codec: str, told: bool) -> None:
    """The packets make the pictures that were sent, whether the head names the codec or not."""
    sent = pictures(codec)
    number = {"h264": 0x100, "hevc": 5}[codec]
    demuxer = Demuxer(media_head(4, number if told else 0), None)
    noise = [rtp(first + b"\x01\x03\x04", 1) for first in (b"\x01", b"\x02", b"\x81")]
    made = read(
        demuxer,
        [
            *([] if told else noise),
            *(p for n, data in enumerate(sent) for p in packets(data, 3600 * n, codec)),
        ],
    )
    assert [picture.data for picture in made] == sent[:-1]  # the last one ends with the next
    assert [picture.timestamp for picture in made] == [0, 3600, 7200]
    assert [picture.is_key for picture in made] == [True, False, False]
    assert {picture.codec for picture in made} == {codec}


@pytest.mark.parametrize("codec", CODECS)
def test_units_sent_together(codec: str) -> None:
    """Several small units come in one packet."""
    units = [unit for unit in video.nal_units(pictures(codec)[0]) if len(unit) < 1000]
    together = b"".join(len(unit).to_bytes(2) + unit for unit in units)
    payload = (b"\x18" if codec == "h264" else bytes((48 << 1, 1))) + together
    demuxer = Demuxer(media_head(4, {"h264": 1, "hevc": 5}[codec]), None)
    (picture,) = read(demuxer, [rtp(payload, 1), rtp(b"\x01" * 8, 2)])
    assert picture.data == b"".join(START + unit for unit in units)


def test_rtp_that_is_no_video() -> None:
    """Sound, another source, what is too short and what is no RTP are passed over."""
    demuxer = Demuxer(media_head(), None)
    first, second = b"\x65first", b"\x41second"
    made = read(
        demuxer,
        [
            b"\x80\x60",
            b"\x00" * 20,
            rtp(b"sound", 1, kind=8),
            rtp(b"\x65", 1),
            rtp(first, 1, csrc=2, extension=b"\x12\x34\x00\x01abcd"),
            rtp(b"\x65other", 5, source=2),
            rtp(second, 2)[:0] + bytes((0xA0,)) + rtp(second + b"\x00\x02", 2)[1:],  # padded
            rtp(first, 3),
        ],
    )
    assert [picture.data for picture in made] == [START + first, START + second]


@pytest.mark.parametrize("codec", CODECS)
def test_a_program_stream(codec: str) -> None:
    """Its bytes come cut anywhere; the sound in it is left out."""
    sent = pictures(codec)
    stream = program_stream(sent, codec={"h264": 0x1B, "hevc": 0x24}[codec])
    for size in (7, 700, len(stream)):
        pieces = [stream[at : at + size] for at in range(0, len(stream), size)]
        made = read(Demuxer(media_head(2), None), pieces)
        assert [(picture.codec, picture.data) for picture in made] == [(codec, data) for data in sent]
        assert [picture.timestamp for picture in made] == [5000, 8600, 12200, 15800]


def test_a_program_stream_that_says_nothing_of_itself() -> None:
    """The first bytes tell it apart from RTP, and it may travel inside it."""
    sent = pictures()
    stream = program_stream(sent)
    assert len(read(Demuxer(b"", None), [stream])) == 4
    inside = [rtp(stream[at : at + 900], at) for at in range(0, len(stream), 900)]
    assert [picture.data for picture in read(Demuxer(b"", None), inside)] == sent
    assert read(Demuxer(b"", None), [b"neither of them"]) == []


def test_a_program_stream_of_something_else() -> None:
    """Video without a map, or of another codec, makes no picture; what is broken is passed over."""
    stream = program_stream([b"x" * 50], codec=0x10)
    assert read(Demuxer(media_head(2), None), [stream, stream]) == []
    short = b"\x00\x00\x01\xe0\x00\x02\x80\x00" + b"\x00\x00\x01\xbc\x00\x00" + b"\x00\x00\x01\x09"
    assert read(Demuxer(media_head(2), None), [short, b"\x00\x00\x01\xba\x00"]) == []


def test_a_picture_that_does_not_end(monkeypatch: pytest.MonkeyPatch) -> None:
    """The memory is not filled with it."""
    monkeypatch.setattr(demux, "MAX_PICTURE", 100)
    with pytest.raises(ValueError, match="does not end"):
        read(Demuxer(media_head(), None), [rtp(b"\x65" + bytes(80), 1)] * 2)
    with pytest.raises(ValueError, match="does not end"):
        read(Demuxer(media_head(2), None), [program_stream([b"\x65" * 200])])


def test_packets_in_chunks() -> None:
    """A long packet comes in pieces; one exactly as long as a chunk has none after it."""
    source = rtp(b"a" * 1400, 1)
    exact = rtp(b"b" * (1200 - 12), 2)
    short = rtp(b"c" * 10, 3)
    joiner = Joiner()
    chunks = [b"the rest of another", source[:1200], source[1200:], exact, short]
    assert [whole for chunk in chunks for whole in joiner.feed(chunk)] == [source, exact, short]
    demuxer = Demuxer(media_head(), None)
    made = read(demuxer, [source[:1200], source[1200:], exact, short], in_chunks=True)
    assert [picture.data for picture in made] == [START + b"a" * 1400, START + b"b" * 1188]


# ---------------------------------------------------------------- encrypted


def test_pictures_the_device_encrypted() -> None:
    """The header of their packets, or the map of their stream, says so; the key reads them."""
    plain, sealed = START + SPS + START + IDR, START + SPS_ENCRYPTED + START + IDR_ENCRYPTED
    extension = encryption_extension()
    sent = [
        rtp(unit, time, extension=extension) for time in (1, 2) for unit in (SPS_ENCRYPTED, IDR_ENCRYPTED)
    ]
    (picture,) = read(Demuxer(media_head(), KEY), sent)
    assert (picture.data, picture.encrypted) == (plain, True)
    with pytest.raises(VerificationCodeNeeded, match="give its verification code"):
        read(Demuxer(media_head(), None), sent)
    (picture,) = read(Demuxer(media_head(2), KEY), [program_stream([sealed], description=descriptor())])
    assert (picture.data, picture.encrypted) == (plain, True)
    with pytest.raises(VerificationCodeNeeded):
        read(Demuxer(media_head(2), None), [program_stream([sealed], description=descriptor())])
