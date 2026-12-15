"""When doors stand open, people may enter and card readers ask for what.

No access controller was measured: the answers below are made up, with the fields one sends,
the loose types (flags and numbers as text, a key with a space after it) and the missing ones.
Only the capabilities of the plans of people are those of a door station.
"""

from __future__ import annotations

import json
from calendar import Day
from dataclasses import dataclass, field
from datetime import date, datetime, time
from typing import TYPE_CHECKING, Any

import aiohttp
import pytest
from aiohttp import web

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.models.plans import (
    END_OF_DAY,
    REMOTE_OPENING,
    SUPER_PASSWORD,
    AntiPassback,
    DoorPlanMode,
    HolidayGroup,
    HolidayPlan,
    Interlock,
    MultiCard,
    MultiCardRule,
    MultiCardStep,
    Period,
    PersonGroup,
    PlanLimits,
    PlanTemplate,
    ReaderAntiPassback,
    ReaderMode,
    WeekPlan,
    weekly,
)
from aiohikvision.parsers import plans as parse
from aiohikvision.services.intercom.plans import NO_TEMPLATE, Plans
from aiohikvision.services.write import VerifyMismatch
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]

BASE = "/ISAPI/AccessControl/"
OK = {"statusCode": 1, "statusString": "OK", "subStatusCode": "ok"}


def entry(day: str | None, number: int, begin: str, end: str, **more: Any) -> dict[str, Any]:
    """A period as a device writes it."""
    week = {} if day is None else {"week": day}
    return {
        **week,
        "id": number,
        "enable": True,
        "TimeSegment": {"beginTime": begin, "endTime": end},
        **more,
    }


@dataclass
class Controller:
    """The documents of an access controller, kept as written.

    ``ignores`` answers every write OK and changes nothing; ``forgets`` drops the document.
    """

    documents: dict[str, dict[str, Any]] = field(default_factory=dict)
    ignores: bool = False
    forgets: bool = False
    written: list[tuple[str, dict[str, Any]]] = field(default_factory=list)

    def attach(self, device: FakeIsapiDevice) -> None:
        for name in self.documents:
            device.responders[BASE + name] = self._answer(name)

    def _answer(self, name: str) -> Callable[[str, str], web.Response]:
        def answer(method: str, body: str) -> web.Response:
            if method == "GET":
                return web.json_response(self.documents[name])
            document = json.loads(body)
            self.written.append((f"{method} {name}", document))
            if self.forgets:
                self.documents[name] = {}
            elif not self.ignores:
                self.documents[name] = document
            return web.json_response(OK)

        return answer


@pytest.fixture
async def session() -> AsyncIterator[aiohttp.ClientSession]:
    async with aiohttp.ClientSession() as client:
        yield client


@pytest.fixture
def controller() -> Controller:
    return Controller()


@pytest.fixture
def fake() -> FakeIsapiDevice:
    return FakeIsapiDevice("door_station")


@pytest.fixture
def opened(serve: Serve, session, controller, fake) -> Callable[..., Awaitable[Plans]]:
    async def start(**documents: dict[str, Any]) -> Plans:
        # A document is named by its path, "/" spelled "__"
        controller.documents = {name.replace("__", "/"): {**body} for name, body in documents.items()}
        controller.attach(fake)
        server = await serve(fake)
        return Plans(
            IsapiLink(session, Endpoint("127.0.0.1", server.port), fake.username, fake.password),
        )

    return start


# ------------------------------------------------------------------ reading


async def test_a_week_plan_of_a_door(opened) -> None:
    plans = await opened(
        DoorStatusWeekPlanCfg__1={
            "DoorStatusWeekPlanCfg": {
                "enable": "true",
                "WeekPlanCfg": [
                    entry("Tuesday", 1, "00:00:00", "24:00:00", doorStatus="normal"),
                    entry("Monday", 2, "13:00", "24:00", doorStatus="remainClosed"),
                    entry("Monday", "1", "08:00:00+08:00", "12:00:00", doorStatus="remainOpen"),
                    entry("Sunday", 1, "01:00:00", "02:00:00", doorStatus="halfOpen"),
                    entry("Sunday", 2, "03:00:00", "04:00:00"),
                    entry("Friday", 1, "00:00:00", "00:00:00", doorStatus="invalid", enable="false"),
                    entry("Friday", 2, "noon", "13:00:00", doorStatus="normal"),
                    {"week": "Friday", "id": 3, "enable": True},
                    "not a period",
                ],
            }
        }
    )
    assert await plans.doors.week_plan(1) == WeekPlan(
        enabled=True,
        periods=(
            Period(time(8), time(12), DoorPlanMode.REMAIN_OPEN, Day.MONDAY),
            Period(time(13), END_OF_DAY, DoorPlanMode.REMAIN_CLOSED, Day.MONDAY),
            Period(time(0), END_OF_DAY, DoorPlanMode.NORMAL, Day.TUESDAY),
            Period(time(1), time(2), "halfOpen", Day.SUNDAY),
            Period(time(3), time(4), None, Day.SUNDAY),
        ),
    )


