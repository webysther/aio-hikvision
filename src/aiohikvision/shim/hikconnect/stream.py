"""A stand-in for ``hikconnect.stream``: the :class:`Frame` of a live video."""

from __future__ import annotations

from typing import Final, NamedTuple

_MICROSECONDS_PER_100: Final = 9
"""Ticks of the 90 kHz clock in 100 microseconds."""


class Frame(NamedTuple):
    """A picture of a live video."""

    codec: str
    """``h264`` or ``h265``."""
    pts: int
    """When it is shown, on a 90 kHz clock that starts at 0 and never goes back."""
    data: bytes
    """The picture in Annex B, the parameter sets in it."""
    keyframe: bool
    """Whether a decoder can start at it."""


def codec_name(webcodecs: str) -> str:
    """Return hikconnect's name of a codec from that of WebCodecs (``avc1.64001f``)."""
    return "h264" if webcodecs.startswith("avc") else "h265"


def ticks(microseconds: int) -> int:
    """Return a time on the 90 kHz clock: the library rounded it down, so this rounds it up."""
    return (microseconds * _MICROSECONDS_PER_100 + 99) // 100
