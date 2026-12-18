# Copyright (c) 2026 yannik2480, MIT License
"""Reading new entries of the access event log, against a log that answers like a DS-KD8003."""

from __future__ import annotations

import json
from datetime import datetime
from types import SimpleNamespace
from typing import Any

import pytest

from aiohikvision.isapi.wire.faults import DeviceRejected, NotIsapi, Unreachable, Unsupported
from aiohikvision.isapi.wire.feed import FeedFrame
from aiohikvision.services.intercom import Intercom
from aiohikvision.services.intercom import access_log as acslog


class FakeLink:
    """Answers AcsEvent searches from a list of entries, oldest first."""

    def __init__(self, log: list[dict[str, Any]], *, reverse: bool = True) -> None:
        self.log = log
        self.reverse = reverse
        self.searches: list[tuple[int, int, int]] = []  # (major, minor, position) of each search

    async def call(self, method: str, path: str, *, body: str, content_type: str) -> Any:
        cond = json.loads(body)["AcsEventCond"]
        major, minor, start = cond["major"], cond["minor"], cond["searchResultPosition"]
        self.searches.append((major, minor, start))
        # As the device does: major 0 is every entry, minor 0 every minor of the major.
        matching = [
            entry for entry in self.log if major in (0, entry["major"]) and minor in (0, entry["minor"])
        ]
        ordered = list(reversed(matching)) if self.reverse else matching
        page = ordered[start : start + acslog.PAGE]
        payload = {
            "AcsEvent": {
                "searchID": cond["searchID"],
                "numOfMatches": len(page),
                "totalMatches": len(matching),
                "responseStatusStrg": "MORE" if start + len(page) < len(matching) else "OK",
                "InfoList": page,
            }
        }
        return SimpleNamespace(text=json.dumps(payload))


def _entry(serial: int) -> dict[str, Any]:
    return {
        "major": 5,
        "minor": 75,
        "time": f"2026-11-14T08:{serial // 60:02d}:{serial % 60:02d}+01:00",
        "serialNo": serial,
        "doorNo": 1,
    }


@pytest.mark.parametrize("reverse", [True, False])
async def test_poll_reads_every_entry_that_came_since_the_last_poll(reverse: bool) -> None:
    log = [_entry(n) for n in range(1, 41)]
    access = acslog.AccessLog(FakeLink(log, reverse=reverse))
    assert await access.poll() == []  # the first poll only marks where the log stands

    log.extend(_entry(n) for n in range(41, 111))  # more than three pages since the last poll
    frames = await access.poll()

    assert [f.extra["serial"] for f in frames] == list(range(41, 111))
    assert await access.poll() == []
    assert access.stats.entries == 70


async def test_poll_after_a_cleared_log_continues_from_the_new_entries() -> None:
    log = [_entry(n) for n in range(1, 11)]
    access = acslog.AccessLog(FakeLink(log))
    await access.poll()

    log[:] = [_entry(n) for n in range(1, 4)]  # the log was cleared and started over
    assert await access.poll() == []

    log.append(_entry(4))
    assert [f.extra["serial"] for f in await access.poll()] == [4]


# --- doors -------------------------------------------------------------------------------

STATUS_READ = (acslog.OPERATION, 0x78)  # "remote: get status", once a minute on a DS-KD8003


def _kd8003(minute: int, code: tuple[int, int]) -> dict[str, Any]:
    """An operation as a DS-KD8003 writes it: no serial number, no door, no time zone."""
    return {
        "major": code[0],
        "minor": code[1],
        "time": f"2026-01-01 {minute // 60:02d}:{minute % 60:02d}:00",
        "mask": "unknown",
    }


def _at(minute: int, event: acslog.DoorEvent, door: int) -> dict[str, Any]:
    """An entry of a device that names its doors."""
    return {**_kd8003(minute, (event.major, event.minor)), "doorNo": door}


