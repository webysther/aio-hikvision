"""What a PTZ channel does beyond moving: where it looks, its patrols, its wiper and light."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta  # the dataclasses read their annotations

from aiohikvision.models._coded import CodedEnum, coded


@coded(RUNNING=1, PAUSED=2, STOPPED=3, OTHER=4)
class PatrolState(CodedEnum):
    """What a patrol does now."""

    RUNNING = "running"
    PAUSED = "paused"
    STOPPED = "stopped"
    OTHER = "other"
    """A state this library does not know, or none given."""


@coded(LIGHT=1, WIPER=2, FAN=3, HEATER=4, OTHER=5)
class AuxiliaryKind(CodedEnum):
    """What an auxiliary of a PTZ channel is."""

    LIGHT = "light"
    WIPER = "wiper"
    FAN = "fan"
    HEATER = "heater"
    OTHER = "other"
    """A kind this library does not know, or none given."""


@dataclass(frozen=True, slots=True)
class PtzPosition:
    """Where a PTZ channel looks; None for an axis the device does not tell."""

    pan: float | None = None
    """Degrees around, from 0 to 360, in tenths."""
    tilt: float | None = None
    """Degrees up or down, from -90 to 270, in tenths: what level is, and which way is up,
    depend on the model."""
    zoom: float | None = None
    """The zoom, from 0 to 100, in tenths."""


@dataclass(frozen=True, slots=True)
class PatrolStop:
    """A stop of a patrol: a preset, and how the camera gets there and stays."""

    preset: int
    """The number of the preset."""
    speed: int | None = None
    """How fast the camera turns to it, on the device's own scale."""
    stay: timedelta | None = None
    """How long it stays there."""


@dataclass(frozen=True, slots=True)
class Patrol:
    """A round of presets a PTZ channel goes through once started."""

    id: int
    """Its number: what its commands name."""
    name: str | None = None
    """Its name as set on the device; None when it has none."""
    enabled: bool = True
    """Whether it is set to be used; True when the device does not say."""
    stops: tuple[PatrolStop, ...] = ()
    """Its presets, in order; empty for a patrol nobody filled."""


@dataclass(frozen=True, slots=True)
class Auxiliary:
    """Something of a PTZ channel that is switched on and off: a wiper, a light."""

    id: str
    """Its id on the channel: what a switch names."""
    kind: AuxiliaryKind
    """What it is."""
    on: bool | None = None
    """Whether it is on; None when the device does not say."""


@dataclass(frozen=True, slots=True)
class PtzFeatures:
    """What a PTZ channel says it can do, besides moving.

    A device may leave any of it out, a recorder nearly all of it: a False is a feature the
    capabilities do not show, which the device may still have.
    """

    controllable: bool | None = None
    """Whether its control is switched on; None when the device does not say."""
    absolute: bool = False
    """It turns to an absolute position (``move_to``)."""
    momentary: bool = False
    """It moves for a time it counts itself (``momentary``)."""
    position_3d: bool = False
    """It centres and zooms on a rectangle of the picture (``position_3d``)."""
    tells_position: bool | None = None
    """It tells where it looks (``position``); None when the device does not say."""
    lockable: bool = False
    """Its control can be locked for a while (``lock``)."""
    auto_tracking: bool = False
    """It can follow what moves (``auto_tracking``)."""
    max_presets: int | None = None
    """How many presets it holds."""
    max_patrols: int | None = None
    """How many patrols it holds."""
    preset_name_length: int | None = None
    """The longest name a preset takes."""