async def test_the_holidays_and_the_template_of_a_reader(opened) -> None:
    plans = await opened(
        VerifyHolidayPlanCfg__1={
            "VerifyHolidayPlanCfg": {
                "enable": True,
                "beginDate": "2026-12-24",
                "endDate": "2026-12-26T00:00:00",
                "HolidayPlanCfg": [entry(None, 1, "00:00:00", "24:00:00", verifyMode="cardAndPw")],
            }
        },
        VerifyHolidayGroupCfg__1={
            "VerifyHolidayGroupCfg": {"enable": True, "groupName ": "REDACTED", "holidayPlanNo": "3, 1,2"}
        },
        VerifyPlanTemplate__1={
            "VerifyPlanTemplate": {
                "enable": False,
                "templateName": "REDACTED",
                "weekPlanNo": "1",
                "holidayGroupNo": [1, "2"],
            }
        },
        CardReaderPlan__1={"CardReaderPlan": {"templateNo": "1"}},
        CardReaderPlan__2={"CardReaderPlan": {"templateNo": 0}},
        CardReaderPlan__3={"CardReaderPlan": {}},
    )
    readers = plans.readers
    assert await readers.holiday_plan(1) == HolidayPlan(
        enabled=True,
        begin=date(2026, 12, 24),
        end=date(2026, 12, 26),
        periods=(Period(time(0), END_OF_DAY, ReaderMode.CARD_AND_PIN),),
    )
    assert await readers.holiday_group(1) == HolidayGroup(enabled=True, name="REDACTED", plans=(1, 2, 3))
    assert await readers.template(1) == PlanTemplate(
        enabled=False, name="REDACTED", week_plan=1, holiday_groups=(1, 2)
    )
    assert await readers.followed(1) == 1
    assert await readers.followed(2) == NO_TEMPLATE
    assert await readers.followed(3) is None


async def test_documents_that_say_nothing(opened) -> None:
    plans = await opened(
        UserRightWeekPlanCfg__1={"UserRightWeekPlanCfg": {}},
        UserRightHolidayPlanCfg__1={"UserRightHolidayPlanCfg": {"beginDate": "", "endDate": 7}},
        UserRightHolidayGroupCfg__1={"UserRightHolidayGroupCfg": {"groupName": "", "holidayPlanNo": ""}},
        UserRightPlanTemplate__1={"UserRightPlanTemplate": {"weekPlanNo": 0, "holidayGroupNo": "0"}},
        UserRightPlanTemplate__2={"other": {}},
    )
    assert await plans.people.week_plan(1) == WeekPlan(enabled=None)
    assert await plans.people.holiday_plan(1) == HolidayPlan(enabled=None)
    assert await plans.people.holiday_group(1) == HolidayGroup(enabled=None)
    assert await plans.people.template(1) == PlanTemplate(enabled=None)
    assert await plans.people.template(2) is None


async def test_a_device_without_any_of_it(opened) -> None:
    plans = await opened()
    assert await plans.doors.limits() is None
    assert await plans.doors.week_plan(1) is None
    assert await plans.doors.holiday_plan(1) is None
    assert await plans.doors.holiday_group(1) is None
    assert await plans.doors.template(1) is None
    assert await plans.doors.followed(1) is None
    assert await plans.anti_passback() is None
    assert await plans.reader_anti_passback(1) is None
    assert await plans.interlock() is None
    assert await plans.multi_card(1) is None
    assert await plans.person_group(1) is None
    with pytest.raises(Unsupported):
        await plans.doors.follow(1, 1)