def test_door_codes_name_their_events() -> None:
    for event in acslog.DoorEvent:
        assert acslog.DoorEvent.of(event.major, event.minor) is event
    assert acslog.DoorEvent.of(*STATUS_READ) is None
    assert acslog.DoorEvent.of(None, 0x19) is None

    opened = acslog.frame_from_entry(_at(1, acslog.DoorEvent.OPENED, 2))
    closed = acslog.frame_from_entry(_at(2, acslog.DoorEvent.CLOSED, 2))
    assert opened is not None
    assert closed is not None
    assert (opened.raw_type, opened.state, opened.extra["door"]) == ("door_open", "active", 2)
    assert (closed.raw_type, closed.state) == ("door_open", "inactive")
    assert acslog.door_event_of(opened) is acslog.DoorEvent.OPENED

    status = acslog.frame_from_entry(_kd8003(3, STATUS_READ))
    assert status is not None
    assert status.raw_type == "acs_3_120"
    assert status.extra["door"] is None
    assert acslog.door_event_of(status) is None


@pytest.mark.parametrize(
    ("minor", "event", "raw_type"),
    [
        (0x53, acslog.DoorEvent.LOCK_INPUT_SHORT_CIRCUIT, "lock_input_short_circuit"),
        (0x57, acslog.DoorEvent.CONTACT_INPUT_BROKEN_CIRCUIT, "door_contact_input_broken_circuit"),
        (0x5B, acslog.DoorEvent.EXIT_BUTTON_INPUT_EXCEPTION, "exit_button_input_exception"),
        (0xCC, acslog.DoorEvent.MONITOR_OPEN, "monitor_open_door"),
        (0xE5, acslog.DoorEvent.PASSWORD_OPEN, "password_open_door"),
    ],
)
def test_how_a_door_opened_and_its_wiring_faults(minor: int, event: acslog.DoorEvent, raw_type: str) -> None:
    frame = acslog.frame_from_entry({**_kd8003(1, (acslog.EVENT, minor)), "doorNo": 1})
    assert frame is not None
    assert (frame.raw_type, frame.state, frame.extra["door"]) == (raw_type, "active", 1)
    assert acslog.door_event_of(frame) is event


@pytest.mark.parametrize(
    ("events", "expected"),
    [
        ((), acslog.DoorState()),
        ((acslog.DoorEvent.OPENED,), acslog.DoorState(open=True)),
        ((acslog.DoorEvent.FORCED_OPEN, acslog.DoorEvent.CLOSED), acslog.DoorState(open=False)),
        ((acslog.DoorEvent.OPEN_TOO_LONG,), acslog.DoorState(open=True)),
        ((acslog.DoorEvent.OPENED, acslog.DoorEvent.NOT_OPENED), acslog.DoorState(open=False)),
        ((acslog.DoorEvent.NOT_CLOSED,), acslog.DoorState(open=True)),
        ((acslog.DoorEvent.FIRE_ALWAYS_OPEN_BEGIN,), acslog.DoorState(mode=acslog.DoorMode.ALWAYS_OPEN)),
        (
            (acslog.DoorEvent.FIRE_ALWAYS_OPEN_BEGIN, acslog.DoorEvent.FIRE_ALWAYS_OPEN_END),
            acslog.DoorState(mode=acslog.DoorMode.NORMAL),
        ),
        ((acslog.DoorEvent.UNLOCKED, acslog.DoorEvent.LOCKED), acslog.DoorState(unlocked=False)),
        ((acslog.DoorEvent.UNLOCKED,), acslog.DoorState(unlocked=True)),
        ((acslog.DoorEvent.REMOTE_ALWAYS_OPEN,), acslog.DoorState(mode=acslog.DoorMode.ALWAYS_OPEN)),
        (
            (acslog.DoorEvent.ALWAYS_CLOSED_BEGIN, acslog.DoorEvent.ALWAYS_CLOSED_END),
            acslog.DoorState(mode=acslog.DoorMode.NORMAL),
        ),
        ((acslog.DoorEvent.REMOTE_OPEN, acslog.DoorEvent.EXIT_BUTTON_PRESSED), acslog.DoorState()),
        # How the door was opened, and a faulty wire, say nothing of where it stands
        ((acslog.DoorEvent.MONITOR_OPEN, acslog.DoorEvent.PASSWORD_OPEN), acslog.DoorState()),
        ((acslog.DoorEvent.CONTACT_INPUT_BROKEN_CIRCUIT,), acslog.DoorState()),
    ],
)
def test_a_door_state_follows_its_events(
    events: tuple[acslog.DoorEvent, ...], expected: acslog.DoorState
) -> None:
    state = acslog.DoorState()
    for event in events:
        state = state.after(event)
    assert state == expected


