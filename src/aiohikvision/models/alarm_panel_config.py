"""How an alarm panel (an AX PRO, a security control panel) is configured.

Read from ``/ISAPI/SecurityCP/Configuration/``; its state now is in
:mod:`aiohikvision.models.alarm_panel`. Every field the panel may leave out is None when it
does. No code, password or card number is kept: a user, a card and a remote control are known by
their name and by what they may do.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time

from aiohikvision.models._coded import CodedEnum, coded
from aiohikvision.models.logs import LogCategory


@coded(
    SIREN=1,
    KEYPAD=2,
    REPEATER=3,
    OUTPUT=4,
    OUTPUT_MODULE=5,
    CARD_READER=6,
    EXTENSION_MODULE=7,
    REMOTE=8,
    CARD=9,
)
class PanelDeviceKind(CodedEnum):
    """What a device configured in a panel is, the detectors of its zones aside.

    The first seven have the names and codes of
    :class:`~aiohikvision.models.alarm_panel.PeripheralKind`, whose state the panel reports.
    """

    SIREN = "siren"
    KEYPAD = "keypad"
    REPEATER = "repeater"
    """A wireless repeater, which extends the panel's range."""
    OUTPUT = "output"
    """A relay output."""
    OUTPUT_MODULE = "output_module"
    """A module that holds relay outputs."""
    CARD_READER = "card_reader"
    """A tag reader, to arm and disarm with a tag."""
    EXTENSION_MODULE = "extension_module"
    """A module that adds zones, outputs or a wireless receiver."""
    REMOTE = "remote"
    """A remote control (a keyfob)."""
    CARD = "card"
    """A card or tag, for the keypads and the card readers."""


@coded(ZONE=1, PARTITION=2, TIMERS=3, OPTIONS=4, ARMING_OPTIONS=5)
class PanelPart(CodedEnum):
    """A part of a panel's configuration that is not a device of its own."""

    ZONE = "zone"
    """The zones (:class:`ZoneConfig`)."""
    PARTITION = "partition"
    """The partitions (:class:`PartitionConfig`)."""
    TIMERS = "timers"
    """The delays and times of each partition (:class:`PartitionTimers`)."""
    OPTIONS = "options"
    """The panel's own options (:class:`PanelOptions`)."""
    ARMING_OPTIONS = "arming_options"
    """What the panel checks and shows when arming (:class:`ArmingOptions`)."""


@coded(
    ARM=1,
    ARM_AWAY=2,
    ARM_STAY=3,
    DISARM=4,
    PANIC=5,
    CLEAR_ALARM=6,
    OUTPUTS=7,
    QUERY_FAULTS=8,
    QUERY_STATE=9,
    OTHER=10,
)
class Permission(CodedEnum):
    """What a card or a remote control may do."""

    ARM = "arm"
    """Arm (a card, which does not tell away from stay)."""
    ARM_AWAY = "arm_away"
    ARM_STAY = "arm_stay"
    DISARM = "disarm"
    PANIC = "panic"
    """Raise the panic alarm."""
    CLEAR_ALARM = "clear_alarm"
    OUTPUTS = "outputs"
    """Drive the relay outputs."""
    QUERY_FAULTS = "query_faults"
    """Have the panel say its faults."""
    QUERY_STATE = "query_state"
    """Have the panel say whether it is armed."""
    OTHER = "other"
    """Something this library does not know."""


@coded(DISARMED=1, ARMING=2, ARMED=3, FAILED=4, OTHER=5)
class ArmStage(CodedEnum):
    """How far the arming of a partition is."""

    DISARMED = "disarmed"
    ARMING = "arming"
    """The exit delay runs."""
    ARMED = "armed"
    FAILED = "failed"
    """The panel did not arm it (``armFailed``): its faults say why."""
    OTHER = "other"
    """A state this library does not know."""


