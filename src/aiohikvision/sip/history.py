"""The calls of the past days, kept in a file: who rang, when, how it ended, and a picture of it.

:class:`~aiohikvision.sip.calls.CallServer` keeps its latest calls in memory only. A
:class:`CallHistory` given its changes writes them in a SQLite file of the standard library, which
outlives the program::

    history = CallHistory(Path("calls.db"), picture=lambda call: camera.snapshot())
    await history.open()
    calls = CallServer(transport, advertise="<our address>", on_change=history.take)
    ...
    for past in await history.calls():
        print(past.started_at, past.outcome)

The file holds pictures of who came to the door: only its owner may read it, and what is older than
``keep`` is deleted from it.
"""

from __future__ import annotations

import asyncio
import logging
import sqlite3
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import TYPE_CHECKING, Any, Final

from aiohikvision.errors import HikvisionError
from aiohikvision.sip.calls import CallState, EndReason

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Coroutine
    from pathlib import Path

    from aiohikvision.sip.calls import Call

_LOGGER = logging.getLogger(__name__)

KEPT: Final = timedelta(days=30)
"""How long a call is kept unless told another time."""
OWNER_ONLY: Final = 0o600
"""The file is read and written by its owner, and by nobody else."""
_SCHEMA: Final = """
CREATE TABLE IF NOT EXISTS calls (
    id TEXT PRIMARY KEY,
    door TEXT NOT NULL,
    caller TEXT NOT NULL,
    callee TEXT NOT NULL,
    started_at REAL NOT NULL,
    answered_at REAL,
    ended_at REAL,
    outcome TEXT,
    picture BLOB
);
CREATE INDEX IF NOT EXISTS calls_by_start ON calls (started_at);
"""
_COLUMNS: Final = "id, door, caller, callee, started_at, answered_at, ended_at, outcome, picture IS NOT NULL"


class CallOutcome(StrEnum):
    """What became of a call. The values are in the file: they never change."""

    ANSWERED = "answered"
    """It was answered, whoever hung up."""
    REJECTED = "rejected"
    """It was refused: the door showed "busy"."""
    MISSED = "missed"
    """Nobody answered: the visitor gave up, its ring time ran out, or the server stopped."""

    @classmethod
    def of(cls, call: Call) -> CallOutcome | None:
        """Return what became of a call; None while it rings or lasts."""
        if call.state is not CallState.ENDED:
            return None
        if call.answered_at is not None:
            return cls.ANSWERED
        return cls.REJECTED if call.end_reason is EndReason.REJECTED else cls.MISSED


@dataclass(frozen=True, slots=True)
class PastCall:
    """A call of the history."""

    id: str
    """Its own id in the history: a door station may use a SIP Call-ID again."""
    door: str
    """The address of the door station."""
    caller: str
    """The door's display name, or its own number."""
    callee: str
    """The number it called."""
    started_at: datetime
    """When the door called, in UTC."""
    answered_at: datetime | None
    """When it was answered, in UTC; None when it was not."""
    ended_at: datetime | None
    """When it ended, in UTC; None while it lasts, or when the program stopped before its end."""
    outcome: CallOutcome | None
    """What became of it; None as ``ended_at``."""
    has_picture: bool
    """Whether a picture was kept: :meth:`CallHistory.picture` gives it."""


