"""H.264 RTP pictures for WebCodecs, reordered from the fake door's datagrams."""

from __future__ import annotations

import struct

from aiortc.jitterbuffer import JitterFrame

from aiohikvision.media.webcodecs import DecoderConfig, VideoChunk
from aiohikvision.rtp.video import H264RtpReceiver, VideoFrameAssembler


def packet(
    sequence: int,
    timestamp: int,
    payload: bytes,
    *,
    marker: bool = False,
    payload_type: int = 96,
    ssrc: int = 7,
) -> bytes:
    """Build an RTP datagram for H.264 payload type 96."""
    second = payload_type | (0x80 if marker else 0)
    return struct.pack("!BBHII", 0x80, second, sequence, timestamp, ssrc) + payload


def test_assembler_waits_for_a_configured_keyframe_and_resets_on_change() -> None:
    """SPS/PPS configure WebCodecs, but only a key picture starts the stream."""
    start = b"\x00\x00\x00\x01"
    sps = b"\x67\x42\x80\x1f"
    pps = b"\x68\xce\x06\xe2"
    assembler = VideoFrameAssembler()

    assert assembler.push(JitterFrame(b"", 0)) == []
    assert assembler.push(JitterFrame(start + b"\x65\x00", 0)) == []
    assert assembler.push(JitterFrame(start + sps, 90_000)) == [DecoderConfig("avc1.42801f")]
    assert assembler.push(JitterFrame(start + pps, 90_000)) == []
    assert assembler.push(JitterFrame(start + b"\x41\x00", 90_000)) == []

    keyframe = assembler.push(JitterFrame(start + b"\x65\x00", 180_000))
    assert len(keyframe) == 1
    assert isinstance(keyframe[0], VideoChunk)
    assert keyframe[0].keyframe
    assert keyframe[0].data.startswith(start + sps + start + pps)
    assert keyframe[0].timestamp_us == 0

    delta = assembler.push(JitterFrame(start + b"\x41\x01", 270_000))
    assert len(delta) == 1
    assert isinstance(delta[0], VideoChunk)
    assert not delta[0].keyframe
    assert delta[0].timestamp_us == 1_000_000

    repeated = assembler.push(JitterFrame(start + sps + start + pps + start + b"\x65\x02", 360_000))
    assert len(repeated) == 1
    assert isinstance(repeated[0], VideoChunk)
    assert repeated[0].keyframe

    changed = assembler.push(JitterFrame(start + b"\x67\x4d\x00\x1e", 360_000))
    assert changed == [DecoderConfig("avc1.4d001e")]
    assert assembler.push(JitterFrame(start + b"\x41\x02", 450_000)) == []
    assert assembler.push(JitterFrame(start + b"\x65\x03", 540_000))

    assembler.reset()
    assert assembler.push(JitterFrame(start + b"\x41\x00", 0)) == []


def test_a_150_packet_keyframe_is_reassembled_after_reordering() -> None:
    """The buffer holds a complete measured-size IDR picture and restores packet order."""
    received: list[DecoderConfig | VideoChunk] = []
    keyframe_requests: list[bool] = []
    receiver = H264RtpReceiver(
        96,
        received.append,
        lambda: keyframe_requests.append(True),
    )
    datagrams = [
        packet(10, 90_000, b"\x67\x42\x80\x1f"),
        packet(11, 90_000, b"\x68\xce\x06\xe2"),
    ]
    datagrams.extend(
        packet(
            sequence,
            90_000,
            bytes((0x7C, 0x85 if sequence == 12 else 0x45 if sequence == 161 else 0x05))
            + bytes((sequence & 0xFF,)) * 8,
            marker=sequence == 161,
        )
        for sequence in range(12, 162)
    )
    datagrams[40], datagrams[41] = datagrams[41], datagrams[40]

    for data in datagrams:
        receiver.received(data)

    assert receiver.ssrc == 7
    assert keyframe_requests == []
    assert len(received) == 2
    assert received[0] == DecoderConfig("avc1.42801f")
    chunk = received[1]
    assert isinstance(chunk, VideoChunk)
    assert chunk.timestamp_us == 0
    assert chunk.keyframe
    assert chunk.data.startswith(b"\x00\x00\x00\x01\x67\x42\x80\x1f")
    assert chunk.data.count(b"\x00\x00\x00\x01") == 3

    receiver.received(packet(162, 180_000, b"\x01\x00", marker=True))
    assert len(received) == 3
    delta = received[2]
    assert isinstance(delta, VideoChunk)
    assert not delta.keyframe
    assert delta.timestamp_us == 1_000_000


def test_request_keyframe_waits_for_the_peer_ssrc() -> None:
    """A PLI cannot identify its media source before the first RTP packet."""
    keyframe_requests: list[bool] = []
    receiver = H264RtpReceiver(96, lambda _item: None, lambda: keyframe_requests.append(True))
    receiver.request_keyframe()
    assert not keyframe_requests
    receiver.received(packet(1, 0, b"\x65\x00", marker=True))
    receiver.request_keyframe()
    assert keyframe_requests == [True]


def test_receiver_drops_invalid_payloads_and_requests_a_keyframe_after_a_gap() -> None:
    """Malformed RTP/H.264 is ignored; an overrun asks the source for an IDR."""
    requests: list[bool] = []
    receiver = H264RtpReceiver(96, lambda _item: None, lambda: requests.append(True), capacity=2)
    receiver.received(b"not RTP")
    receiver.received(packet(1, 0, b"\x65", marker=True))
    receiver.received(packet(1, 0, b"\x65\x00", marker=True, payload_type=97))
    receiver.received(packet(2, 0, b"\x7c\x85\x00"))
    receiver.received(packet(5, 90_001, b"\x65\x00", marker=True))
    assert requests == [True]

    receiver.received(packet(6, 90_001, b"\x65\x00", marker=True, ssrc=8))
    assert receiver.ssrc == 8