@dataclass(frozen=True, slots=True)
class ZoneConfig:
    """How a zone is configured."""

    id: int
    """Its number in the configuration, from 0."""
    name: str | None = None
    enabled: bool | None = None
    """Whether the panel uses it at all."""
    zone_type: str | None = None
    """How it alarms, as the panel spells it (``Instant``, ``Delay``, ``24hNoSound``, ``Fire``…)."""
    detector: str | None = None
    """Its detector's type, as the panel spells it (``magneticContact``, ``passiveInfraredDetector``…)."""
    linked: bool | None = None
    """Whether a detector is enrolled in it."""
    wireless: bool | None = None
    """Whether its detector talks to the panel by radio; None when the panel does not say."""
    partition: int | None = None
    """The partition it belongs to."""
    delay: int | None = None
    """Which entry delay of its partition it waits for, 1 or 2 (a zone of the type ``Delay``)."""
    stay_bypass: bool | None = None
    """Whether it is left out when its partition is armed with people inside."""
    chime: bool | None = None
    """Whether the panel rings as a doorbell when it is triggered."""
    silent: bool | None = None
    """Whether its alarms make no sound."""
    sensitivity: int | None = None
    """How long a wired input must change to count, in milliseconds (10, 250, 500 or 750)."""
    timeout: int | None = None
    """The time limit of a zone of the type ``Timeout``."""
    timeout_type: str | None = None
    """What that limit counts: the time triggered (``tigger``, as it is spelled) or restored (``recover``)."""
    tamper_contact: str | None = None
    """Its tamper contact: ``normalOpen``, ``normalClose`` or ``disable``."""
    offline_after: int | None = None
    """After how many hours of silence its detector counts as offline."""


@dataclass(frozen=True, slots=True)
class DetectorConfig:
    """The settings of a zone's detector itself; only some types have them."""

    detector: str
    """Its type, spelled as :attr:`ZoneConfig.detector`."""
    zone: int | None = None
    """The zone it is enrolled in."""
    sensitivity: str | None = None
    """``high``, ``middle``, ``low``, ``auto`` or ``antiPet`` (ignores pets), as the type has them."""
    led: bool | None = None
    """Whether its LED lights when it is triggered."""
    self_test: bool | None = None
    """Whether it tests itself."""


@dataclass(frozen=True, slots=True)
class PartitionConfig:
    """How a partition (an area) is configured."""

    id: int
    """Its number, from 1."""
    name: str | None = None
    """Its name, on a panel that keeps it here; its state has it (``AlarmPanel.partitions()``)."""
    enabled: bool | None = None
    """Whether it is in use."""
    zones: tuple[int, ...] | None = None
    """The zones in it, as :attr:`ZoneConfig.id`."""
    one_key_arming: bool | None = None
    """Whether it can be armed with one touch."""
    public: bool | None = None
    """Whether it is a common area, armed once every partition that shares it is."""


@dataclass(frozen=True, slots=True)
class PartitionTimers:
    """The delays of a partition, and the times it is armed and disarmed by itself."""

    id: int
    """The partition's number, from 1."""
    entry_delay_1: int | None = None
    """Seconds to disarm after coming in, for the zones whose :attr:`ZoneConfig.delay` is 1."""
    entry_delay_2: int | None = None
    """The same for the zones whose delay is 2."""
    exit_delay: int | None = None
    """Seconds to leave after arming."""
    perimeter_delay: int | None = None
    """Seconds an alarm of a perimeter zone waits before the siren sounds."""
    siren_duration: int | None = None
    """How long an alarm sounds, in seconds."""
    auto_arm: bool | None = None
    """Whether it is armed every day at :attr:`auto_arm_at`."""
    auto_arm_at: time | None = None
    """On the panel's clock."""
    auto_disarm: bool | None = None
    """Whether it is disarmed every day at :attr:`auto_disarm_at`."""
    auto_disarm_at: time | None = None
    late_warning: bool | None = None
    """Whether the panel gives a late warning at :attr:`late_warning_at`."""
    late_warning_at: time | None = None
    days_off: bool | None = None
    """Whether the automatic times skip the days of :attr:`skipped_days`."""
    skipped_days: tuple[int, ...] | None = None
    """1 (Monday) to 7 (Sunday)."""


