"""Number plates: the lists a camera keeps, what it read, how it reads, and its barrier gate.

A plate is personal data: every field that holds one is left out of the ``repr`` of its model,
so a model written to a log shows none.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime  # the dataclasses read their annotations

from aiohikvision.models._coded import CodedEnum, coded


@coded(ALLOW=1, BLOCK=2, OTHER=3)
class PlateList(CodedEnum):
    """The list of the camera a plate is on."""

    ALLOW = "allow"
    """The allow list (``whiteList`` on older firmware)."""
    BLOCK = "block"
    """The block list (``blackList`` on older firmware)."""
    OTHER = "other"
    """Neither: a plate on no list (a visitor), or a list this library does not know."""


@coded(FORWARD=1, REVERSE=2, OTHER=3)
class TravelDirection(CodedEnum):
    """Which way a vehicle went, seen from the camera's lane."""

    FORWARD = "forward"
    REVERSE = "reverse"
    OTHER = "other"
    """A direction this library does not know."""


@coded(
    VEHICLE=1,
    SMALL_CAR=2,
    MINI_CAR=3,
    SUV_MPV=4,
    VAN=5,
    PICKUP=6,
    BUGGY=7,
    TRUCK=8,
    MEDIUM_BUS=9,
    LARGE_BUS=10,
    TWO_WHEELER=11,
    THREE_WHEELER=12,
    PEDESTRIAN=13,
    MOTOR_VEHICLE=14,
    NON_MOTOR_VEHICLE=15,
    SMALL_VEHICLE=16,
    LARGE_VEHICLE=17,
    OTHER=18,
)
class VehicleType(CodedEnum):
    """The kind of vehicle a camera saw."""

    VEHICLE = "vehicle"
    SMALL_CAR = "small_car"
    MINI_CAR = "mini_car"
    SUV_MPV = "suv_mpv"
    VAN = "van"
    PICKUP = "pickup"
    BUGGY = "buggy"
    TRUCK = "truck"
    MEDIUM_BUS = "medium_bus"
    LARGE_BUS = "large_bus"
    TWO_WHEELER = "two_wheeler"
    THREE_WHEELER = "three_wheeler"
    PEDESTRIAN = "pedestrian"
    MOTOR_VEHICLE = "motor_vehicle"
    NON_MOTOR_VEHICLE = "non_motor_vehicle"
    SMALL_VEHICLE = "small_vehicle"
    """A small vehicle, from a camera that only tells the size."""
    LARGE_VEHICLE = "large_vehicle"
    """A large vehicle, from a camera that only tells the size."""
    OTHER = "other"
    """Another vehicle, or one this library does not know."""


@coded(
    WHITE=1,
    SILVER=2,
    GRAY=3,
    BLACK=4,
    RED=5,
    DARK_BLUE=6,
    BLUE=7,
    YELLOW=8,
    GREEN=9,
    BROWN=10,
    PINK=11,
    PURPLE=12,
    DARK_GRAY=13,
    CYAN=14,
    ORANGE=15,
    NEW_ENERGY_GREEN=16,
    NEW_ENERGY_YELLOW_GREEN=17,
    OTHER=18,
)
class PaintColor(CodedEnum):
    """The colour of a vehicle or of its plate."""

    WHITE = "white"
    SILVER = "silver"
    GRAY = "gray"
    BLACK = "black"
    RED = "red"
    DARK_BLUE = "dark_blue"
    BLUE = "blue"
    YELLOW = "yellow"
    GREEN = "green"
    BROWN = "brown"
    PINK = "pink"
    PURPLE = "purple"
    DARK_GRAY = "dark_gray"
    CYAN = "cyan"
    ORANGE = "orange"
    NEW_ENERGY_GREEN = "new_energy_green"
    """The green of the plates of electric vehicles in China."""
    NEW_ENERGY_YELLOW_GREEN = "new_energy_yellow_green"
    """The yellow and green of the plates of large electric vehicles in China."""
    OTHER = "other"
    """Another colour, or one this library does not know."""


@coded(
    EUROPE=1,
    CIS=2,
    EUROPE_AND_CIS=3,
    MIDDLE_EAST=4,
    ASIA_PACIFIC=5,
    AFRICA_AND_AMERICA=6,
    ALL=7,
    OTHER=8,
)
class PlateRegion(CodedEnum):
    """The part of the world whose plates a camera reads."""

    EUROPE = "europe"
    CIS = "cis"
    """Russia and its neighbours."""
    EUROPE_AND_CIS = "europe_and_cis"
    MIDDLE_EAST = "middle_east"
    ASIA_PACIFIC = "asia_pacific"
    AFRICA_AND_AMERICA = "africa_and_america"
    ALL = "all"
    OTHER = "other"
    """A region this library does not know: read, never written."""


