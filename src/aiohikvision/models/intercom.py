"""What a door station knows about the building it serves: its number, its buttons, its phone book."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from aiohikvision.models._coded import CodedEnum, coded
from aiohikvision.models.plans import ButtonPlanMode


@dataclass(frozen=True, slots=True)
class FieldLimits:
    """What a device takes in a field, from its capabilities; None or empty for what it does not say."""

    minimum: int | None = None
    """The lowest number, or the shortest text."""
    maximum: int | None = None
    """The highest number, or the longest text."""
    options: tuple[str, ...] = ()
    """The values it may take, as the device writes them."""


@coded(
    DOOR_STATION=1,
    OUTER_DOOR_STATION=2,
    VILLA_DOOR_STATION=3,
    DOORPHONE=4,
    DOORBELL=5,
    INDOOR_STATION=6,
    MASTER_STATION=7,
    ACCESS_TERMINAL=8,
)
class StationKind(CodedEnum):
    """What a station of a building's intercom is. The text is the device's own spelling."""

    DOOR_STATION = "outdoor"
    """The door station of a unit."""
    OUTER_DOOR_STATION = "fence"
    """The one at the gate, before the buildings."""
    VILLA_DOOR_STATION = "villa"
    DOORPHONE = "confirm"
    """The one at the door of an apartment."""
    DOORBELL = "doorbell"
    INDOOR_STATION = "indoor"
    MASTER_STATION = "manage"
    """The one of the concierge."""
    ACCESS_TERMINAL = "acs"


@dataclass(frozen=True, slots=True)
class StationNumber:
    """Where a station sits in the numbering of a building's intercom; None where it does not say."""

    kind: StationKind | None = None
    """What it is; None also for a kind this library does not know."""
    community: str | None = None
    """The number of its community."""
    period: int | None = None
    """The phase of the community it belongs to (``periodNumber``)."""
    building: int | None = None
    """Its building."""
    unit: int | None = None
    """Its unit within the building."""
    floor: int | None = None
    """Its floor; below ground is negative, and 0 does not exist."""
    room: int | None = None
    """Its room, for a station that has one."""
    index: int | None = None
    """0 for the main station of its place, else the number of a sub station (``deviceIndex``)."""


@coded(MAIN_DOOR_STATION=1, INDOOR_STATION=2, MASTER_STATION=3, SIP_SERVER=4, CENTER=5)
class LinkedStation(CodedEnum):
    """Another device of the intercom a station is linked to by its address."""

    MAIN_DOOR_STATION = "main_door_station"
    """The main door station, for a sub one."""
    INDOOR_STATION = "indoor_station"
    MASTER_STATION = "master_station"
    """The one of the concierge."""
    SIP_SERVER = "sip_server"
    """The server of Hikvision's own intercom protocol: not the one of a VoIP line."""
    CENTER = "center"
    """The platform of the management center."""


@dataclass(frozen=True, slots=True)
class StationLinks:
    """The addresses of the devices a station is linked to."""

    addresses: Mapping[LinkedStation, str] = field(default_factory=dict, repr=False)
    """The address of each device it is linked to; one it is not linked to is left out."""
    offered: tuple[LinkedStation, ...] = ()
    """The links it has room for, set or not."""
    center_port: int | None = None
    """The port of the management center; None when it is not set."""


@dataclass(frozen=True, slots=True)
class PrivateSip:
    """How a station registers with the others of Hikvision's own intercom, which speaks a private SIP."""

    number: str | None = None
    """The number it registers as, which it makes from its place in the building."""
    port: int | None = None
    """The port it listens on."""
    addresses: Mapping[LinkedStation, str] = field(default_factory=dict, repr=False)
    """The address of each device it registers with; one not set is left out."""
    offered: tuple[LinkedStation, ...] = ()
    """The devices it has room for, set or not."""
    has_password: bool | None = None
    """Whether its registration password is set: never what it is; None when it does not say."""


@coded(PRIVATE=1, SIP=2)
class IntercomProtocol(CodedEnum):
    """What a station speaks to the others. The text is the device's own spelling."""

    PRIVATE = "Private"
    """Hikvision's own protocol."""
    SIP = "StandardSIP"


@coded(DEFAULT=1, TEAM=2, PERSONAL=3)
class CloudCalls(CodedEnum):
    """Which Hik-Connect service a station calls the phones through."""

    DEFAULT = "default"
    TEAM = "team"
    """Hik-Connect for Teams."""
    PERSONAL = "personal"
    """Hik-Connect, the one of homes."""


@coded(OWN=1, ADDED=2)
class CallCamera(CodedEnum):
    """Whose picture a station shows in a call. The text is the device's own spelling."""

    OWN = "local"
    """Its own camera's."""
    ADDED = "added"
    """The one of a camera added to it."""


@dataclass(frozen=True, slots=True)
class Voice:
    """Whether a station listens and speaks; None where it does not say."""

    recognition: bool | None = None
    """Whether a visitor may say whom to call."""
    announcements: bool | None = None
    """Whether it says aloud what it does."""


@dataclass(frozen=True, slots=True)
class CallButton:
    """A call button, of the door station itself or of its touch screen; None where it does not say."""

    id: int
    """Its id: 1 for the first button of a door station, 21 to 30 for those of a DS-KD8003's screen."""
    mode: ButtonPlanMode | None = None
    """What it does outside its plan: it calls its number, or the management center."""
    number: int | None = None
    """The room it calls; None when none is set."""
    label: str | None = field(default=None, repr=False)
    """The text the touch screen shows on it."""
    calls_center: bool | None = None
    """Whether it calls the management center too."""
    template: int | None = None
    """The template of its plan, 0 for none."""
    sub_module: int | None = None
    """The sub module it is on; None for a button of the door station itself."""


@dataclass(frozen=True, slots=True)
class Nametag:
    """What a button of a nametag module calls."""

    button: int
    """The number of the button, from 1."""
    room: int | None = None
    """The room it calls; None when none is set."""


@dataclass(frozen=True, slots=True)
class PhoneEntry:
    """The phones (SIP numbers) a station calls for a room."""

    id: str
    """Its id on the device, which :meth:`PhoneBook.change` and :meth:`PhoneBook.remove` take."""
    room: str
    """The number of the room."""
    numbers: tuple[str, ...] = field(default=(), repr=False)
    """The numbers it calls for the room, in order."""
    period: int | None = None
    """The phase of the community; None when the device does not say."""
    building: int | None = None
    """The building; None when the device does not say."""
    unit: int | None = None
    """The unit; None when the device does not say."""


@dataclass(frozen=True, slots=True)
class LiftControl:
    """How a door station reaches the controller of a lift; None where it does not say."""

    enabled: bool | None = None
    """Whether it controls the lift."""
    model: str | None = None
    """The controller: ``DS-K2210``."""
    address: str | None = field(default=None, repr=False)
    """The address of the controller; None when none is set."""
    port: int | None = None
    """Its port; None when none is set."""
    basements: int | None = None
    """How many floors are below ground."""
