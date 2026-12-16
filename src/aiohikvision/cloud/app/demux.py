# Copyright (c) Tomas Bedrich and the hikconnect contributors, MIT License
"""The pictures of a live stream of the cloud, put together from its packets. No I/O.

The cloud sends RTP (RFC 6184 for H.264, RFC 7798 for H.265) or a program stream, sometimes one
inside the other. FFmpeg would read both, but not what the device encrypted, which is undone on whole
pictures: so they are put together here.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, NamedTuple

from aiohikvision.cloud.app.cipher import Encryption, decrypt_picture, read_encryption
from aiohikvision.cloud.app.messages import read_media_head
from aiohikvision.cloud.statuses import VerificationCodeNeeded
from aiohikvision.media.webcodecs import HEVC_PPS, HEVC_VPS, nal_units

if TYPE_CHECKING:
    from collections.abc import Iterator

CHUNK: Final = 1200
"""The most bytes of a packet the encrypted media come in at once: a longer one comes in pieces."""
MAX_PICTURE: Final = 8 * 1024 * 1024
"""The most a picture may weigh: a broken stream that never ends one must not fill the memory."""

_START: Final = b"\x00\x00\x00\x01"
_SHORT_START: Final = b"\x00\x00\x01"
_PACK: Final = 0xBA
_MAP: Final = 0xBC
_FIRST_VIDEO: Final = 0xE0
_LAST_VIDEO: Final = 0xEF
_PS_CODECS: Final = {0x1B: "h264", 0x24: "hevc"}
_ENCRYPTION_MARK: Final = b"\x80\x06\x00\x01"
_DESCRIPTOR: Final = 8

_RTP_HEADER: Final = 12
_RTP_VERSION: Final = 2
_RTP_VIDEO: Final = 96
"""The payload type Hikvision sends video as; sound and private data have others."""
_RTP_EXTENSION: Final = b"\x40\x00"
"""The header extension that says how the device encrypted the packet."""

_KEY_PICTURES_HEVC: Final = range(16, 24)
"""The NAL unit types of an H.265 picture a decoder can start at (ITU-T H.265, table 7-1)."""
_KEY_PICTURE_H264: Final = 5
_STAP_A: Final = 24
_FU_A: Final = 28
_AGGREGATION_HEVC: Final = 48
_FRAGMENT_HEVC: Final = 49
_SPS_H264: Final = 7


class Picture(NamedTuple):
    """A picture, whole, as a decoder takes it."""

    codec: str
    """``h264`` or ``hevc``."""
    timestamp: int | None
    """Its time on the 90 kHz clock of the device."""
    data: bytes
    """Its NAL units in Annex B, the parameter sets among them."""
    encrypted: bool = False
    """Whether the device had encrypted it."""

    @property
    def is_key(self) -> bool:
        """Whether a decoder can start here."""
        if self.codec == "hevc":
            return any(unit[0] >> 1 & 0x3F in _KEY_PICTURES_HEVC for unit in nal_units(self.data))
        return any(unit[0] & 0x1F == _KEY_PICTURE_H264 for unit in nal_units(self.data))


def _codec_of(payload: bytes) -> str | None:
    """Tell the codec from an RTP payload with a parameter set; None for another."""
    if len(payload) < 2 or payload[0] & 0x80:  # noqa: PLR2004  # an H.265 header
        return None
    # H.265 parameter sets: H.264 has no unit that starts so
    if HEVC_VPS <= payload[0] >> 1 <= HEVC_PPS and payload[1] == 1:
        return "hevc"
    return "h264" if payload[0] & 0x1F in (_SPS_H264, _STAP_A) else None


class RtpPictures:
    """Puts the payloads of RTP packets together into pictures."""

    def __init__(self, codec: str | None) -> None:
        """Begin; without a codec, the first parameter set tells it."""
        self._codec = codec
        self._timestamp: int | None = None
        self._encryption: Encryption | None = None
        self._data = bytearray()

    def feed(
        self, timestamp: int, payload: bytes, encryption: Encryption | None
    ) -> Iterator[tuple[Picture, Encryption | None]]:
        """Take a payload; return the picture it ends, and how the device encrypted it.

        A picture ends when the time changes: whether devices mark the last packet of each was not
        seen. It is encrypted as its last packet says, which is how Hikvision's player reads it.
        """
        if self._codec is None:
            self._codec = _codec_of(payload)
            if self._codec is None:
                return
        if timestamp != self._timestamp and self._data:
            yield Picture(self._codec, self._timestamp, bytes(self._data)), self._encryption
            self._data.clear()
        self._timestamp, self._encryption = timestamp, encryption
        if self._codec == "hevc":
            self._unpack_hevc(payload)
        else:
            self._unpack_h264(payload)
        _check_size(self._data)

    def _unpack_h264(self, payload: bytes) -> None:
        """Add the NAL units of a payload (RFC 6184, 5.7 and 5.8)."""
        kind = payload[0] & 0x1F
        if kind == _STAP_A:
            self._add_aggregated(payload[1:])
        elif kind == _FU_A:
            if payload[1] & 0x80:
                self._data += _START + bytes((payload[0] & 0xE0 | payload[1] & 0x1F,))
            self._data += payload[2:]
        else:
            self._data += _START + payload

    def _unpack_hevc(self, payload: bytes) -> None:
        """Add the NAL units of a payload (RFC 7798, 4.4.2 and 4.4.3)."""
        kind = payload[0] >> 1 & 0x3F
        if kind == _AGGREGATION_HEVC:
            self._add_aggregated(payload[2:])
        elif kind == _FRAGMENT_HEVC:
            if payload[2] & 0x80:
                self._data += _START + bytes((payload[0] & 0x81 | (payload[2] & 0x3F) << 1, payload[1]))
            self._data += payload[3:]
        else:
            self._data += _START + payload

    def _add_aggregated(self, units: bytes) -> None:
        """Add units that come in one packet, each after its length."""
        at = 0
        while at + 2 <= len(units):
            size = int.from_bytes(units[at : at + 2])
            self._data += _START + units[at + 2 : at + 2 + size]
            at += 2 + size


class ProgramPictures:
    """Takes the pictures out of a program stream (MPEG-PS), one for each of its packs."""

    def __init__(self) -> None:
        """Begin."""
        self._buffer = bytearray()
        self._data = bytearray()
        self._timestamp: int | None = None
        self._codec: str | None = None
        self._encryption: Encryption | None = None

    def feed(self, data: bytes) -> Iterator[tuple[Picture, Encryption | None]]:
        """Take the next bytes, of any length; return the pictures they end, and how each is encrypted."""
        self._buffer += data
        at = 0
        while (found := self._buffer.find(_SHORT_START, at)) >= 0:
            at = found
            size = self._size_at(at)
            if size is None or at + size > len(self._buffer):
                break
            kind = self._buffer[at + 3]
            body = bytes(self._buffer[at + 6 : at + size])
            at += size
            if kind == _PACK:
                if self._data and self._codec:
                    yield Picture(self._codec, self._timestamp, bytes(self._data)), self._encryption
                self._data.clear()
                self._timestamp = None
            elif kind == _MAP:
                self._read_map(body)
            elif _FIRST_VIDEO <= kind <= _LAST_VIDEO:
                self._add_video(body)
        else:
            at = max(at, len(self._buffer) - 2)  # a start code may be cut here
        del self._buffer[:at]

    def _size_at(self, at: int) -> int | None:
        """Return the bytes of the packet at a start code; None when too few came to tell."""
        buffer = self._buffer
        if at + 6 > len(buffer):
            return None
        if buffer[at + 3] < _PACK:
            return 3  # a start code of the video, or the end: no packet
        if buffer[at + 3] == _PACK:
            return 14 + (buffer[at + 13] & 7) if at + 14 <= len(buffer) else None
        return 6 + int.from_bytes(buffer[at + 4 : at + 6])

    def _read_map(self, body: bytes) -> None:
        """Read the codec and the encryption from the map of the stream (ISO/IEC 13818-1, 2.5.4)."""
        mark = body.find(_ENCRYPTION_MARK)
        self._encryption = read_encryption(body[mark : mark + _DESCRIPTOR]) if mark >= 0 else None
        at = 6 + int.from_bytes(body[2:4])
        while at + 4 <= len(body) - 4:  # its CRC ends it
            if (codec := _PS_CODECS.get(body[at])) is not None:
                self._codec = codec
                return
            at += 4 + int.from_bytes(body[at + 2 : at + 4])

    def _add_video(self, body: bytes) -> None:
        """Add the video of a packet, and take its time if it is the first of the picture."""
        if len(body) < 3:  # noqa: PLR2004  # the flags and the length of its header
            return
        if body[1] & 0x80 and len(body) >= 8 and self._timestamp is None:  # noqa: PLR2004  # with a time
            self._timestamp = (
                (body[3] >> 1 & 7) << 30 | body[4] << 22 | body[5] >> 1 << 15 | body[6] << 7 | body[7] >> 1
            )
        self._data += body[3 + body[2] :]
        _check_size(self._data)


def _check_size(data: bytearray) -> None:
    """Refuse a picture that does not end."""
    if len(data) > MAX_PICTURE:
        msg = "a picture that does not end"
        raise ValueError(msg)


class Joiner:
    """Puts RTP packets together from the chunks of the encrypted media.

    A packet of 1376 bytes comes as 1200 and 176. A full chunk is followed by the rest of its packet,
    unless the next one starts as a packet of the same source: the first was exactly a chunk long.
    """

    def __init__(self) -> None:
        """Begin: the first chunk that starts as a packet tells the source."""
        self._packet = bytearray()
        self._source: bytes | None = None

    def feed(self, chunk: bytes) -> Iterator[bytes]:
        """Take a chunk; return the packets it ends."""
        starts = len(chunk) >= _RTP_HEADER and chunk[0] >> 6 == _RTP_VERSION
        if starts and self._source is None:
            self._source = chunk[8:12]
        if starts and chunk[8:12] == self._source:
            if self._packet:
                yield bytes(self._packet)
                self._packet.clear()
        elif not self._packet:
            return  # the rest of a packet sent before the connection
        self._packet += chunk
        if len(chunk) < CHUNK:
            yield bytes(self._packet)
            self._packet.clear()


class Demuxer:
    """Makes pictures of the packets of a stream, decrypted when the device encrypted them."""

    def __init__(self, head: bytes, key: bytes | None) -> None:
        """Begin with the head of the stream, as the server writes it, and the key of the device."""
        self._said, codec = read_media_head(head)
        self._key = key
        self._container = "rtp" if self._said == "rtp" else None
        self._rtp_has_program: bool | None = None
        self._source: bytes | None = None
        self._joiner = Joiner()
        self._rtp = RtpPictures(codec)
        self._program = ProgramPictures()

    def feed(self, packet: bytes, *, in_chunks: bool = False) -> Iterator[Picture]:
        """Take a packet of the media; ``in_chunks`` when long ones come in pieces."""
        if self._container is None:
            if packet.startswith(_SHORT_START):
                self._container = "ps"
            elif len(packet) >= _RTP_HEADER and packet[0] >> 6 == _RTP_VERSION:
                self._container = "rtp"
            else:
                self._container = self._said
        if self._container == "ps":
            yield from self._read(self._program.feed(packet))
        elif self._container == "rtp":
            for whole in self._joiner.feed(packet) if in_chunks else (packet,):
                if len(whole) >= _RTP_HEADER and whole[0] >> 6 == _RTP_VERSION:
                    yield from self._feed_rtp(whole)

    def _feed_rtp(self, packet: bytes) -> Iterator[Picture]:
        """Take an RTP packet (RFC 3550, 5.1): the video only, of the first source that sends any."""
        start = _RTP_HEADER + 4 * (packet[0] & 0x0F)
        encryption = None
        if packet[0] & 0x10:
            end = start + 4 + 4 * int.from_bytes(packet[start + 2 : start + 4])
            if packet[start : start + 2] == _RTP_EXTENSION:
                encryption = read_encryption(packet[start + 4 : end])
            start = end
        payload = packet[start : len(packet) - (packet[-1] if packet[0] & 0x20 else 0)]
        if len(payload) < 4 or packet[1] & 0x7F != _RTP_VIDEO:  # noqa: PLR2004  # no unit is shorter
            return
        if self._source is None:
            self._source = packet[8:12]
        if packet[8:12] != self._source:
            return
        if self._rtp_has_program is None:
            self._rtp_has_program = payload.startswith(_SHORT_START + bytes((_PACK,)))
        if self._rtp_has_program:
            yield from self._read(self._program.feed(payload))
        else:
            yield from self._read(self._rtp.feed(int.from_bytes(packet[4:8]), payload, encryption))

    def _read(self, pictures: Iterator[tuple[Picture, Encryption | None]]) -> Iterator[Picture]:
        """Decrypt the pictures the device encrypted."""
        for picture, encryption in pictures:
            if encryption is None:
                yield picture
                continue
            if self._key is None:
                msg = "the device encrypts its video: give its verification code"
                raise VerificationCodeNeeded(msg)
            data = decrypt_picture(picture.codec, picture.data, encryption, self._key)
            yield picture._replace(data=data, encrypted=True)