@pytest.mark.parametrize("reverse", [True, False])
async def test_latest_finds_each_doors_newest_entry_of_an_event(reverse: bool) -> None:
    log = [_kd8003(minute, STATUS_READ) for minute in range(200)]
    log += [_at(200 + n, acslog.DoorEvent.OPENED, 2) for n in range(40)]  # door 2: older
    log += [_at(300 + n, acslog.DoorEvent.OPENED, 1) for n in range(40)]
    link = FakeLink(log, reverse=reverse)

    newest = await acslog.AccessLog(link).latest(acslog.DoorEvent.OPENED, doors=(1, 2))

    assert newest.keys() == {1, 2}
    assert newest[1].device_time is not None
    assert newest[2].device_time is not None
    assert newest[1].device_time.strftime("%H:%M") == "05:39"
    assert newest[2].device_time.strftime("%H:%M") == "03:59"
    assert all(search[:2] == (5, 0x19) for search in link.searches)  # the device filters
    if reverse:
        assert [search[2] for search in link.searches] == [0, 30]  # stops once both are found


async def test_latest_on_a_door_station_that_names_no_door() -> None:
    log = [_kd8003(minute, STATUS_READ) for minute in range(100)]
    log += [_kd8003(100 + n, (acslog.EVENT, 0x15)) for n in range(50)]
    link = FakeLink(log)

    newest = await acslog.AccessLog(link).latest(acslog.DoorEvent.UNLOCKED, doors=(1, 2))

    assert list(newest) == [None]  # the newest entry, for whichever door
    assert newest[None].raw_type == "door_unlocked"
    assert len(link.searches) == 1


async def test_latest_misses_a_door_the_log_says_nothing_about() -> None:
    log = [_at(n, acslog.DoorEvent.CLOSED, 1) for n in range(45)]
    link = FakeLink(log)

    newest = await acslog.AccessLog(link).latest(acslog.DoorEvent.CLOSED, doors=(1, 2))

    assert newest.keys() == {1}
    assert [search[2] for search in link.searches] == [0, 30]  # every page, then it ends
    assert await acslog.AccessLog(FakeLink([])).latest(acslog.DoorEvent.CLOSED) == {}


async def test_door_states_replay_each_doors_newest_entries() -> None:
    log = [
        _at(1, acslog.DoorEvent.LOCKED, 1),
        _at(2, acslog.DoorEvent.REMOTE_ALWAYS_OPEN, 1),
        _at(3, acslog.DoorEvent.UNLOCKED, 1),
        _at(4, acslog.DoorEvent.OPENED, 1),
        _at(5, acslog.DoorEvent.CLOSED, 1),
        _at(6, acslog.DoorEvent.REMOTE_CLOSE, 1),
        _at(7, acslog.DoorEvent.OPENED, 2),
        _kd8003(8, STATUS_READ),
    ]
    link = FakeLink(log)

    states = await acslog.AccessLog(link).door_states(doors=(1, 2))

    assert states == {
        1: acslog.DoorState(open=False, unlocked=True, mode=acslog.DoorMode.NORMAL),
        2: acslog.DoorState(open=True),
    }
    assert len(link.searches) == len(acslog.SEED_EVENTS)


async def test_door_states_of_one_opening_on_a_ds_kd8003() -> None:
    """A DS-KD8003's door events of one opening, its door contact on input 1 not wired.

    Measured on 2026-12-05 (by card) and 2026-12-06 (from afar, the door held open 10 s, then
    closed by hand): the same codes at the same offsets, the contact "open" from the unlock
    on and never "closed"; the time is changed and the card holder left out.
    """
    opening = [(214, 0), (1, 0), (25, 0), (21, 0), (22, 1), (216, 6), (92, 8)]
    log = [
        {"major": 5, "minor": minor, "time": f"2026-01-01 08:00:{second:02d}", "doorNo": 1, "mask": "unknown"}
        for minor, second in opening
    ]
    log.append(_kd8003(481, STATUS_READ))

    states = await acslog.AccessLog(FakeLink(log)).door_states(doors=(1, 2))

    assert states == {1: acslog.DoorState(open=True, unlocked=False)}
    named = [acslog.frame_from_entry(entry) for entry in log[:7]]
    assert [frame and frame.raw_type for frame in named] == [
        "door_unlock_recorded",
        "acs_5_1",  # a valid card
        "door_open",
        "door_unlocked",
        "door_unlocked",
        "door_not_closed",
        "door_abnormally_unlocked",
    ]


