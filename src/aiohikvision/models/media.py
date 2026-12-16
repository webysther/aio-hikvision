# Copyright (c) 2026 yannik2480, MIT License
"""What a camera recorded, how its picture is set, and where its PTZ goes."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime  # the dataclasses read their annotations
from typing import Final

PTZ_DIRECTIONS: Final[dict[str, tuple[int, int, int]]] = {
    "pan_left": (-1, 0, 0),
    "pan_right": (1, 0, 0),
    "tilt_up": (0, 1, 0),
    "tilt_down": (0, -1, 0),
    "zoom_in": (0, 0, 1),
    "zoom_out": (0, 0, -1),
}
"""The steps of a PTZ channel (``Ptz.step``): the sign of its pan, tilt and zoom."""


@dataclass(frozen=True, slots=True)
class Recording:
    """A recorded file of a track (``/ISAPI/ContentMgmt/search``)."""

    track: str
    """The track: the channel and its stream, as ISAPI numbers it (``101``)."""
    start: datetime
    """When it starts, in UTC."""
    end: datetime
    """When it ends, in UTC."""
    uri: str
    """Its RTSP playback address, which names the file to download."""
    kind: str | None = None
    """Why it was recorded, as the device says it, in lower case: ``timing``, ``vmd``…"""
    size: int | None = None
    """Its size in bytes, when the device says it."""
    name: str | None = None
    """The recording name the device returned, when present."""
    locked: bool = False
    """Whether the device protects this recording from deletion."""


@dataclass(frozen=True, slots=True)
class ImageSetting:
    """A setting of a camera's picture, as its capabilities describe it."""

    section: str
    """The part of the picture it belongs to: ``Color``, ``WDR``, ``IrcutFilter``…"""
    name: str
    """Its element in the section: ``brightnessLevel``, ``mode``, ``GeneralMode/generalLevel``."""
    value: str | None
    """Its value now, as the device writes it."""
    minimum: int | None = None
    """The lowest level it takes; None when it is a choice."""
    maximum: int | None = None
    """The highest level it takes; None when it is a choice."""
    options: tuple[str, ...] = ()
    """The values it takes, when it is a choice."""
    step: int = 1
    """How far apart the levels it takes are, from ``minimum``."""

    def __str__(self) -> str:
        """Show where it is: "Color/brightnessLevel"."""
        return f"{self.section}/{self.name}"


@dataclass(frozen=True, slots=True)
class TextOverlay:
    """A text a camera writes over its picture and its snapshots (``TextOverlay``).

    A channel holds a few, each with an id: their text and whether each shows can be changed.
    """

    id: str
    """Its id on the channel (``1``, ``2``…): what a change names."""
    enabled: bool
    """Whether it shows."""
    text: str
    """What it writes; empty when it has no text."""
    position: tuple[int, int] | None = None
    """Where it is written, x and y, in the normalized size of the picture the overlays share
    (their ``normalizedScreenSize``, such as 704 by 480); None when the device does not say."""


@dataclass(frozen=True, slots=True)
class Preset:
    """A position a PTZ camera goes to."""

    id: int
    """The preset's number, from 1: what the camera is told to go to."""
    name: str | None
    """Its name as set on the camera; None when it has none."""


@dataclass(frozen=True, slots=True)
class PtzCapability:
    """Continuous movement and stored presets a PTZ channel offers."""

    pan_tilt: bool = False
    """Whether the channel pans and tilts continuously."""
    zoom: bool = False
    """Whether the channel zooms continuously."""
    presets: tuple[Preset, ...] = ()
    """The enabled positions stored on the channel."""

    @property
    def directions(self) -> list[str]:
        """Return the directions supported by this PTZ capability."""
        return [
            direction
            for direction, (pan, tilt, zoom) in PTZ_DIRECTIONS.items()
            if (self.pan_tilt and (pan or tilt)) or (self.zoom and zoom)
        ]
