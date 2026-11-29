"""What a device says of itself beyond its identity: its protocols, holidays, alarm servers, disks."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date  # the dataclasses read their annotations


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


@dataclass(frozen=True, slots=True)
class ProxyChannel:
    """A camera reached through a recorder's input proxy channel."""

    id: int
    name: str | None
    address: str | None
    model: str | None
    serial: str | None
    firmware: str | None
