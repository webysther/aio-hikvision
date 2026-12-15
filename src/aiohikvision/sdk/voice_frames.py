"""The bytes of a voice through port 8000: which codec a device talks in, and the sound both ways.

Numbers are big-endian. Nothing here reads or writes a socket.

How they were found: the traffic of Hikvision's SDK (6.1) with a stand-in for a device was read, one
input changed at a time, and frames were made until its callback gave the sound they carried.
"""

from __future__ import annotations

import struct
from enum import IntEnum
from typing import Final

SOUND_SIZE: Final = 160
"""Bytes of sound in a packet to the device: 20 ms of G.711, what the SDK's manual asks for. The SDK sends
what it is given at once: the pace is the caller's."""

_SOUND_TO_DEVICE: Final = struct.pack(">I", 1)
"""What each packet to the device starts with, for every codec but AAC, whose packets have their length."""
_SOUND_FROM_DEVICE: Final = 8
"""Bytes before the sound of the device's packets: their length, itself included, and a number the SDK
takes any value of."""

_CODEC_QUESTION: Final = struct.Struct(">IB31x")
"""The question about the codec: the channel, a constant, and bytes the SDK leaves empty."""
_CODEC_QUESTION_MARK: Final = 1
_VOICE_REQUEST: Final = struct.Struct(">I")


class VoiceCommand(IntEnum):
    """The commands of a voice."""

    CODEC = 0x00110044
    """Ask for the codec in use."""
    TALK = 0x00111030
    """Open the voice: its connection carries the sound both ways, until either side closes it."""


class VoiceCodec(IntEnum):
    """The codecs a device names, with the numbers of the SDK's ``NET_DVR_COMPRESSION_AUDIO``.

    Given a sound card of silence, the SDK answers 1 with 0xFF and 2 with 0xD5: the silence of each law.
    """

    G722 = 0
    ULAW = 1
    ALAW = 2
    MP2 = 5
    G726 = 6
    AAC = 7


G711_NAMES: Final[dict[int, str]] = {VoiceCodec.ULAW: "G.711ulaw", VoiceCodec.ALAW: "G.711alaw"}
"""The codecs the library sends, as ISAPI names them."""


def codec_question(channel: int) -> bytes:
    """Build the body that asks for the codec of a voice channel; ``channel`` is from 1."""
    return _CODEC_QUESTION.pack(channel - 1, _CODEC_QUESTION_MARK)


def voice_request(channel: int) -> bytes:
    """Build the body that opens a voice channel; ``channel`` is from 1."""
    return _VOICE_REQUEST.pack(channel - 1)


def read_codec(body: bytes) -> int | None:
    """Read the codec of an answer: one of :class:`VoiceCodec` or another number; None of an empty one."""
    return body[0] if body else None


def pack_sound(sound: bytes) -> tuple[bytes, bytes]:
    """Put G.711 into packets for the device; return them, and the end that does not fill one yet."""
    whole = len(sound) - len(sound) % SOUND_SIZE
    packets = (_SOUND_TO_DEVICE + sound[at : at + SOUND_SIZE] for at in range(0, whole, SOUND_SIZE))
    return b"".join(packets), sound[whole:]


def read_sound(frame: bytes) -> bytes:
    """Take the sound out of a packet of the device, length included; empty when it brings none."""
    return frame[_SOUND_FROM_DEVICE:]
