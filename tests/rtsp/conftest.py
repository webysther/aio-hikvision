"""What the RTSP tests share: a camera's RTSP server on loopback."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest

from tests.fakes.rtsp import FakeRtspServer

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable


@pytest.fixture
async def camera() -> AsyncIterator[FakeRtspServer]:
    """Serve a camera's RTSP on loopback for the test."""
    server = FakeRtspServer()
    await server.start()
    yield server
    await server.stop()


async def until(condition: Callable[[], object], timeout: float = 30.0) -> None:  # noqa: ASYNC109
    """Wait for a condition to hold."""
    async with asyncio.timeout(timeout):
        while not condition():  # noqa: ASYNC110 (polls state that no event announces)
            await asyncio.sleep(0.01)
