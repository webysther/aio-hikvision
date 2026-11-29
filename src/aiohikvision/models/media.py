"""What a camera recorded, how its picture is set, and where its PTZ goes."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime  # the dataclasses read their annotations


@dataclass(frozen=True, slots=True)
class Recording:
    """A recorded file of a track (``/ISAPI/ContentMgmt/search``)."""

    track: str
    """The track: the channel and its stream, as ISAPI numbers it (``101``)."""
    start: datetime
    end: datetime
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
    minimum: int | None = None
    maximum: int | None = None
    options: tuple[str, ...] = ()
    """The values it takes, when it is a choice."""

    def __str__(self) -> str:
        """Show where it is: "Color/brightnessLevel"."""
        return f"{self.section}/{self.name}"


@dataclass(frozen=True, slots=True)
class Preset:
    """A position a PTZ camera goes to."""

    id: int
    name: str | None


@dataclass(frozen=True, slots=True)
class PtzCapability:
    """Continuous movement and stored presets a PTZ channel offers."""

    pan_tilt: bool = False
    zoom: bool = False
    presets: tuple[Preset, ...] = ()

    @property
    def directions(self) -> list[str]:
        """Return the directions supported by this PTZ capability."""
        directions: list[str] = []
        if self.pan_tilt:
            directions.extend(("pan_left", "pan_right", "tilt_up", "tilt_down"))
        if self.zoom:
            directions.extend(("zoom_in", "zoom_out"))
        return directions