@dataclass(frozen=True, slots=True)
class PanelDevice:
    """How a device of the panel other than a detector is configured.

    A field its kind does not have is None, as one the panel leaves out. A panel may list its
    empty places too: ``linked`` is False for them.
    """

    kind: PanelDeviceKind
    id: int
    """Its number among the devices of its kind (from 0 for an output or an output module, else from 1)."""
    name: str | None = None
    enabled: bool | None = None
    """Whether it may be used (a card reader, a remote control, a card)."""
    linked: bool | None = None
    """Whether a device is enrolled in this place."""
    partitions: tuple[int, ...] | None = None
    """The partitions it serves."""
    volume: int | None = None
    """A siren's volume: 0 is muted, 3 the loudest (``AlarmPanelConfig.limits()`` says what it takes)."""
    duration: int | None = None
    """How long a siren sounds, or an output stays on, in seconds."""
    continuous: bool | None = None
    """Whether an output stays on until it is switched off, whatever its duration."""
    triggers: tuple[str, ...] | None = None
    """What drives a siren or an output, as the panel spells it: ``alarm``, ``arming``, ``disarming``,
    ``manualCtrl``, ``zone``, ``system``."""
    led: bool | None = None
    """Whether the LED of a siren or a card reader lights."""
    buzzer: bool | None = None
    """Whether a keypad or a card reader beeps, or a siren's buzzer sounds with an alarm."""
    strobe: bool | None = None
    """Whether a siren's lamp flashes with an alarm."""
    arming_beep: bool | None = None
    """Whether a siren beeps when the panel is armed and disarmed."""
    arming_light: bool | None = None
    """Whether a siren blinks when the panel is armed and disarmed."""
    tamper: bool | None = None
    """Whether opening a siren or taking it off raises an alarm."""
    location: str | None = None
    """Where a siren is: ``indoor`` or ``outdoor``."""
    card_swiping: bool | None = None
    """Whether a keypad takes cards."""
    function_keys: bool | None = None
    """Whether a keypad's keys arm and disarm (``armByKeyEnabled``)."""
    permissions: tuple[Permission, ...] | None = None
    """What a card or a remote control may do. A remote control without any has the panel's defaults."""
    user: str | None = None
    """The panel's user a remote control or a card belongs to."""
    card_type: str | None = None
    """``operateCard`` (arms and disarms) or ``patrolCard`` (marks a guard's round)."""


@dataclass(frozen=True, slots=True)
class PanelUser:
    """A user of the panel: the name and what it may do. Passwords are never read into it."""

    id: int
    name: str | None = None
    may_bypass: bool | None = None
    """Whether it may bypass zones."""
    notified: bool | None = None
    """Whether it is sent the panel's messages."""
    duress: bool | None = None
    """Whether it can raise the duress alarm."""


@dataclass(frozen=True, slots=True)
class PanelOptions:
    """The options of the panel itself (``systemManage``)."""

    volume: int | None = None
    """The volume of its own speaker."""
    voice_prompts: bool | None = None
    """Whether it speaks; its alarm sound plays either way."""
    faults_on_disarm: bool | None = None
    """Whether it says its faults again when it is disarmed or its alarms are cleared."""
    forced_arming: bool | None = None
    """Whether arming by the clock goes on in spite of faults."""
    faulty_zone_arming: bool | None = None
    """What the panel does with a faulty zone when arming (``zonesfaultArming``): True is described
    as forbidding it."""
    fault_notices: bool | None = None
    """Whether it announces its faults."""
    tamper_alarm: bool | None = None
    """Whether a device opened or taken off sounds the siren; without it, it is only logged."""
    lock_button: bool | None = None
    """Whether a press of its button locks the panel: it then handles no event and does not arm."""
    keys_disabled: bool | None = None
    """Whether its own function keys do nothing."""
    wireless_supervision: bool | None = None
    """Whether it watches that its wireless devices answer."""
    installer_access: bool | None = None
    """Whether the installer may configure it."""
    status_reports: bool | None = None
    """Whether it reports its state as it changes."""
    auto_upgrade: bool | None = None
    """Whether it updates its firmware by itself."""


