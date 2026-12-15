"""What Hikvision's cloud answers about an account, read."""

from __future__ import annotations

from typing import TYPE_CHECKING

from aiohikvision.models.cloud import CloudDevice
from aiohikvision.parsers._json import integer, text

if TYPE_CHECKING:
    from collections.abc import Mapping

ONLINE = 1
"""The ``onlineStatus`` of a device the cloud reaches."""


def parse_devices(page: Mapping[str, object]) -> tuple[CloudDevice, ...]:
    """Return the devices of a page of the list, but any without an id: nothing can be asked of it."""
    listed = page.get("device")
    return tuple(
        device
        for entry in (listed if isinstance(listed, list) else [])
        if isinstance(entry, dict) and (device := _device(entry)) is not None
    )


def _device(entry: Mapping[str, object]) -> CloudDevice | None:
    """Read a device of the list."""
    device_id = text(entry.get("id"))
    if device_id is None:
        return None
    status = integer(entry.get("onlineStatus"))
    return CloudDevice(
        id=device_id,
        serial=text(entry.get("serialNo")),
        name=text(entry.get("name")),
        category=text(entry.get("category")),
        model=text(entry.get("type")),
        version=text(entry.get("version")),
        online=None if status is None else status == ONLINE,
    )
