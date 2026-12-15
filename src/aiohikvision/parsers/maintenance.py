"""How a device is kept: its time servers, weekly restart, switches, firmware, serial ports and language."""

from __future__ import annotations

import re
from datetime import datetime, time
from typing import TYPE_CHECKING, Any, Final

from aiohikvision.models.maintenance import (
    AutoRestart,
    FirmwareUpdate,
    HardwareSwitch,
    Language,
    SerialPort,
    TimeServer,
    UpgradeProgress,
    UpgradeState,
)
from aiohikvision.parsers.hosts import parse_host

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.xmlview import XmlNode

TIME_ZONE: Final = "/ISAPI/System/time/timeZone"
TIME_SERVERS: Final = "/ISAPI/System/time/ntpServers"
AUTO_RESTART: Final = "/ISAPI/System/autoMaintenance?format=json"
AUTO_RESTART_ROOT: Final = "AutoMaintenance"
HARDWARE: Final = "/ISAPI/System/Hardware"
HARDWARE_DEFOG: Final = "/ISAPI/System/Hardware/defog"
"""The defogging alone, for a device whose ``Hardware`` does not list it."""
FIRMWARE_VERSION: Final = "/ISAPI/System/onlineUpgrade/version"
FIRMWARE_SERVER: Final = "/ISAPI/System/onlineUpgrade/server"
ONLINE_UPGRADE_STATUS: Final = "/ISAPI/System/onlineUpgrade/status"
UPGRADE_STATUS: Final = "/ISAPI/System/upgradeStatus"
SERIAL_PORTS: Final = "/ISAPI/System/Serial/ports"
LANGUAGE: Final = "/ISAPI/System/DeviceLanguage"
LANGUAGE_CAPABILITIES: Final = "/ISAPI/System/DeviceLanguage/capabilities"

HARDWARE_ELEMENTS: Final = {
    HardwareSwitch.INFRARED_LIGHT: "IrLightSwitch/mode",
    HardwareSwitch.STATUS_LED: "LED/enabled",
    HardwareSwitch.AUTO_BACK_FOCUS: "ABF/enabled",
    HardwareSwitch.DEFOG: "Defog/enabled",
    HardwareSwitch.SUPPLEMENT_LIGHT: "SupplementLight/enabled",
    HardwareSwitch.DEICING: "Deicing/enabled",
    HardwareSwitch.MANUAL_DEICING: "ManualDeicing/enabled",
}
"""The element of ``HardwareService`` that holds each switch."""
_OPEN: Final = "open"
"""What the infrared light's ``mode`` says when it is on; ``close`` when it is off."""

_UPGRADE_STATES: Final = {
    "notupgrade": UpgradeState.IDLE,
    "upgrading": UpgradeState.UPGRADING,
    "successful": UpgradeState.SUCCEEDED,
    "languagemismatch": UpgradeState.WRONG_LANGUAGE,
    "writeflasherror": UpgradeState.WRITE_FAILED,
    "packagetypemismatch": UpgradeState.WRONG_PACKAGE,
    "packageversionmismatch": UpgradeState.WRONG_VERSION,
    "netunreachable": UpgradeState.NETWORK_UNREACHABLE,
    "unknownerror": UpgradeState.FAILED,
}

_TIME_OF_DAY: Final = re.compile(r"(\d{2}:\d{2})(:\d{2})?")
"""A time of the day, alone (``03:00``) or inside a date and time (``2026-01-01T03:00:00``)."""
_WEEKDAYS: Final = range(1, 8)


# ----------------------------------------------------------------- time


def parse_time_servers(document: XmlNode | None) -> tuple[TimeServer, ...]:
    """Return the time servers of an ``NTPServerList``, or the one of an ``NTPServer``."""
    if document is None:
        return ()
    nodes = [document] if document.name == "NTPServer" else document.all("NTPServer")
    return tuple(
        TimeServer(number, parse_host(node), node.numeric("portNo"), node.numeric("synchronizeInterval"))
        for node in nodes
        if (number := node.numeric("id"))
    )


def local_time_text(moment: datetime, written: str | None) -> str:
    """Write a moment as a device writes its ``localTime``: in the offset of ``written``, its time now.

    A device that writes no offset gets the date and time of ``moment`` in its own zone, without one.
    """
    try:
        offset = datetime.fromisoformat(written or "").tzinfo
    except ValueError:
        offset = None
    local = moment.astimezone(offset) if offset is not None else moment.replace(tzinfo=None)
    return local.isoformat(timespec="seconds")


# -------------------------------------------------------- weekly restart


def auto_restart_of(document: object) -> dict[str, Any]:
    """Return the members of the ``AutoMaintenance`` a document holds; empty when it holds none."""
    body = document.get(AUTO_RESTART_ROOT) if isinstance(document, dict) else None
    return body if isinstance(body, dict) else {}


def parse_auto_restart(body: dict[str, Any]) -> AutoRestart | None:
    """Return the weekly restart of an ``AutoMaintenance``; None when the device has none."""
    if not body:
        return None
    day = str(body.get("dayOfWeek"))
    weekday = int(day) if day.isdecimal() and int(day) in _WEEKDAYS else None
    return AutoRestart(_true(body.get("enabled")), weekday, _time_of_day(body.get("rebootTime")))