@dataclass(frozen=True, slots=True)
class ArmingOptions:
    """What the panel checks and shows when it is armed (``advanceCfg``)."""

    checks: bool | None = None
    """Whether it looks for faults before arming."""
    checked_faults: tuple[str, ...] | None = None
    """The faults it looks for: ``tamperEvident``, ``offline``, ``undervoltage``, ``trigger``, ``power``,
    ``communication``."""
    accepted_faults: tuple[str, ...] | None = None
    """Those of them it arms with all the same."""
    tells_faults: bool | None = None
    """Whether it says them when arming."""
    light_stays_on: bool | None = None
    """Whether its arming LED stays lit while armed."""
    early_alarm: bool | None = None
    """Whether an early alarm goes before the alarm."""
    early_alarm_delay: int | None = None
    """How long before, in seconds."""


@dataclass(frozen=True, slots=True)
class FaultChecks:
    """The faults the panel looks for by itself (``faultCheckCfg``)."""

    reported: bool | None = None
    """Whether it reports faults at all."""
    cameras: bool | None = None
    """The network cameras linked to it."""
    battery: bool | None = None
    wired_network: bool | None = None
    wifi: bool | None = None
    mobile_network: bool | None = None
    sim_card: bool | None = None
    phone_line: bool | None = None
    rs485: bool | None = None
    mains_after: int | None = None
    """How long mains power must be gone to be a fault."""


@dataclass(frozen=True, slots=True)
class SchedulePeriod:
    """A period of a weekly schedule, on the panel's clock."""

    day: int
    """1 (Monday) to 7 (Sunday)."""
    begin: str | None = None
    """As the panel writes it (``08:00``)."""
    end: str | None = None
    """As the panel writes it: the end of a day may be ``24:00``."""
    enabled: bool | None = None
    """Whether it counts; None in a schedule whose periods all do."""


@dataclass(frozen=True, slots=True)
class MuteSchedule:
    """When the panel keeps its voice quiet."""

    enabled: bool | None = None
    periods: tuple[SchedulePeriod, ...] = ()


@dataclass(frozen=True, slots=True)
class Limits:
    """What a setting takes."""

    minimum: int | None = None
    """The lowest value; of a name, its shortest length."""
    maximum: int | None = None
    """The highest value; of a name, its longest length."""
    options: tuple[str, ...] = ()
    """The values to choose from, as the panel spells them."""


@dataclass(frozen=True, slots=True)
class ArmFault:
    """A fault that kept a partition from being armed."""

    fault: str
    """As the panel spells it (``batteryMiss``, ``wirelessSirenOffline``, ``shortCircuit``…)."""
    ids: tuple[int, ...] = ()
    """The zones, or the devices of the kind the fault names, that have it."""


@dataclass(frozen=True, slots=True)
class ArmProgress:
    """How the arming of a partition went, and what kept it from being armed."""

    id: int
    """The partition's number, from 1."""
    name: str | None = None
    stage: ArmStage | None = None
    exit_delay: int | None = None
    """Seconds of the exit delay, while arming."""
    panel_faults: tuple[ArmFault, ...] = ()
    """The faults of the panel and its devices."""
    zone_faults: tuple[ArmFault, ...] = ()
    """The faults of the partition's zones."""


@dataclass(frozen=True, slots=True)
class PanelLogEntry:
    """An entry of the panel's log."""

    time: datetime | None
    """When; None when the panel's time is not one."""
    category: LogCategory
    event: str | None
    """What happened, as the panel spells it (``guard``, ``unguard``, ``bypass``, ``ACLoss``…)."""
    medium: str | None = None
    """What it came through: ``network``, ``keypad``, ``remoteCtrl``, ``card``."""
    user: str | None = None
    """The user who did it."""
    address: str | None = None
    """The address it was done from, over the network."""
    target: str | None = None
    """The zone's number, or another detail of the event."""
    details: str | None = None
    """What the panel adds."""