async def test_what_a_door_station_takes_for_people(opened, fake) -> None:
    for name in (
        "UserRightWeekPlanCfg",
        "UserRightHolidayPlanCfg",
        "UserRightHolidayGroupCfg",
        "UserRightPlanTemplate",
    ):
        # The capture was made without asking for JSON
        fake.aliases[f"{BASE}{name}/capabilities?format=json"] = f"{BASE}{name}/capabilities"
    plans = await opened()
    assert await plans.people.limits() == PlanLimits(
        week_plans=255, holiday_plans=1024, holiday_groups=64, templates=255, periods=8
    )


def test_the_modes_a_family_offers() -> None:
    week = {
        "VerifyWeekPlanCfg ": {
            "planNo": {"@min": 1, "@max": "16"},
            "WeekPlanCfg": {"verifyMode": {"@opt": "card, fpOrCard,iris"}},
        }
    }
    assert parse.parse_limits(parse.READERS, [week, None, None, None]) == PlanLimits(
        week_plans=16, modes=(ReaderMode.CARD, ReaderMode.FINGERPRINT_OR_CARD, "iris")
    )
    listed = {"DoorStatusWeekPlanCfg": {"WeekPlanCfg": {"doorStatus": {"@opt": ["normal", None]}}}}
    assert parse.parse_limits(parse.DOORS, [listed, None, None, None]) == PlanLimits(
        modes=(DoorPlanMode.NORMAL,)
    )
    templates = {"DoorStatusPlanTemplate": {"templateNo ": {"@max": 16}}}
    assert parse.parse_limits(parse.DOORS, [None, None, None, templates]) == PlanLimits(templates=16)


# ------------------------------------------------------------------ writing plans


async def test_replacing_the_periods_of_a_week_plan(opened, controller) -> None:
    plans = await opened(
        DoorStatusWeekPlanCfg__2={
            "DoorStatusWeekPlanCfg": {
                "enable": False,
                "operateType": "byTerminal",
                "WeekPlanCfg": [
                    entry("Monday", 1, "00:00:00", "24:00:00", doorStatus="normal", extra=1),
                    entry("Monday", 2, "00:00:00", "00:00:00", doorStatus="invalid", enable=False),
                ],
            }
        }
    )
    periods = weekly(time(8), time(18), DoorPlanMode.REMAIN_OPEN, days=(Day.TUESDAY, Day.MONDAY))
    plan = await plans.doors.set_week_plan(2, periods)
    assert plan == WeekPlan(enabled=True, periods=(periods[1], periods[0]))
    # What the device held beyond the new periods goes back switched off, the rest as it was
    assert controller.written == [
        (
            "PUT DoorStatusWeekPlanCfg/2",
            {
                "DoorStatusWeekPlanCfg": {
                    "enable": True,
                    "operateType": "byTerminal",
                    "WeekPlanCfg": [
                        entry("Monday", 1, "08:00:00", "18:00:00", doorStatus="remainOpen", extra=1),
                        entry("Monday", 2, "00:00:00", "00:00:00", doorStatus="invalid", enable=False),
                        entry("Tuesday", 1, "08:00:00", "18:00:00", doorStatus="remainOpen"),
                    ],
                }
            },
        )
    ]


async def test_people_have_periods_without_a_mode(opened, controller) -> None:
    plans = await opened(UserRightWeekPlanCfg__1={"UserRightWeekPlanCfg": {"WeekPlanCfg": []}})
    plan = await plans.people.set_week_plan(1, weekly(time(0), END_OF_DAY), enabled=False)
    assert plan.enabled is False
    assert [period.day for period in plan.periods] == list(Day)
    written = controller.written[0][1]["UserRightWeekPlanCfg"]["WeekPlanCfg"]
    assert written[6] == entry("Sunday", 1, "00:00:00", "24:00:00")


async def test_a_holiday_of_a_reader(opened, controller) -> None:
    plans = await opened(
        VerifyHolidayPlanCfg__1={
            "VerifyHolidayPlanCfg": {"enable": False, "beginDate": "", "endDate": "", "HolidayPlanCfg": []}
        }
    )
    periods = (Period(time(12), END_OF_DAY, "iris"), Period(time(0), time(12), ReaderMode.FACE))
    plan = await plans.readers.set_holiday_plan(1, date(2026, 12, 24), date(2026, 12, 25), periods)
    assert plan == HolidayPlan(
        enabled=True, begin=date(2026, 12, 24), end=date(2026, 12, 25), periods=(periods[1], periods[0])
    )
    assert controller.written[0][1]["VerifyHolidayPlanCfg"] == {
        "enable": True,
        "beginDate": "2026-12-24",
        "endDate": "2026-12-25",
        "HolidayPlanCfg": [
            entry(None, 1, "00:00:00", "12:00:00", verifyMode="face"),
            entry(None, 2, "12:00:00", "24:00:00", verifyMode="iris"),
        ],
    }


