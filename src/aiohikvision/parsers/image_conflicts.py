"""Image settings that exclude each other, and choices written with their switch (pure).

Some features of a picture cannot be on together: highlight compensation (HLC) with wide
dynamic range (WDR) or defog, WDR with backlight compensation (BLC). A camera checks a change
against what is on now, not against the document it is sent, and refuses it with a
``subStatusCode`` that names what is in the way. :data:`CONFLICTS` says, for each of those
refusals, which features to switch off to make room; :func:`blockers` reads it. Each feature is
switched off in a write of its own (:data:`FEATURES`), then the change is tried again.

A few choices come with a switch of their own in the same section (BLC's area and
``BLC/enabled``): the camera's page shows them as one control, with an off option, and the
camera leaves the choice out of its document while the switch is off. :func:`linked_edits`
writes the two together.

Paths are ``Section/element`` (``WDR/mode``, ``HLC/enabled``), as the channel's image document
nests them; they are matched without regard to case, and written as given.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Final


class Feature(StrEnum):
    """A feature of the picture that excludes others."""

    WDR = "wdr"
    """Wide dynamic range."""
    HLC = "hlc"
    """Highlight compensation."""
    BLC = "blc"
    """Backlight compensation."""
    DEFOG = "defog"
    """Defog (``Dehaze``)."""


@dataclass(frozen=True, slots=True)
class Toggle:
    """How a feature is switched off, and the elements whose change switches it on."""

    path: str
    """The element that switches it off, as the device spells it: ``WDR/mode``."""
    off: str
    """The value of :attr:`path` that switches it off: ``close``, ``false``."""
    on_paths: frozenset[str]
    """The elements, in lower case, whose change may switch it on (its switch, its mode)."""


FEATURES: Final[dict[Feature, Toggle]] = {
    Feature.WDR: Toggle("WDR/mode", "close", frozenset({"wdr/mode"})),
    Feature.HLC: Toggle("HLC/enabled", "false", frozenset({"hlc/enabled", "hlc/hlcmode"})),
    Feature.BLC: Toggle("BLC/enabled", "false", frozenset({"blc/enabled", "blc/blcmode"})),
    Feature.DEFOG: Toggle("Dehaze/DehazeMode", "close", frozenset({"dehaze/dehazemode"})),
}
"""Each feature that excludes others: how it is switched off, and what switches it on."""


@dataclass(frozen=True, slots=True)
class Conflict:
    """A refusal of a change for a feature in the way, and the features to switch off for it."""

    refusal: str
    """The ``subStatusCode`` of the refusal, as cameras write it: ``MutexWithWDR``."""
    blockers: tuple[Feature, ...]
    """The features to switch off before the change is tried again."""
    changing: Feature | None = None
    """The feature whose change this row is for; None for a change of any other setting."""


CONFLICTS: Final[tuple[Conflict, ...]] = (
    # The feature named stays on and blocks whatever is changed.
    Conflict("WDRNotDisable", (Feature.WDR,)),
    Conflict("HLCNotDisable", (Feature.HLC,)),
    Conflict("BLCNotDisable", (Feature.BLC,)),
    # The same code both ways: something switched on while WDR is on, or WDR switched on while
    # BLC or HLC is on.
    Conflict("MutexWithWDR", (Feature.BLC, Feature.HLC), Feature.WDR),
    Conflict("MutexWithWDR", (Feature.WDR,)),
    # HLC against WDR and defog. Some firmware (DS-2CD2385G1) answers one code per direction,
    # others the first for both. Only a change of one of the three is resolved: for any other
    # setting the camera complains about a state the caller did not make.
    *(
        row
        for refusal in ("HLCMutexWDROrDehaze", "WDROrDehazeMutexHLC")
        for row in (
            Conflict(refusal, (Feature.WDR, Feature.DEFOG), Feature.HLC),
            Conflict(refusal, (Feature.HLC,), Feature.WDR),
            Conflict(refusal, (Feature.HLC,), Feature.DEFOG),
        )
    ),
)
"""Which refusal is resolved by switching off which features, by the feature being changed."""

OFF_OPTION: Final = "close"
"""The option of a choice that switches its feature off, in lower case (``CLOSE``, ``close``)."""

LINKED: Final[dict[str, str]] = {
    "blc/blcmode": "BLC/enabled",
    "hlc/hlcmode": "HLC/enabled",
    "imageflip/imageflipstyle": "ImageFlip/enabled",
}
"""The choices written with a switch of their section, by their path in lower case: the switch.

The image flip has no off option, but its camera leaves the direction out while the flip is off
and refuses the flip switched on without one: the two are written together too."""


def feature_of(path: str) -> Feature | None:
    """Return the feature a change of ``path`` may switch on; None for any other setting."""
    lowered = path.lower()
    return next((feature for feature, toggle in FEATURES.items() if lowered in toggle.on_paths), None)


def blockers(refusal: str, path: str) -> tuple[Feature, ...] | None:
    """Return the features to switch off so that the change of ``path`` the device refused goes through.

    The row of the feature being changed first, then the row for any setting. None when the
    refusal is not a conflict this table resolves, or when only the feature being changed
    itself is named: switching it off would undo the change.
    """
    changing = feature_of(path)
    rows = [row for row in CONFLICTS if row.refusal.lower() == refusal.lower()]
    row = next((row for row in rows if changing is not None and row.changing is changing), None)
    if row is None:
        row = next((row for row in rows if row.changing is None), None)
    if row is None:
        return None
    found = tuple(feature for feature in row.blockers if feature is not changing)
    return found or None


def is_off(value: str) -> bool:
    """Whether the value of a choice switches its feature off."""
    return value.strip().lower() == OFF_OPTION


def flag_of(path: str) -> str | None:
    """Return the switch written with the choice at ``path``; None for a choice without one."""
    return LINKED.get(path.lower())


def linked_edits(path: str, value: str, now: str | None, flag_now: str | None) -> dict[str, str] | None:
    """Return the elements to write so that ``path`` reads ``value``: the choice, with its switch.

    ``now`` and ``flag_now`` are what the device holds of the choice and of its switch (None
    when its document lacks them). The switch follows the choice when they are one control: an
    off option switches it off; any other value switches it on when the choice was off or left
    out, as it is while the switch is off. A choice the device holds while its switch is off
    (a door station's BLC area) is a control of its own: its switch is left alone. A choice
    left out is added after its switch when it switches the feature on.

    Empty when there is nothing to change; None when the element is missing and cannot be
    added (its mode is not the active one).
    """
    flag = flag_of(path)
    if flag is None or flag_now is None:
        return None if now is None else {path: value}
    edits: dict[str, str] = {}
    switched: str | None = None
    if is_off(value):
        switched = "false"
    elif now is None or is_off(now):
        switched = "true"
    if now is not None or not is_off(value):
        edits[path] = value
    if switched is not None and switched != flag_now.strip().lower():
        edits[flag] = switched
    return edits
