"""The configuration of an alarm panel, from the JSON of ``/ISAPI/SecurityCP/Configuration/``.

Each kind of thing a panel configures is a :class:`Resource`: where it is, the key its entries
are wrapped in, and, for each field of its model, its key in the JSON and how it is read. One
table serves the reads, the writes (:func:`edits_of`) and what each field takes
(:func:`parse_limits`). Values are as loose as in the panel's state
(:mod:`aiohikvision.parsers.alarm_panel`), whose readers are used here.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, time
from typing import TYPE_CHECKING, Any, Final

from aiohikvision.models.alarm_panel_config import (
    ArmFault,
    ArmingOptions,
    ArmProgress,
    ArmStage,
    DetectorConfig,
    FaultChecks,
    Limits,
    MuteSchedule,
    PanelDevice,
    PanelDeviceKind,
    PanelLogEntry,
    PanelOptions,
    PanelPart,
    PanelUser,
    PartitionConfig,
    PartitionTimers,
    Permission,
    SchedulePeriod,
    ZoneConfig,
)
from aiohikvision.models.logs import LogCategory
from aiohikvision.parsers._json import flag as _flag
from aiohikvision.parsers._json import integer as _integer
from aiohikvision.parsers._json import known as _lookup
from aiohikvision.parsers._json import text as _text
from aiohikvision.parsers.alarm_panel import (
    _entries,
    _section,
    _wireless,
)
from aiohikvision.parsers.ids import seg

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

CONFIGURATION: Final = "/ISAPI/SecurityCP/Configuration"
ARM_SCHEDULE_PATH: Final = f"{CONFIGURATION}/armSchedule?format=json"
MUTE_SCHEDULE_PATH: Final = f"{CONFIGURATION}/muteVoicePlanCFG?format=json"
ARM_STATUS_PATH: Final = "/ISAPI/SecurityCP/status/armStatus?format=json"
"""How an arming went; asked with a POST that names the partitions."""
LOG_PATH: Final = "/ISAPI/SecurityCP/Log/search?format=json"

type Reader = Callable[[object], object]
"""Reads the value of a key as a field of a model; None when it says nothing."""


@dataclass(frozen=True, slots=True)
class Field:
    """Where a field of a model is in an entry's JSON, and how it is read."""

    read: Reader
    keys: tuple[str, ...]
    """Its key, then the other spellings it may have; ``/`` leads into a nested object. Without
    any, the field is read from the whole entry."""
    added: bool = False
    """Whether a write may add the key: the panel leaves it out while what it belongs to is off."""


@dataclass(frozen=True, slots=True)
class Resource:
    """A kind of thing a panel configures."""

    path: str
    """Where all of them are read; each is written at ``path/<id>``."""
    root: str
    """The key each entry is wrapped in."""
    fields: Mapping[str, Field]
    """The fields of its model, by name."""
    capabilities: tuple[str, ...] = ()
    """The key its capabilities are wrapped in, then the others they may be."""
    listed: bool = True
    """Whether the panel has several, in a list; otherwise the document is the one entry."""

    def url(self, part: str | int | None = None) -> str:
        """Return the path of the whole resource, or of a part of it (an id, ``capabilities``)."""
        tail = "" if part is None else f"/{seg(str(part))}"
        return f"{self.path}{tail}?format=json"


def _field(read: Reader, *keys: str) -> Field:
    return Field(read, keys)


# ------------------------------------------------------------------ readers


def _ids(value: object) -> tuple[int, ...] | None:
    """Read a list of numbers: ``[1, 3]``, ``["1", "3"]`` or ``"1,3"``."""
    if isinstance(value, str):
        return tuple(int(number) for number in re.findall(r"\d+", value))
    if not isinstance(value, list):
        return None
    return tuple(number for item in value if (number := _integer(item)) is not None)


def _names(value: object) -> tuple[str, ...] | None:
    """Read a list of names: ``["alarm", "zone"]`` or ``"alarm,zone"``; flags are spelled out."""
    items = value.split(",") if isinstance(value, str) else value
    if not isinstance(items, list):
        return None
    spelled = (str(item).lower() if isinstance(item, bool) else _text(item) for item in items)
    return tuple(name for name in spelled if name is not None)


