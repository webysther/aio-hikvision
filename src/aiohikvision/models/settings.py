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
    """The setting's key, which callers keep (``brightness``)."""
    kind: SettingKind
    """How it is shown and written."""
    section: str
    """The element of the picture's document its fields are below (``IrcutFilter``); empty where its
    source finds the fields by itself."""
    resource: str
    """The sub-resource it is read from and written to (``supplementLight``, ``AudioOut``); empty where
    its source has a single resource."""
    fields: tuple[str, ...]
    """Element paths below the section; the first one present is used (they differ per mode)."""
    enabled_default: bool = False
    """Whether a consumer shows it from the start; the others are offered but hidden until enabled."""
    seconds: bool = False
    """Whether its number is a duration in seconds."""
    source: str = "image"
    """The family of resources that serves it (``services.settings.SOURCES``)."""
    tried: bool = True
    """Whether a change of it is known to work on a real device: the log says once when not."""


@dataclass(frozen=True, slots=True)
class SettingCapability:
    """What a device supports of one setting: its options, or its range.

    The range of a text is that of its length.
    """

    key: str
    """The key of the setting (:attr:`SettingSpec.key`)."""
    options: tuple[str, ...] = ()
    """The values it takes, when it is a choice; empty otherwise."""
    minimum: int | None = None
    """The lowest number it takes (of a text, its shortest length); None when it is a choice."""
    maximum: int | None = None
    """The highest number it takes (of a text, its longest length); None when it is a choice."""
    labels: tuple[str, ...] = ()
    """Names to show for ``options`` when the device's values are ids (alarm sounds)."""
    step: int = 1
    """How far apart the numbers it takes are, from ``minimum``: 20 for a sensitivity of 0, 20, 40…
    A number in between is sent as it is: a device that rounds it raises ``VerifyMismatch``."""


@dataclass(frozen=True, slots=True)
class SettingValue:
    """The value of a setting now, as the device writes it, and the element it was read from."""

    field: str
    """The element it was read from, among :attr:`SettingSpec.fields`: the one written back."""
    value: str
    """The value as the device writes it (``true``, ``50``, ``auto``)."""