@coded(OPEN=1, CLOSE=2, STOP=3, LOCK=4, UNLOCK=5)
class GateCommand(CodedEnum):
    """What a barrier gate is told to do; each moves, or holds, a real barrier."""

    OPEN = "open"
    """Raise the barrier."""
    CLOSE = "close"
    """Lower the barrier, on whatever is under it when the gate has no sensor of its own."""
    STOP = "stop"
    """Stop the barrier where it is; only the gate of a camera takes it."""
    LOCK = "lock"
    """Lock the barrier. The position it is locked in is the gate's own: try it at the gate."""
    UNLOCK = "unlock"
    """End a lock; only the gate of a parking terminal takes it."""


@dataclass(frozen=True, slots=True)
class ListedPlate:
    """A plate on a list of the camera."""

    id: str | None
    """Its id on the camera."""
    plate: str | None = field(repr=False)
    """The plate."""
    list: PlateList | None
    """The list it is on; None when the camera does not say."""
    created: datetime | None = None
    """The time the camera gives the entry; UTC when it writes no offset."""
    direction: TravelDirection | None = None
    """The direction of the entry, when it has one."""
    lane: int | None = None
    """The lane of the entry, when it has one."""


@dataclass(frozen=True, slots=True)
class PlateRecognition:
    """How a channel reads plates."""

    enabled: bool | None
    """Whether it reads them; None when the camera does not say."""
    region: PlateRegion | None = None
    """The part of the world whose plates it reads; None when the camera has no such setting."""
    regions: tuple[PlateRegion, ...] = ()
    """The regions it can be set to; empty when it does not say."""
    country: int | None = None
    """The number the camera gives the country it reads, 0 for none in particular."""
    countries: tuple[int, ...] = ()
    """The numbers it can be set to; empty when it does not say."""
    state: str | None = None
    """The state or province, as the camera writes it."""


@dataclass(frozen=True, slots=True)
class PlatePicture:
    """A picture an alert refers to."""

    name: str | None
    """Its file name, the one the picture's part of the stream carries."""
    kind: str | None
    """What it shows, as the camera names it: ``licensePlatePicture``, ``detectionPicture``…"""
    url: str | None = field(default=None, repr=False)
    """Where to fetch it; None when it follows the alert in the stream."""


@dataclass(frozen=True, slots=True)
class PlateAlert:
    """A vehicle a camera saw, and the plate it read."""

    plate: str | None = field(repr=False)
    """The plate; None when the camera saw a vehicle and could not read its plate."""
    original_plate: str | None = field(default=None, repr=False)
    """The plate in its own script, when the camera also writes it in Latin letters."""
    channel: str | None = None
    """The channel that saw it."""
    time: datetime | None = None
    """When, on the device's clock; UTC when it writes no offset."""
    confidence: int | None = None
    """How sure the camera is of the plate, from 0 to 100."""
    direction: TravelDirection | None = None
    """Which way the vehicle went; None when the camera cannot tell."""
    lane: int | None = None
    """The lane it was in."""
    list: PlateList | None = None
    """The list the plate is on; None when the camera does not say."""
    list_name: str | None = None
    """The name of that list, as the camera writes it."""
    country: str | None = None
    """The country of the plate, as the camera writes it (``DE``)."""
    country_number: int | None = None
    """The number the camera gives that country (see ``PlateRecognition.country``)."""
    area: str | None = None
    """The state or province of the plate, as the camera writes it."""
    plate_type: str | None = None
    """The kind of plate, as the camera names it (``embassy``, ``newEnergy``…)."""
    plate_color: PaintColor | None = None
    """The colour of the plate; None when the camera cannot tell."""
    vehicle_type: VehicleType | None = None
    """The kind of vehicle; None when the camera cannot tell."""
    vehicle_color: PaintColor | None = None
    """The colour of the vehicle; None when the camera cannot tell."""
    speed: int | None = None
    """Its speed, in km/h."""
    gate: str | None = None
    """The entrance or exit it was at, when the camera watches one."""
    parking_space: str | None = None
    """The parking space it is given, when the camera watches a car park."""
    past: bool = False
    """Whether the camera sends again what it saw earlier (it was out of reach then)."""
    id: str | None = None
    """What the camera calls this capture: the same for every message about it."""
    pictures: tuple[PlatePicture, ...] = ()
    """The pictures that go with it."""


@dataclass(frozen=True, slots=True)
class PlateCapture:
    """What a camera read when asked to look now."""

    alert: PlateAlert
    """The vehicle and its plate."""
    pictures: dict[str, bytes] = field(default_factory=dict, repr=False)
    """The pictures, by the file name the alert refers to."""


@dataclass(frozen=True, slots=True)
class GateRules:
    """What a camera does with its barrier gate on its own."""

    gate: int | None
    """The gate, from 1."""
    enabled: bool | None
    """Whether these rules are in use."""
    by_camera: bool | None
    """Whether the camera decides; False when it leaves the gate to a platform."""
    opens_for: tuple[PlateList, ...] = ()
    """The lists whose plates open the gate; ``OTHER`` stands for the plates on no list."""
    waits_for_follower: bool | None = None
    """Whether the gate stays open for a vehicle right behind another."""