_DELAY = re.compile(r"\d+$")


def _delay(value: object) -> int | None:
    """Read which entry delay a zone waits for: ``1``, ``"1"`` or ``"entryDelay1"``."""
    found = _DELAY.search(_text(value) or "")
    return None if found is None else int(found[0])


_CLOCK = re.compile(r"(\d{1,2}):(\d{2})(?::(\d{2}))?")


def _clock(value: object) -> time | None:
    """Read a time of the day, with its seconds or without; ``24:00`` is midnight."""
    found = _CLOCK.fullmatch(_text(value) or "")
    if found is None:
        return None
    hour, minute, second = (int(part or 0) for part in found.groups())
    try:
        return time(0 if (hour, minute, second) == (24, 0, 0) else hour, minute, second)
    except ValueError:
        return None


_DAYS: Final = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def _day(value: object) -> int | None:
    """Read a day of the week, a number from 1 (Monday) or a name."""
    name = (_text(value) or "").lower()
    if name in _DAYS:
        return _DAYS.index(name) + 1
    number = _integer(value)
    return number if number in range(1, len(_DAYS) + 1) else None


def _days(value: object) -> tuple[int, ...] | None:
    """Read a list of days: ``[{"dayOfWeek": "Saturday"}]``."""
    if not isinstance(value, list):
        return None
    days = (_day(item.get("dayOfWeek")) for item in value if isinstance(item, dict))
    return tuple(day for day in days if day is not None)


_PERMISSIONS: Final = {
    "awayarming": Permission.ARM_AWAY,
    "stayarming": Permission.ARM_STAY,
    "disarming": Permission.DISARM,
    "panic": Permission.PANIC,
    "clearalarm": Permission.CLEAR_ALARM,
    "operateoutputs": Permission.OUTPUTS,
    "queryfault": Permission.QUERY_FAULTS,
    "queryarmstate": Permission.QUERY_STATE,
}


def _permissions(value: object) -> tuple[Permission, ...] | None:
    """Read what a remote control may do."""
    names = _names(value)
    if names is None:
        return None
    return tuple(_PERMISSIONS.get(name.lower(), Permission.OTHER) for name in names)


def _card_permissions(entry: object) -> tuple[Permission, ...] | None:
    """Read what a card may do, from a flag for each; None when the panel says neither."""
    flags = {
        Permission.ARM: _flag(_value(entry, _field(_flag, "armEnabled"))),
        Permission.DISARM: _flag(_value(entry, _field(_flag, "disarmEnabled"))),
    }
    if set(flags.values()) == {None}:
        return None
    return tuple(permission for permission, allowed in flags.items() if allowed)


# ------------------------------------------------------------------- tables

_NAME: Final = _field(_text, "name")
_LINKED: Final = _field(_flag, "related")
_ENABLED: Final = _field(_flag, "enabled")
_PARTITIONS: Final = _field(_ids, "subSystem")
_TRIGGERS: Final = _field(_names, "linkage")
_BUZZER: Final = _field(_flag, "buzzerEnabled")