async def test_groups_templates_and_who_follows_them(opened, controller) -> None:
    plans = await opened(
        DoorStatusHolidayGroupCfg__1={
            "DoorStatusHolidayGroupCfg": {"enable": True, "groupName ": "old", "holidayPlanNo": "1"}
        },
        DoorStatusPlanTemplate__2={
            "DoorStatusPlanTemplate": {
                "enable": "false",
                "templateName": "kept",
                "weekPlanNo": 1,
                "holidayGroupNo": [1],
            }
        },
        DoorStatusPlan__1={"DoorStatusPlan": {"templateNo": 0}},
    )
    group = await plans.doors.set_holiday_group(1, name="new", plans=(2, 3))
    assert group == HolidayGroup(enabled=True, name="new", plans=(2, 3))
    template = await plans.doors.set_template(2, week_plan=2, holiday_groups=(), enabled=True)
    assert template == PlanTemplate(enabled=True, name="kept", week_plan=2)
    await plans.doors.follow(1, 2)
    assert await plans.doors.followed(1) == 2
    assert [document for _, document in controller.written] == [
        {"DoorStatusHolidayGroupCfg": {"enable": True, "groupName ": "new", "holidayPlanNo": "2,3"}},
        {
            "DoorStatusPlanTemplate": {
                "enable": True,
                "templateName": "kept",
                "weekPlanNo": 2,
                "holidayGroupNo": [],
            }
        },
        {"DoorStatusPlan": {"templateNo": 2}},
    ]
    await plans.doors.follow(1, NO_TEMPLATE)
    assert await plans.doors.followed(1) == NO_TEMPLATE


async def test_a_device_that_does_not_keep_what_it_is_sent(opened, controller) -> None:
    plans = await opened(DoorStatusPlan__1={"DoorStatusPlan": {"templateNo": 0}})
    controller.ignores = True
    with pytest.raises(VerifyMismatch) as raised:
        await plans.doors.follow(1, 2)
    assert raised.value.element == "templateNo"
    controller.forgets = True
    with pytest.raises(VerifyMismatch) as raised:
        await plans.doors.follow(1, 2)
    assert raised.value.element == "DoorStatusPlan"
    with pytest.raises(Unsupported, match="has no DoorStatusPlan"):
        await plans.doors.follow(1, 2)


NOON = (time(0), time(12))


@pytest.mark.parametrize(
    ("periods", "said"),
    [
        ([Period(*NOON, "normal")], "weekday"),
        ([Period(*NOON, None, Day.MONDAY)], "mode"),
        ([Period(time(12), time(12), "normal", Day.MONDAY)], "begin before"),
        ([Period(time(hour), time(hour + 1), "normal", Day.MONDAY) for hour in range(9)], "at most 8"),
        (
            [Period(*NOON, "normal", Day.MONDAY), Period(time(11), time(13), "sleep", Day.MONDAY)],
            "overlap",
        ),
    ],
)
async def test_periods_no_device_takes(opened, periods, said) -> None:
    plans = await opened()
    with pytest.raises(ValueError, match=said):
        await plans.doors.set_week_plan(1, periods)


async def test_what_is_refused_before_anything_is_sent(opened, fake) -> None:
    plans = await opened()
    with pytest.raises(ValueError, match="weekday"):
        await plans.people.set_holiday_plan(
            1, date(2026, 1, 1), date(2026, 1, 1), weekly(*NOON, days=[Day.MONDAY])
        )
    with pytest.raises(ValueError, match="mode"):
        await plans.people.set_week_plan(1, weekly(*NOON, "normal"))
    with pytest.raises(ValueError, match="end before"):
        await plans.people.set_holiday_plan(1, date(2026, 1, 2), date(2026, 1, 1), ())
    with pytest.raises(ValueError, match="nothing to change"):
        await plans.people.set_template(1)
    with pytest.raises(ValueError, match="2 doors"):
        await plans.set_interlock(groups=[(1, 1)])
    assert not fake.requests


# ------------------------------------------------------------------ who enters after whom


