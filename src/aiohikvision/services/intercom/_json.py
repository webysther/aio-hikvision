# Copyright (c) 2026 yannik2480, MIT License
"""Reading the JSON documents of a door station: the values it writes as numbers or digits."""

from __future__ import annotations

from typing import Any


def integer(value: object) -> int | None:
    """Return a number the device wrote as a number or digits; None otherwise (a flag too)."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip().isdigit():
        return int(value)
    return None


def block(document: object, name: str) -> dict[str, Any]:
    """Return the object a JSON document holds under ``name``; empty when it holds none."""
    found = document.get(name) if isinstance(document, dict) else None
    return found if isinstance(found, dict) else {}


def text(value: object) -> str | None:
    """Return a string the device wrote; None for anything else, or an empty one."""
    return value if isinstance(value, str) and value else None
