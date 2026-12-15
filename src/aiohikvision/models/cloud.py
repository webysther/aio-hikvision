"""An account of Hikvision's cloud: where it lives, and the devices it has."""

from __future__ import annotations

from dataclasses import dataclass, field

from aiohikvision.models._coded import CodedEnum, coded


@coded(SINGAPORE=1, EUROPE=2, SOUTH_AMERICA=3, NORTH_AMERICA=4, RUSSIA=5)
class CloudRegion(CodedEnum):
    """Where an account of Hik-Connect for Teams was made: its keys work there only."""

    SINGAPORE = "singapore"
    """Singapore and India."""
    EUROPE = "europe"
    SOUTH_AMERICA = "south_america"
    NORTH_AMERICA = "north_america"
    RUSSIA = "russia"


@dataclass(frozen=True, slots=True)
class CloudDevice:
    """A device of an account, as the cloud lists it."""

    id: str
    """What the cloud calls it."""
    serial: str | None = field(default=None, repr=False)
    """Its short serial number, the nine characters on its label: ISAPI gives a longer one that ends so."""
    name: str | None = field(default=None, repr=False)
    """The name it was given in the account."""
    category: str | None = None
    """What it is, as the cloud writes it (``encodingDevice`` for cameras and recorders,
    ``videoIntercomDevice``, ``accessControllerDevice``, ``alarmDevice``…)."""
    model: str | None = None
    """Its model."""
    version: str | None = None
    """Its firmware, as the cloud writes it."""
    online: bool | None = None
    """Whether the cloud reaches it; None when it does not say."""

    def is_called(self, wanted: str) -> bool:
        """Return whether a text names the device: its id, or its serial number, short or long."""
        return wanted == self.id or bool(self.serial and wanted.upper().endswith(self.serial.upper()))