async def test_anti_passback(opened, controller) -> None:
    plans = await opened(
        AntiSneakCfg={"AntiSneakCfg": {"enable": "false", "startCardReaderNo": 0}},
        CardReaderAntiSneakCfg__1={"CardReaderAntiSneakCfg": {"enable": True, "followUpCardReader": [3, 2]}},
    )
    assert await plans.anti_passback() == AntiPassback(enabled=False)
    assert await plans.set_anti_passback(enabled=True, first_reader=1) == AntiPassback(
        enabled=True, first_reader=1
    )
    assert await plans.set_anti_passback(first_reader=0) == AntiPassback(enabled=True)
    assert await plans.reader_anti_passback(1) == ReaderAntiPassback(enabled=True, next_readers=(2, 3))
    assert await plans.set_reader_anti_passback(1, next_readers=(4,)) == ReaderAntiPassback(
        enabled=True, next_readers=(4,)
    )
    assert controller.written[-1][1] == {
        "CardReaderAntiSneakCfg": {"enable": True, "followUpCardReader": [4]}
    }


async def test_interlocked_doors(opened, controller) -> None:
    plans = await opened(
        MultiDoorInterLockCfg={
            "MultiDoorInterLockCfg": {
                "enable": False,
                "MultiDoorGroup": [
                    {"id": 1, "doorNoList": [3, 1], "extra": 1},
                    {"id": 2, "doorNoList": [2, 4]},
                    {"id": 3, "doorNoList": []},
                ],
            }
        }
    )
    assert await plans.interlock() == Interlock(enabled=False, groups=((1, 3), (2, 4)))
    assert await plans.set_interlock(enabled=True) == Interlock(enabled=True, groups=((1, 3), (2, 4)))
    assert await plans.set_interlock(groups=[(1, 2)]) == Interlock(enabled=True, groups=((1, 2),))
    assert controller.written[-1][1]["MultiDoorInterLockCfg"]["MultiDoorGroup"] == [
        {"id": 1, "doorNoList": [1, 2], "extra": 1},
        {"id": 2, "doorNoList": []},
        {"id": 3, "doorNoList": []},
    ]


async def test_a_door_that_needs_several_cards(opened) -> None:
    plans = await opened(
        MultiCardCfg__1={
            "MultiCardCfg": {
                "enable": True,
                "swipeIntervalTimeout": "10",
                "GroupCfg": [
                    {
                        "id": 1,
                        "enable": True,
                        "templateNo": 1,
                        "GroupCombination": [
                            {"enable": 1, "memberNum": 2, "sequenceNo": 1, "groupNo": 1},
                            {"enable": 0, "memberNum": 1, "sequenceNo": 2, "groupNo": 2},
                            {"memberNum": 1, "sequenceNo": 2, "groupNo": SUPER_PASSWORD},
                            {"groupNo": REMOTE_OPENING},
                        ],
                    },
                    {"id": 2, "enable": "false", "templateNo": 0},
                    {"enable": True},
                ],
            }
        }
    )
    rules = (
        MultiCardRule(
            1,
            enabled=True,
            template=1,
            steps=(MultiCardStep(1, 2, 1), MultiCardStep(65534, 1, 2), MultiCardStep(65535)),
        ),
        MultiCardRule(2, enabled=False),
    )
    assert await plans.multi_card(1) == MultiCard(enabled=True, interval=10, rules=rules)
    assert await plans.set_multi_card(1, enabled=False, interval=20) == MultiCard(
        enabled=False, interval=20, rules=rules
    )


async def test_a_group_of_people(opened) -> None:
    begin, end = "2026-01-01T00:00:00", "2026-12-31T23:59:59"
    period = {"enable": True, "beginTime": begin, "endTime": end}
    plans = await opened(
        GroupCfg__1={"GroupCfg": {"enable": False, "ValidPeriodCfg": period, "groupName ": "REDACTED"}},
        GroupCfg__2={"GroupCfg": {"enable": True, "ValidPeriodCfg": {**period, "enable": "false"}}},
    )
    group = await plans.set_person_group(1, enabled=True)
    assert group == PersonGroup(
        enabled=True, name="REDACTED", begin=datetime.fromisoformat(begin), end=datetime.fromisoformat(end)
    )
    assert "REDACTED" not in repr(group)
    assert await plans.person_group(2) == PersonGroup(enabled=True)
    assert (await plans.set_person_group(2, name="second")).name == "second"


def test_every_mode_has_a_code_and_is_found_by_it() -> None:
    for values in (DoorPlanMode, ReaderMode):
        assert all(values.from_code(mode.code) is mode for mode in values)