@pytest.mark.parametrize(("minor", "raw_type"), [(0x25, "doorbell"), (0x26, "acs_5_38")])
def test_only_the_doorbell_code_rings(minor: int, raw_type: str) -> None:
    """0x25 is the doorbell; 0x26, next to it, is a fingerprint match."""
    frame = acslog.frame_from_entry({"major": 5, "minor": minor, "time": "2026-01-01 08:00:00"})
    assert frame is not None
    assert frame.raw_type == raw_type


def _logged(major: int, minor: int, time: str, door: int | None = 1) -> dict[str, Any]:
    """An entry as a DS-KD8003 logs it: no serial number, its clock without a zone."""
    entry: dict[str, Any] = {"major": major, "minor": minor, "time": time, "mask": "unknown"}
    if door is not None:
        entry["doorNo"] = door
    return entry


async def test_what_the_log_tells_a_person() -> None:
    # Status reads, one a minute, then an opening by card as a DS-KD8003 logs it (its door
    # contact unwired: "not closed" and "abnormally unlocked" follow), an opening from afar,
    # the door held open, and the device taken off the wall
    log = [_logged(3, 0x78, "2026-12-05 19:02:38", None), _logged(3, 0x78, "2026-12-05 19:03:30", None)]
    door = Intercom(FakeLink(log))
    assert await door.read_access_events() == ()
    log.extend(
        [
            _logged(5, 0xD6, "2026-12-05 19:03:38"),
            _logged(5, 0x01, "2026-12-05 19:03:38"),
            _logged(5, 0x19, "2026-12-05 19:03:38"),
            _logged(5, 0x15, "2026-12-05 19:03:38"),
            _logged(5, 0x16, "2026-12-05 19:03:39"),
            _logged(5, 0xD8, "2026-12-05 19:03:44"),
            _logged(5, 0x5C, "2026-12-05 19:03:46"),
            _logged(3, 0x400, "2026-12-05 19:04:10"),
            _logged(3, 0x402, "2026-12-05 19:04:20"),
            _logged(1, 0x404, "2026-12-05 19:04:30", None),
            _logged(3, 0x78, "2026-12-05 19:04:31", None),
        ]
    )
    events = await door.read_access_events()
    assert [(event.kind, event.door) for event in events] == [
        (acslog.AccessKind.CARD, 1),
        (acslog.AccessKind.NOT_CLOSED, 1),
        (acslog.AccessKind.REMOTE, 1),
        (acslog.AccessKind.HELD_OPEN, 1),
        (acslog.AccessKind.TAMPER, None),
    ]
    assert events[0].time is not None
    assert events[0].time.isoformat() == "2026-12-05T19:03:38+00:00"
    # Nothing new: nothing told
    assert await door.read_access_events() == ()


# --- what a device writes oddly, and how a poll fails ---------------------------------------


def test_codes_and_times_as_devices_write_them() -> None:
    # Codes in strings, as some firmware writes them; a time with a Z
    frame = acslog.frame_from_entry({"major": "5", "minor": " 37 ", "time": "2026-01-01T08:00:00Z"})
    assert frame is not None
    assert frame.raw_type == "doorbell"
    assert frame.device_time is not None
    assert frame.device_time.isoformat() == "2026-01-01T08:00:00+00:00"
    # An entry without codes, or with codes that are no numbers, is no frame
    assert acslog.frame_from_entry({"minor": 1}) is None
    assert acslog.frame_from_entry({"major": True, "minor": 1}) is None
    assert acslog.frame_from_entry({"major": 5, "minor": "x1"}) is None
    # A time that is missing, empty or not a time is no time
    for time in (None, "", "yesterday", 1767254400):
        untimed = acslog.frame_from_entry({"major": 5, "minor": 1, "time": time})
        assert untimed is not None
        assert untimed.device_time is None


