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
    """The port it listens on."""
    enabled: bool
    """Whether the device accepts it; True when the document does not say."""


@dataclass(frozen=True, slots=True)
class Holiday:
    """A holiday of the device's schedules (``/ISAPI/System/Holidays``)."""

    id: int
    """The holiday's number in the list, from 1."""
    name: str | None
    """Its name as set on the device; None when it has none."""
    enabled: bool
    """Whether the schedules treat it as a holiday."""
    start: date | None = None
    """Its first day; None when the device gives none or no ISO date."""
    end: date | None = None
    """Its last day; None when the device gives none or no ISO date."""


@dataclass(frozen=True, slots=True)
class AlarmServer:
    """Where the device posts its events over HTTP (``/ISAPI/Event/notification/httpHosts``)."""

    id: int
    """The server's number in the device's list, from 1."""
    host: str | None
    """Its IP address or, without one, its host name; None when the device has neither."""
    port: int | None
    """Its port; None when the device gives none."""
    path: str = "/"
    """The path the events are posted to."""
    protocol: str = "http"
    """``http`` or ``https``."""


HEALTHY_DISK_STATUSES: Final = frozenset({"ok", "normal", "idle", "sleeping"})
"""The statuses of a disk that works: recorders spin idle disks down (``idle``, ``sleeping``)."""


@dataclass(frozen=True, slots=True)
class Disk:
    """A disk the device records on: a local one, or a NAS (``/ISAPI/ContentMgmt/Storage``)."""

    id: int
    """The disk's number on the device, from 1."""
    name: str | None
    """Its name (``hddName``) or, for a NAS, its address; None when the device gives neither."""
    nas: bool
    """Whether it is a network disk rather than one inside the device."""
    status: str | None
    """As the device says it, in lower case: ``ok``, ``unformatted``, ``error``…"""
    capacity_mb: int | None
    """Its size in megabytes; None when the device does not say."""
    free_mb: int | None
    """Its free space in megabytes; None when the device does not say."""
    path: str | None = None
    """The folder a NAS shares (``/volume1/cameras``); None for a local disk."""

    @property
    def healthy(self) -> bool:
        """Tell whether the disk works: idle and sleeping disks too (``HEALTHY_DISK_STATUSES``)."""
        return self.status in HEALTHY_DISK_STATUSES


@dataclass(frozen=True, slots=True)
class ProxyChannel:
    """A camera reached through a recorder's input proxy channel."""

    id: int
    """The recorder's input channel, from 1."""
    name: str | None
    """The channel's name on the recorder; None when it has none."""
    address: str | None
    """The camera's IP address; None when the recorder does not say."""
    model: str | None
    """The camera's model; None when the recorder does not say."""
    serial: str | None
    """The camera's serial number; None when the recorder does not say."""
    firmware: str | None
    """The camera's firmware version; None when the recorder does not say."""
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