class CallHistory:
    """The calls of the past days in a SQLite file, written in a thread of its own, in order."""

    def __init__(
        self,
        path: Path,
        *,
        keep: timedelta | None = KEPT,
        picture: Callable[[Call], Awaitable[bytes]] | None = None,
    ) -> None:
        """Keep the calls in ``path`` for ``keep`` (None: for ever).

        ``picture`` takes the picture of a call as it rings, e.g. ``lambda call: camera.snapshot()``;
        a call whose picture fails is kept without one.
        """
        self.path = path
        self.keep = keep
        self._picture = picture
        self._file = ThreadPoolExecutor(max_workers=1, thread_name_prefix="aiohikvision call history")
        self._database: sqlite3.Connection | None = None  # used in the file's thread only
        # The id each call going on has in the file, by its SIP Call-ID
        self._ids: dict[str, str] = {}
        self._tasks: set[asyncio.Task[None]] = set()

    async def open(self) -> None:
        """Make the file when it is not there, and delete what is older than ``keep``."""
        await self._in_file(self._prepare)

    async def close(self) -> None:
        """Wait for what is still being written, the pictures included."""
        while tasks := tuple(self._tasks):
            await asyncio.gather(*tasks)
            # Waiting for tasks that are all done gives the event loop no turn to take them out
            self._tasks.difference_update(tasks)
        await self._in_file(self._leave)
        self._file.shutdown()

    def take(self, call: Call) -> None:
        """Write how a call stands: the ``on_change`` of a ``CallServer``."""
        known = self._ids.get(call.id)
        outcome = CallOutcome.of(call)
        if known is None and outcome is not None:
            return  # a word of the door about a call already written to its end
        # The times of a call are on the monotonic clock: what it read when ours read 0
        when = datetime.now(UTC).timestamp() - time.monotonic()
        row_id = known or uuid.uuid4().hex
        row = (
            row_id,
            call.door,
            call.caller,
            call.callee,
            when + call.started_at,
            when + call.answered_at if call.answered_at is not None else None,
            when + call.ended_at if call.ended_at is not None else None,
            outcome,
        )
        if outcome is None:
            self._ids[call.id] = row_id
        else:
            del self._ids[call.id]
        # Handed to the file's thread at once: what is read after this call finds it there
        self._start(self._written(self._in_file(self._save, row)))
        if known is None and self._picture is not None and call.state is CallState.RINGING:
            self._start(self._take_picture(row_id, self._picture(call)))

    async def calls(self, limit: int | None = None) -> tuple[PastCall, ...]:
        """Return the calls kept, the latest first, ``limit`` at most."""
        rows = await self._in_file(
            self._query,
            f"SELECT {_COLUMNS} FROM calls ORDER BY started_at DESC LIMIT ?",  # noqa: S608  # ours
            (-1 if limit is None else limit,),
        )
        return tuple(_past_call(row) for row in rows)

    async def picture(self, call_id: str) -> bytes | None:
        """Return the picture of a call, as the camera gave it; None without one."""
        rows = await self._in_file(self._query, "SELECT picture FROM calls WHERE id = ?", (call_id,))
        picture: bytes | None = rows[0][0] if rows else None
        return picture

    async def remove(self, call_id: str) -> bool:
        """Delete a call and its picture; False when it is not there."""
        return await self._in_file(self._change, "DELETE FROM calls WHERE id = ?", (call_id,)) > 0

    async def clear(self) -> int:
        """Delete every call and every picture; return how many calls there were."""
        return await self._in_file(self._change, "DELETE FROM calls", ())

    def _in_file[*Args, Result](
        self, work: Callable[[*Args], Result], *args: *Args
    ) -> asyncio.Future[Result]:
        """Work on the file in its thread, after what was asked before."""
        return asyncio.get_running_loop().run_in_executor(self._file, work, *args)

    def _start(self, work: Coroutine[None, None, None]) -> None:
        """Do some work for a callback, which cannot wait for it."""
        task = asyncio.get_running_loop().create_task(work)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _written(self, saving: Awaitable[None]) -> None:
        """Wait for a call to be written; the call goes on when the file cannot be."""
        try:
            await saving
        except sqlite3.Error as err:
            _LOGGER.warning("A call was not written in the history: %s", err)

    async def _take_picture(self, row_id: str, taking: Awaitable[bytes]) -> None:
        """Keep the picture of a call once it comes, or its call without one."""
        try:
            picture = await taking
            await self._in_file(self._change, "UPDATE calls SET picture = ? WHERE id = ?", (picture, row_id))
        except (HikvisionError, OSError, sqlite3.Error) as err:
            _LOGGER.warning("A call is kept without its picture: %s", err)

    # ------------------------------------------------- in the file's thread

    @property
    def _connection(self) -> sqlite3.Connection:
        """The open file."""
        if self._database is None:
            msg = "the history is not open"
            raise sqlite3.ProgrammingError(msg)
        return self._database

    def _prepare(self) -> None:
        self.path.touch(mode=OWNER_ONLY)
        self._database = connection = sqlite3.connect(self.path)
        # What is deleted is overwritten. A log beside the file (WAL) takes each change without waiting
        # for the disk, about a second on a busy one: a power cut may lose the last, never the file.
        connection.executescript(
            "PRAGMA secure_delete = ON; PRAGMA journal_mode = WAL; PRAGMA synchronous = NORMAL;" + _SCHEMA
        )
        with connection:
            self._forget(connection)

    def _leave(self) -> None:
        if self._database is not None:
            self._database.close()
            self._database = None

    def _save(self, row: tuple[object, ...]) -> None:
        with self._connection as connection:
            connection.execute(
                "INSERT INTO calls (id, door, caller, callee, started_at, answered_at, ended_at, outcome) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT (id) DO UPDATE SET "
                "answered_at = excluded.answered_at, ended_at = excluded.ended_at, "
                "outcome = excluded.outcome",
                row,
            )
            self._forget(connection)

    def _forget(self, connection: sqlite3.Connection) -> None:
        """Delete the calls older than ``keep``."""
        if self.keep is not None:
            oldest = (datetime.now(UTC) - self.keep).timestamp()
            connection.execute("DELETE FROM calls WHERE started_at < ?", (oldest,))

    def _query(self, statement: str, values: tuple[object, ...]) -> list[tuple[Any, ...]]:
        return self._connection.execute(statement, values).fetchall()

    def _change(self, statement: str, values: tuple[object, ...]) -> int:
        with self._connection as connection:
            return connection.execute(statement, values).rowcount


def _past_call(row: tuple[Any, ...]) -> PastCall:
    """Read a row of the file (``_COLUMNS``)."""
    call_id, door, caller, callee, started_at, answered_at, ended_at, outcome, has_picture = row
    return PastCall(
        id=call_id,
        door=door,
        caller=caller,
        callee=callee,
        started_at=datetime.fromtimestamp(started_at, UTC),
        answered_at=datetime.fromtimestamp(answered_at, UTC) if answered_at is not None else None,
        ended_at=datetime.fromtimestamp(ended_at, UTC) if ended_at is not None else None,
        outcome=CallOutcome(outcome) if outcome is not None else None,
        has_picture=bool(has_picture),
    )
