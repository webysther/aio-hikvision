"""An account of Hikvision's cloud: where it lives, and the devices it has."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime

from aiohikvision.models._coded import CodedEnum, coded
from aiohikvision.models.calls import CallStatus


@coded(SINGAPORE=1, EUROPE=2, SOUTH_AMERICA=3, NORTH_AMERICA=4, RUSSIA=5)
class CloudRegion(CodedEnum):
    """Where an account of Hik-Connect for Teams was made: its keys work there only."""

    SINGAPORE = "singapore"
    """Singapore and India."""
    EUROPE = "europe"
    SOUTH_AMERICA = "south_america"
    NORTH_AMERICA = "north_america"
    RUSSIA = "russia"


@dataclass(frozen=True, slots=True)
class CloudDevice:
    """A device of an account, as the cloud lists it."""

    id: str
    """What the cloud calls it."""
    serial: str | None = field(default=None, repr=False)
    """Its short serial number, the nine characters on its label: ISAPI gives a longer one that ends so."""
    name: str | None = field(default=None, repr=False)
    """The name it was given in the account."""
    category: str | None = None
    """What it is, as the cloud writes it (``encodingDevice`` for cameras and recorders,
    ``videoIntercomDevice``, ``accessControllerDevice``, ``alarmDevice``…)."""
    model: str | None = None
    """Its model."""
    version: str | None = None
    """Its firmware, as the cloud writes it."""
    online: bool | None = None
    """Whether the cloud reaches it; None when it does not say."""

    def is_called(self, wanted: str) -> bool:
        """Return whether a text names the device: its id, or its serial number, short or long."""
        return wanted == self.id or bool(self.serial and wanted.upper().endswith(self.serial.upper()))


@coded(FULL_DUPLEX=1, PUSH_TO_TALK=3)
class CloudTalkMode(CodedEnum):
    """How a device talks through the cloud."""

    FULL_DUPLEX = "full_duplex"
    """Both sides at once."""
    PUSH_TO_TALK = "push_to_talk"
    """One side at a time."""


@dataclass(frozen=True, slots=True)
class HikConnectDevice(CloudDevice):
    """A device of an account of the Hik-Connect app: the cloud of the app says more about it.

    What tells where it is (its addresses, its Wi-Fi) is None while it is offline: the cloud keeps
    what it last knew.
    """

    local_address: str | None = field(default=None, repr=False)
    """Its address in its own network."""
    public_address: str | None = field(default=None, repr=False)
    """The address its network reaches the Internet with."""
    wifi_signal: int | None = None
    """The strength of its Wi-Fi, in percent; None on a cable."""
    update_available: bool | None = None
    """Whether the cloud has a newer firmware for it."""
    encrypted: bool | None = None
    """Whether its pictures are encrypted ("Image and Video Encryption"): its verification code reads them."""
    talk: CloudTalkMode | None = None
    """How it talks through the cloud; None when it does not."""
    locks: Mapping[int, int] = field(default_factory=dict)
    """How many locks each of its channels has."""
    relays: int = 0
    """How many relays it has, for an indoor station."""
    answers_isapi: bool = False
    """Whether the app opens its doors and follows its calls by ISAPI, instead of requests of the cloud's."""
    intercom: bool = False
    """Whether it is a door or an indoor station."""


@dataclass(frozen=True, slots=True)
class CloudCamera:
    """A camera of a device, as the cloud of the app lists it."""

    id: str
    """What the cloud calls it: the alarm areas name their cameras so."""
    channel: int
    """Its channel on the device."""
    name: str | None = field(default=None, repr=False)
    """The name it was given."""
    online: bool | None = None
    """Whether the device gets its picture."""
    shown: bool | None = None
    """Whether the app shows it."""


@dataclass(frozen=True, slots=True)
class CloudCaller:
    """Who rings, by the numbering of the building; None for what the device does not say."""

    building: int | None = None
    floor: int | None = None
    zone: int | None = None
    unit: int | None = None
    number: int | None = None
    """The number of the station that rings."""
    kind: int | None = None
    """What the station is, by the cloud's number for it."""
    locks: int | None = None
    """How many locks it has."""


@coded(DISARMED=0, ARMED=1, ARMED_SILENTLY=2)
class AreaMode(CodedEnum):
    """Whether an alarm area of the app is armed."""

    DISARMED = "disarmed"
    ARMED = "armed"
    ARMED_SILENTLY = "armed_silently"
    """Armed, without a sound."""


@dataclass(frozen=True, slots=True)
class CloudArea:
    """An alarm area of a recorder: cameras armed together from the app."""

    id: int
    """What the cloud calls it. It changes when its cameras or its name do."""
    name: str | None = None
    mode: AreaMode | None = None
    """None for an area just made, or a mode this library does not know."""
    kind: int | None = None
    """Its type, by the cloud's number for it."""
    created: datetime | None = None
    modified: datetime | None = None


@coded(CALL=1, ALARM=2, OFFLINE=3, STATUS=4, OTHER=5)
class CloudMessageKind(CodedEnum):
    """What a message of the cloud is about."""

    CALL = "call"
    """A door station rings, or its call moved on (``call``)."""
    ALARM = "alarm"
    """Something a device watches for happened (``alarm``)."""
    OFFLINE = "offline"
    """The cloud lost a device."""
    STATUS = "status"
    """The state of an alarm panel or of a module of an indoor station changed (``topic``)."""
    OTHER = "other"
    """Anything else: ``content`` has it as it came."""


@dataclass(frozen=True, slots=True)
class CloudMessage:
    """Something that happened on a device of the account."""

    kind: CloudMessageKind
    serial: str | None = field(default=None, repr=False)
    """The short serial number of the device."""
    channel: int | None = None
    call: CallStatus | None = None
    """Where the call stands."""
    alarm: int | None = None
    """What happened, by the app's number for it: 10002 is motion, 13371 a lock opened."""
    text: str | None = field(default=None, repr=False)
    """What the app shows, in the language of the account."""
    topic: str | None = None
    """What a status message is about, as the device writes it (``x-type``)."""
    content: Mapping[str, object] = field(default_factory=dict, repr=False)
    """The message as it came. It can name people and hold links to pictures."""
