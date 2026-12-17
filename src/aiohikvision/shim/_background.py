"""The asynchronous library from synchronous code: one event loop, in a thread of its own.

The stand-in of a synchronous library uses it. A call waits for its answer in the thread that makes it,
as that library does.
"""

from __future__ import annotations

import asyncio
import atexit
import threading
import weakref
from functools import cache
from typing import TYPE_CHECKING, Any, Final
from urllib.parse import urlsplit

from aiohikvision.patterns.hikvision import connect

if TYPE_CHECKING:
    from collections.abc import Coroutine

    from aiohikvision.patterns.hikvision import Hikvision

CLOSE_WITHIN: Final = 2.0
"""Seconds the interpreter waits, as it exits, for the sessions still closing."""

_STARTING: Final = threading.Lock()
_OPEN: Final[weakref.WeakSet[Connection]] = weakref.WeakSet()
"""What is connected now, to close at exit."""


@cache
def _started() -> asyncio.AbstractEventLoop:
    """Start the loop; called once, under the lock."""
    loop = asyncio.new_event_loop()
    thread = threading.Thread(target=loop.run_forever, name="aiohikvision-shim", daemon=True)
    thread.start()
    atexit.register(stop, loop, thread)
    return loop


def _loop() -> asyncio.AbstractEventLoop:
    """Return the loop every connection shares, started by the first that needs it."""
    with _STARTING:
        return _started()


def stop(loop: asyncio.AbstractEventLoop, thread: threading.Thread) -> None:
    """Close what is still connected as the interpreter exits, and stop the loop."""

    async def finish() -> None:
        for connection in list(_OPEN):
            asyncio.create_task(connection.hik.close())  # noqa: RUF006  # waited for below
        rest = asyncio.all_tasks() - {asyncio.current_task()}
        if rest:
            await asyncio.wait(rest, timeout=CLOSE_WITHIN)

    asyncio.run_coroutine_threadsafe(finish(), loop).result()
    loop.call_soon_threadsafe(loop.stop)
    thread.join()
    loop.close()


def run[Answer](work: Coroutine[Any, Any, Answer]) -> Answer:
    """Do ``work`` in the loop, and wait for its answer."""
    return asyncio.run_coroutine_threadsafe(work, _loop()).result()


def address_of(host: str, port: int | None) -> tuple[str, int | None]:
    """Return the host and the port of a host that may be written as an address."""
    parts = urlsplit(host if "://" in host else f"//{host}")
    return parts.hostname or host, parts.port or port


def _close_later(loop: asyncio.AbstractEventLoop, hik: Hikvision) -> None:
    """Close the session of a device nobody holds any more, without waiting for it.

    The garbage collector calls it, in whatever thread. The loop is the one it was opened in, given, not
    asked for: that takes a lock its thread may hold.
    """
    if not loop.is_closed():
        asyncio.run_coroutine_threadsafe(hik.close(), loop)


class Connection:
    """A device, connected from synchronous code.

    Its session closes once nobody holds this, or as the interpreter exits.
    """

    def __init__(  # what connect() takes
        self, host: str, username: str, password: str, *, port: int | None = None, https: bool = False
    ) -> None:
        """Connect, as :func:`aiohikvision.connect` does.

        Basic authentication is sent over plain HTTP to a device that offers nothing better, as the
        original does: the library says so in the log.
        """

        async def reach() -> Hikvision:
            return await connect(host, username, password, port=port, https=https, allow_basic_over_http=True)

        self.hik = run(reach())
        _OPEN.add(self)
        # At exit, stop() closes it while the loop still runs
        weakref.finalize(self, _close_later, _loop(), self.hik).atexit = False
