# Copyright (c) 2026 yannik2480, MIT License
"""Device status (uptime, CPU, memory, reboots), open video sessions, recorder recording."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from aiohikvision.isapi.wire.link import IsapiLink
from aiohikvision.isapi.wire.xmlview import XmlNode

STATUS_PATH = "/ISAPI/System/status"
WORKING_PATH = "/ISAPI/System/workingstatus?format=json"
STREAMING_STATUS_PATH = "/ISAPI/Streaming/status"
# Some firmware puts a Unix timestamp into totalRebootCount; no real counter gets this high.
MAX_REBOOTS = 100_000
# Values in this range (2000-01-01 to 2100-01-01) are read as such a timestamp.
EPOCH_RANGE = (946_684_800, 4_102_444_800)


@dataclass(frozen=True, slots=True)
class DeviceHealth:
    """How a device is doing, from its status (``/ISAPI/System/status``); None where it does not say."""

    uptime_seconds: int | None = None
    """How long since it started, in seconds."""
    cpu_percent: int | None = None
    """How busy its CPU is, in percent."""
    memory_percent: float | None = None
    """How much of its memory is used, in percent to one decimal; only for recorders (cameras
    report memory on an undocumented scale), None otherwise."""
    reboots: int | None = None
    """How many times it has restarted; None when it reports a timestamp in its place."""
    reboots_timestamp: datetime | None = None
    """A timestamp (UTC) the device reported in place of the reboot count, as some firmware
    does; None otherwise."""


def _reboots(raw: float | None) -> tuple[int | None, datetime | None]:
    """Reboot count, or the timestamp some firmware reports in its place."""
    if raw is None or raw < 0:
        return None, None
    if raw <= MAX_REBOOTS:
        return int(raw), None
    if EPOCH_RANGE[0] <= raw < EPOCH_RANGE[1]:
        return None, datetime.fromtimestamp(int(raw), UTC)
    return None, None


def _number(raw: str | None) -> float | None:
    """Return a number of the document; None when it is missing or not a number."""
    try:
        return float(raw) if raw is not None else None
    except ValueError:
        return None


def parse_status(document: XmlNode | None, *, memory_in_mb: bool) -> DeviceHealth | None:
    """Read the status document.

    Recorders report used and available memory in MB, cameras use a different, undocumented
    scale; memory is therefore only given for recorders.
    """
    if document is None:
        return None
    uptime = _number(document.text("deviceUpTime"))
    cpu = _number(document.text("CPUList/CPU/cpuUtilization"))
    reboots, reboots_timestamp = _reboots(_number(document.text("totalRebootCount")))
    memory = None
    if memory_in_mb:
        used = _number(document.text("MemoryList/Memory/memoryUsage"))
        free = _number(document.text("MemoryList/Memory/memoryAvailable"))
        if used is not None and free is not None and used + free > 0:
            memory = round(used / (used + free) * 100, 1)
    if uptime is None and cpu is None and memory is None:
        return None
    return DeviceHealth(
        uptime_seconds=int(uptime) if uptime is not None else None,
        cpu_percent=int(cpu) if cpu is not None else None,
        memory_percent=memory,
        reboots=reboots,
        reboots_timestamp=reboots_timestamp,
    )


async def read_status(link: IsapiLink, *, memory_in_mb: bool) -> DeviceHealth | None:
    """Read the device's uptime, CPU, memory and reboots (:func:`parse_status`).

    ``memory_in_mb`` says whether the device reports its memory in MB (recorders do). None when
    the device does not answer, or says none of its uptime, CPU and memory.
    """
    document = await link.read_xml(STATUS_PATH, optional=True)
    return parse_status(document, memory_in_mb=memory_in_mb)


def parse_session_count(document: XmlNode | None) -> int | None:
    """How many video sessions are open; who has them is :func:`parse_session_clients`'s."""
    if document is None:
        return None
    count = _number(document.text("totalStreamingSessions"))
    return int(count) if count is not None and count >= 0 else None


async def read_session_count(link: IsapiLink) -> int | None:
    """How many clients stream from the device now (RTSP or HTTP); None when it does not say."""
    return parse_session_count(await link.read_xml(STREAMING_STATUS_PATH, optional=True))


def parse_session_clients(document: XmlNode | None) -> tuple[str, ...] | None:
    """Return the address of who has each video session, in the device's order; None when it does not say.

    An address comes again for each session it has. A device with sessions open that names nobody
    does not say.
    """
    count = parse_session_count(document)
    if document is None or count is None:
        return None
    sessions = document.first("StreamingSessionStatusList")
    listed = [
        node.text("clientAddress/ipAddress") or node.text("clientAddress/ipv6Address")
        for node in (sessions.children("StreamingSessionStatus") if sessions is not None else ())
    ]
    clients = tuple(address for address in listed if address)
    return clients if clients or not count else None


async def read_session_clients(link: IsapiLink) -> tuple[str, ...] | None:
    """Read who streams from the device now, by address (:func:`parse_session_clients`)."""
    return parse_session_clients(await link.read_xml(STREAMING_STATUS_PATH, optional=True))


def parse_recording(document: Any) -> dict[str, bool]:
    """Whether each recorder channel is recording right now (``record`` 1 = yes)."""
    status = document.get("WorkingStatus") if isinstance(document, dict) else None
    channels = status.get("ChanStatus") if isinstance(status, dict) else None
    recording: dict[str, bool] = {}
    for item in channels if isinstance(channels, list) else []:
        if isinstance(item, dict) and item.get("chanNo") is not None and "record" in item:
            recording[str(item["chanNo"])] = item["record"] == 1
    return recording


async def read_recording(link: IsapiLink) -> dict[str, bool] | None:
    """Read whether each channel of a recorder is recording now, by channel id.

    None when the device has no working status (it is no recorder).
    """
    document = await link.read_json(WORKING_PATH, optional=True)
    return parse_recording(document) if document is not None else None
