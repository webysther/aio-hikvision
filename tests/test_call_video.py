"""The video of a call for many viewers, and the RTCP that asks the door for a key picture."""

from __future__ import annotations

import struct

import pytest
from aiortc.rtp import RTCP_PSFB_FIR, RTCP_PSFB_PLI, RtcpPsfbPacket

from aiohikvision import MissingExtra
from aiohikvision.media.webcodecs import DecoderConfig, VideoChunk
from aiohikvision.rtp.feedback import full_intra_request, picture_loss
from aiohikvision.rtp.video import H264RtpReceiver
from aiohikvision.rtsp.live import LiveView
from aiohikvision.sip.call_video import CallVideo

CONFIG = DecoderConfig("avc1.42801f")
KEY = VideoChunk(0, True, b"key")  # noqa: FBT003
DELTA = VideoChunk(33_333, False, b"delta")  # noqa: FBT003


def viewer(feed: CallVideo, max_lag: int = 60) -> LiveView:
    """Return a viewer that joined the call's video."""
    view = LiveView(feed, "call", audio=False, max_lag=max_lag)
    feed.join(view, "call")
    return view


def test_a_viewer_starts_from_the_last_key_picture() -> None:
    """Nothing before the decoder's configuration; then a new viewer gets the group of pictures."""
    asked: list[None] = []
    feed = CallVideo(lambda: asked.append(None))
    feed.take(KEY)  # nothing decodes it yet
    first = viewer(feed)
    assert asked == [None]  # no key picture to start from: one is asked for
    feed.take(CONFIG)
    feed.take(KEY)
    feed.take(DELTA)
    assert feed.gop == [KEY, DELTA]
    second = viewer(feed)
    assert asked == [None]
    assert list(second._items) == [CONFIG, KEY, DELTA]
    assert list(first._items) == [CONFIG, KEY, DELTA]

    feed.leave(first)
    feed.end()
    assert second._ended
    assert not feed.viewers
    late = viewer(feed)
    assert late._ended  # the call is over: it reads nothing


def test_a_long_group_of_pictures_is_not_replayed() -> None:
    """Past max_gop_bytes, a new viewer waits for the next key picture."""
    feed = CallVideo(lambda: None, max_gop_bytes=7)
    feed.take(CONFIG)
    feed.take(KEY)
    feed.take(DELTA)
    assert feed.gop == []
    feed.take(DELTA)  # no group to add to
    assert feed.gop == []


def test_the_feedback_is_rtcp() -> None:
    """PLI and FIR are the bytes aiortc writes (RFC 4585, RFC 5104)."""
    assert picture_loss(1, 7) == bytes(RtcpPsfbPacket(fmt=RTCP_PSFB_PLI, ssrc=1, media_ssrc=7))
    fir = RtcpPsfbPacket(fmt=RTCP_PSFB_FIR, ssrc=1, media_ssrc=0, fci=struct.pack("!IB3x", 7, 1))
    assert full_intra_request(1, 7, 257) == bytes(fir)


def test_aiortc_reordering_needs_its_extra(monkeypatch: pytest.MonkeyPatch) -> None:
    """The RTP receiver of aiortc says what to install."""
    monkeypatch.setattr("importlib.util.find_spec", lambda _name: None)
    with pytest.raises(MissingExtra, match=r"aiohikvision\[video\]"):
        H264RtpReceiver(96, lambda _item: None, lambda: None)
