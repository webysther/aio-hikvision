"""What a device writes in its own log, and where it sends it."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime  # the dataclasses read their annotations

from aiohikvision.models._coded import CodedEnum, coded


@coded(ALARM=1, EXCEPTION=2, OPERATION=3, EVENT=4, INFORMATION=5, OTHER=6)
class LogCategory(CodedEnum):
    """The major type of a log entry."""

    ALARM = "alarm"
    """Something was detected or triggered."""
    EXCEPTION = "exception"
    """Something failed: a disk, the network, a login."""
    OPERATION = "operation"
    """Someone, or the device itself, did something: a login, a setting changed, a restart."""
    EVENT = "event"
    """Something an alarm panel did by its schedules."""
    INFORMATION = "information"
    """Everything else worth a line."""
    OTHER = "other"
    """A major type this library does not know."""


@coded(
    ZONE=1,
    TAMPER=2,
    DURESS=3,
    WRONG_PASSWORD=4,
    DOOR_NOT_OPENED=5,
    DOOR_NOT_CLOSED=6,
    SOS=7,
    CALL_REQUEST=8,
    LOCK_FINGERPRINT_DURESS=9,
    LOCK_PASSWORD_DURESS=10,
    LOCK_FORCED=11,
    LOCK_LOCKED=12,
    LOCK_LOW_BATTERY=13,
    OTHER=14,
)
class IntercomAlarm(CodedEnum):
    """An alarm of a video intercom, or of the smart lock beside it (``VisAlarmRecord``)."""

    ZONE = "zone"
    """A detector wired to an indoor station."""
    TAMPER = "tamper"
    """A station taken off its place (``dismantle``)."""
    DURESS = "duress"
    """The door opened under threat (``hijack``)."""
    WRONG_PASSWORD = "wrong_password"  # noqa: S105 - an alarm, not a password
    """Too many wrong passwords (``passwordErr``)."""
    DOOR_NOT_OPENED = "door_not_opened"
    """The door stayed closed (``doorNotOpen``)."""
    DOOR_NOT_CLOSED = "door_not_closed"
    """The door stayed open (``doorNotClose``)."""
    SOS = "sos"
    """Someone asked for help with the SOS key."""
    CALL_REQUEST = "call_request"
    """A call asked for (``callReq``)."""
    LOCK_FINGERPRINT_DURESS = "lock_fingerprint_duress"
    """The smart lock opened with the finger kept for threats (``smartLockHijackFingerPrint``)."""
    LOCK_PASSWORD_DURESS = "lock_password_duress"  # noqa: S105 - an alarm, not a password
    """The smart lock opened with the password kept for threats (``smartLockHijackPassword``)."""
    LOCK_FORCED = "lock_forced"
    """The smart lock forced (``smartLockBreaking``)."""
    LOCK_LOCKED = "lock_locked"
    """The smart lock locked (``smartLockBeLocked``)."""
    LOCK_LOW_BATTERY = "lock_low_battery"
    """The smart lock's battery nearly empty (``smartLockLowBattery``)."""
    OTHER = "other"
    """An alarm this library does not know (:attr:`LogEntry.record_type` has its text)."""


@coded(PASSWORD=1, DURESS=2, CARD=3, RESIDENT=4, MANAGEMENT_CENTER=5, OTHER=6)
class DoorOpening(CodedEnum):
    """How the door of a video intercom was opened (``OpenDoorRecord``)."""

    PASSWORD = "password"  # noqa: S105 - how a door was opened, not a password
    """With a password."""
    DURESS = "duress"
    """Under threat (``hijack``)."""
    CARD = "card"
    """With a card."""
    RESIDENT = "resident"
    """From an indoor station."""
    MANAGEMENT_CENTER = "management_center"
    """From the management center (``center``)."""
    OTHER = "other"
    """A way this library does not know (:attr:`LogEntry.record_type` has its text)."""


@dataclass(frozen=True, slots=True)
class LogEntry:
    """A line of a device's log (``/ISAPI/ContentMgmt/logSearch``); None for what it does not say."""

    category: LogCategory
    """Its major type."""
    major: str
    """Its major type as the device writes it (``Alarm``); empty when it gives none."""
    minor: str | None = None
    """Its minor type as the device writes it (``motionStart``, ``localLogin``…)."""
    meaning: str | None = None
    """What that minor type means, in a few words; None for one this library does not know."""
    time: datetime | None = None
    """When it happened, in UTC."""
    user: str | None = None
    """The account that did it."""
    address: str | None = None
    """The IP address it was done from."""
    channel: str | None = None
    """The channel it is about (``localID``), as the device writes it."""
    module: str | None = None
    """The part of the device that wrote it (``paraType``): ``network``, ``alarm``, ``image``…"""
    medium: str | None = None
    """What an alarm panel was operated with (``object``): ``network``, ``keypad``, ``card``…"""
    parameters: str | None = None
    """What it was about (``params``): the number of a zone…"""
    serial: str | None = None
    """Its serial number in the device's log (``seq``)."""
    note: str | None = None
    """What the device adds to it (``additionInformation``)."""
    info: str | None = None
    """The text of its details (``logInfo``)."""
    record: str | None = None
    """The kind of record its details hold (``VisAlarmRecord``, ``OpenDoorRecord``)."""
    record_type: str | None = None
    """The ``type`` of that record, as the device writes it (``smartLockLowBattery``)."""
    alarm: IntercomAlarm | None = None
    """The alarm of a video intercom; None when the entry is not one."""
    opening: DoorOpening | None = None
    """How the door of a video intercom was opened; None when the entry is not an opening."""


@dataclass(frozen=True, slots=True)
class LogPage:
    """One page of a search of the log."""

    entries: tuple[LogEntry, ...]
    """Its entries, in the device's order."""
    status: str
    """What the device says of the search, in upper case: ``OK``, ``MORE``, ``NO MATCHES``…; empty
    when it says nothing."""

    @property
    def more(self) -> bool:
        """Tell whether the device has entries after this page."""
        return self.status == "MORE"


@dataclass(frozen=True, slots=True)
class LogServer:
    """Where a device sends its log, besides keeping it (``/ISAPI/System/logServer``)."""

    enabled: bool
    """Whether it sends it."""
    host: str | None = None
    """The server's host name or IP address; None when the device holds neither."""
    port: int | None = None
    """The server's port; None when the device gives none."""
    encrypted: bool | None = None
    """Whether it is sent encrypted; None when the device does not say."""
    interval_hours: int | None = None
    """How often it is sent, in hours; None when the device does not say."""
