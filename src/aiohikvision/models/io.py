"""The alarm inputs and relay outputs of a device."""

from __future__ import annotations

from dataclasses import dataclass

from aiohikvision.models._coded import CodedEnum, coded


@coded(INPUT=1, OUTPUT=2)
class PortKind(CodedEnum):
    """Whether a port reads an alarm (input) or drives a relay (output)."""

    INPUT = "input"
    OUTPUT = "output"


@dataclass(frozen=True, slots=True)
class Port:
    """An alarm input or a relay output."""

    kind: PortKind
    """Whether it is an input or an output."""
    id: int
    """Its id on the device, from 1: the one its commands name."""
    name: str | None = None
    """The name the device gives it, when it gives one."""
    proxy: bool = False
    """Reached through the recorder (``/ISAPI/ContentMgmt/IOProxy``): a port of one of its cameras."""
    channel: str | None = None
    """The camera channel of a proxied port, when the recorder identifies one."""

    def __str__(self) -> str:
        """Show the kind and the id: "output 1"."""
        return f"{self.kind} {self.id}"