class ZoneLink(FakeLink):
    """A log whose firmware refuses a search period without a time zone (or every search)."""

    def __init__(self, log: list[dict[str, Any]], *, refuse_all: bool = False) -> None:
        super().__init__(log)
        self.refuse_all = refuse_all
        self.periods: list[str] = []  # the start of each search's period, as sent

    async def call(self, method: str, path: str, *, body: str, content_type: str) -> Any:
        start = json.loads(body)["AcsEventCond"]["startTime"]
        self.periods.append(start)
        if self.refuse_all or not start.endswith("+00:00"):
            raise DeviceRejected("HTTP 400", 400, "badParameters")
        return await super().call(method, path, body=body, content_type=content_type)


async def test_a_period_refused_without_a_zone_is_sent_with_one() -> None:
    log = [_entry(n) for n in range(1, 4)]
    link = ZoneLink(log)
    access = acslog.AccessLog(link)
    assert await access.poll() == []
    assert access.supported is True
    assert link.periods == ["2000-01-01T00:00:00", "2000-01-01T00:00:00+00:00"]

    log.append(_entry(4))
    assert [f.extra["serial"] for f in await access.poll()] == [4]
    assert link.periods[2:] == ["2000-01-01T00:00:00+00:00"]  # the zone is kept


async def test_a_log_that_refuses_every_search() -> None:
    link = ZoneLink([_entry(1)], refuse_all=True)
    access = acslog.AccessLog(link)
    # The first poll tries the zone once, then tells the device has no log it can read
    with pytest.raises(Unsupported):
        await access.poll()
    assert access.supported is False
    assert len(link.periods) == 2
    # Later refusals are raised as they are, the zone not tried again
    with pytest.raises(DeviceRejected):
        await access.poll()
    assert len(link.periods) == 3
    assert (access.stats.polls, access.stats.failures, access.stats.last_error) == (2, 2, "DeviceRejected")


class MinorLink(FakeLink):
    """A log whose firmware refuses some searches naming their minor, as a DS-KV6124 (V3.9.0) did."""

    def __init__(self, log: list[dict[str, Any]], *, refuses: str) -> None:
        super().__init__(log)
        self.refuses = refuses  # "period", "minor" or "all"
        self.asked: list[tuple[bool, int]] = []  # whether each search named a period, and its minor
        self.starts: list[str | None] = []  # the start of each search's period, None without one

    async def call(self, method: str, path: str, *, body: str, content_type: str) -> Any:
        cond = json.loads(body)["AcsEventCond"]
        period, minor = "startTime" in cond, cond["minor"]
        self.asked.append((period, minor))
        self.starts.append(cond.get("startTime"))
        if (
            self.refuses == "all"
            or (self.refuses == "period" and period)
            or (self.refuses == "minor" and minor)
        ):
            raise DeviceRejected("minor", 400, "badParameters")
        return await super().call(method, path, body=body, content_type=content_type)


async def test_a_minor_refused_with_a_period_is_searched_without_one() -> None:
    log = [_at(1, acslog.DoorEvent.OPENED, 2), _at(2, acslog.DoorEvent.CLOSED, 1)]
    link = MinorLink(log, refuses="period")
    access = acslog.AccessLog(link)
    found = await access.latest(acslog.DoorEvent.OPENED, (1, 2))
    assert list(found) == [2]
    # The period is refused, with a zone too; then searched without it
    assert link.asked == [(True, 0x19), (True, 0x19), (False, 0x19)]
    assert link.starts == ["2000-01-01T00:00:00", "2000-01-01T00:00:00+00:00", None]
    # The form is kept for the link, the other searches and another reader of it included
    await access.poll()
    await acslog.AccessLog(link).latest(acslog.DoorEvent.CLOSED, (1,))
    assert link.asked[3:] == [(False, 0), (False, 0x1A)]


