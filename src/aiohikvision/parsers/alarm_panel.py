"""The state of an alarm panel, from the JSON of ``/ISAPI/SecurityCP/status/``.

Panels are loose with types: a flag may come as ``true`` or ``"true"``, a number as ``3`` or
``"3"``, and a key with a space around it (``" tamperEvident"``). Each value is read for what
it means, whatever its type; anything else is None.
"""

from __future__ import annotations

from typing import Any, Final

from aiohikvision.models.alarm_panel import (
    Arming,
    Battery,
    Connection,
    Links,
    PanelBattery,
    PanelStatus,
    Partition,
    Peripheral,
    PeripheralKind,
    Presence,
    Zone,
)

STATUS_PATH: Final = "/ISAPI/SecurityCP/status/host?format=json"
"""The whole state of the panel in one answer."""
PARTITIONS_PATH: Final = "/ISAPI/SecurityCP/status/subSystems?format=json"
ZONES_PATH: Final = "/ISAPI/SecurityCP/status/zones?format=json"
PERIPHERALS_PATH: Final = "/ISAPI/SecurityCP/status/exDevStatus?format=json"
BATTERIES_PATH: Final = "/ISAPI/SecurityCP/status/batteries?format=json"
LINKS_PATH: Final = "/ISAPI/SecurityCP/status/communication?format=json"

_ARMING: Final = {
    "disarm": Arming.DISARMED,
    "stay": Arming.STAY,
    "away": Arming.AWAY,
    "arming": Arming.ARMING,
}
_PRESENCE: Final = {
    "notrelated": Presence.NOT_LINKED,
    "online": Presence.ONLINE,
    "offline": Presence.OFFLINE,
    "on": Presence.ON,
    "off": Presence.OFF,
    "trigger": Presence.TRIGGERED,
    "breakdown": Presence.FAULT,
    "heartbeatabnormal": Presence.HEARTBEAT_LOST,
}
_CONNECTION: Final = {
    "normal": Connection.CONNECTED,
    "break": Connection.DISCONNECTED,
    "ipconflict": Connection.ADDRESS_CONFLICT,
}
# Each kind of peripheral: its list, the key of each entry, and the key that says wired or wireless.
_PERIPHERAL_LISTS: Final = (
    (PeripheralKind.SIREN, "SirenList", "Siren", "sirenAttrib"),
    (PeripheralKind.KEYPAD, "KeypadList", "Keypad", "keypadAttrib"),
    (PeripheralKind.REPEATER, "RepeaterList", "Repeater", None),
    (PeripheralKind.OUTPUT, "OutputList", "Output", None),
    (PeripheralKind.OUTPUT_MODULE, "OutputModList", "OutputMod", None),
    (PeripheralKind.CARD_READER, "CardReaderList", "CardReader", None),
    (PeripheralKind.EXTENSION_MODULE, "ExtensionList", "ExtensionModule", "moduleAttrib"),
)


def parse_status(document: object) -> PanelStatus:
    """Return the whole state of a panel from ``status/host`` (``AlarmHostStatus``)."""
    status = _section(_clean(document), "AlarmHostStatus")
    host = _section(status, "HostStatus")
    mains = _section(status, "ACPowerStatus")
    return PanelStatus(
        partitions=_partitions(status),
        zones=_zones(status),
        peripherals=_peripherals(_section(status, "ExDevStatus")),
        batteries=_batteries(status),
        links=_links(status.get("CommuniStatus")),
        mains=_connected(mains.get("connect")),
        tampered=_flag(host.get("tamperEvident")),
        temperature=_number(host.get("temperature")),
    )


def parse_partitions(document: object) -> tuple[Partition, ...]:
    """Return the partitions of ``status/subSystems`` (``SubSysList``)."""
    return _partitions(_clean(document))


def parse_zones(document: object) -> tuple[Zone, ...]:
    """Return the zones of ``status/zones`` (``ZoneList``)."""
    return _zones(_clean(document))


def parse_peripherals(document: object) -> tuple[Peripheral, ...]:
    """Return the peripherals of ``status/exDevStatus`` (``ExDevStatus``), sirens first."""
    return _peripherals(_section(_clean(document), "ExDevStatus"))


def parse_batteries(document: object) -> tuple[PanelBattery, ...]:
    """Return the panel's own batteries, from ``status/batteries`` (``BatteryList``)."""
    return _batteries(_clean(document))


def parse_links(document: object) -> Links | None:
    """Return how the panel reaches the outside, from ``status/communication`` (``CommuniStatus``)."""
    cleaned = _clean(document)
    return _links(cleaned.get("CommuniStatus") if isinstance(cleaned, dict) else None)


def _partitions(document: dict[str, Any]) -> tuple[Partition, ...]:
    return tuple(
        Partition(
            number,
            _text(entry.get("name")),
            _lookup(_ARMING, entry.get("arming"), Arming.OTHER),
            _flag(entry.get("alarm")),
            _flag(entry.get("enabled")),
        )
        for entry in _entries(document, "SubSysList", "SubSys")
        if (number := _integer(entry.get("id"))) is not None
    )


