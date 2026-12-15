"""The bytes of a voice, beside those Hikvision's SDK sent to a stand-in for a device, and took from it."""

from __future__ import annotations

import pytest

from aiohikvision.sdk.voice_frames import (
    G711_NAMES,
    SOUND_SIZE,
    VoiceCodec,
    codec_question,
    pack_sound,
    read_codec,
    read_sound,
    voice_request,
)

RAMP = bytes(range(SOUND_SIZE))


@pytest.mark.parametrize(
    ("channel", "question", "request_"),
    [
        (1, "0000000001" + "00" * 31, "00000000"),
        (2, "0000000101" + "00" * 31, "00000001"),
        (257, "0000010001" + "00" * 31, "00000100"),
    ],
)
def test_the_channel_is_asked_for_as_the_sdk_does(channel: int, question: str, request_: str) -> None:
    """The bodies of NET_DVR_StartVoiceCom_MR_V30 for its ``dwVoiceChan``."""
    assert codec_question(channel).hex() == question
    assert voice_request(channel).hex() == request_


@pytest.mark.parametrize(
    ("body", "codec", "name"),
    [
        (b"\x01" + bytes(7), VoiceCodec.ULAW, "G.711ulaw"),
        (b"\x02", VoiceCodec.ALAW, "G.711alaw"),
        (bytes(36), VoiceCodec.G722, None),
        (b"\x07", VoiceCodec.AAC, None),
        (b"\xc8", 200, None),
        (b"", None, None),
    ],
)
def test_the_codec_of_an_answer(body: bytes, codec: int | None, name: str | None) -> None:
    """It is the first byte; one the library does not know is no error."""
    assert read_codec(body) == codec
    assert G711_NAMES.get(read_codec(body) or 0) == name


def test_the_sound_to_the_device() -> None:
    """Three calls of NET_DVR_VoiceComSendData with 160 bytes each sent these 492 bytes."""
    sounds = [bytes(range(start, start + SOUND_SIZE)) for start in range(3)]
    sent = b"".join(b"\x00\x00\x00\x01" + sound for sound in sounds)
    assert pack_sound(b"".join(sounds)) == (sent, b"")


def test_sound_that_fills_no_packet_waits() -> None:
    """Every packet has the size the device expects: the rest is the caller's to keep."""
    assert pack_sound(RAMP + b"\xff" * 40) == (b"\x00\x00\x00\x01" + RAMP, b"\xff" * 40)
    assert pack_sound(b"\xff" * 40) == (b"", b"\xff" * 40)


@pytest.mark.parametrize("number", ["00000000", "00000001", "ffffffff"])
def test_the_sound_of_the_device(number: str) -> None:
    """The SDK's callback gave the 160 bytes of this packet, whatever the number after its length."""
    assert read_sound(bytes.fromhex("000000a8" + number) + RAMP) == RAMP


@pytest.mark.parametrize("frame", ["0000000800000000", "00000004"])
def test_a_packet_without_sound(frame: str) -> None:
    """The SDK takes an empty packet and calls nobody back."""
    assert read_sound(bytes.fromhex(frame)) == b""
