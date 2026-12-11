"""Who a device is: what ``/ISAPI/System/deviceInfo`` says about it."""

from __future__ import annotations

from dataclasses import dataclass

from aiohikvision.models.firmware import Firmware


@dataclass(frozen=True, slots=True)
class Identity:
    """Who a device is.

    ``serial`` and ``mac`` identify it; ``device_id`` is the ``deviceID`` it reports (a UUID
    on recent firmware, a short text on older ones), kept as it is for consumers whose
    identifiers were built from it. ``sub_type`` refines ``device_type`` (``doorStation`` for
    a ``VIS``); ``locks`` and ``outputs`` are the electric locks and alarm outputs it says it
    has, None where it does not say.
    """

    serial: str
    """The serial number as the device writes it (``serialNumber``); empty when it gives only a MAC."""
    model: str
    """The model (``DS-KD8003-IME1(B)``…); ``Hikvision device`` when it gives none."""
    name: str
    """The name set on the device; its model when it has none."""
    firmware: Firmware
    """The firmware version and build date."""
    mac: str | None = None
    """The MAC address as the device writes it; None when it gives none."""
    device_type: str | None = None
    """The kind of device as it says it: ``IPCamera``, ``NVR``, ``VIS``…; None when it does not
    say."""
    hardware: str | None = None
    """The hardware version; None when the device does not say."""
    device_id: str | None = None
    """The ``deviceID`` it reports, kept as it is; None when it reports none."""
    sub_type: str | None = None
    """The ``subDeviceType`` that refines ``device_type``; None when it does not say."""
    locks: int | None = None
    """How many electric locks it says it drives; None when it does not say."""
    outputs: int | None = None
    """How many alarm outputs it says it has; None when it does not say."""

    @property
    def stable_id(self) -> str:
        """Return the serial (or the MAC) without separators, in lower case: for identifiers."""
        return "".join(ch for ch in (self.serial or self.mac or "") if ch.isalnum()).lower()