RESOURCES: Final[Mapping[PanelPart | PanelDeviceKind, Resource]] = {
    PanelPart.ZONE: Resource(
        f"{CONFIGURATION}/zones",
        "Zone",
        {
            "name": _field(_text, "zoneName"),
            "enabled": _field(_flag, "enable"),
            "zone_type": _field(_text, "zoneType"),
            "detector": _field(_text, "detectorType"),
            "linked": _field(_flag, "relateDetector"),
            "wireless": _field(_wireless, "zoneAttrib"),
            "partition": _field(_integer, "subSystemNo"),
            "delay": _field(_delay, "delayTime"),
            "stay_bypass": _field(_flag, "stayAwayEnabled"),
            "chime": _field(_flag, "chimeEnabled"),
            "silent": _field(_flag, "silentEnabled"),
            "sensitivity": _field(_integer, "sensitivity"),
            "timeout": _field(_integer, "timeout"),
            "timeout_type": _field(_text, "timeoutType"),
            "tamper_contact": _field(_text, "tamperType"),
            "offline_after": _field(_integer, "checkTime"),
        },
        ("ZonesCap", "WiredZonesCap"),
    ),
    PanelPart.PARTITION: Resource(
        f"{CONFIGURATION}/subSys",
        "SubSys",
        {
            "name": _NAME,
            "enabled": _ENABLED,
            "zones": _field(_ids, "linkageZones"),
            "one_key_arming": _field(_flag, "oneKeyArmEnabled"),
            "public": _field(_flag, "isPublicSubSys"),
        },
        ("SubSysCap",),
    ),
    PanelPart.TIMERS: Resource(
        f"{CONFIGURATION}/subSysTime",
        "SubSysTime",
        {
            # The first spelling is the protocol's own
            "entry_delay_1": _field(_integer, "enteyDelay1", "entryDelay1"),
            "entry_delay_2": _field(_integer, "enteyDelay2", "entryDelay2"),
            "exit_delay": _field(_integer, "exitDelay"),
            "perimeter_delay": _field(_integer, "permeterDelayTime", "perimeterDelayTime"),
            "siren_duration": _field(_integer, "sounderTime"),
            "auto_arm": _field(_flag, "autoArmingEnable"),
            "auto_arm_at": Field(_clock, ("autoArming",), added=True),
            "auto_disarm": _field(_flag, "autoDisarmingEnable"),
            "auto_disarm_at": _field(_clock, "autoDisarming"),
            "late_warning": _field(_flag, "lateWarningEnable"),
            "late_warning_at": _field(_clock, "lateWarning"),
            "days_off": _field(_flag, "weekendsExceptEnable"),
            "skipped_days": _field(_days, "WeekCfg"),
        },
        ("SubSysTimeCap",),
    ),
    PanelPart.OPTIONS: Resource(
        f"{CONFIGURATION}/systemManage",
        "Manage",
        {
            "volume": _field(_integer, "sysVolume"),
            "voice_prompts": _field(_flag, "wordVoiceEnabled"),
            "faults_on_disarm": _field(_flag, "disArmAndClearAlarmVoicePrompt"),
            "forced_arming": _field(_flag, "mandatoryArmEnabled"),
            "faulty_zone_arming": _field(_flag, "zonesfaultArming"),
            "fault_notices": _field(_flag, "systemfaultArming"),
            "tamper_alarm": _field(_flag, "tamperLinkageAlarmEnabled"),
            "lock_button": _field(_flag, "oneKeyLockEnabled"),
            "keys_disabled": _field(_flag, "disableHostKey"),
            "wireless_supervision": _field(_flag, "wirelessSuperVision"),
            "installer_access": _field(_flag, "setterEnabled"),
            "status_reports": _field(_flag, "realtimeStatus"),
            "auto_upgrade": _field(_flag, "autoUpgrade"),
        },
        ("ManageCap",),
        listed=False,
    ),
    PanelPart.ARMING_OPTIONS: Resource(
        f"{CONFIGURATION}/advanceCfg",
        "AdvancedParameter",
        {
            "checks": _field(_flag, "armProcessEnabled"),
            "checked_faults": _field(_names, "preventionOfArm"),
            "accepted_faults": _field(_names, "armWithFault"),
            "tells_faults": _field(_flag, "armFaultTipsEnabled"),
            "light_stays_on": _field(_flag, "armIndicatorLightAlwaysOnEnabled"),
            "early_alarm": _field(_flag, "preAlarmEnabled"),
            "early_alarm_delay": _field(_integer, "delayTime"),
        },
        ("AdvancedParameterCap",),
        listed=False,
    ),
    PanelDeviceKind.SIREN: Resource(
        # Wired sirens too, whatever the path says
        f"{CONFIGURATION}/wirelessSiren",
        "Siren",
        {
            "name": _NAME,
            "linked": _LINKED,
            "partitions": _PARTITIONS,
            "volume": _field(_integer, "volume"),
            "duration": _field(_integer, "sounderAlarmDuration"),
            "triggers": _TRIGGERS,
            "led": _field(_flag, "LEDEnabled"),
            "buzzer": _field(_flag, "buzzEnabled"),
            "strobe": _field(_flag, "alarmStrobeFlashEnabled"),
            "arming_beep": _field(_flag, "ArmAndDisarmIndicatorCfg/buzzerEnabled"),
            "arming_light": _field(_flag, "ArmAndDisarmIndicatorCfg/LEDEnabled"),
            "tamper": _field(_flag, "tamperEnabled"),
            "location": _field(_text, "location"),
        },
        ("SirenCap",),
    ),
    PanelDeviceKind.KEYPAD: Resource(
        f"{CONFIGURATION}/keypad",
        "Keypad",
        {
            "name": _NAME,
            "linked": _LINKED,
            "partitions": _PARTITIONS,
            "buzzer": _BUZZER,
            "card_swiping": _field(_flag, "swipingCardEnabled"),
            "function_keys": _field(_flag, "armByKeyEnabled"),
        },
        ("KeypadCap",),
    ),
    PanelDeviceKind.REPEATER: Resource(
        f"{CONFIGURATION}/repeaters", "Repeater", {"name": _NAME, "linked": _LINKED}, ("RepeaterCap",)
    ),
    PanelDeviceKind.OUTPUT: Resource(
        f"{CONFIGURATION}/outputs",
        "Output",
        {
            "name": _NAME,
            "linked": _LINKED,
            "partitions": _PARTITIONS,
            "duration": _field(_integer, "duration"),
            "continuous": _field(_flag, "durationConstOutputEnable"),
            "triggers": _TRIGGERS,
        },
        ("OutputCap",),
    ),
    PanelDeviceKind.OUTPUT_MODULE: Resource(
        f"{CONFIGURATION}/outputModules",
        "OutputModule",
        {"name": _NAME, "linked": _LINKED},
        ("OutputModuleCap",),
    ),
    PanelDeviceKind.CARD_READER: Resource(
        f"{CONFIGURATION}/cardReader",
        "CardReader",
        {
            "name": _NAME,
            "enabled": _ENABLED,
            "linked": _LINKED,
            "partitions": _PARTITIONS,
            "buzzer": _BUZZER,
            "led": _field(_flag, "LEDEnabled"),
        },
        ("CardReaderCap",),
    ),
    PanelDeviceKind.EXTENSION_MODULE: Resource(
        f"{CONFIGURATION}/extensionModule",
        "ExtensionModule",
        {"name": _NAME, "linked": _LINKED},
        ("ExtensionModuleCap",),
    ),
    PanelDeviceKind.REMOTE: Resource(
        f"{CONFIGURATION}/remoteCtrl",
        "RemoteCtrl",
        {
            "name": _NAME,
            "enabled": _ENABLED,
            "partitions": _PARTITIONS,
            "permissions": _field(_permissions, "right"),
            "user": _field(_text, "relatedNetUserName"),
        },
        ("RemoteCtrlCap",),
    ),
    PanelDeviceKind.CARD: Resource(
        f"{CONFIGURATION}/card",
        "Card",
        {
            "name": _NAME,
            "enabled": _ENABLED,
            "partitions": _PARTITIONS,
            "permissions": _field(_card_permissions),
            "user": _field(_text, "relatedNetUserName"),
            "card_type": _field(_text, "cardType"),
        },
        ("CardCap",),
    ),
}
"""Where each part of the configuration is, and its fields."""

