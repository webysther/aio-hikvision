"""The settings a device offers: what each one is, its choices or range, its value now.

A setting is known by its key (``brightness``, ``door_open_duration``…), which callers keep:
the integration's entities are named after it. Its kind says how it is shown and written: a
choice among options, a number in a range, a switch, or a text of a length in a range.
"""

from __future__ import annotations

from dataclasses import dataclass

from aiohikvision.models._coded import CodedEnum, coded


@coded(SELECT=1, NUMBER=2, SWITCH=3, TEXT=4)
class SettingKind(CodedEnum):
    """How a setting is shown and written."""

    SELECT = "select"
    """One of the options the device lists."""
    NUMBER = "number"
    """A whole number between the device's minimum and maximum."""
    SWITCH = "switch"
    """On or off."""
    TEXT = "text"
    """A text whose length is between the device's minimum and maximum (a door's name)."""


@dataclass(frozen=True, slots=True)
class SettingSpec:
    """How a setting is read and written: where it is, and of which kind."""

    key: str
    kind: SettingKind
    section: str
    resource: str
    fields: tuple[str, ...]
    """Element paths below the section; the first one present is used (they differ per mode)."""
    enabled_default: bool = False
    seconds: bool = False
    source: str = "image"
    """The family of resources that serves it (``services.settings.SOURCES``)."""


@dataclass(frozen=True, slots=True)
class SettingCapability:
    """What a device supports of one setting: its options, or its range.

    The range of a text is that of its length.
    """

    key: str
    options: tuple[str, ...] = ()
    minimum: int | None = None
    maximum: int | None = None
    labels: tuple[str, ...] = ()
    """Names to show for ``options`` when the device's values are ids (alarm sounds)."""


@dataclass(frozen=True, slots=True)
class SettingValue:
    """The value of a setting now, as the device writes it, and the element it was read from."""

    field: str
    value: str
