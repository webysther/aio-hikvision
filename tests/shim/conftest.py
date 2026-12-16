"""What the tests of the stand-ins share: the fake device of the ISAPI tests, and calls made in a thread."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from tests.isapi.conftest import serve

if TYPE_CHECKING:
    from collections.abc import Callable

__all__ = ["call", "serve", "until"]


async def call[Answer](function: Callable[..., Answer], *args: object, **options: object) -> Answer:
    """Call a synchronous stand-in as an application does: not in the loop of the fake device."""
    return await asyncio.to_thread(function, *args, **options)


async def until(condition: Callable[[], object]) -> None:
    """Wait for a condition to hold."""
    async with asyncio.timeout(30):
        while not condition():  # noqa: ASYNC110  # threads of the stand-ins change it
            await asyncio.sleep(0.01)