USERS: Final = Resource(
    f"{CONFIGURATION}/users",
    "UserCfg",
    {
        "name": _field(_text, "userName"),
        "may_bypass": _field(_flag, "bypassEnabled"),
        "notified": _field(_flag, "messageSendEnabled"),
        "duress": _field(_flag, "duressEnabled"),
    },
)
"""The users. Their entries carry passwords, which no field reads; nothing writes them."""

FAULT_CHECKS: Final = Resource(
    f"{CONFIGURATION}/faultCheckCfg",
    "FaultCheckParameter",
    {
        "reported": _field(_flag, "systemfaultDetectEnabled"),
        "cameras": _field(_flag, "ipcDetectEnabled"),
        "battery": _field(_flag, "batteryDetectionEnabled"),
        "wired_network": _field(_flag, "LANDetectionEnabled"),
        "wifi": _field(_flag, "WIFIDetectionEnabled"),
        "mobile_network": _field(_flag, "cellularDetectionEnabled"),
        "sim_card": _field(_flag, "SIMDetectionEnabled"),
        "phone_line": _field(_flag, "telLineBrokenEnabled"),
        "rs485": _field(_flag, "RS485AbnormalEnabled"),
        "mains_after": _field(_integer, "ACcheckTime"),
    },
    listed=False,
)

