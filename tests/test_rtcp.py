"""RTCP a receiver sends: a receiver report, and the requests of a key picture."""

from __future__ import annotations

import struct

from aiohikvision.rtp.rtcp import full_intra_request, is_rtcp, picture_loss, receiver_report


def test_a_receiver_report_without_blocks() -> None:
    """Version 2, no report block, type 201, one word after the header: our SSRC."""
    assert receiver_report(0x01020304) == bytes.fromhex("80c9000101020304")


def test_a_picture_loss_indication() -> None:
    """Format 1 of payload-specific feedback (206): our SSRC, then the video's."""
    assert picture_loss(1, 2) == struct.pack("!BBHII", 0x81, 206, 2, 1, 2)


def test_a_full_intra_request() -> None:
    """Format 4: the media source 0 in the header; the video's SSRC and the request's number after."""
    assert full_intra_request(1, 2, 257) == struct.pack("!BBHIIIB3x", 0x84, 206, 4, 1, 0, 2, 1)


def test_rtcp_and_rtp_on_one_socket() -> None:
    """RTCP types 192 to 223 in the second byte; RTP has its payload type there."""
    assert is_rtcp(receiver_report(1))
    assert is_rtcp(picture_loss(1, 2))
    rtp = struct.pack("!BBHII", 0x80, 0x80 | 96, 1, 2, 3)
    assert not is_rtcp(rtp)
    assert not is_rtcp(b"\x80\xc9\x00")
    assert not is_rtcp(b"\x40\xc9\x00\x01\x00\x00\x00\x01")
