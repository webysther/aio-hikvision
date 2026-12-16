"""The asynchronous library from synchronous code: one event loop, in a thread of its own.

The stand-ins of the synchronous libraries share it. A call waits for its answer in the thread that
makes it, as those libraries do.
"""

from __future__ import annotations

import asyncio
import atexit
import contextlib
import ssl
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
"""The devices connected now, to close at exit."""


@cache
def _started() -> asyncio.AbstractEventLoop:
    """Start the loop; called once, under the lock."""
    loop = asyncio.new_event_loop()
    thread = threading.Thread(target=loop.run_forever, name="aiohikvision-shim", daemon=True)
    thread.start()
    atexit.register(stop, loop, thread)
    return loop


def _loop() -> asyncio.AbstractEventLoop:
    """Return the loop every stand-in shares, started by the first that needs it."""
    with _STARTING:
        return _started()


def stop(loop: asyncio.AbstractEventLoop, thread: threading.Thread) -> None:
    """Close what is still connected as the interpreter exits, and stop the loop."""

    async def finish() -> None:
        for connection in list(_OPEN):
            asyncio.create_task(connection.close())  # noqa: RUF006  # waited for below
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


def address_of(host: str, port: int | None, scheme: str = "http") -> tuple[str, int | None, bool]:
    """Return the host, the port and whether it is HTTPS of a host that may be written as an address."""
    parts = urlsplit(host if "://" in host else f"{scheme}://{host}")
    return parts.hostname or host, parts.port or port, parts.scheme == "https"


def trusting(verify: bool | str) -> ssl.SSLContext | None:  # noqa: FBT001  # requests' own argument
    """Return how to check the certificate of a device, told as requests is: a flag, or a file to trust."""
    if verify is True:
        return None
    if isinstance(verify, str):
        return ssl.create_default_context(cafile=verify)
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    return context


async def _close(hik: Hikvision, tasks: set[asyncio.Task[None]]) -> None:
    """End the work in progress on a device, and close its session."""
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    await hik.close()


def _close_later(loop: asyncio.AbstractEventLoop, hik: Hikvision, tasks: set[asyncio.Task[None]]) -> None:
    """Close a device nobody holds any more, without waiting: the garbage collector runs anywhere.

    The loop is the one it was opened in, given, not asked for: that takes a lock its thread may hold.
    """
    if not loop.is_closed():
        asyncio.run_coroutine_threadsafe(_close(hik, tasks), loop)


class Connection:
    """A device, connected from synchronous code; its session closes once nobody holds this."""

    def __init__(  # what connect() takes
        self,
        host: str,
        username: str,
        password: str,
        *,
        port: int | None = None,
        https: bool = False,
        verify: bool | str = True,
        session_login: bool = False,
    ) -> None:
        """Connect, as :func:`aiohikvision.connect` does.

        Basic authentication is sent over plain HTTP to a device that offers nothing better, as the
        originals do: the library says so in the log.
        """
        context = trusting(verify) if https else None

        async def reach() -> Hikvision:
            return await connect(
                host,
                username,
                password,
                port=port,
                https=https,
                ssl_context=context,
                session_login=session_login,
                allow_basic_over_http=True,
            )

        self.hik = run(reach())
        self._tasks: set[asyncio.Task[None]] = set()
        _OPEN.add(self)
        # At exit, stop() closes it while the loop still runs
        weakref.finalize(self, _close_later, _loop(), self.hik, self._tasks).atexit = False

    async def close(self) -> None:
        """End its work and close its session, in the loop."""
        await _close(self.hik, self._tasks)

    def start(self, work: Coroutine[Any, Any, None]) -> asyncio.Task[None]:
        """Do ``work`` in the background, until :meth:`end`."""

        async def begin() -> asyncio.Task[None]:
            task = asyncio.create_task(work)
            self._tasks.add(task)
            task.add_done_callback(self._tasks.discard)
            return task

        return run(begin())

    @staticmethod
    def end(task: asyncio.Task[None]) -> None:
        """Stop what :meth:`start` began, and wait until it has."""

        async def cancel() -> None:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task

        run(cancel())