_DETECTOR_FIELDS: Final = {
    "zone": _field(_integer, "zoneNo"),
    "sensitivity": _field(_text, "sensitivityLevel"),
    "led": _field(_flag, "LEDEnabled", "LEDEnable"),
    "self_test": _field(_flag, "checkEnabled"),
}
DETECTORS: Final[Mapping[str, Resource]] = {
    name: Resource(f"{CONFIGURATION}/{path}", root, _DETECTOR_FIELDS)
    for name, path, root in (
        ("magneticContact", "magneticContact", "MagneticContact"),
        ("slimMagneticContact", "slimMagneticContact", "SlimMagneticContact"),
        ("passiveInfraredDetector", "passiveInfraredDetector", "PassiveInfraredDetector"),
        ("curtainInfraredDetector", "curtainInfraredDetector", "CurtainInfraredDetector"),
        ("indoorDualTechnologyDetector", "indoorDualTechnologyDetector", "IndoorDualTechnologyDetector"),
        ("glassBreakDetector", "glassBreakDetector", "GlassBreakDetector"),
        ("panicButton", "panicButton", "PanicButton"),
        ("pircam", "pircam/zone", "pircam"),
    )
}
"""The types of detector with settings of their own, by the name a zone gives them."""


# ------------------------------------------------------------------ entries


def _locate(entry: object, key: str) -> tuple[dict[str, Any], str] | None:
    """Return the object that holds a key, following ``/``, and the key as it is there.

    A panel may write a key with spaces around it.
    """
    *parents, name = key.split("/")
    holder: dict[str, Any] = entry if isinstance(entry, dict) else {}
    for parent in parents:
        holder = _section(holder, parent)
    return next(((holder, found) for found in holder if found.strip() == name), None)


def _find(entry: object, field: Field) -> tuple[dict[str, Any], str] | None:
    """Return the object that holds a field and its key there, trying each of its spellings."""
    return next((found for key in field.keys if (found := _locate(entry, key)) is not None), None)


def _value(entry: object, field: Field) -> object:
    """Return what the entry has for a field, as it is there; None when it has nothing."""
    if not field.keys:
        return entry
    found = _find(entry, field)
    return None if found is None else found[0][found[1]]


def _values(entry: object, resource: Resource) -> dict[str, Any]:
    """Return the fields of a model read from an entry."""
    return {name: field.read(_value(entry, field)) for name, field in resource.fields.items()}


def _numbered(document: object, resource: Resource) -> list[tuple[int, dict[str, Any]]]:
    """Return the entries of a list with their numbers; one without a number is left out."""
    return [
        (number, entry)
        for entry in _entries(document, "List", resource.root)
        if (number := _integer(entry.get("id"))) is not None
    ]


def find_entry(document: object, resource: Resource, number: int | None) -> dict[str, Any] | None:
    """Return an entry of a resource as it is in its document: by its number, or the only one."""
    if resource.listed:
        return next((entry for found, entry in _numbered(document, resource) if found == number), None)
    entry = document.get(resource.root) if isinstance(document, dict) else None
    return entry if isinstance(entry, dict) else None


