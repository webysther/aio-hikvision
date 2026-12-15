"""How a device is kept: its time servers, weekly restart, hardware switches, firmware, ports and language."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import time  # the dataclasses read their annotations

from aiohikvision.models._coded import CodedEnum, coded


@dataclass(frozen=True, slots=True)
class TimeServer:
    """A time server (NTP) a device sets its clock by (``/ISAPI/System/time/ntpServers``)."""

    id: int
    """The server's number in the device's list, from 1."""
    host: str | None
    """Its host name or IP address; None when the device holds neither."""
    port: int | None = None
    """Its port (123 for NTP); None when the device gives none."""
    interval_minutes: int | None = None
    """How often the device asks it the time, in minutes; None when the device does not say."""


@dataclass(frozen=True, slots=True)
class AutoRestart:
    """The weekly restart a device can do by itself (``/ISAPI/System/autoMaintenance``)."""

    enabled: bool
    """Whether the device restarts once a week."""
    weekday: int | None = None
    """The day, as ``date.isoweekday``: 1 is Monday, 7 is Sunday; None when the device does not say."""
    at: time | None = None
    """The time of the restart, on the device's clock; None when the device gives none."""


@coded(
    INFRARED_LIGHT=1,
    STATUS_LED=2,
    AUTO_BACK_FOCUS=3,
    DEFOG=4,
    SUPPLEMENT_LIGHT=5,
    DEICING=6,
    MANUAL_DEICING=7,
)
class HardwareSwitch(CodedEnum):
    """A part of a device that can be switched on and off (``/ISAPI/System/Hardware``)."""

    INFRARED_LIGHT = "infrared_light"
    """The infrared light (``IrLightSwitch``)."""
    STATUS_LED = "status_led"
    """The indicator light of the device (``LED``)."""
    AUTO_BACK_FOCUS = "auto_back_focus"
    """The sensor moved to keep the picture sharp (``ABF``)."""
    DEFOG = "defog"
    """What keeps the window in front of the lens free of condensation (``Defog``)."""
    SUPPLEMENT_LIGHT = "supplement_light"
    """The light for the dark other than the infrared one (``SupplementLight``)."""
    DEICING = "deicing"
    """The heating that melts ice by itself (``Deicing``)."""
    MANUAL_DEICING = "manual_deicing"
    """The same heating, switched on by hand (``ManualDeicing``)."""


@dataclass(frozen=True, slots=True)
class FirmwareUpdate:
    """Whether a newer firmware is offered to a device (``/ISAPI/System/onlineUpgrade``)."""

    available: bool
    """Whether there is a firmware newer than the one the device runs."""
    version: str | None = None
    """The version offered; None when there is none, or the device does not name it."""
    notes: str | None = None
    """What changes in it, as its maker wrote it; None when the device gives nothing."""
    server_reached: bool | None = None
    """Whether the device reaches the server of firmwares: without it, no newer firmware only
    means that none is known. None when the device does not say."""


@coded(
    IDLE=1,
    UPGRADING=2,
    SUCCEEDED=3,
    WRONG_LANGUAGE=4,
    WRITE_FAILED=5,
    WRONG_PACKAGE=6,
    WRONG_VERSION=7,
    NETWORK_UNREACHABLE=8,
    FAILED=9,
    OTHER=10,
)
class UpgradeState(CodedEnum):
    """How the upgrade of a device's firmware goes."""

    IDLE = "idle"
    """No upgrade runs (``notUpgrade``)."""
    UPGRADING = "upgrading"
    """The firmware is being written: the device must keep its power."""
    SUCCEEDED = "succeeded"
    """The last one was written (``successful``)."""
    WRONG_LANGUAGE = "wrong_language"
    """The firmware is of another language (``languageMismatch``)."""
    WRITE_FAILED = "write_failed"
    """The device could not write its memory (``writeFlashError``)."""
    WRONG_PACKAGE = "wrong_package"
    """The firmware is of another kind of device (``packageTypeMismatch``)."""
    WRONG_VERSION = "wrong_version"
    """The version does not fit the one running (``packageVersionMismatch``)."""
    NETWORK_UNREACHABLE = "network_unreachable"
    """The device did not reach the network (``netUnreachable``)."""
    FAILED = "failed"
    """It failed without a reason (``unknownError``)."""
    OTHER = "other"
    """A state this library does not know."""


@dataclass(frozen=True, slots=True)
class UpgradeProgress:
    """How far the upgrade of a device's firmware is."""

    state: UpgradeState
    """How it goes."""
    percent: int | None = None
    """How much is done, from 0 to 100; None when the device does not say."""


@dataclass(frozen=True, slots=True)
class SerialPort:
    """A serial port of a device (``/ISAPI/System/Serial/ports``); None for what it does not say."""

    id: int
    """The port's number on the device, from 1."""
    enabled: bool | None = None
    """Whether it is on."""
    kind: str | None = None
    """``RS232``, ``RS485`` or ``RS422``, as the device writes it."""
    mode: str | None = None
    """What it is used for, as the device writes it: ``console``, ``transparent``, ``cardReader``,
    ``stairsControl`` (a lift), ``disabled``…"""
    baud_rate: int | None = None
    """Its speed, in bits per second."""
    data_bits: int | None = None
    """How many bits each character has."""
    parity: str | None = None
    """``none``, ``even``, ``odd``, ``mark`` or ``space``."""
    stop_bits: str | None = None
    """``1``, ``1.5`` or ``2``."""
    duplex: str | None = None
    """``half`` or ``full``."""
    flow_control: str | None = None
    """``none``, ``software`` or ``hardware``."""


@dataclass(frozen=True, slots=True)
class Language:
    """The language a device speaks and shows (``/ISAPI/System/DeviceLanguage``)."""

    current: str
    """The language now, as the device names it: ``English``, ``Italian``, ``BrazilianPortuguese``…"""
    options: tuple[str, ...] = ()
    """The languages it offers; empty when it does not say."""
    restarts: bool | None = None
    """Whether the device restarts to change it; None when it does not say."""
    changes_firmware: bool = False
    """Whether the device writes another firmware to change it: :meth:`System.set_language
    <aiohikvision.services.system.System.set_language>` then refuses."""
