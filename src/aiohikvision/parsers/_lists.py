"""Replacing the entries of a list inside a device's document, the rest of it left as it came."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable


def refill(text: str, name: str, entries: Callable[[str], str]) -> str | None:
    """Return the document with the entries of its first list ``name`` replaced; None when it has none.

    ``entries`` is given the namespace prefix of the list (``"hik:"``, ``""`` for none) and returns
    the new entries, written with it. The attributes of the list stay, and a list that closes
    itself is opened.
    """
    prefix = r"(?:[\w.-]+:)?"
    found = re.search(
        rf"<(?P<tag>(?P<prefix>{prefix}){name})(?P<attributes>(?:\s[^<>]*?)?)\s*"
        rf"(?:/>|>.*?</{prefix}{name}\s*>)",
        text,
        re.DOTALL | re.IGNORECASE,
    )
    if found is None:
        return None
    tag = found["tag"]
    filled = f"<{tag}{found['attributes']}>{entries(found['prefix'])}</{tag}>"
    return text[: found.start()] + filled + text[found.end() :]