# ------------------------------------------------------------------- writes


@dataclass(frozen=True, slots=True)
class Edit:
    """A field of an entry to change: where it is and what to write there."""

    field: Field
    holder: dict[str, Any]
    key: str
    value: object
    """Written as the panel writes it."""

    def apply(self) -> None:
        """Write the value in the entry."""
        self.holder[self.key] = self.value

    def kept_by(self, entry: object) -> bool:
        """Whether an entry read later has the value."""
        return self.field.read(_value(entry, self.field)) == self.field.read(self.value)


def edits_of(entry: dict[str, Any], resource: Resource, changes: Mapping[str, object]) -> list[Edit]:
    """Return what to change in an entry for its fields to have these values.

    A field that has its value already is left out. Raises :class:`KeyError`, with the field's
    name, when the entry does not have it.
    """
    edits = []
    for name, value in changes.items():
        field = resource.fields[name]
        found = _find(entry, field)
        if found is None:
            if not field.added:
                raise KeyError(name)
            found = (entry, field.keys[0])
        edit = Edit(field, *found, _spelled(found[0].get(found[1]), value))
        if not edit.kept_by(entry):
            edits.append(edit)
    return edits


def _spelled(current: object, value: object) -> object:
    """Return a value written as the panel writes the one it replaces.

    A flag or a number stays text where the panel has text (``entryDelay1`` becomes
    ``entryDelay2``), and a time keeps its seconds where the panel has them.
    """
    if isinstance(value, time):
        seconds = isinstance(current, str) and current.count(":") > 1
        return value.isoformat("seconds" if seconds else "minutes")
    if not isinstance(current, str) or isinstance(value, str):
        return value
    if isinstance(value, bool):
        return str(value).lower()
    return re.sub(r"\d*$", str(value), current.strip(), count=1)


# ------------------------------------------------------------------- models


def parse_zone_configs(document: object) -> tuple[ZoneConfig, ...]:
    """Return how each zone is configured."""
    resource = RESOURCES[PanelPart.ZONE]
    return tuple(zone_config(number, entry) for number, entry in _numbered(document, resource))


def zone_config(number: int, entry: object) -> ZoneConfig:
    """Return how a zone is configured, from its entry."""
    return ZoneConfig(number, **_values(entry, RESOURCES[PanelPart.ZONE]))


def parse_partition_configs(document: object) -> tuple[PartitionConfig, ...]:
    """Return how each partition is configured."""
    resource = RESOURCES[PanelPart.PARTITION]
    return tuple(partition_config(number, entry) for number, entry in _numbered(document, resource))


def partition_config(number: int, entry: object) -> PartitionConfig:
    """Return how a partition is configured, from its entry."""
    return PartitionConfig(number, **_values(entry, RESOURCES[PanelPart.PARTITION]))


def parse_timers(document: object) -> tuple[PartitionTimers, ...]:
    """Return the delays and times of each partition."""
    resource = RESOURCES[PanelPart.TIMERS]
    return tuple(partition_timers(number, entry) for number, entry in _numbered(document, resource))


def partition_timers(number: int, entry: object) -> PartitionTimers:
    """Return the delays and times of a partition, from its entry."""
    return PartitionTimers(number, **_values(entry, RESOURCES[PanelPart.TIMERS]))


def parse_devices(document: object, kind: PanelDeviceKind) -> tuple[PanelDevice, ...]:
    """Return the devices of a kind, from the list of that kind."""
    return tuple(panel_device(kind, number, entry) for number, entry in _numbered(document, RESOURCES[kind]))


def panel_device(kind: PanelDeviceKind, number: int, entry: object) -> PanelDevice:
    """Return how a device is configured, from its entry."""
    return PanelDevice(kind, number, **_values(entry, RESOURCES[kind]))


def parse_detectors(document: object, detector: str) -> tuple[DetectorConfig, ...]:
    """Return the settings of the detectors of a type (a key of :data:`DETECTORS`)."""
    resource = DETECTORS[detector]
    return tuple(
        DetectorConfig(detector, **_values(entry, resource))
        for entry in _entries(document, "List", resource.root)
    )


