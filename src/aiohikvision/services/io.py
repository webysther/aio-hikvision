"""The alarm inputs and relay outputs of a device."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from aiohikvision.models.io import Port, PortKind
from aiohikvision.parsers.io import (
    FOLDERS,
    IO_PROXY,
    SYSTEM_IO,
    output_command,
    parse_armed,
    parse_ports,
    parse_state,
    parse_states,
    port_path,
)
from aiohikvision.services._switch import switch
from aiohikvision.uncovered import not_yet

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink


class IO:
    """The alarm inputs and relay outputs of a device, a recorder's cameras' too."""

    def __init__(self, link: IsapiLink) -> None:
        """Talk to the device through its link."""
        self.link = link

    async def ports(self) -> tuple[Port, ...]:
        """Return every input, then every output; a recorder adds those of its cameras."""
        lists = [
            (f"{root}/{FOLDERS[kind]}", kind, root == IO_PROXY)
            for kind in PortKind
            for root in (SYSTEM_IO, IO_PROXY)
        ]
        documents = await asyncio.gather(*(self.link.read_xml(path, optional=True) for path, _, _ in lists))
        return tuple(
            port
            for document, (_, kind, proxy) in zip(documents, lists, strict=True)
            for port in parse_ports(document, kind, proxy=proxy)
        )

    async def states(self, ports: tuple[Port, ...]) -> dict[Port, bool]:
        """Return whether each port is active, in one request when the device lists them all."""
        listed = parse_states(await self.link.read_xml(f"{SYSTEM_IO}/status", optional=True))
        if listed:
            return {port: listed[port.kind, port.id] for port in ports if (port.kind, port.id) in listed}
        each = await asyncio.gather(
            *(self.link.read_xml(f"{port_path(port)}/status", optional=True) for port in ports)
        )
        return {
            port: active
            for port, document in zip(ports, each, strict=True)
            if (active := parse_state(document)) is not None
        }

    async def switch(self, port: Port, *, on: bool) -> None:
        """Drive a relay output high (on) or low."""
        await self.link.write_xml(f"{port_path(port)}/trigger", output_command(on=on))

    async def armed(self) -> dict[str, bool] | None:
        """Return whether each alarm input is armed, or None when the device does not answer."""
        document = await self.link.read_xml(f"{SYSTEM_IO}/inputs", optional=True)
        return parse_armed(document) if document is not None else None

    async def arm(self, port: Port, *, on: bool) -> None:
        """Arm an alarm input (its alarms raise events) or disarm it."""
        await switch(self.link, f"{SYSTEM_IO}/inputs/{port.id}", on=on)

    @not_yet("PUT", "/ISAPI/System/IO/outputs/<ID>")
    async def change_output(
        self, port: Port, *, name: str | None = None, resting_high: bool | None = None
    ) -> None:
        """Not implemented yet: change the name of a relay output, or the state it rests in."""