@pytest.mark.parametrize("reverse", [True, False])
async def test_a_refused_minor_is_kept_here(reverse: bool) -> None:
    """The major alone is searched, page by page, and only the event's entries are kept."""
    noise = [_at(minute, acslog.DoorEvent.UNLOCKED, 1) for minute in range(3, 3 + acslog.PAGE)]
    log = [_at(1, acslog.DoorEvent.OPENED, 2), _at(2, acslog.DoorEvent.OPENED, 1), *noise]
    link = MinorLink(log, refuses="minor")
    link.reverse = reverse
    access = acslog.AccessLog(link)
    found = await access.latest(acslog.DoorEvent.OPENED, (1, 2))
    assert sorted(found, key=str) == [1, 2]
    assert {frame.extra["minor"] for frame in found.values()} == {0x19}
    # The minor, refused with and without a period (and a zone), is then left out of the search
    assert link.asked[:4] == [(True, 0x19), (True, 0x19), (False, 0x19), (True, 0)]
    assert set(link.asked[4:]) == {(True, 0)}
    # The whole log is searched as before: it names no minor
    assert await access.poll() == []
    assert link.asked[-1] == (True, 0)


async def test_a_log_that_refuses_every_minor() -> None:
    link = MinorLink([_at(1, acslog.DoorEvent.OPENED, 1)], refuses="all")
    access = acslog.AccessLog(link)
    with pytest.raises(DeviceRejected, match="minor"):
        await access.latest(acslog.DoorEvent.OPENED)
    # Every form once, the zone once
    assert link.asked == [(True, 0x19), (True, 0x19), (False, 0x19), (True, 0), (False, 0)]
    # A search of the whole log has no minor to leave out: two forms
    link.asked.clear()
    with pytest.raises(Unsupported):
        await access.poll()
    assert link.asked == [(True, 0), (False, 0)]


async def test_another_refusal_of_another_form_is_raised() -> None:
    """Only a refusal naming the minor makes another form be tried."""

    class OtherLink(MinorLink):
        async def call(self, method: str, path: str, *, body: str, content_type: str) -> Any:
            if "startTime" not in json.loads(body)["AcsEventCond"]:
                raise DeviceRejected("HTTP 400", 400, "badParameters")
            return await super().call(method, path, body=body, content_type=content_type)

    link = OtherLink([_at(1, acslog.DoorEvent.OPENED, 1)], refuses="period")
    with pytest.raises(DeviceRejected, match="HTTP 400"):
        await acslog.AccessLog(link).latest(acslog.DoorEvent.OPENED)


class AnswerLink:
    """A device that answers every search with the same text."""

    def __init__(self, text: str) -> None:
        self.text = text

    async def call(self, method: str, path: str, *, body: str, content_type: str) -> Any:
        return SimpleNamespace(text=self.text)


@pytest.mark.parametrize("answer", ["<html>login</html>", "[]", '{"AcsEvent": []}', '{"ResponseStatus": {}}'])
async def test_an_answer_that_is_not_the_log(answer: str) -> None:
    with pytest.raises(NotIsapi):
        await acslog.AccessLog(AnswerLink(answer)).latest(acslog.DoorEvent.OPENED)
    # Polled, the device has no access event log
    access = acslog.AccessLog(AnswerLink(answer))
    with pytest.raises(Unsupported):
        await access.poll()
    assert access.stats.last_error == "NotIsapi"


async def test_a_log_whose_entries_are_no_list() -> None:
    access = acslog.AccessLog(AnswerLink('{"AcsEvent": {"totalMatches": 0, "InfoList": "none"}}'))
    assert await access.poll() == []
    assert access.supported is True
    assert await access.latest(acslog.DoorEvent.OPENED) == {}


class UnreachableLink:
    """A device that went away."""

    async def call(self, method: str, path: str, *, body: str, content_type: str) -> Any:
        raise Unreachable("timeout")


async def test_a_device_out_of_reach() -> None:
    access = acslog.AccessLog(UnreachableLink())
    with pytest.raises(Unreachable):
        await access.poll()
    # It says nothing of whether the device has the log
    assert access.supported is None
    assert (access.stats.failures, access.stats.last_error) == (1, "Unreachable")


