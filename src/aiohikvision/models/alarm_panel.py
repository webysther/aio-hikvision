"""The state of an alarm panel (an AX PRO, a security control panel): its partitions, zones and peripherals.

Read from ``/ISAPI/SecurityCP/status/``. Every field the panel may leave out is None when it
does; a status spelled in a way this library does not know is ``OTHER``.
"""

from __future__ import annotations

from dataclasses import dataclass

from aiohikvision.models._coded import CodedEnum, coded


@coded(DISARMED=1, STAY=2, AWAY=3, ARMING=4, OTHER=5)
class Arming(CodedEnum):
    """Whether a partition is armed, and how."""

    DISARMED = "disarmed"
    """Not armed (``disarm``)."""
    STAY = "stay"
    """Armed with people inside: the perimeter only (``stay``)."""
    AWAY = "away"
    """Armed with nobody inside: every zone (``away``)."""
    ARMING = "arming"
    """Being armed: the exit delay runs (``arming``)."""
    OTHER = "other"
    """A state this library does not know."""


@coded(NOT_LINKED=1, ONLINE=2, OFFLINE=3, ON=4, OFF=5, TRIGGERED=6, FAULT=7, HEARTBEAT_LOST=8, OTHER=9)
class Presence(CodedEnum):
    """Whether a zone or a peripheral answers the panel, and, for some, what it does."""

    NOT_LINKED = "not_linked"
    """Nothing is enrolled in this slot (``notRelated``)."""
    ONLINE = "online"
    """Enrolled and answering."""
    OFFLINE = "offline"
    """Enrolled and silent."""
    ON = "on"
    """A siren sounding, a relay closed."""
    OFF = "off"
    """A siren silent, a relay open."""
    TRIGGERED = "triggered"
    """A zone's detector triggered (``trigger``)."""
    FAULT = "fault"
    """A zone's detector broken (``breakDown``)."""
    HEARTBEAT_LOST = "heartbeat_lost"
    """A wireless device that stopped reporting in time (``heartbeatAbnormal``)."""
    OTHER = "other"
    """A state this library does not know."""


@coded(
    SIREN=1,
    KEYPAD=2,
    REPEATER=3,
    OUTPUT=4,
    OUTPUT_MODULE=5,
    CARD_READER=6,
    EXTENSION_MODULE=7,
    REMOTE=8,
    TRANSMITTER=10,
)
class PeripheralKind(CodedEnum):
    """What a peripheral of an alarm panel is.

    Each has the name and code of its :class:`~aiohikvision.models.alarm_panel_config.PanelDeviceKind`,
    the kind in the panel's configuration, but the transmitter, which the configuration does not
    list: its code skips that of a card (9), a kind of the configuration only.
    """

    SIREN = "siren"
    KEYPAD = "keypad"
    REPEATER = "repeater"
    """A wireless repeater, which extends the panel's range."""
    OUTPUT = "output"
    """A relay output."""
    OUTPUT_MODULE = "output_module"
    """A wireless module that holds relay outputs."""
    CARD_READER = "card_reader"
    """A tag reader, to arm and disarm with a tag."""
    EXTENSION_MODULE = "extension_module"
    """A wired module that adds zones, outputs or a wireless receiver."""
    REMOTE = "remote"
    """A key fob, to arm and disarm from its keys; it says its charge, not whether it answers."""
    TRANSMITTER = "transmitter"
    """A wireless transmitter, which brings a wired detector to the panel by radio."""


@coded(CONNECTED=1, DISCONNECTED=2, ADDRESS_CONFLICT=3, OTHER=4)
class Connection(CodedEnum):
    """Whether one of a panel's links (wired, Wi-Fi, mobile, cloud) is up."""

    CONNECTED = "connected"
    """Up (``normal``)."""
    DISCONNECTED = "disconnected"
    """Down (``break``)."""
    ADDRESS_CONFLICT = "address_conflict"
    """The wired network's address used by another device (``ipConflict``)."""
    OTHER = "other"
    """A state this library does not know."""


@dataclass(frozen=True, slots=True)
class Partition:
    """A partition (an area, a subsystem): zones armed and disarmed together."""

    id: int
    """Its number, from 1."""
    name: str | None
    """Its name; None when the panel gives none."""
    arming: Arming | None
    """Whether it is armed, and how."""
    alarm: bool | None
    """Whether it is in alarm."""
    enabled: bool | None
    """Whether it is in use."""


