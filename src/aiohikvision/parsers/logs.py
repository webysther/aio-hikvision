"""The log of a device: the question of a search, its answer, and the server it is sent to."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone
from typing import TYPE_CHECKING, Final
from xml.sax.saxutils import escape

from aiohikvision.models.logs import (
    DoorOpening,
    IntercomAlarm,
    LogCategory,
    LogEntry,
    LogPage,
    LogServer,
)
from aiohikvision.parsers.hosts import parse_host
from aiohikvision.parsers.log_types import log_name
from aiohikvision.parsers.media import wall_offset
from aiohikvision.parsers.system import instant

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.xmlview import XmlNode

LOG_SEARCH: Final = "/ISAPI/ContentMgmt/logSearch"
SECURITY_LOG_SEARCH: Final = "/ISAPI/ContentMgmt/security/logSearch"
LOG_SERVER: Final = "/ISAPI/System/logServer"

PAGE: Final = 50
"""Entries asked for in one page of a search; a device may send fewer."""
_DOMAIN: Final = "log.std-cgi.com"
"""What every type of the log starts with; alone, it stands for all of them."""
_TRACK: Final = 101
"""A search names a track, though a log has none: the first channel's main stream."""

_WRITTEN: Final = {
    LogCategory.ALARM: "Alarm",
    LogCategory.EXCEPTION: "Exception",
    LogCategory.OPERATION: "Operation",
    LogCategory.EVENT: "Event",
    LogCategory.INFORMATION: "Information",
}
_CATEGORIES: Final = {
    **{written.lower(): category for category, written in _WRITTEN.items()},
    # As some documents spell it
    "infomation": LogCategory.INFORMATION,
}
_ALARM_RECORD: Final = "VisAlarmRecord"
_ALARMS: Final = {
    "zone": IntercomAlarm.ZONE,
    "dismantle": IntercomAlarm.TAMPER,
    "hijack": IntercomAlarm.DURESS,
    "passworderr": IntercomAlarm.WRONG_PASSWORD,
    "doornotopen": IntercomAlarm.DOOR_NOT_OPENED,
    "doornotclose": IntercomAlarm.DOOR_NOT_CLOSED,
    "sos": IntercomAlarm.SOS,
    "callreq": IntercomAlarm.CALL_REQUEST,
    "smartlockhijackfingerprint": IntercomAlarm.LOCK_FINGERPRINT_DURESS,
    "smartlockhijackpassword": IntercomAlarm.LOCK_PASSWORD_DURESS,
    "smartlockbreaking": IntercomAlarm.LOCK_FORCED,
    "smartlockbelocked": IntercomAlarm.LOCK_LOCKED,
    "smartlocklowbattery": IntercomAlarm.LOCK_LOW_BATTERY,
}
_OPENING_RECORD: Final = "OpenDoorRecord"
_OPENINGS: Final = {
    "password": DoorOpening.PASSWORD,
    "hijack": DoorOpening.DURESS,
    "card": DoorOpening.CARD,
    "resident": DoorOpening.RESIDENT,
    "center": DoorOpening.MANAGEMENT_CENTER,
}


def log_type(category: LogCategory | str | None, minor: str | None) -> str:
    """Return the type a search asks for: every entry, those of a major type, or of a minor one of it.

    ``category`` may be the text of the device (``Infomation``, as some spell it). Raises
    ``ValueError`` for a minor type without its major one, and for ``LogCategory.OTHER``.
    """
    if category is None:
        if minor is not None:
            msg = "a minor type of the log needs its major type"
            raise ValueError(msg)
        return _DOMAIN
    if category is LogCategory.OTHER:
        msg = "LogCategory.OTHER is no type to search for: give the text the device uses"
        raise ValueError(msg)
    major = _WRITTEN[category] if isinstance(category, LogCategory) else category
    return "/".join(part for part in (_DOMAIN, major, minor) if part)