async def test_an_empty_log_then_its_first_entries() -> None:
    log: list[dict[str, Any]] = []
    link = FakeLink(log)
    access = acslog.AccessLog(link)
    assert await access.poll() == []
    assert await access.poll() == []  # still empty: nothing new

    log.extend(_entry(n) for n in range(1, 6))
    assert [f.extra["serial"] for f in await access.poll()] == [1, 2, 3, 4, 5]
    assert [search[2] for search in link.searches[2:]] == [0]  # one page holds them all


async def test_a_poll_reads_no_more_than_its_pages() -> None:
    log = [_entry(1)]
    link = FakeLink(log)
    access = acslog.AccessLog(link)
    await access.poll()
    before = len(link.searches)

    log.extend(_entry(n) for n in range(2, 402))  # 400 entries since: more than a poll reads
    frames = await access.poll()

    limit = acslog.PAGE * acslog.MAX_PAGES
    assert [f.extra["serial"] for f in frames] == list(range(402 - limit, 402))  # the newest ones
    # One search per page read, and the oldest pages never read
    assert [search[2] for search in link.searches[before:]] == list(range(0, limit, acslog.PAGE))


@pytest.mark.parametrize("reverse", [True, False])
async def test_a_poll_reads_back_to_the_oldest_entry_once(reverse: bool) -> None:
    """A log read from its end is read to its first entry, and no entry comes twice."""
    log: list[dict[str, Any]] = [_entry(1), _entry(2)]
    access = acslog.AccessLog(FakeLink(log, reverse=reverse))
    await access.poll()
    log.extend(_entry(n) for n in range(3, 46))  # 45 in all: a page and a half
    assert [frame.extra["serial"] for frame in await access.poll()] == list(range(3, 46))


def _minors(frames: list[FeedFrame]) -> list[int]:
    """The minor code of each frame, in order."""
    return [frame.extra["minor"] for frame in frames]


@pytest.mark.parametrize("reverse", [True, False])
async def test_an_entry_of_the_second_already_read_is_not_lost(reverse: bool) -> None:
    """A DS-KD8003 numbers no entry, and one opening writes several in a second, read halfway."""
    log = [_at(1, acslog.DoorEvent.UNLOCKED, 1), _at(2, acslog.DoorEvent.UNLOCKED, 1)]
    access = acslog.AccessLog(FakeLink(log, reverse=reverse))
    await access.poll()

    log.append(_at(2, acslog.DoorEvent.OPENED, 1))
    assert _minors(await access.poll()) == [0x19]
    log.append(_at(2, acslog.DoorEvent.OPENED, 2))  # the other door
    log.append(_at(2, acslog.DoorEvent.OPENED, 1))  # the same door again
    assert [frame.extra["door"] for frame in await access.poll()] == [2, 1]
    assert await access.poll() == []
    log.append(_at(3, acslog.DoorEvent.CLOSED, 1))
    assert _minors(await access.poll()) == [0x1A]


@pytest.mark.parametrize("reverse", [True, False])
async def test_entries_of_one_second_come_in_the_order_of_the_log(reverse: bool) -> None:
    """Opened then closed is not closed then opened, on one page or over two."""
    log = [_at(1, acslog.DoorEvent.UNLOCKED, 1), _at(2, acslog.DoorEvent.LOCKED, 1)]
    access = acslog.AccessLog(FakeLink(log, reverse=reverse))
    await access.poll()

    moves = [acslog.DoorEvent.OPENED, acslog.DoorEvent.CLOSED, acslog.DoorEvent.UNLOCKED]
    log.extend(_at(3, moves[n % 3], 1) for n in range(acslog.PAGE + 5))
    assert _minors(await access.poll()) == [moves[n % 3].minor for n in range(acslog.PAGE + 5)]


async def test_a_second_that_ends_a_page_is_read_whole() -> None:
    """The entries already read of the last second may be on the page after those that are new."""
    log = [_at(1, acslog.DoorEvent.UNLOCKED, 1), _at(2, acslog.DoorEvent.OPENED, 1)]
    access = acslog.AccessLog(FakeLink(log))
    await access.poll()

    log.extend(_at(2, acslog.DoorEvent.OPENED, 1) for _ in range(acslog.PAGE + 1))
    assert len(await access.poll()) == acslog.PAGE + 1


