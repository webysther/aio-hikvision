"""The alarm inputs and relay outputs of a device, and their state."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from aiohikvision.models.io import Port, PortKind

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.xmlview import XmlNode

SYSTEM_IO: Final = "/ISAPI/System/IO"
IO_PROXY: Final = "/ISAPI/ContentMgmt/IOProxy"
"""The ports a recorder reaches on its cameras."""

FOLDERS: Final = {PortKind.INPUT: "inputs", PortKind.OUTPUT: "outputs"}

ACTIVE_STATES: Final = frozenset({"active", "high"})
INACTIVE_STATES: Final = frozenset({"inactive", "low"})
PROXY_CHANNEL_DIVISOR: Final = 100
STATUS_ID_BY_KIND: Final = {PortKind.INPUT: "inputIOPortID", PortKind.OUTPUT: "outputIOPortID"}
"""Where an ``IOPortStatus`` without ``ioPortID`` (the element devices write) names its port."""


def parse_ports(document: XmlNode | None, kind: PortKind, *, proxy: bool = False) -> tuple[Port, ...]:
    """Return the ports of a list of inputs or outputs (``IOInputPort``, ``IOProxyOutputPort``…)."""
    if document is None:
        return ()
    element = ("IOProxy" if proxy else "IO") + ("InputPort" if kind is PortKind.INPUT else "OutputPort")
    return tuple(
        Port(
            kind,
            number,
            node.text("name") or None,
            proxy,
            str(number // PROXY_CHANNEL_DIVISOR) if proxy and number >= PROXY_CHANNEL_DIVISOR else None,
        )
        for node in document.all(element)
        if (number := node.numeric("id"))
    )


def parse_state(document: XmlNode | None) -> bool | None:
    """Return whether one port is active (``IOPortStatus``); None when it does not say."""
    if document is None:
        return None
    return _active(document.text("ioState"))


def parse_states(document: XmlNode | None) -> dict[tuple[PortKind, int], bool]:
    """Return whether each port of a list of states (``/ISAPI/System/IO/status``) is active."""
    if document is None:
        return {}
    states = {}
    for node in document.all("IOPortStatus"):
        kind = PortKind.OUTPUT if (node.text("ioPortType") or "").lower() == "output" else PortKind.INPUT
        number = node.numeric("ioPortID") or node.numeric(STATUS_ID_BY_KIND[kind])
        active = _active(node.text("ioState"))
        if number and active is not None:
            states[kind, number] = active
    return states


def parse_armed(document: XmlNode | None) -> dict[str, bool]:
    """Return which alarm inputs are armed, keyed by their id."""
    if document is None:
        return {}
    return {
        str(number): enabled
        for node in document.all("IOInputPort")
        if (number := node.numeric("id")) and (enabled := node.flag("enabled")) is not None
    }


def _active(state: str | None) -> bool | None:
    """Return whether an ``ioState`` is active (``active``, ``high``); None for a state it is not."""
    written = (state or "").lower()
    return True if written in ACTIVE_STATES else False if written in INACTIVE_STATES else None


def output_command(*, on: bool) -> str:
    """Return the document that drives a relay output high (on) or low."""
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<IOPortData version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">'
        f"<outputState>{'high' if on else 'low'}</outputState></IOPortData>"
    )


def port_path(port: Port) -> str:
    """Return where a port is: ``/ISAPI/System/IO/outputs/1``."""
    return f"{IO_PROXY if port.proxy else SYSTEM_IO}/{FOLDERS[port.kind]}/{port.id}"