def _zones(document: dict[str, Any]) -> tuple[Zone, ...]:
    return tuple(
        Zone(
            number,
            _text(entry.get("name")),
            _lookup(_PRESENCE, entry.get("status"), Presence.OTHER),
            _flag(entry.get("armed")),
            _flag(entry.get("alarm")),
            _flag(entry.get("tamperEvident")),
            _flag(entry.get("bypassed")),
            _flag(entry.get("shielded")),
            _battery(entry),
            _integer(entry.get("signal")),
            _integer(entry.get("temperature")),
            _text(entry.get("detectorType")),
            _text(entry.get("model")),
            _text(entry.get("zoneType")),
        )
        for entry in _entries(document, "ZoneList", "Zone")
        if (number := _integer(entry.get("id"))) is not None
    )


def _peripherals(document: dict[str, Any]) -> tuple[Peripheral, ...]:
    return tuple(
        Peripheral(
            kind,
            number,
            _text(entry.get("name")),
            _lookup(_PRESENCE, entry.get("status"), Presence.OTHER),
            _flag(entry.get("tamperEvident")),
            _wireless(entry.get(attribute)) if attribute else None,
            _battery(entry),
            _integer(entry.get("signal")),
            _text(entry.get("seq")),
            _text(entry.get("model")),
        )
        for kind, list_key, entry_key, attribute in _PERIPHERAL_LISTS
        for entry in _entries(document, list_key, entry_key)
        if (number := _integer(entry.get("id"))) is not None
    )


def _batteries(document: dict[str, Any]) -> tuple[PanelBattery, ...]:
    return tuple(
        PanelBattery(
            number,
            _missing(entry.get("status")),
            _integer(entry.get("percent")),
            _integer(entry.get("voltage")),
        )
        for entry in _entries(document, "BatteryList", "Battery")
        if (number := _integer(entry.get("id"))) is not None
    )


def _links(section: object) -> Links | None:
    if not isinstance(section, dict):
        return None
    return Links(
        wired=_lookup(_CONNECTION, section.get("wired"), Connection.OTHER),
        wifi=_lookup(_CONNECTION, section.get("wifi"), Connection.OTHER),
        wifi_signal=_integer(section.get("wifiSignal")),
        mobile=_lookup(_CONNECTION, section.get("mobile"), Connection.OTHER),
        mobile_signal=_integer(section.get("mobileSignal")),
        cloud=_lookup(_CONNECTION, section.get("cloud"), Connection.OTHER),
    )


def _battery(entry: dict[str, Any]) -> Battery | None:
    """Return a device's battery from ``charge`` and ``chargeValue``; None when it says neither."""
    charge, percent = _text(entry.get("charge")), _integer(entry.get("chargeValue"))
    if charge is None and percent is None:
        return None
    return Battery(None if charge is None else charge.lower() == "lowpower", percent)


def _clean(value: object) -> Any:  # noqa: ANN401  # JSON of any shape
    """Return the document with the spaces around its keys taken away."""
    if isinstance(value, dict):
        return {str(key).strip(): _clean(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_clean(item) for item in value]
    return value


def _section(document: object, key: str) -> dict[str, Any]:
    """Return an object of the document; an empty one when it is missing or not an object."""
    section = document.get(key) if isinstance(document, dict) else None
    return section if isinstance(section, dict) else {}


def _entries(document: object, list_key: str, entry_key: str) -> list[dict[str, Any]]:
    """Return the entries of a list of wrapped entries: ``{"ZoneList": [{"Zone": {...}}]}``."""
    items = document.get(list_key) if isinstance(document, dict) else None
    if not isinstance(items, list):
        return []
    return [
        entry for item in items if isinstance(item, dict) and isinstance(entry := item.get(entry_key), dict)
    ]


def _flag(value: object) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, str) and value.strip().lower() in {"true", "false"}:
        return value.strip().lower() == "true"
    return None


def _integer(value: object) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str):
        try:
            return int(value.strip())
        except ValueError:
            return None
    return None


def _number(value: object) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.strip())
        except ValueError:
            return None
    return None


def _text(value: object) -> str | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def _lookup[E](table: dict[str, E], value: object, other: E) -> E | None:
    """Return the member a spelling names (case ignored); ``other`` for an unknown one, None for none."""
    text = _text(value)
    if text is None:
        return None
    return table.get(text.lower(), other)


def _connected(value: object) -> bool | None:
    state = _lookup(_CONNECTION, value, Connection.OTHER)
    return None if state in (None, Connection.OTHER) else state is Connection.CONNECTED


def _wireless(value: object) -> bool | None:
    text = _text(value)
    return None if text is None or text.lower() not in {"wired", "wireless"} else text.lower() == "wireless"


def _missing(value: object) -> bool | None:
    text = _text(value)
    return None if text is None else text.lower() == "miss"