def auto_restart_edits(
    body: dict[str, Any], *, enabled: bool | None, weekday: int | None, at: time | None
) -> dict[str, Any]:
    """Return the members of an ``AutoMaintenance`` to change, each written as the device writes it.

    A flag or a number it writes as text stays text, and its time keeps its form: with the date
    or the seconds around it, if it has them.
    """
    edits: dict[str, Any] = {}
    if enabled is not None:
        edits["enabled"] = str(enabled).lower() if isinstance(body.get("enabled"), str) else enabled
    if weekday is not None:
        edits["dayOfWeek"] = str(weekday) if isinstance(body.get("dayOfWeek"), str) else weekday
    if at is not None:
        edits["rebootTime"] = _with_time_of_day(str(body.get("rebootTime") or ""), at)
    return edits


def _true(value: object) -> bool:
    """Return a flag a device wrote as a boolean or as text."""
    return value is True or str(value).lower() in {"true", "1"}


def _time_of_day(written: object) -> time | None:
    """Return the time of the day in a text; None when it holds none."""
    found = _TIME_OF_DAY.search(str(written))
    try:
        return time.fromisoformat(found[0]) if found else None
    except ValueError:
        return None


def _with_time_of_day(written: str, at: time) -> str:
    """Return a text with its time of the day replaced, with seconds only if it had them."""
    found = _TIME_OF_DAY.search(written)
    if found is None:
        return at.isoformat(timespec="seconds")
    text = at.isoformat(timespec="seconds" if found[2] else "minutes")
    return written[: found.start()] + text + written[found.end() :]


# ------------------------------------------------------------- hardware


def parse_hardware(document: XmlNode | None) -> dict[HardwareSwitch, bool]:
    """Return the switches a ``HardwareService`` holds, and whether each is on."""
    if document is None:
        return {}
    return {
        switch: text.lower() == _OPEN if switch is HardwareSwitch.INFRARED_LIGHT else _true(text)
        for switch, element in HARDWARE_ELEMENTS.items()
        if (text := document.text(element))
    }


def hardware_value(switch: HardwareSwitch, *, on: bool) -> str:
    """Return what the element of a switch says when it is on, or off."""
    if switch is HardwareSwitch.INFRARED_LIGHT:
        return _OPEN if on else "close"
    return "true" if on else "false"


# ------------------------------------------------------------- firmware


def parse_firmware_update(version: XmlNode | None, server: XmlNode | None) -> FirmwareUpdate | None:
    """Return the firmware offered, from ``OnlineUpgradeVersion`` and ``OnlineUpgradeServer``."""
    if version is None:
        return None
    offered = version.text("newVersion")
    available = version.flag("newVersionAvailable", default=offered is not None) is True
    return FirmwareUpdate(
        available,
        offered if available else None,
        version.text("changeLog") if available else None,
        server.flag("connectStatus") if server is not None else None,
    )


def parse_upgrade(status: XmlNode | None, online: XmlNode | None) -> UpgradeProgress | None:
    """Return how far an upgrade is, from ``upgradeStatus`` and ``OnlineUpgradeStatus``.

    The first says whether any upgrade runs; the second how the one a device downloaded by
    itself goes, or ended. None when the device sent neither.
    """
    if status is not None and status.flag("upgrading"):
        return UpgradeProgress(UpgradeState.UPGRADING, status.numeric("percent"))
    said = online.text("status") if online is not None else None
    if online is not None and said:
        return UpgradeProgress(
            _UPGRADE_STATES.get(said.lower(), UpgradeState.OTHER), online.numeric("percent")
        )
    return UpgradeProgress(UpgradeState.IDLE) if status is not None else None


# ------------------------------------------------- serial ports, language


def parse_serial_ports(document: XmlNode | None) -> tuple[SerialPort, ...]:
    """Return the ports of a ``SerialPortList``."""
    if document is None:
        return ()
    return tuple(
        SerialPort(
            id=number,
            enabled=node.flag("enabled"),
            kind=node.text("serialPortType"),
            mode=node.text("workMode") or node.text("rs485WorkMode"),
            baud_rate=node.numeric("baudRate"),
            data_bits=node.numeric("dataBits"),
            parity=node.text("parityType"),
            stop_bits=node.text("stopBits"),
            duplex=node.text("duplexMode"),
            flow_control=node.text("flowCtrl"),
        )
        for node in document.all("SerialPort")
        if (number := node.numeric("id"))
    )


def parse_language(document: XmlNode | None, capabilities: XmlNode | None) -> Language | None:
    """Return the language of a ``DeviceLanguage``, with what its capabilities offer."""
    current = document.text("language") if document is not None else None
    if not current:
        return None
    if capabilities is None:
        return Language(current)
    return Language(
        current,
        tuple(capabilities.options("language")),
        capabilities.flag("deviceReboot"),
        capabilities.flag("upgradeFirmWareEnabled") is True,
    )
