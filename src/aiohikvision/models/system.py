"""What a device says of itself beyond its identity: its protocols, holidays, alarm servers, disks, clock."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta  # the dataclasses read their annotations
from typing import Final


@dataclass(frozen=True, slots=True)
class Protocol:
    """A protocol the device is reached by (``/ISAPI/Security/adminAccesses``)."""

    name: str
    """In lower case: ``http``, ``https``, ``rtsp``, ``dev_manage`` (the SDK)…"""
    port: int
    enabled: bool


@dataclass(frozen=True, slots=True)
class Holiday:
    """A holiday of the device's schedules (``/ISAPI/System/Holidays``)."""

    id: int
    name: str | None
    enabled: bool
    start: date | None = None
    end: date | None = None


@dataclass(frozen=True, slots=True)
class AlarmServer:
    """Where the device posts its events over HTTP (``/ISAPI/Event/notification/httpHosts``)."""

    id: int
    host: str | None
    port: int | None
    path: str = "/"
    protocol: str = "http"
    """``http`` or ``https``."""


HEALTHY_DISK_STATUSES: Final = frozenset({"ok", "normal", "idle", "sleeping"})
"""The statuses of a disk that works: recorders spin idle disks down (``idle``, ``sleeping``)."""


@dataclass(frozen=True, slots=True)
class Disk:
    """A disk the device records on: a local one, or a NAS (``/ISAPI/ContentMgmt/Storage``)."""

    id: int
    name: str | None
    nas: bool
    status: str | None
    """As the device says it, in lower case: ``ok``, ``unformatted``, ``error``…"""
    capacity_mb: int | None
    free_mb: int | None

    @property
    def healthy(self) -> bool:
        """Tell whether the disk works: idle and sleeping disks too (``HEALTHY_DISK_STATUSES``)."""
        return self.status in HEALTHY_DISK_STATUSES


@dataclass(frozen=True, slots=True)
class ProxyChannel:
    """A camera reached through a recorder's input proxy channel."""

    id: int
    name: str | None
    address: str | None
    model: str | None
    serial: str | None
    firmware: str | None
    online: bool | None = None
    """Whether the recorder reaches the camera now; None when its status does not say."""
    channel: int | None = None
    """The recorder's channel that streams it (its streams' ids over 100: 101 is 1); None
    when its status does not say."""


@dataclass(frozen=True, slots=True)
class Clock:
    """The time a device keeps (``/ISAPI/System/time``): what it stamps its events and pictures with."""

    mode: str
    """How it is set, in lower case: ``ntp`` (from a time server), ``manual``…"""
    local_time: datetime | None
    """Its time when it was read, with its offset from UTC; None when it gives no offset."""
    time_zone: str | None
    """Its time zone, as the device writes it (POSIX: ``CST-1:00:00DST01:00:00,M3.5.0…``)."""

    def ahead_of(self, now: datetime) -> timedelta | None:
        """Return how far the device's time is ahead of ``now`` (behind when negative)."""
        return self.local_time - now if self.local_time is not None else None