def parse_users(document: object) -> tuple[PanelUser, ...]:
    """Return the panel's users, without their passwords."""
    return tuple(PanelUser(number, **_values(entry, USERS)) for number, entry in _numbered(document, USERS))


def parse_options(document: object) -> PanelOptions | None:
    """Return the panel's own options; None when the document has none."""
    resource = RESOURCES[PanelPart.OPTIONS]
    entry = find_entry(document, resource, None)
    return None if entry is None else PanelOptions(**_values(entry, resource))


def parse_arming_options(document: object) -> ArmingOptions | None:
    """Return what the panel checks when arming; None when the document does not say."""
    resource = RESOURCES[PanelPart.ARMING_OPTIONS]
    entry = find_entry(document, resource, None)
    return None if entry is None else ArmingOptions(**_values(entry, resource))


def parse_fault_checks(document: object) -> FaultChecks | None:
    """Return the faults the panel looks for; None when the document does not say."""
    entry = find_entry(document, FAULT_CHECKS, None)
    return None if entry is None else FaultChecks(**_values(entry, FAULT_CHECKS))


def parse_arm_schedule(document: object) -> tuple[SchedulePeriod, ...]:
    """Return the periods of the arming schedule (``Schedule``)."""
    blocks = _entries(_section(document, "Schedule"), "TimeBlockList", "TimeBlock")
    return _periods(blocks, "dayOfWeek", "TimeRange")


def parse_mute_schedule(document: object) -> MuteSchedule | None:
    """Return when the panel keeps its voice quiet (``MuteVoicePlanCFG``); None when it does not say."""
    plan = _section(document, "MuteVoicePlanCFG")
    if not plan:
        return None
    blocks = plan.get("WeekPlanCfg")
    return MuteSchedule(
        _flag(plan.get("enable")),
        _periods(blocks if isinstance(blocks, list) else [], "week", "TimeSegment"),
    )


def _periods(blocks: Iterable[object], day_key: str, range_key: str) -> tuple[SchedulePeriod, ...]:
    """Return the periods of a week; one whose day is not told is left out."""
    return tuple(
        SchedulePeriod(
            day,
            _text(_section(block, range_key).get("beginTime")),
            _text(_section(block, range_key).get("endTime")),
            _flag(block.get("enable")),
        )
        for block in blocks
        if isinstance(block, dict) and (day := _day(block.get(day_key))) is not None
    )


def parse_limits(document: object, resource: Resource) -> dict[str, Limits]:
    """Return what each field of a resource takes, from its capabilities; only the fields they list."""
    section = next(
        (found for key in resource.capabilities if (found := _section(document, key))),
        {},
    )
    return {
        name: _limits(section_value)
        for name, field in resource.fields.items()
        if field.keys and (section_value := _value(section, field)) is not None
    }


def _limits(value: object) -> Limits:
    """Read ``{"@min": 0, "@max": 3}``, ``{"@opt": "1,2"}`` or ``"true,false"``."""
    if not isinstance(value, dict):
        return Limits(options=_names(value) or ())
    return Limits(_integer(value.get("@min")), _integer(value.get("@max")), _names(value.get("@opt")) or ())


# ------------------------------------------------------------ arming and log

_STAGES: Final = {
    "disarmed": ArmStage.DISARMED,
    "arming": ArmStage.ARMING,
    "armed": ArmStage.ARMED,
    "armfailed": ArmStage.FAILED,
}


def arm_status_query(partitions: Iterable[int]) -> dict[str, Any]:
    """Return the body that asks how the arming of these partitions went."""
    return {"SubSysList": [{"SubSys": {"id": partition}} for partition in partitions]}


