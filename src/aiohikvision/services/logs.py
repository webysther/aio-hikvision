"""The log a device keeps of what happened to it, and the server it can send it to.

Every device keeps one: logins, settings changed, restarts, disks that fail, alarms. A video
intercom writes there the alarms its other ways leave out, as the SOS key of an indoor station
and the smart lock beside it (:attr:`~aiohikvision.models.logs.LogEntry.alarm`)::

    since = datetime.now(UTC) - timedelta(days=1)
    async for entry in device.logs.entries(since, category=LogCategory.OPERATION):
        print(entry.time, entry.minor, entry.user)
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timezone
from typing import TYPE_CHECKING, Final

from aiohikvision.cgi.resources import log_queries, parse_log
from aiohikvision.isapi.wire.faults import DeviceRejected, NotIsapi, Unsupported
from aiohikvision.isapi.wire.xmlview import XmlError
from aiohikvision.parsers.logs import (
    LOG_SEARCH,
    LOG_SERVER,
    SECURITY_LOG_SEARCH,
    device_offset,
    log_search_document,
    log_time,
    log_type,
    parse_log_page,
    parse_log_server,
)
from aiohikvision.parsers.system import TIME
from aiohikvision.services._host import point_at
from aiohikvision.services._untried import untried

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from datetime import timedelta

    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.models.logs import LogCategory, LogEntry, LogPage, LogServer

_SEARCHED: Final = frozenset({"", "OK", "MORE", "NO MATCHES"})
"""What a search that worked says; anything else (``FAILED``, ``INVALID TIME``, ``TIMEOUT``…) is a fault."""


class Logs:
    """The log of a device: its entries between two times, and the server it is sent to."""

    def __init__(self, link: IsapiLink) -> None:
        """Talk to the device through its link."""
        self.link = link
        self._zoned: bool | None = None
        """Whether the device takes the times of a search with their offset from UTC; None until
        a search tells."""

    async def entries(
        self,
        start: datetime,
        end: datetime | None = None,
        *,
        category: LogCategory | str | None = None,
        minor: str | None = None,
        security: bool = False,
    ) -> AsyncIterator[LogEntry]:
        """Yield the entries from ``start`` to ``end`` (now when None), in the order the device has them.

        ``category`` is a major type, every one when None; ``minor`` is one of its minor types, as
        the device writes it (``motionStart``). A device that spells a major type its own way takes
        that text in place of the :class:`~aiohikvision.models.logs.LogCategory`. With
        ``security``, the log a camera keeps apart for logins and other security matters.

        Pages are asked for as they are read: stop reading, and no more are. Raises ``Unsupported``
        on a device without this log, since an empty log says something else, and
        ``DeviceRejected`` when the search fails, even halfway. Times need their time zone.

        A camera of before ISAPI has alarms, exceptions and operations, each type answered whole
        (it keeps 2000 entries): the three come together, the oldest first. ``minor`` is there
        the number of a type (``0x3``), and it has no ``security`` log.
        """
        until = end if end is not None else datetime.now(UTC)
        if start.tzinfo is None or until.tzinfo is None:
            msg = "a search of the log needs times with a time zone"
            raise ValueError(msg)
        if self.link.cgi:
            for entry in await self._entries_by_cgi(start, until, category, minor, security=security):
                yield entry
            return
        search = _Search(
            SECURITY_LOG_SEARCH if security else LOG_SEARCH,
            log_type(category, minor),
            start,
            until,
            await self._offset(),
        )
        page = await self._first(search)
        while page.entries:
            for entry in page.entries:
                yield entry
            if not page.more:
                return
            search.position += len(page.entries)
            before, page = page, await search.ask(self.link, zoned=self._zoned is not False)
            # A device may send its last page again and again
            if page.entries == before.entries:
                return

    async def _entries_by_cgi(
        self,
        start: datetime,
        end: datetime,
        category: LogCategory | str | None,
        minor: str | None,
        *,
        security: bool,
    ) -> list[LogEntry]:
        """Return the entries of a camera of before ISAPI, one request for each major type."""
        if security:
            msg = "a camera of before ISAPI keeps no security log apart"
            raise Unsupported(msg)
        offset = await self._offset()
        clock = timezone(offset)
        found: list[LogEntry] = []
        for path in log_queries(category, minor, start.astimezone(clock), end.astimezone(clock)):
            found.extend(parse_log(await self.link.read_xml(path), offset))
        return sorted(found, key=lambda entry: entry.time or start)

    async def server(self) -> LogServer | None:
        """Return the server the log is sent to; None when the device sends it to none."""
        return parse_log_server(await self.link.read_xml(LOG_SERVER, optional=True))

    @untried
    async def set_server(
        self, host: str | None = None, *, port: int | None = None, enabled: bool | None = None
    ) -> None:
        """Change the server the log is sent to, or only whether it is sent (``enabled``).

        ``host`` is a host name or an IP address. What is None stays as it is.
        """
        others = {} if enabled is None else {"enabled": "true" if enabled else "false"}
        if host is None and port is None and not others:
            msg = "nothing to change"
            raise ValueError(msg)
        await point_at(self.link, LOG_SERVER, host, port, others)

    async def _offset(self) -> timedelta:
        """Return how far the device's clock is from UTC: zero when it does not tell its time."""
        document = await self.link.read_xml(TIME, optional=True)
        return device_offset(document.text("localTime") if document is not None else None, datetime.now(UTC))

    async def _first(self, search: _Search) -> LogPage:
        """Return the first page, learning how the device takes the times of a search.

        With their offset, unless it refuses them so: then once more as if they were UTC. A
        device that is busy told nothing.
        """
        try:
            page = await search.ask(self.link, zoned=self._zoned is not False)
        except DeviceRejected as err:
            if self._zoned is not None or err.retryable:
                raise
            page = await search.ask(self.link, zoned=False)
            self._zoned = False
        else:
            self._zoned = self._zoned is not False
        return page


class _Search:
    """One search of the log: what it asks, and how far it got."""

    def __init__(self, path: str, kind: str, start: datetime, end: datetime, offset: timedelta) -> None:
        """Ask ``path`` for the entries of a type between two times, on a clock ``offset`` from UTC."""
        self.path = path
        self.kind = kind
        self.start = start
        self.end = end
        self.offset = offset
        self.position = 0
        # One id for every page: the device keeps what it found under it
        self.id = str(uuid.uuid4()).upper()

    async def ask(self, link: IsapiLink, *, zoned: bool) -> LogPage:
        """Return the page at the position, its times written with their offset or as if they were UTC."""
        start, end = (log_time(moment, self.offset, zoned=zoned) for moment in (self.start, self.end))
        question = log_search_document(self.id, self.kind, start, end, self.position)
        reply = await link.call("POST", self.path, body=question)
        try:
            document = reply.xml()
        except XmlError as err:
            msg = f"{self.path}: {err}"
            raise NotIsapi(msg) from err
        if document.name != "CMSearchResult":
            msg = f"{self.path} answered {document.name}, not the result of a search"
            raise NotIsapi(msg)
        page = parse_log_page(document, self.offset)
        if page.status not in _SEARCHED:
            msg = f"the search of the log answered {page.status}"
            raise DeviceRejected(msg, reply.status, page.status)
        return page
