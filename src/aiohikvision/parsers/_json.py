"""The values of a JSON document, read whichever way a device writes them.

Devices write the same value in more than one way, from one firmware to the next: a number or
its digits (``3``, ``"3"``), a flag, its text or a digit (``true``, ``"true"``, ``1``). Each
function here takes a value of any type and returns None for one that is not what it reads, so
that an odd value leaves one field unknown and not the whole document unread.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Mapping

_FLAGS: Final = {"true": True, "1": True, "false": False, "0": False}


def text(value: object) -> str | None:
    """Return a text without the spaces around it, or a number as one; None when empty, and for a flag."""
    if isinstance(value, bool) or not isinstance(value, str | int | float):
        return None
    return str(value).strip() or None


def flag(value: object) -> bool | None:
    """Return a flag, written as one, as its text or as a digit."""
    return value if isinstance(value, bool) else _FLAGS.get((text(value) or "").lower())


def integer(value: object) -> int | None:
    """Return a whole number, written as one or as text; a decimal is truncated, a flag is none."""
    try:
        return int(text(value) or "")
    except ValueError:
        found = number(value)
        return None if found is None else int(found)


def number(value: object) -> float | None:
    """Return a number, written as one or as text; a flag is none, and so are NaN and infinity."""
    try:
        found = float(text(value) or "")
    except ValueError:
        return None
    return found if math.isfinite(found) else None


def known[E](table: Mapping[str, E], value: object, other: E) -> E | None:
    """Return the member a spelling names, whatever its case; ``other`` when unknown, None for none."""
    written = text(value)
    return None if written is None else table.get(written.lower(), other)
