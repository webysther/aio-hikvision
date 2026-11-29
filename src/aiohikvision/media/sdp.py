"""The session description an RTSP server gives (RFC 4566): its tracks, and where each is set up.

Only what a player needs is read: each ``m=`` line (its kind and first payload type), its
``a=rtpmap`` (the encoding and its clock), its ``a=fmtp`` (for H.264, the parameter sets), and
the ``a=control`` of the session and of each track (RFC 2326, C.1.1).
"""

from __future__ import annotations

import base64
import binascii
from dataclasses import dataclass, field
from typing import Final

STATIC_PAYLOADS: Final = {0: ("PCMU", 8000), 8: ("PCMA", 8000), 26: ("JPEG", 90000)}
"""The payload types RFC 3551 fixes, which a description may give without ``a=rtpmap``."""


@dataclass(frozen=True, slots=True)
class MediaDescription:
    """A track of the session: ``video`` or ``audio`` (or ``application``, metadata)."""

    kind: str
    payload_type: int
    encoding: str = ""
    """The encoding, upper case: ``H264``, ``H265``, ``PCMU``, ``PCMA``; empty when not said."""
    clock_rate: int = 0
    control: str | None = None
    fmtp: dict[str, str] = field(default_factory=dict)

    def parameter_sets(self) -> tuple[bytes, ...]:
        """Return the H.264 parameter sets of ``sprop-parameter-sets`` (SPS, PPS), in order.

        One that is not base64 is left out: the stream carries them again before each key picture.
        """
        found = []
        for text in self.fmtp.get("sprop-parameter-sets", "").split(","):
            try:
                nal = base64.b64decode(text.strip(), validate=True)
            except binascii.Error:
                continue
            if nal:
                found.append(nal)
        return tuple(found)


@dataclass(frozen=True, slots=True)
class SessionDescription:
    """A session: its control, and its tracks in order."""

    control: str | None
    media: tuple[MediaDescription, ...]

    @classmethod
    def parse(cls, text: str) -> SessionDescription:
        """Read a session description; lines it does not need are skipped."""
        control: str | None = None
        media: list[_Track] = []
        for raw in text.splitlines():
            line = raw.strip()
            if line.startswith("m="):
                media.append(_Track.of(line[2:]))
            elif line.startswith("a="):
                name, _, value = line[2:].partition(":")
                if media:
                    media[-1].attribute(name, value)
                elif name == "control":
                    control = value
        return cls(control, tuple(track.description() for track in media if track.payload_type is not None))

    def first(self, kind: str, encodings: tuple[str, ...]) -> MediaDescription | None:
        """Return the first track of a kind in one of these encodings, if any."""
        return next((m for m in self.media if m.kind == kind and m.encoding in encodings), None)


def resolve_control(base: str, control: str | None) -> str:
    """Return the address of a control: absolute as it is, ``*`` or none the base, else under the base."""
    if not control or control == "*":
        return base
    if "://" in control:
        return control
    return f"{base.rstrip('/')}/{control}"


class _Track:
    """A track as it is read, line after line."""

    def __init__(self, kind: str, payload_type: int | None) -> None:
        self.kind = kind
        self.payload_type = payload_type
        self.encoding = ""
        self.clock_rate = 0
        self.control: str | None = None
        self.fmtp: dict[str, str] = {}
        if payload_type in STATIC_PAYLOADS:
            self.encoding, self.clock_rate = STATIC_PAYLOADS[payload_type]

    @classmethod
    def of(cls, media: str) -> _Track:
        """Read an ``m=`` line: ``video 0 RTP/AVP 96``."""
        parts = media.split()
        formats = parts[3:]
        payload_type = int(formats[0]) if formats and formats[0].isdigit() else None
        return cls(parts[0] if parts else "", payload_type)

    def attribute(self, name: str, value: str) -> None:
        """Take an ``a=`` line of the track."""
        if name == "control":
            self.control = value
            return
        number, _, rest = value.partition(" ")
        if not number.isdigit() or int(number) != self.payload_type:
            return
        if name == "rtpmap":
            encoding, _, clock = rest.partition("/")
            self.encoding = encoding.strip().upper()
            rate = clock.partition("/")[0]
            self.clock_rate = int(rate) if rate.isdigit() else 0
        elif name == "fmtp":
            for pair in rest.split(";"):
                key, _, item = pair.strip().partition("=")
                if key:
                    self.fmtp[key.lower()] = item.strip()

    def description(self) -> MediaDescription:
        """Return the track read."""
        return MediaDescription(
            self.kind, self.payload_type or 0, self.encoding, self.clock_rate, self.control, self.fmtp
        )
