"""The event loop the synchronous stand-ins share."""

from __future__ import annotations

import asyncio
import gc
import ssl
import subprocess
import sys
import threading
import weakref
from typing import TYPE_CHECKING

import pytest

from aiohikvision.shim import _background
from aiohikvision.shim._background import Connection, address_of, run, stop, trusting
from tests.fakes import FakeIsapiDevice
from tests.shim.conftest import call, until

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable
    from pathlib import Path

    from aiohttp.test_utils import TestServer


async def _connect(serve: Callable[[FakeIsapiDevice], Awaitable[TestServer]]) -> Connection:
    fake = FakeIsapiDevice("camera_g2")
    server = await serve(fake)
    return await call(Connection, "127.0.0.1", fake.username, fake.password, port=server.port)


def test_an_answer_and_an_error() -> None:
    """What the work returns or raises comes back to the thread that asked."""

    async def answer() -> int:
        return 4

    async def fail() -> int:
        msg = "no"
        raise ValueError(msg)

    assert run(answer()) == 4
    with pytest.raises(ValueError, match="no"):
        run(fail())


def test_an_address() -> None:
    """A host may be written as an address, with its scheme and its port."""
    assert address_of("192.0.2.10", 80) == ("192.0.2.10", 80, False)
    assert address_of("192.0.2.10:8080", 80) == ("192.0.2.10", 8080, False)
    assert address_of("https://192.0.2.10", 443) == ("192.0.2.10", 443, True)
    assert address_of("", None) == ("", None, False)


def test_how_a_certificate_is_checked(tmp_path: Path) -> None:
    """As requests is told: True, False, or a file to trust."""
    assert trusting(True) is None  # noqa: FBT003
    unchecked = trusting(False)  # noqa: FBT003
    assert unchecked is not None
    assert unchecked.verify_mode is ssl.CERT_NONE
    empty = tmp_path / "authority.crt"
    empty.write_text("")
    with pytest.raises(ssl.SSLError):
        trusting(str(empty))


async def test_a_device_nobody_holds_is_closed(
    serve: Callable[[FakeIsapiDevice], Awaitable[TestServer]],
) -> None:
    """Its session closes once the stand-in is gone, whatever it was doing."""
    connection = await _connect(serve)
    ended = threading.Event()

    async def work() -> None:
        try:
            await asyncio.sleep(3600)
        finally:
            ended.set()

    await call(connection.start, work())
    session = connection.hik.device.link._session
    gone = weakref.ref(connection)
    del connection
    gc.collect()
    await until(lambda: gone() is None)  # the thread that made it may hold it a moment more
    await until(lambda: session.closed)
    assert ended.is_set()


async def test_the_exit_of_the_interpreter(
    serve: Callable[[FakeIsapiDevice], Awaitable[TestServer]], monkeypatch: pytest.MonkeyPatch
) -> None:
    """What is still connected closes before the loop stops; nothing is asked of a stopped loop."""
    loop = asyncio.new_event_loop()
    thread = threading.Thread(target=loop.run_forever)
    thread.start()
    monkeypatch.setattr(_background, "_started", lambda: loop)
    monkeypatch.setattr(_background, "_OPEN", weakref.WeakSet())
    connection = await _connect(serve)
    session = connection.hik.device.link._session
    await call(stop, loop, thread)
    assert session.closed
    assert loop.is_closed()
    del connection
    gc.collect()


def test_a_loop_with_nothing_to_close(monkeypatch: pytest.MonkeyPatch) -> None:
    """It stops at once."""
    loop = asyncio.new_event_loop()
    thread = threading.Thread(target=loop.run_forever)
    thread.start()
    monkeypatch.setattr(_background, "_OPEN", weakref.WeakSet())
    stop(loop, thread)
    assert loop.is_closed()


def test_an_exit_with_nothing_connected() -> None:
    """The loop stops, and the program ends without a word."""
    code = "from aiohikvision.shim._background import run\nasync def f(): return 'done'\nprint(run(f()))"
    done = subprocess.run(  # noqa: S603  # our own interpreter and script
        [sys.executable, "-W", "error", "-c", code], capture_output=True, text=True, check=False
    )
    assert (done.returncode, done.stdout, done.stderr) == (0, "done\n", "")
