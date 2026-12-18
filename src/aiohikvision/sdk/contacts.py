"""The input of each door contact a device reports through port 8000, when its record does not say it.

A DS-KV6124 (V3.9.0) sends the same record (:attr:`RecordCode.DOOR_CONTACT`) as either of its two door
contacts opens or closes: it never carries the input, not even where an opening carries its door. What
names the input is the alarm of a door forced open (:attr:`NoticeCode.FORCED_OPEN`), which it sends about a
second after an opening that lasts, and never as one closes (measured in Hikvision-Addons issue #402;
aiohikvision #2).
:class:`DoorContacts` pairs the two, and gives a closing the only input known to be open. It is pure: hand
it every alarm of the channel, in the order they came::

    contacts = DoorContacts()
    async with AlarmChannel(link) as alarms:
        async for alarm in alarms:
            for change in contacts.after(alarm):
                ...  # change.open, change.door (None when it cannot be told), change.time
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Final

from aiohikvision.sdk.alarm_frames import IntercomNotice, IntercomRecord, NoticeCode

if TYPE_CHECKING:
    from aiohikvision.sdk.alarm_frames import PortAlarm

PAIRING: Final = timedelta(seconds=2)
"""How long after an opening, by the device's clock, its forced-open alarm is taken for it. A DS-KV6124
(V3.9.0) stamped it one second after the record in each of the seven openings of issue #402; both are
stamped in whole seconds, so they may be up to two apart."""


@dataclass(frozen=True, slots=True)
class ContactChange:
    """A door contact that opened or closed."""

    open: bool
    """Whether it opened."""
    door: int | None = None
    """The input, from 1, as the device numbers its doors; None when it cannot be told."""
    time: datetime | None = None
    """When, as the record says: the device's clock read as UTC."""


class DoorContacts:
    """The door contacts of a device's alarms, each with its input when it can be told.

    - An opening waits for its forced-open alarm, which names its input.
    - One that closes before that alarm came (a bounce, shorter than about a second, which gets none) comes
      out as an opening and a closing of no input, and changes nothing known.
    - One whose alarm does not come within :data:`PAIRING`, as when the door was unlocked first, comes out
      with no input when the next alarm shows it (or at :meth:`flush`).
    - A closing is the input's when that one alone is known to be open, and no other opened without a name;
      otherwise it has no input, and which ones are open is forgotten until an opening names them again.

    ``inputs`` is how many door contacts the device has, when known: with one, every change is its own and
    nothing waits. What was open before the first alarm is not known.
    """

    def __init__(self, *, inputs: int | None = None) -> None:
        """Know no contact open yet."""
        self._single = inputs == 1
        self._open: set[int] = set()
        self._unnamed = 0
        self._waiting: IntercomRecord | None = None

    @property
    def open_doors(self) -> frozenset[int]:
        """The inputs known to be open."""
        return frozenset(self._open)

    def after(self, alarm: PortAlarm) -> tuple[ContactChange, ...]:
        """Return what an alarm tells of the contacts, once it can be told: often nothing yet, or two."""
        if isinstance(alarm, IntercomNotice) and alarm.code == NoticeCode.FORCED_OPEN:
            return self._forced_open(alarm)
        if not isinstance(alarm, IntercomRecord) or alarm.door_open is None:
            return self._after_other(alarm)
        if self._single:
            return (ContactChange(open=alarm.door_open, door=1, time=alarm.time),)
        if alarm.door_open:
            settled = self.flush()
            self._waiting = alarm
            return settled
        return self._closed(alarm)

    def flush(self) -> tuple[ContactChange, ...]:
        """Give out an opening still waiting for its forced-open alarm, with no input."""
        waiting, self._waiting = self._waiting, None
        if waiting is None:
            return ()
        self._unnamed += 1
        return (ContactChange(open=True, time=waiting.time),)

    def _forced_open(self, alarm: IntercomNotice) -> tuple[ContactChange, ...]:
        """Name the input of the opening waiting, when the alarm is its."""
        waiting = self._waiting
        if waiting is None or alarm.door is None or _late(alarm.time, waiting.time):
            # An alarm of its own (a door station with no contact wired sends one after every opening), or
            # one it kept from before: a DS-KD8003 sends some of hours ago
            return ()
        if _late(waiting.time, alarm.time, PAIRING):
            return self.flush()
        self._waiting = None
        self._open.add(alarm.door)
        return (ContactChange(open=True, door=alarm.door, time=waiting.time),)

    def _closed(self, record: IntercomRecord) -> tuple[ContactChange, ...]:
        """Give a closing its input when only one can have closed."""
        waiting, self._waiting = self._waiting, None
        if waiting is not None:
            return (ContactChange(open=True, time=waiting.time), ContactChange(open=False, time=record.time))
        if not self._unnamed and len(self._open) == 1:
            return (ContactChange(open=False, door=self._open.pop(), time=record.time),)
        # One of those open closed, and which one is not known
        self._unnamed = max(len(self._open) + self._unnamed - 1, 0)
        self._open.clear()
        return (ContactChange(open=False, time=record.time),)

    def _after_other(self, alarm: PortAlarm) -> tuple[ContactChange, ...]:
        """Give out an opening waiting past :data:`PAIRING`, once a later alarm of the intercom shows it."""
        stamp = alarm.time if isinstance(alarm, IntercomNotice | IntercomRecord) else None
        if self._waiting is None or not _late(self._waiting.time, stamp, PAIRING):
            return ()
        return self.flush()


def _late(first: datetime | None, then: datetime | None, by: timedelta = timedelta(0)) -> bool:
    """Whether ``then`` is stamped more than ``by`` after ``first``; False when either has no time."""
    return first is not None and then is not None and then - first > by


__all__ = ["PAIRING", "ContactChange", "DoorContacts"]