@dataclass(frozen=True, slots=True)
class Battery:
    """The charge of a wireless device's battery."""

    low: bool | None
    """Whether the panel says it is low (``lowPower``)."""
    percent: int | None
    """What is left, 0 to 100."""


@dataclass(frozen=True, slots=True)
class Zone:
    """A zone: the input of one detector (a door contact, a motion sensor, a smoke detector…)."""

    id: int
    """Its number on the panel (from 0 or 1, as the panel counts)."""
    name: str | None
    presence: Presence | None
    """Whether its detector answers, is triggered or broken."""
    armed: bool | None
    """Whether its partition watches it now."""
    alarm: bool | None
    """Whether it is in alarm."""
    tampered: bool | None
    """Whether its detector was opened or taken off."""
    bypassed: bool | None
    """Whether it is left out of arming for now."""
    shielded: bool | None
    """Whether it is switched off."""
    battery: Battery | None
    """Its detector's battery; None for a wired one."""
    signal: int | None
    """Its detector's radio signal, 0 to 255."""
    temperature: int | None
    """What its detector measures, in °C."""
    detector: str | None
    """Its detector's type, as the panel spells it (``magneticContact``, ``passiveInfraredDetector``…)."""
    model: str | None
    """Its detector's model."""
    zone_type: str | None
    """How it alarms, as the panel spells it (``Instant``, ``Delay``, ``24hNoSound``, ``Fire``…)."""
    open: bool | None = None
    """Whether its door or window contact is open; None for a detector without one."""
    shock: bool | None = None
    """Whether its contact's shock sensor feels a blow (a ``magnetShockDetector``)."""
    tilt: bool | None = None
    """Whether its contact's tilt sensor finds it tilted (a ``magnetShockDetector``)."""
    humidity: int | None = None
    """The relative humidity its detector measures, in %."""
    partition: int | None = None
    """The partition it belongs to (``subSystemNo``)."""
    masked: bool | None = None
    """Whether its detector finds itself covered (``isMasking``)."""
    water_alarm: bool | None = None
    """Whether its water leak detector finds water."""
    wireless: bool | None = None
    """Whether its detector talks to the panel by radio; None when the panel does not say."""
    via_repeater: bool | None = None
    """Whether its detector reaches the panel through a repeater."""


@dataclass(frozen=True, slots=True)
class Peripheral:
    """A device enrolled in a panel other than a detector: a siren, a keypad, a repeater."""

    kind: PeripheralKind
    id: int
    """Its number among the peripherals of its kind."""
    name: str | None
    presence: Presence | None
    tampered: bool | None
    """Whether it was opened or taken off."""
    wireless: bool | None
    """Whether it talks to the panel by radio; None when the panel does not say."""
    battery: Battery | None
    """Its battery; None for one on mains power."""
    signal: int | None
    """Its radio signal, 0 to 255."""
    serial: str | None
    """Its serial number, as the panel lists it."""
    model: str | None


@dataclass(frozen=True, slots=True)
class PanelBattery:
    """A backup battery of the panel itself."""

    id: int
    missing: bool | None
    """Whether the battery is gone (``miss``)."""
    percent: int | None
    """Its charge, 0 to 100."""
    voltage: int | None
    """Its voltage, in volts."""


@dataclass(frozen=True, slots=True)
class Links:
    """How the panel reaches the outside: its networks, and the cloud."""

    wired: Connection | None = None
    wifi: Connection | None = None
    wifi_signal: int | None = None
    """The Wi-Fi's strength, 0 to 4."""
    mobile: Connection | None = None
    """The mobile network (GPRS, 3G, 4G)."""
    mobile_signal: int | None = None
    """The mobile network's strength, 0 to 4."""
    cloud: Connection | None = None
    """Hik-Connect."""


@dataclass(frozen=True, slots=True)
class PanelStatus:
    """The whole state of an alarm panel, as one read of ``/ISAPI/SecurityCP/status/host`` gives it."""

    partitions: tuple[Partition, ...] = ()
    zones: tuple[Zone, ...] = ()
    peripherals: tuple[Peripheral, ...] = ()
    batteries: tuple[PanelBattery, ...] = ()
    links: Links | None = None
    """None when the panel does not say."""
    mains: bool | None = None
    """Whether it has mains power."""
    tampered: bool | None = None
    """Whether the panel itself was opened or taken off."""
    temperature: float | None = None
    """The panel's temperature, in °C."""

    def peripherals_of(self, kind: PeripheralKind) -> tuple[Peripheral, ...]:
        """Return the peripherals of one kind."""
        return tuple(peripheral for peripheral in self.peripherals if peripheral.kind is kind)