async def test_a_log_of_a_single_second_then_its_next_entry() -> None:
    """Nothing tells yet in which order the device lists its entries."""
    log = [_at(1, acslog.DoorEvent.UNLOCKED, 1)]
    access = acslog.AccessLog(FakeLink(log))
    await access.poll()

    log.append(_at(1, acslog.DoorEvent.OPENED, 1))
    assert _minors(await access.poll()) == [0x19]


async def test_latest_reads_no_more_than_its_pages() -> None:
    # Door 1 opened many times; door 2 never: the search stops before the oldest entries
    log = [_at(n, acslog.DoorEvent.OPENED, 1) for n in range(400)]
    link = FakeLink(log)

    newest = await acslog.AccessLog(link).latest(acslog.DoorEvent.OPENED, doors=(1, 2))

    assert newest.keys() == {1}
    assert newest[1].device_time is not None
    assert newest[1].device_time.strftime("%H:%M") == "06:39"
    # One search per page read, and the oldest pages never read
    limit = acslog.PAGE * acslog.MAX_PAGES
    assert [search[2] for search in link.searches] == list(range(0, limit, acslog.PAGE))


@pytest.mark.parametrize("reverse", [True, False])
async def test_a_higher_limit_finds_a_door_seldom_used(reverse: bool) -> None:
    # Door 2 opened once, before the 400 times door 1 did
    log = [_at(n, acslog.DoorEvent.OPENED, 1 if n else 2) for n in range(401)]
    access = acslog.AccessLog(FakeLink(log, reverse=reverse))

    assert (await access.latest(acslog.DoorEvent.OPENED, doors=(1, 2))).keys() == {1}
    assert (await access.latest(acslog.DoorEvent.OPENED, doors=(1, 2), limit=450)).keys() == {1, 2}
    assert (await access.door_states(doors=(1, 2))).keys() == {1}
    assert (await access.door_states(doors=(1, 2), limit=450))[2] == acslog.DoorState(open=True)


@pytest.mark.parametrize(("limit", "pages"), [(0, 1), (1, 1), (30, 1), (31, 2), (60, 2)])
async def test_a_limit_is_read_in_whole_pages(limit: int, pages: int) -> None:
    link = FakeLink([_at(n, acslog.DoorEvent.OPENED, 1) for n in range(200)])
    await acslog.AccessLog(link).latest(acslog.DoorEvent.OPENED, doors=(1, 2), limit=limit)
    assert len(link.searches) == pages


# --- the door of an event of a stream ----------------------------------------------------


def _posted(minor: int, time: str | None, door: int | None = 1) -> FeedFrame:
    """An access controller event as a stream gives it."""
    return FeedFrame(
        "AccessControllerEvent",
        "active",
        device_time=datetime.fromisoformat(time) if time else None,
        extra={"major": 5, "minor": minor, "door": door},
    )


@pytest.mark.parametrize("reverse", [True, False])
async def test_the_log_names_the_door_of_an_event(reverse: bool) -> None:
    log = [{**_entry(n), "minor": 25, "doorNo": 1 if n % 2 else 2} for n in range(1, 2 * acslog.PAGE)]
    access = acslog.AccessLog(FakeLink(log, reverse=reverse))
    posted = _posted(25, log[-2]["time"])
    log[-1]["minor"] = 26  # the other door closing, just after
    named = await access.with_logged_door(posted)
    assert named.extra["door"] == 2
    assert posted.extra["door"] == 1  # the event given is left as it was
    # Without a time, the newest entry with its codes
    assert (await access.with_logged_door(_posted(25, None))).extra["door"] == 2


async def test_an_event_the_log_does_not_have_yet(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(acslog, "LOG_DELAY", 0.0)
    link = FakeLink([{**_entry(1), "minor": 25}])
    access = acslog.AccessLog(link)
    late = _posted(25, "2026-11-14T09:00:00+01:00")
    assert await access.with_logged_door(late) is late
    assert len(link.searches) == 2
    # An event of no door, or no event of the access controller, is not looked for
    for other in (_posted(25, None, door=None), FeedFrame("VMD", "active")):
        assert await access.with_logged_door(other) is other
    assert len(link.searches) == 2
