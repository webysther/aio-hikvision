"""The phones a door station calls for each room (``/ISAPI/VideoIntercom/PhoneNumberRecords``).

Its web page calls it Number Settings: a room has up to four SIP numbers, called in order when a
button or a visitor calls the room. They are people's numbers: nothing here logs them.
"""

from __future__ import annotations

import json
import uuid
from typing import TYPE_CHECKING, Any, Final

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.parsers import intercom as parse
from aiohikvision.parsers._json import integer
from aiohikvision.parsers.ids import seg
from aiohikvision.services.write import VerifyMismatch

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.models.intercom import PhoneEntry

RECORDS: Final = "/ISAPI/VideoIntercom/PhoneNumberRecords?format=json"
RECORD: Final = "/ISAPI/VideoIntercom/PhoneNumberRecords/{entry}?format=json"
SEARCH: Final = "/ISAPI/VideoIntercom/PhoneNumberRecords/phoneSearch?format=json"
MAX_NUMBERS: Final = 4
"""The most numbers of a room (a DS-KD8003)."""
MAX_NUMBER_LENGTH: Final = 32
PAGE: Final = 30
"""The entries asked for at once: the most a DS-KD8003 returns."""
MAX_PAGES: Final = 100
"""Where a search stops, on a device that never says it is over: more than the 2000 entries of a
DS-KD8003."""


class PhoneBook:
    """The phones a door station calls for each room."""

    def __init__(self, link: IsapiLink) -> None:
        """Read and change it through the link of the door station."""
        self.link = link

    async def entries(self, rooms: Iterable[str | int] = ()) -> tuple[PhoneEntry, ...]:
        """Read the entries of some rooms, all of them by default.

        Raises ``Unsupported`` on a door station without a phone book.
        """
        search = str(uuid.uuid4())
        wanted = [str(room) for room in rooms]
        found: list[PhoneEntry] = []
        for _ in range(MAX_PAGES):
            description = {
                "searchID": search,
                "maxResults": PAGE,
                "searchResultPosition": len(found),
                "RoomNoList": wanted,
            }
            reply = await self.link.call(
                "POST",
                SEARCH,
                body=json.dumps({"PhoneSearchDescription": description}),
                content_type="application/json",
            )
            result = parse.root(reply.json(), "PhoneSearchResult")
            if result is None:
                msg = f"{SEARCH} answered no PhoneSearchResult"
                raise Unsupported(msg)
            page = parse.parse_phones(result)
            found += page
            if not page or len(found) >= (integer(result.get("totalMatches")) or 0):
                break
        return tuple(found)

    async def add(
        self,
        room: str | int,
        numbers: Sequence[str],
        *,
        period: int | None = None,
        building: int | None = None,
        unit: int | None = None,
    ) -> PhoneEntry:
        """Add the numbers to call for a room, and return the entry as it reads back.

        An outer door station needs the period, the building and the unit of the room too.
        """
        record = _record(room, numbers, period, building, unit)
        before = {entry.id for entry in await self.entries([room])}
        await self._send("POST", RECORDS, record)
        added = [
            entry
            for entry in await self.entries([room])
            if entry.id not in before and _holds(entry, room, numbers)
        ]
        return _kept(added, room)

    async def change(
        self,
        entry: PhoneEntry,
        numbers: Sequence[str],
    ) -> PhoneEntry:
        """Replace the numbers of an entry, and return it as it reads back."""
        record = _record(entry.room, numbers, entry.period, entry.building, entry.unit)
        await self._send("PUT", RECORD.format(entry=seg(entry.id)), record)
        return _kept(
            [
                kept
                for kept in await self.entries([entry.room])
                if kept.id == entry.id and _holds(kept, entry.room, numbers)
            ],
            entry.room,
        )

    async def remove(self, entry: PhoneEntry) -> None:
        """Remove an entry: its room no longer calls those numbers."""
        await self.link.call("DELETE", RECORD.format(entry=seg(entry.id)))
        if any(kept.id == entry.id for kept in await self.entries([entry.room])):
            msg = f"the door station kept the entry of room {entry.room}"
            raise VerifyMismatch(msg, 200, "verify", element="PhoneNumberRecord")

    async def _send(self, method: str, path: str, record: dict[str, Any]) -> None:
        body = json.dumps({"PhoneNumberRecord": record})
        await self.link.call(method, path, body=body, content_type="application/json")


def _record(
    room: str | int, numbers: Sequence[str], period: int | None, building: int | None, unit: int | None
) -> dict[str, Any]:
    """Return an entry as a device takes it, or raise ``ValueError`` for one it does not."""
    if not 0 < len(numbers) <= MAX_NUMBERS:
        msg = f"a room has 1 to {MAX_NUMBERS} numbers"
        raise ValueError(msg)
    if any(not 0 < len(number) <= MAX_NUMBER_LENGTH for number in numbers):
        msg = f"a number has 1 to {MAX_NUMBER_LENGTH} characters"
        raise ValueError(msg)
    place = {"periodNumber": period, "buildingNumber": building, "unitNumber": unit}
    return {
        "roomNo": str(room),
        "PhoneNumbers": [{"phoneNumber": number} for number in numbers],
        **{name: value for name, value in place.items() if value is not None},
    }


def _holds(entry: PhoneEntry, room: str | int, numbers: Sequence[str]) -> bool:
    """Whether an entry is the one written."""
    return (entry.room, entry.numbers) == (str(room), tuple(numbers))


def _kept(entries: Sequence[PhoneEntry], room: str | int) -> PhoneEntry:
    """Return the entry as it reads back; raise ``VerifyMismatch`` when the device did not keep it."""
    if not entries:
        msg = f"the door station did not keep the numbers of room {room}"
        raise VerifyMismatch(msg, 200, "verify", element="PhoneNumberRecord")
    return entries[0]


__all__ = ["PhoneBook"]
