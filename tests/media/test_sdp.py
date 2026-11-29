"""The description an RTSP server gives: its tracks, their encodings, controls and parameter sets."""

from __future__ import annotations

from aiohikvision.media.sdp import MediaDescription, SessionDescription, resolve_control
from tests.fakes.rtsp import PPS, SPS, sdp


def test_a_camera_description() -> None:
    """Video H.264 with its parameter sets, PCMU sound, metadata; the session's control."""
    description = SessionDescription.parse(sdp())
    assert description.control == "*"
    video, audio, metadata = description.media
    assert (video.kind, video.payload_type, video.encoding, video.clock_rate) == ("video", 96, "H264", 90000)
    assert video.control == "trackID=1"
    assert video.fmtp["packetization-mode"] == "1"
    assert video.parameter_sets() == (SPS, PPS)
    assert (audio.kind, audio.encoding, audio.clock_rate, audio.control) == (
        "audio",
        "PCMU",
        8000,
        "trackID=2",
    )
    assert metadata.kind == "application"
    assert description.first("video", ("H264",)) is video
    assert description.first("audio", ("PCMA",)) is None


def test_static_payload_types_need_no_rtpmap() -> None:
    """PCMA is payload type 8 without ``a=rtpmap``; a track without a format is left out."""
    text = (
        "v=0\r\na=range:npt=0-\r\nm=audio 0 RTP/AVP 8\r\na=control:audio\r\na=rtcp-fb:8 nack\r\n"
        "m=video 0 RTP/AVP\r\na=rtpmap:x\r\n"
    )
    (audio,) = SessionDescription.parse(text).media
    assert (audio.encoding, audio.clock_rate, audio.control) == ("PCMA", 8000, "audio")


def test_attributes_of_other_formats_are_skipped() -> None:
    """An rtpmap or fmtp of another payload type, or without one, is not the track's."""
    text = (
        "m=video 0 RTP/AVP 96 97\r\na=rtpmap:97 H265/90000\r\na=rtpmap:96 h264/90000/x\r\n"
        "a=fmtp:97 x=1\r\na=fmtp:none\r\na=fmtp:96 ;sprop-parameter-sets=!!,Z01AHw==\r\n"
    )
    (video,) = SessionDescription.parse(text).media
    assert video.encoding == "H264"
    assert video.fmtp == {"sprop-parameter-sets": "!!,Z01AHw=="}
    # The one that is not base64 is left out
    assert video.parameter_sets() == (bytes.fromhex("674d401f"),)
    assert MediaDescription("video", 96).parameter_sets() == ()


def test_controls_are_relative_to_the_base() -> None:
    """Absolute as is; ``*`` or none the base; else under the base (RFC 2326, C.1.1)."""
    base = "rtsp://192.0.2.10:554/Streaming/Channels/101/"
    assert resolve_control(base, "trackID=1") == "rtsp://192.0.2.10:554/Streaming/Channels/101/trackID=1"
    assert resolve_control(base.rstrip("/"), "trackID=1") == f"{base}trackID=1"
    assert resolve_control(base, "*") == base
    assert resolve_control(base, None) == base
    assert resolve_control(base, "rtsp://192.0.2.11/x") == "rtsp://192.0.2.11/x"
