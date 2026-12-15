"""When doors stand open, people may enter and card readers ask for what, and who enters after whom.

For door stations and access controllers (``/ISAPI/AccessControl/``); the plans of the call
buttons of a door station are a :class:`PlanSet` too (``intercom.buttons.plans``). The doors, the people
and the card readers each have their own week plans, holiday plans, holiday groups and
templates, numbered from 1 (:class:`PlanSet`), and follow a template: a door or a reader by
its number (:meth:`FollowedPlanSet.follow`), a person by the ``planTemplateNo`` of each door
they may open. To keep a door unlocked on working days::

    plans = Plans(device.link)
    working_days = weekly(time(8), time(18), DoorPlanMode.REMAIN_OPEN, days=tuple(Day)[:5])
    await plans.doors.set_week_plan(2, working_days)
    await plans.doors.set_template(2, name="Office", week_plan=2, enabled=True)
    await plans.doors.follow(1, 2)

A template may be followed by several doors, people or readers: a change to it, or to its
plans, is a change for all of them.

A read gives None on a device without the document. A write reads the document, changes only
what it is asked to, writes it back and reads it again: ``Unsupported`` on a device without
it, ``VerifyMismatch`` when the device does not keep what was written, ``ValueError`` before
anything is sent for what no device takes.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any, Final

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.parsers import plans as parse
from aiohikvision.services._untried import say_untried, untried
from aiohikvision.services.write import VerifyMismatch
from aiohikvision.uncovered import not_yet

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence
    from datetime import date

    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.models.plans import (
        AntiPassback,
        Following,
        HolidayGroup,
        HolidayPlan,
        Interlock,
        MultiCard,
        Period,
        PersonGroup,
        PlanLimits,
        PlanTemplate,
        ReaderAntiPassback,
        WeekPlan,
    )

NO_TEMPLATE: Final = 0
"""The template number of a door or a reader that follows none, and stays in its normal mode."""


async def _read[M](link: IsapiLink, resource: parse.Resource[M], number: int | None = None) -> M | None:
    """Read a document; None when the device has none."""
    return resource.parse(await link.read_json(resource.path(number), optional=True))


async def _change[M](
    link: IsapiLink, resource: parse.Resource[M], number: int | None = None, **asked: object
) -> M:
    """Change the fields of a document that are not None, and return it as it reads back."""
    changes = {field: value for field, value in asked.items() if value is not None}
    if not changes:
        msg = "nothing to change"
        raise ValueError(msg)
    path = resource.path(number)
    edited = resource.edited(await link.read_json(path), changes)
    if edited is None:
        msg = f"{path} has no {resource.name}"
        raise Unsupported(msg)
    await link.call("PUT", path, body=json.dumps(edited), content_type="application/json")
    wanted, kept = resource.parse(edited), resource.parse(await link.read_json(path))
    if kept is None:
        msg = f"{path} no longer has {resource.name}"
        raise VerifyMismatch(msg, 200, "verify", element=resource.name)
    for field in changes:
        element = resource.elements[field]
        if not element.same(getattr(wanted, field), getattr(kept, field)):
            msg = f"{element.name} did not stick"
            raise VerifyMismatch(msg, 200, "verify", element=element.name)
    return kept


class PlanSet:
    """The week plans, holiday plans, holiday groups and templates of one family."""

    def __init__(self, link: IsapiLink, family: parse.Family) -> None:
        """Read and change the plans of a family through the link of the device."""
        self.link = link
        self.family = family

    def _say_untried(self, write: str) -> None:
        """Say that a write was never tried, but for the plans of the buttons: a DS-KD8003 took them all."""
        if self.family is not parse.BUTTONS:
            say_untried(f"PlanSet.{write}")

    async def limits(self) -> PlanLimits | None:
        """Read how many plans the device holds and the modes they take; None when it does not say."""
        parts: tuple[parse.Resource[Any], ...] = (
            parse.week_plan(self.family),
            parse.holiday_plan(self.family),
            parse.holiday_group(self.family),
            parse.template(self.family),
        )
        documents = [await self.link.read_json(part.capabilities_path, optional=True) for part in parts]
        return parse.parse_limits(self.family, documents)

    async def week_plan(self, number: int) -> WeekPlan | None:
        """Read a week plan."""
        return await _read(self.link, parse.week_plan(self.family), number)

    async def set_week_plan(
        self, number: int, periods: Iterable[Period], *, enabled: bool = True
    ) -> WeekPlan:
        """Replace the periods of a week plan, each with its weekday (``weekly`` makes them).

        A DS-KD8003 does not give back how a call button is pressed: asking for a long press raises
        ``VerifyMismatch`` there, though the plan was sent.
        """
        self._say_untried("set_week_plan")
        ordered = parse.check_periods(periods, self.family, week=True)
        resource = parse.week_plan(self.family)
        return await _change(self.link, resource, number, enabled=enabled, periods=ordered)

    async def holiday_plan(self, number: int) -> HolidayPlan | None:
        """Read a holiday plan."""
        return await _read(self.link, parse.holiday_plan(self.family), number)

    async def set_holiday_plan(
        self, number: int, begin: date, end: date, periods: Iterable[Period], *, enabled: bool = True
    ) -> HolidayPlan:
        """Replace the dates of a holiday plan, the last one included, and its periods.

        A long press of a call button raises ``VerifyMismatch`` as in :meth:`set_week_plan`.
        """
        self._say_untried("set_holiday_plan")
        if begin > end:
            msg = "a holiday must not end before it begins"
            raise ValueError(msg)
        ordered = parse.check_periods(periods, self.family, week=False)
        resource = parse.holiday_plan(self.family)
        return await _change(
            self.link, resource, number, enabled=enabled, begin=begin, end=end, periods=ordered
        )

    async def holiday_group(self, number: int) -> HolidayGroup | None:
        """Read a holiday group."""
        return await _read(self.link, parse.holiday_group(self.family), number)

    async def set_holiday_group(
        self,
        number: int,
        *,
        name: str | None = None,
        plans: Sequence[int] | None = None,
        enabled: bool | None = None,
    ) -> HolidayGroup:
        """Change a holiday group: its name, the numbers of its holiday plans, whether it is in use."""
        self._say_untried("set_holiday_group")
        resource = parse.holiday_group(self.family)
        return await _change(self.link, resource, number, name=name, plans=plans, enabled=enabled)

    async def template(self, number: int) -> PlanTemplate | None:
        """Read a template."""
        return await _read(self.link, parse.template(self.family), number)

    async def set_template(
        self,
        number: int,
        *,
        name: str | None = None,
        week_plan: int | None = None,
        holiday_groups: Sequence[int] | None = None,
        enabled: bool | None = None,
    ) -> PlanTemplate:
        """Change a template: its name, its week plan, its holiday groups, whether it is in use."""
        self._say_untried("set_template")
        return await _change(
            self.link,
            parse.template(self.family),
            number,
            name=name,
            week_plan=week_plan,
            holiday_groups=holiday_groups,
            enabled=enabled,
        )


class FollowedPlanSet(PlanSet):
    """The plans of doors or card readers, and which template each door or reader follows."""

    def __init__(self, link: IsapiLink, family: parse.Family, following: parse.Resource[Following]) -> None:
        """Read and change the plans of a family, and who follows them, through the link."""
        super().__init__(link, family)
        self._following = following

    async def followed(self, number: int) -> int | None:
        """Read the template a door or reader follows: :data:`NO_TEMPLATE`, or None when unknown."""
        following = await _read(self.link, self._following, number)
        return following.template if following is not None else None

    @untried
    async def follow(self, number: int, template: int) -> None:
        """Have a door or reader follow a template; :data:`NO_TEMPLATE` brings it back to normal."""
        await _change(self.link, self._following, number, template=template)


class Plans:
    """The plans of a door station or an access controller, and its rules of who enters after whom."""

    def __init__(self, link: IsapiLink) -> None:
        """Read and change the plans through the link of the device."""
        self.link = link
        self.doors = FollowedPlanSet(link, parse.DOORS, parse.DOOR_TEMPLATE)
        """When each door follows its lock, stays open or stays closed."""
        self.people = PlanSet(link, parse.PEOPLE)
        """When people may enter."""
        self.readers = FollowedPlanSet(link, parse.READERS, parse.READER_TEMPLATE)
        """What each card reader asks for, and when."""

    async def anti_passback(self) -> AntiPassback | None:
        """Read whether a person must leave before they enter again."""
        return await _read(self.link, parse.ANTI_PASSBACK)

    @untried
    async def set_anti_passback(
        self, *, enabled: bool | None = None, first_reader: int | None = None
    ) -> AntiPassback:
        """Change whether the device checks it, and the reader everyone starts at (0 for none)."""
        return await _change(self.link, parse.ANTI_PASSBACK, enabled=enabled, first_reader=first_reader)

    async def reader_anti_passback(self, reader: int) -> ReaderAntiPassback | None:
        """Read which card readers take a person who passed this one."""
        return await _read(self.link, parse.READER_ANTI_PASSBACK, reader)

    @untried
    async def set_reader_anti_passback(
        self, reader: int, *, enabled: bool | None = None, next_readers: Sequence[int] | None = None
    ) -> ReaderAntiPassback:
        """Change whether a card reader takes part, and the readers that may follow it."""
        return await _change(
            self.link, parse.READER_ANTI_PASSBACK, reader, enabled=enabled, next_readers=next_readers
        )

    async def interlock(self) -> Interlock | None:
        """Read the doors of which only one opens at a time."""
        return await _read(self.link, parse.INTERLOCK)

    @untried
    async def set_interlock(
        self, *, enabled: bool | None = None, groups: Sequence[Sequence[int]] | None = None
    ) -> Interlock:
        """Change whether doors are interlocked, and every group of them."""
        if any(len(set(doors)) < parse.MIN_INTERLOCKED for doors in groups or ()):
            msg = f"an interlocked group needs {parse.MIN_INTERLOCKED} doors"
            raise ValueError(msg)
        return await _change(self.link, parse.INTERLOCK, enabled=enabled, groups=groups)

    async def multi_card(self, door: int) -> MultiCard | None:
        """Read whether a door needs the cards of several people, and whose."""
        return await _read(self.link, parse.MULTI_CARD, door)

    @untried
    async def set_multi_card(
        self, door: int, *, enabled: bool | None = None, interval: int | None = None
    ) -> MultiCard:
        """Change whether a door needs several cards, and the seconds it waits for the next one."""
        return await _change(self.link, parse.MULTI_CARD, door, enabled=enabled, interval=interval)

    async def person_group(self, number: int) -> PersonGroup | None:
        """Read a group of people of the multi-card rules."""
        return await _read(self.link, parse.PERSON_GROUP, number)

    @untried
    async def set_person_group(
        self, number: int, *, name: str | None = None, enabled: bool | None = None
    ) -> PersonGroup:
        """Change the name of a group of people, and whether it is in use."""
        return await _change(self.link, parse.PERSON_GROUP, number, name=name, enabled=enabled)

    @not_yet("PUT", "/ISAPI/AccessControl/EventCardLinkageCfg/<ID>")
    async def link_event(self, number: int, event: str, action: str) -> None:
        """Not implemented yet: have an event or a card do something: open a door, sound the buzzer."""

    @not_yet("PUT", "/ISAPI/AccessControl/remoteControlPWCfg/door/<ID>")
    async def set_remote_password(self, password: str, door: int = 1) -> None:
        """Not implemented yet: change the password asked for to open a door remotely."""

    @not_yet("PUT", "/ISAPI/AccessControl/Configuration/attendanceMode")
    async def set_attendance_mode(self, mode: str) -> None:
        """Not implemented yet: change how attendance is taken: by hand, by the clock."""

    @not_yet("PUT", "/ISAPI/AccessControl/ClearAntiSneak")
    async def forget_passages(self) -> None:
        """Not implemented yet: forget who went in and out, so that anti-passback lets everyone pass again."""


__all__ = ["NO_TEMPLATE", "FollowedPlanSet", "PlanSet", "Plans"]