def device_offset(local_time: str | None, now: datetime) -> timedelta:
    """Return how far a device's clock is from UTC, from its ``localTime``.

    The offset it writes; one it does not write is told from its time against ``now``.
    """
    local = instant(local_time)
    written = local.utcoffset() if local is not None else None
    return written if written is not None else wall_offset(local_time, now)


def log_time(moment: datetime, offset: timedelta, *, zoned: bool) -> str:
    """Write a time of a search on the device's clock: with its offset from UTC, or as if it were UTC.

    Some devices take a time only with its offset (``+01:00``), others only with a ``Z`` after
    their own time.
    """
    local = moment.astimezone(timezone(offset))
    return local.isoformat(timespec="seconds") if zoned else local.strftime("%Y-%m-%dT%H:%M:%SZ")


def log_search_document(search_id: str, kind: str, start: str, end: str, position: int) -> str:
    """Return a ``CMSearchDescription`` of one page of the log."""
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<CMSearchDescription version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">'
        f"<searchID>{{{search_id}}}</searchID>"
        f"<trackIDList><trackID>{_TRACK}</trackID></trackIDList>"
        f"<metaId>{escape(kind)}</metaId>"
        f"<timeSpanList><timeSpan><startTime>{start}</startTime><endTime>{end}</endTime></timeSpan></timeSpanList>"
        f"<searchResultPostion>{position}</searchResultPostion><maxResults>{PAGE}</maxResults>"
        "</CMSearchDescription>"
    )


def parse_log_page(document: XmlNode, offset: timedelta) -> LogPage:
    """Return the entries of a ``CMSearchResult``, of a device whose clock is ``offset`` from UTC."""
    return LogPage(
        tuple(_entry(item, offset) for item in document.all("matchList/searchMatchItem/logDescriptor")),
        (document.text("responseStatusStrg") or "").upper(),
    )


def _entry(item: XmlNode, offset: timedelta) -> LogEntry:
    """Return the entry of a ``logDescriptor``."""
    major, _, minor = (item.text("metaId") or "").partition("/")[2].partition("/")
    details = item.first("logInfo")
    record = next(details.children(), None) if details is not None else None
    record_name = record.name if record is not None else None
    record_type = record.text("type") if record is not None else None
    said = (record_type or "").lower()
    return LogEntry(
        category=_CATEGORIES.get(major.lower(), LogCategory.OTHER),
        major=major,
        minor=minor or None,
        meaning=log_name(minor) if minor else None,
        time=_read_time(item.text("StartDateTime"), offset),
        user=item.text("userName"),
        address=item.text("ipAddress"),
        channel=item.text("localID"),
        module=item.text("paraType"),
        medium=item.text("object"),
        parameters=item.text("params"),
        serial=item.text("seq"),
        note=item.text("additionInformation"),
        info=item.text("logInfo"),
        record=record_name,
        record_type=record_type,
        alarm=_ALARMS.get(said, IntercomAlarm.OTHER) if record_name == _ALARM_RECORD else None,
        opening=_OPENINGS.get(said, DoorOpening.OTHER) if record_name == _OPENING_RECORD else None,
    )


def _read_time(written: str | None, offset: timedelta) -> datetime | None:
    """Return the time of an entry in UTC; None without one.

    A time with its offset says when it was; with a ``Z``, or nothing, it is the device's clock.
    """
    try:
        moment = datetime.fromisoformat((written or "").strip().removesuffix("Z"))
    except ValueError:
        return None
    return moment.astimezone(UTC) if moment.tzinfo is not None else moment.replace(tzinfo=UTC) - offset


def parse_log_server(document: XmlNode | None) -> LogServer | None:
    """Return the server of a ``LogServer``; None when the device has no such setting."""
    if document is None:
        return None
    return LogServer(
        document.flag("enabled") is True,
        parse_host(document),
        document.numeric("portNo"),
        document.flag("transmissionEncryption"),
        document.numeric("uploadInterval"),
    )
