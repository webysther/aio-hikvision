"""H.264 out of RTP: pictures put back together, and given up after a loss until a key picture."""

from __future__ import annotations

import struct

from aiohikvision.media.h264 import AccessUnit, H264Depacketizer, nal_type
from aiohikvision.rtp.packets import RtpPacket
from tests.fakes.rtsp import DELTA, IDR, PPS, SPS, _fragments

STAP_A = 24


def packet(sequence: int, timestamp: int, payload: bytes, *, marker: bool = True) -> RtpPacket:
    """Return a video packet of payload type 96."""
    return RtpPacket(96, sequence & 0xFFFF, timestamp, 7, marker, payload)


def stap(*nals: bytes) -> bytes:
    """Return NAL units aggregated in a STAP-A."""
    return bytes([STAP_A]) + b"".join(struct.pack("!H", len(nal)) + nal for nal in nals)


def key_picture(first: int, timestamp: int) -> list[RtpPacket]:
    """Return a key picture's packets: the parameter sets, then the IDR in pieces."""
    payloads = [stap(SPS, PPS), *_fragments(IDR)]
    return [
        packet(first + index, timestamp, payload, marker=index == len(payloads) - 1)
        for index, payload in enumerate(payloads)
    ]


def feed(depacketizer: H264Depacketizer, packets: list[RtpPacket]) -> list[AccessUnit]:
    """Push packets; return the pictures they completed."""
    return [unit for p in packets if (unit := depacketizer.push(p)) is not None]


def test_a_key_picture_is_put_back_together() -> None:
    """The STAP-A gives the SPS and the PPS, the FU-A pieces the IDR, all of one timestamp."""
    depacketizer = H264Depacketizer()
    (unit,) = feed(depacketizer, key_picture(10, 3000))
    assert unit == AccessUnit(3000, (SPS, PPS, IDR))
    assert unit.keyframe
    assert unit.size == len(SPS) + len(PPS) + len(IDR)
    assert unit.parameter_sets() == (SPS, PPS)
    # The decoder reads the IDR after its size; the parameter sets are in its configuration
    assert unit.avcc() == struct.pack("!I", len(IDR)) + IDR


def test_pictures_follow_a_key_picture() -> None:
    """A delta picture in one packet follows; it has no parameter sets of its own."""
    depacketizer = H264Depacketizer()
    units = feed(depacketizer, [*key_picture(0, 0), packet(4, 3000, DELTA)])
    assert [unit.keyframe for unit in units] == [True, False]
    assert units[1].parameter_sets() == (None, None)
    assert nal_type(units[1].nals[0]) == 1


def test_nothing_before_the_first_key_picture() -> None:
    """A decoder cannot start at a delta picture: those before the first key picture are given up."""
    depacketizer = H264Depacketizer()
    assert feed(depacketizer, [packet(0, 0, DELTA), packet(1, 3000, DELTA)]) == []
    assert depacketizer.lost == 2
    assert len(feed(depacketizer, key_picture(2, 6000))) == 1


def test_a_lost_packet_waits_for_the_next_key_picture() -> None:
    """A gap spoils its picture and the deltas after it, until a key picture."""
    depacketizer = H264Depacketizer()
    feed(depacketizer, key_picture(0, 0))
    # 4 is lost: 5 is spoiled, 6 refers to it
    assert feed(depacketizer, [packet(5, 6000, DELTA), packet(6, 9000, DELTA)]) == []
    units = feed(depacketizer, key_picture(7, 12000))
    assert [unit.timestamp for unit in units] == [12000]
    assert depacketizer.lost == 2


def test_a_lost_marker_ends_the_picture_spoiled() -> None:
    """A packet of the next timestamp before the marked one: the picture is incomplete."""
    depacketizer = H264Depacketizer()
    pieces = key_picture(0, 0)
    pieces[-1] = packet(pieces[-1].sequence, 0, pieces[-1].payload, marker=False)
    assert feed(depacketizer, [*pieces, packet(len(pieces), 3000, DELTA)]) == []
    assert depacketizer.lost == 2


def test_a_piece_without_its_start() -> None:
    """FU-A pieces whose first piece was lost spoil the picture."""
    depacketizer = H264Depacketizer()
    pieces = key_picture(0, 0)
    assert (
        feed(
            depacketizer,
            [pieces[0], *[packet(p.sequence, 0, p.payload, marker=p.marker) for p in pieces[2:]]],
        )
        == []
    )


def test_the_sequence_wraps() -> None:
    """After 65535 comes 0: no gap."""
    depacketizer = H264Depacketizer()
    pieces = key_picture(0xFFFF - 2, 0)
    assert len(feed(depacketizer, [*pieces, packet(0xFFFF - 2 + len(pieces), 3000, DELTA)])) == 2


def test_broken_payloads_spoil_the_picture() -> None:
    """A STAP-A cut short, a lone FU byte, another packetization mode, an empty payload."""
    for payload in (bytes([STAP_A, 0, 9, 1]), bytes([STAP_A, 0, 0]), b"\x1c", b"\x1a\x00", b""):
        depacketizer = H264Depacketizer()
        feed(depacketizer, key_picture(0, 0))
        assert feed(depacketizer, [packet(4, 3000, payload)]) == []
        assert depacketizer.lost == 1


def test_a_picture_too_big() -> None:
    """Past the most a picture may weigh, it is given up, in one NAL unit or in pieces."""
    small = H264Depacketizer(max_unit_bytes=1000)
    assert feed(small, key_picture(0, 0)) == []
    assert feed(small, [packet(9, 3000, stap(SPS, PPS, IDR[:600], IDR[:600]))]) == []
    assert small.lost == 2
