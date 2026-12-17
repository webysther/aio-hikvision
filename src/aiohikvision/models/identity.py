"""Who a device is: what ``/ISAPI/System/deviceInfo`` says about it."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from aiohikvision.models.firmware import Firmware

DOOR_STATION_MODELS: Final = ("DS-KD", "DS-KV", "DS-KB")
"""The start of the models of Hikvision's door stations: modular, villa, doorbells. Some say
``Talkback`` or ``EmbeddedNetVIS`` (a DS-KD8003-IME1 on V2.0.8, a DS-KB6403-WIP on V1.4.62)."""
INDOOR_STATION_MODELS: Final = ("DS-KH",)
"""The start of the models of Hikvision's indoor stations, which say ``VIS`` as a door station does,
or ``DVR`` (a DS-KH6320-WTE1 on V2.2.24, a DS-KH8350-WTE1 on V2.1.20)."""
RECORDER_MODELS: Final = ("DS-7", "DS-8", "DS-9", "IDS-7", "IDS-9", "HWN-", "NVR-", "ERI-K")
"""The start of the models of recorders, Hikvision's and its other brands' (HiWatch, HiLook), some
of which say ``IPC`` (a DS-7616NI-E2/16P on V3.4.96, an iDS-7208HUHI-M1/S on V4.26.131)."""
DOOR_STATION_SUB_TYPES: Final = frozenset({"doorstation", "villadoorstation"})
"""The ``subDeviceType`` of a door station, in lower case: modular or villa."""
INDOOR_STATION_SUB_TYPE: Final = "indoor"
"""The ``subDeviceType`` of an indoor station, which says ``VIS`` (a DS-KH6320-WTE1 on V2.2.100)."""
ALARM_PANEL_MODELS: Final = ("DS-PWA", "DS-PHA")
"""The start of the models of Hikvision's alarm panels: the AX PRO and AX Hub (a DS-PWA64-L-WE on
V1.2.9, a DS-PWA32-HG on V1.0.8) and the hybrid ones (a DS-PHA20-P on V1.3.2)."""
ALARM_PANEL_TYPES: Final = frozenset({"pwa", "pha"})
"""The ``deviceType`` of an alarm panel, in lower case: ``PWA`` or ``PHA``, as the panels above write it."""
INTERCOM_TYPES: Final = ("vis", "talkback")
"""Words of the ``deviceType`` of a video intercom, in lower case: ``VIS``, ``Vis``, ``EmbeddedNetVIS``
(older doorbells and indoor stations), ``Talkback`` (a DS-KD8003-IME1 on V2.0.8)."""


def _starts_with(model: str | None, families: tuple[str, ...]) -> bool:
    """Whether a model starts with one of these, in any case (``iDS-7`` or ``IDS-7``)."""
    return (model or "").strip().upper().startswith(families)


def says_indoor_station(sub_type: str | None, model: str | None) -> bool:
    """Whether a device says it is an indoor station: its ``subDeviceType``, else its model."""
    written = (sub_type or "").strip().lower()
    if written in DOOR_STATION_SUB_TYPES:
        return False
    return written == INDOOR_STATION_SUB_TYPE or _starts_with(model, INDOOR_STATION_MODELS)


def says_door_station(device_type: str | None, sub_type: str | None, model: str | None) -> bool:
    """Whether a device says it is a door station: its ``subDeviceType``, model or ``deviceType``.

    An indoor station is none, though it says ``VIS`` as a door station does.
    """
    if (sub_type or "").strip().lower() in DOOR_STATION_SUB_TYPES:
        return True
    if says_indoor_station(sub_type, model):
        return False
    written = (device_type or "").strip().lower()
    return _starts_with(model, DOOR_STATION_MODELS) or any(word in written for word in INTERCOM_TYPES)


def says_alarm_panel(device_type: str | None, model: str | None) -> bool:
    """Whether a device says it is an alarm panel: its ``deviceType``, else the start of its model.

    Only the whole ``deviceType`` counts, never a word inside another one.
    """
    return (device_type or "").strip().lower() in ALARM_PANEL_TYPES or _starts_with(model, ALARM_PANEL_MODELS)


def recorder_model(model: str | None) -> bool:
    """Whether a model is a recorder's, whatever its ``deviceType`` says."""
    return _starts_with(model, RECORDER_MODELS)


@dataclass(frozen=True, slots=True)
class Identity:
    """Who a device is.

    ``serial`` and ``mac`` identify it; ``device_id`` is the ``deviceID`` it reports (a UUID
    on recent firmware, a short text on older ones), kept as it is for consumers whose
    identifiers were built from it. ``sub_type`` refines ``device_type`` (``doorStation`` for
    a ``VIS``); ``locks``, ``inputs``, ``outputs`` and ``relays`` are the electric locks, alarm
    inputs and outputs and relays it says it has, None where it does not say.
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
    inputs: int | None = None
    """How many alarm inputs it says it has (``alarmInNum``: the zones of an indoor station);
    None when it does not say."""
    relays: int | None = None
    """How many relays it says it drives (``relayNum``); None when it does not say."""

    @property
    def stable_id(self) -> str:
        """Return the serial (or the MAC) without separators, in lower case: for identifiers."""
        return "".join(ch for ch in (self.serial or self.mac or "") if ch.isalnum()).lower()
