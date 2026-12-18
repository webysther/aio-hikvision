"""The input of each door contact of port 8000, from the two logs of a DS-KV6124 (V3.9.0) in issue #402."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from aiohikvision.sdk.alarm_frames import IntercomNotice, IntercomRecord, NoticeCode, PortAlarm, RecordCode
from aiohikvision.sdk.contacts import PAIRING, ContactChange, DoorContacts

STATION = "10010100000"
START = datetime(2026, 1, 2, 3, 4, tzinfo=UTC)
OPEN, CLOSED = 1, 2


def at(seconds: float) -> datetime:
    """Return a time of the device, so many seconds after the start."""
    return START + timedelta(seconds=seconds)


def contact(seconds: float, value: int) -> IntercomRecord:
    """Return a door contact's record, as the device sends it: no input."""
    return IntercomRecord(RecordCode.DOOR_CONTACT, at(seconds), STATION, contact=value)


def forced(seconds: float, door: int) -> IntercomNotice:
    """Return the alarm of a door forced open, which names the input."""
    return IntercomNotice(NoticeCode.FORCED_OPEN, at(seconds), STATION, door=door)


def opened(seconds: float, door: int | None = None) -> ContactChange:
    """Return an opening, of an input or of none."""
    return ContactChange(open=True, door=door, time=at(seconds))


def closed(seconds: float, door: int | None = None) -> ContactChange:
    """Return a closing, of an input or of none."""
    return ContactChange(open=False, door=door, time=at(seconds))


def changes(contacts: DoorContacts, alarms: list[PortAlarm]) -> list[ContactChange]:
    """Every change the alarms told, in order."""
    return [change for alarm in alarms for change in contacts.after(alarm)]


def test_the_first_log_input_1_then_input_2_with_bounces() -> None:
    """Both closed at first; input 1 opened, closed, bounced and opened; then input 2, which bounced too."""
    alarms: list[PortAlarm] = [
        contact(0, OPEN),
        forced(1, 1),
        contact(13, CLOSED),
        contact(15, OPEN),  # a bounce: closed a second later, no forced-open alarm
        contact(16, CLOSED),
        contact(17, OPEN),
        forced(18, 1),  # input 1 is left open
        contact(28, OPEN),
        forced(29, 2),
        contact(34, CLOSED),  # input 1 or 2: both are open
        contact(36, OPEN),
        contact(37, CLOSED),
        contact(39, OPEN),
        forced(40, 2),
        contact(41, CLOSED),
        contact(43, OPEN),
        forced(44, 2),
        contact(45, CLOSED),
    ]
    contacts = DoorContacts()
    assert changes(contacts, alarms) == [
        opened(0, 1),
        closed(13, 1),
        opened(15),
        closed(16),
        opened(17, 1),
        opened(28, 2),
        closed(34),
        opened(36),
        closed(37),
        opened(39, 2),
        # Input 1 may still be open (it was, as the device left it): these closings are no one's
        closed(41),
        opened(43, 2),
        closed(45),
    ]
    assert contacts.open_doors == frozenset()


def test_the_second_log_input_2_open_at_first() -> None:
    """Input 1 closed and input 2 open at first: input 1 opened and closed, then input 2 closed and opened."""
    alarms: list[PortAlarm] = [
        contact(27, OPEN),
        forced(28, 1),
        contact(32, CLOSED),
        contact(38, CLOSED),  # input 2, open before the first alarm: not known
        contact(42, OPEN),
        forced(43, 2),
    ]
    contacts = DoorContacts()
    assert changes(contacts, alarms) == [opened(27, 1), closed(32, 1), closed(38), opened(42, 2)]
    assert contacts.open_doors == frozenset({2})


def test_an_opening_whose_alarm_does_not_come() -> None:
    """As after the door was unlocked: no input, once a later alarm or a flush shows it."""
    contacts = DoorContacts()
    assert contacts.after(contact(0, OPEN)) == ()
    # An alarm within the pairing leaves it waiting; a later one gives it out
    assert contacts.after(IntercomNotice(NoticeCode.RINGING, at(1), STATION)) == ()
    assert contacts.after(IntercomNotice(NoticeCode.RINGING, at(3), STATION)) == (opened(0),)
    # Opened without a name, it makes the next closing no one's, though input 1 is known open
    assert changes(contacts, [contact(5, OPEN), forced(6, 1), contact(9, CLOSED)]) == [
        opened(5, 1),
        closed(9),
    ]
    assert contacts.open_doors == frozenset()
    assert contacts.flush() == ()
    assert contacts.after(contact(10, OPEN)) == ()
    assert contacts.flush() == (opened(10),)


def test_a_second_opening_before_the_alarm_of_the_first() -> None:
    """The first comes out with no input; the alarm names the second."""
    contacts = DoorContacts()
    assert changes(contacts, [contact(0, OPEN), contact(0.5, OPEN), forced(1, 2)]) == [
        opened(0),
        opened(0.5, 2),
    ]


def test_forced_open_alarms_of_no_opening() -> None:
    """Without an opening waiting, of before it, or too late for it."""
    contacts = DoorContacts()
    assert contacts.after(forced(0, 1)) == ()
    assert contacts.after(contact(10, OPEN)) == ()
    assert contacts.after(forced(9, 1)) == ()  # of before it: still waiting
    assert contacts.after(IntercomNotice(NoticeCode.FORCED_OPEN, at(11), STATION)) == ()  # no door
    late = 10 + PAIRING.total_seconds() + 1
    assert contacts.after(forced(late, 1)) == (opened(10),)
    assert contacts.open_doors == frozenset()


def test_an_alarm_of_before_leaves_an_opening_waiting() -> None:
    """A DS-KD8003 sends some alarms of hours ago."""
    contacts = DoorContacts()
    contacts.after(contact(3600, OPEN))
    assert contacts.after(IntercomNotice(NoticeCode.RINGING, at(0), STATION)) == ()
    assert contacts.after(forced(3601, 1)) == (opened(3600, 1),)


def test_alarms_without_a_time_pair_in_order() -> None:
    """Without a time, an alarm is taken for the opening waiting."""
    contacts = DoorContacts()
    untimed = IntercomRecord(RecordCode.DOOR_CONTACT, None, STATION, contact=OPEN)
    assert contacts.after(untimed) == ()
    assert contacts.after(IntercomNotice(NoticeCode.RINGING, None, STATION)) == ()
    assert contacts.after(IntercomNotice(NoticeCode.FORCED_OPEN, None, STATION, door=2)) == (
        ContactChange(open=True, door=2),
    )


@pytest.mark.parametrize(
    "alarm",
    [
        IntercomRecord(RecordCode.DOOR_CONTACT, at(1), STATION, contact=3),
        IntercomRecord(RecordCode.UNLOCKED, at(1), STATION, door=1, method=3),
    ],
    ids=["unknown value", "another record"],
)
def test_what_is_no_contact(alarm: PortAlarm) -> None:
    """A contact of a value not seen yet, and another record, tell nothing."""
    contacts = DoorContacts()
    assert contacts.after(alarm) == ()
    assert contacts.open_doors == frozenset()


def test_a_device_with_one_contact() -> None:
    """Every change is its own, at once."""
    contacts = DoorContacts(inputs=1)
    assert changes(contacts, [contact(0, OPEN), forced(1, 1), contact(2, CLOSED)]) == [
        opened(0, 1),
        closed(2, 1),
    ]
