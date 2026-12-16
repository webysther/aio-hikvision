"""What a stand-in says of a name the original has and it does not."""

from __future__ import annotations

from typing import TYPE_CHECKING, NoReturn

if TYPE_CHECKING:
    from collections.abc import Mapping


def refuse(owner: str, name: str, instead: Mapping[str, str]) -> NoReturn:
    """Raise the error of a name ``owner`` lacks; ``instead`` is what does it in aiohikvision, by name."""
    msg = f"{owner} has no {name!r}"
    if name in instead:
        msg += f" in this stand-in: use {instead[name]}"
    raise AttributeError(msg, name=name)