def parse_arm_progress(document: object) -> tuple[ArmProgress, ...]:
    """Return how the arming of each partition went (``ArmStatusList``)."""
    return tuple(
        ArmProgress(
            number,
            _text(entry.get("name")),
            _lookup(_STAGES, entry.get("status"), ArmStage.OTHER),
            _integer(entry.get("exitDelayTime")),
            _faults(_section(entry, "SysFault"), "info"),
            _faults(entry, "type"),
        )
        for entry in _entries(document, "ArmStatusList", "ArmStatus")
        if (number := _integer(entry.get("id"))) is not None
    )


def _faults(section: dict[str, Any], name_key: str) -> tuple[ArmFault, ...]:
    """Return the faults of a ``FaultList``, each with the devices or the zones that have it."""
    return tuple(
        ArmFault(name, _fault_ids(fault))
        for fault in _entries(section, "FaultList", "Fault")
        if (name := _text(fault.get(name_key))) is not None
    )


def _fault_ids(fault: dict[str, Any]) -> tuple[int, ...]:
    devices = fault.get("List")
    holders = [
        *(devices if isinstance(devices, list) else []),
        *_entries(fault, "ZoneList", "Zone"),
    ]
    numbers = (_integer(holder.get("id")) for holder in holders if isinstance(holder, dict))
    return tuple(number for number in numbers if number is not None)


_LOG_DOMAIN: Final = "log.hikvision.com"
_LOG_CLASSES: Final = {
    LogCategory.ALARM: "Alarm",
    LogCategory.EXCEPTION: "Exception",
    LogCategory.OPERATION: "Operation",
    LogCategory.EVENT: "Event",
    LogCategory.INFORMATION: "Infomation",  # spelled so by the protocol
}
_LOG_CATEGORIES: Final = {
    **{name.lower(): category for category, name in _LOG_CLASSES.items()},
    "information": LogCategory.INFORMATION,
}


@dataclass(frozen=True, slots=True)
class LogPage:
    """A page of the panel's log."""

    entries: tuple[PanelLogEntry, ...]
    found: int
    """How many entries the panel sent, those that could not be read included."""
    more: bool
    """Whether more follow."""


def log_query(
    search_id: str, start: datetime, end: datetime, category: LogCategory | None, position: int, count: int
) -> dict[str, Any]:
    """Return the body that searches a page of the log."""
    log_class = _LOG_CLASSES.get(category) if category is not None else None
    until = end.isoformat(timespec="seconds")
    return {
        "SearchDescription": {
            "searchID": search_id,
            # The end goes under both its names: that of the protocol's other searches, and the
            # one with a capital I that this search has
            "timeSpanList": [
                {
                    "timeSpan": {
                        "startTime": start.isoformat(timespec="seconds"),
                        "endTime": until,
                        "endTIme": until,
                    }
                }
            ],
            "metaID": _LOG_DOMAIN if log_class is None else f"{_LOG_DOMAIN}/{log_class}",
            "searchResultPostion": position,  # spelled so by the protocol
            "maxResults": count,
        }
    }


def parse_log(document: object) -> LogPage:
    """Return a page of the log (``SearchResult``)."""
    result = _section(document, "SearchResult")
    items = _entries(result, "matchList", "searchMatchItem")
    entries = tuple(_log_entry(_section(item, "logDescriptor")) for item in items)
    more = (_text(result.get("responseStatusStrg")) or "").upper() == "MORE"
    return LogPage(entries, len(items), more)


def _log_entry(descriptor: dict[str, Any]) -> PanelLogEntry:
    """Return an entry of the log; its kind is ``<domain>/<class>/<type>``."""
    _, log_class, event = (*(_text(descriptor.get("metaId")) or "").split("/", 2), "", "")[:3]
    return PanelLogEntry(
        _moment(descriptor.get("startDateTime")),
        _LOG_CATEGORIES.get(log_class.lower(), LogCategory.OTHER),
        _text(event),
        _text(descriptor.get("object")),
        _text(descriptor.get("userName")),
        _text(descriptor.get("ipAddress")),
        _text(descriptor.get("params")),
        _text(descriptor.get("attachInfo")),
    )


def _moment(value: object) -> datetime | None:
    try:
        return datetime.fromisoformat(_text(value) or "")
    except ValueError:
        return None
