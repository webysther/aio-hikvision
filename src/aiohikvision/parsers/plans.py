"""The plans of doors, people, card readers and call buttons, from their JSON.

The four parts of a plan have one shape for every family; only the names and places of the
documents and the elements that carry a period's mode differ (:class:`Family`). Those of doors,
people and readers are under ``/ISAPI/AccessControl/``, those of call buttons under
``/ISAPI/VideoIntercom/keyCfg/``. A :class:`Resource` is one document: how it is read as a model,
and which element each field of the model is written to.

Devices are loose with types: a flag may come as ``true`` or ``"true"``, a number as ``3`` or
``"3"``, a key with a space after it (``"groupName "``). Each value is read for what it means;
anything else is None, or left out of a list.
"""

from __future__ import annotations

import itertools
import operator
from calendar import Day
from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from datetime import date, datetime, time
from typing import TYPE_CHECKING, Any, Final

from aiohikvision.models.plans import (
    END_OF_DAY,
    AntiPassback,
    ButtonPlanMode,
    ButtonPress,
    DoorPlanMode,
    Following,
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
)
from aiohikvision.parsers._json import flag as _flag
from aiohikvision.parsers._json import integer as _integer
from aiohikvision.parsers._json import text as _text
from aiohikvision.parsers.ids import seg

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from aiohikvision.models.plans import PlanMode

RESOURCE_PATH: Final = "/ISAPI/{place}?format=json"
MAX_PERIODS: Final = 8
"""The most periods a day takes: their ``id`` goes from 1 to 8."""
MAX_BUTTON_PERIODS: Final = 5
"""The most periods a day takes in a plan of call buttons (a DS-KD8003)."""
MIN_INTERLOCKED: Final = 2
"""The fewest doors that can be interlocked: one door has no other to wait for."""
_MIDNIGHT: Final = "24:00:00"
"""How a device writes the end of a day."""
_MIDNIGHTS: Final = frozenset({_MIDNIGHT, "24:00"})
_DAYS: Final = {day.name.capitalize(): day for day in Day}
"""The weekdays as a device spells them (``Monday``)."""


@dataclass(frozen=True, slots=True)
class Family:
    """Whose plans: doors, people, card readers or call buttons."""

    prefix: str
    """What the names of its documents start with."""
    mode: str | None = None
    """The element of a period that carries its mode; None when a period has none."""
    modes: type[DoorPlanMode | ReaderMode | ButtonPlanMode] | None = None
    """The modes this library knows for it."""
    place: str | None = None
    """Where its documents are, by their short names (``weekPlan``), their capabilities under a
    name of their own; None for those of the access control, named alike."""
    function: str | None = None
    """The element that holds, instead of ``mode``, what the device does besides its usual modes."""
    press: str | None = None
    """The element that says how the button is pressed; None when nothing is pressed."""
    max_periods: int = MAX_PERIODS
    """The most periods a day takes."""


DOORS: Final = Family("DoorStatus", "doorStatus", DoorPlanMode)
PEOPLE: Final = Family("UserRight")
READERS: Final = Family("Verify", "verifyMode", ReaderMode)
BUTTONS: Final = Family(
    "KeyCfg",
    "callMethod",
    ButtonPlanMode,
    place="VideoIntercom/keyCfg",
    function="customFunctionType",
    press="keyPress",
    max_periods=MAX_BUTTON_PERIODS,
)


@dataclass(frozen=True, slots=True)
class Element:
    """Where a field of a model is written."""

    name: str
    """The element of the document."""
    encode: Callable[[Any, Any], object] = lambda _held, value: value
    """What is written, from what the device holds and the new value."""
    same: Callable[[Any, Any], bool] = operator.eq
    """Whether what reads back is what was written."""


@dataclass(frozen=True, slots=True)
class Resource[M]:
    """A document of plans or of rules: how to read it, and to change a part of it."""

    name: str
    """The root of its JSON."""
    read: Callable[[dict[str, Any]], M]
    elements: Mapping[str, Element]
    """The element of each field of the model that can be written."""
    place: str | None = None
    """Where it is under ``/ISAPI/``; None for ``AccessControl/`` and its name."""
    capabilities: str | None = None
    """The root of its capabilities; None when it is its name."""

    def _path(self, *more: str) -> str:
        """Return the path of the document, or of what is under it."""
        return RESOURCE_PATH.format(place="/".join((self.place or f"AccessControl/{self.name}", *more)))

    def path(self, number: int | None = None) -> str:
        """Return the path of the document, of one plan, door or reader by its number."""
        return self._path() if number is None else self._path(seg(str(number)))

    @property
    def capabilities_path(self) -> str:
        """The path of what the device takes in the document."""
        return self._path("capabilities")

    def parse(self, document: object) -> M | None:
        """Return the model of a document; None when the device sent none."""
        body = _root(_clean(document), self.name)
        return None if body is None else self.read(body)

    def edited(self, document: object, changes: Mapping[str, object]) -> dict[str, Any] | None:
        """Return the document with some fields of its model changed, the rest as the device wrote it.

        None when the document has no such root.
        """
        held = _root(document, self.name)
        if held is None or not isinstance(document, dict):
            return None
        body = dict(held)
        for field, value in changes.items():
            element = self.elements[field]
            key = next((key for key in body if key.strip() == element.name), element.name)
            body[key] = element.encode(body.get(key), value)
        return {**document, self.name: body}


# ---------------------------------------------------------------- the four parts of a plan


def _part[M](
    family: Family,
    part: str,
    read: Callable[[dict[str, Any]], M],
    elements: Mapping[str, Element],
    ending: str = "Cfg",
) -> Resource[M]:
    """Return one of the four parts of a family, under the name and at the place it gives it."""
    if family.place is None:
        return Resource(f"{family.prefix}{part}{ending}", read, elements)
    name = f"{family.prefix}{part}"
    return Resource(name, read, elements, f"{family.place}/{part[0].lower()}{part[1:]}", f"{name}Cap")


def week_plan(family: Family) -> Resource[WeekPlan]:
    """Return the week plans of a family."""
    return _part(
        family,
        "WeekPlan",
        lambda body: WeekPlan(_flag(body.get("enable")), _periods(body.get("WeekPlanCfg"), family)),
        {"enabled": Element("enable"), "periods": _periods_element("WeekPlanCfg", family)},
    )


def holiday_plan(family: Family) -> Resource[HolidayPlan]:
    """Return the holiday plans of a family."""
    return _part(
        family,
        "HolidayPlan",
        lambda body: HolidayPlan(
            _flag(body.get("enable")),
            _date(body.get("beginDate")),
            _date(body.get("endDate")),
            _periods(body.get("HolidayPlanCfg"), family),
        ),
        {
            "enabled": Element("enable"),
            "begin": Element("beginDate", lambda _held, value: value.isoformat()),
            "end": Element("endDate", lambda _held, value: value.isoformat()),
            "periods": _periods_element("HolidayPlanCfg", family),
        },
    )


def holiday_group(family: Family) -> Resource[HolidayGroup]:
    """Return the holiday groups of a family."""
    return _part(
        family,
        "HolidayGroup",
        lambda body: HolidayGroup(
            _flag(body.get("enable")), _text(body.get("groupName")), _numbers(body.get("holidayPlanNo"))
        ),
        {
            "enabled": Element("enable"),
            "name": Element("groupName"),
            "plans": Element("holidayPlanNo", _joined),
        },
    )


def template(family: Family) -> Resource[PlanTemplate]:
    """Return the templates of a family."""
    return _part(
        family,
        "PlanTemplate",
        lambda body: PlanTemplate(
            _flag(body.get("enable")),
            _text(body.get("templateName")),
            _integer(body.get("weekPlanNo")) or None,
            _numbers(body.get("holidayGroupNo")),
        ),
        {
            "enabled": Element("enable"),
            "name": Element("templateName"),
            "week_plan": Element("weekPlanNo"),
            "holiday_groups": Element("holidayGroupNo", _joined),
        },
        ending="",
    )


def check_periods(periods: Iterable[Period], family: Family, *, week: bool) -> tuple[Period, ...]:
    """Return the periods of a plan in order, or raise ``ValueError`` for what no device takes.

    Each period begins before it ends and has a weekday in a week plan only, a mode unless the
    family has none, a press only for a call button; those of a day are at most what the family
    takes, and do not overlap.
    """
    ordered = _in_order(periods)
    for period in ordered:
        if (period.day is not None) is not week:
            msg = "a period needs its weekday in a week plan, and has none in a holiday plan"
            raise ValueError(msg)
        if (period.mode is not None) is not (family.mode is not None):
            msg = "a period needs its mode in a plan of doors or readers, and has none in one of people"
            raise ValueError(msg)
        if period.press is not None and family.press is None:
            msg = "only a period of call buttons says how the button is pressed"
            raise ValueError(msg)
        if period.begin >= period.end:
            msg = "a period must begin before it ends"
            raise ValueError(msg)
    if any(count > family.max_periods for count in Counter(period.day for period in ordered).values()):
        msg = f"a day takes at most {family.max_periods} periods"
        raise ValueError(msg)
    if any(one.day == two.day and two.begin < one.end for one, two in itertools.pairwise(ordered)):
        msg = "the periods of a day must not overlap"
        raise ValueError(msg)
    return ordered


def parse_limits(family: Family, documents: Iterable[object]) -> PlanLimits | None:
    """Return how many plans a device takes, from the capabilities of the four parts of a family.

    In the order week plans, holiday plans, holiday groups, templates; None when it sent none.
    """
    parts: tuple[Resource[Any], ...] = tuple(
        part(family) for part in (week_plan, holiday_plan, holiday_group, template)
    )
    names = [part.capabilities or part.name for part in parts]
    found = [_root(_clean(document), name) for document, name in zip(documents, names, strict=True)]
    if all(body is None for body in found):
        return None
    week, holiday, group, following = (body or {} for body in found)
    period = _section(week, "WeekPlanCfg")
    options = [option for name in (family.mode, family.function) if name for option in _options(period, name)]
    return PlanLimits(
        week_plans=_highest(week, "planNo"),
        holiday_plans=_highest(holiday, "planNo"),
        holiday_groups=_highest(group, "groupNo"),
        templates=_highest(following, "templateNo"),
        periods=_highest(period, "id"),
        modes=tuple(mode for option in options if (mode := _mode(option, family)) is not None),
    )


# ---------------------------------------------------------------- what follows a template


def _following(name: str) -> Resource[Following]:
    return Resource(
        name, lambda body: Following(_integer(body.get("templateNo"))), {"template": Element("templateNo")}
    )


DOOR_TEMPLATE: Final = _following("DoorStatusPlan")
READER_TEMPLATE: Final = _following("CardReaderPlan")


# ---------------------------------------------------------------- who passes after whom


def _interlock(held: object, groups: Sequence[Sequence[int]]) -> list[dict[str, Any]]:
    """Return the interlocked groups, numbered from 1; one the device holds beyond them is emptied."""
    entries = {_integer(entry.get("id")): {**entry, "doorNoList": []} for entry in _objects(held)}
    for number, doors in enumerate(groups, start=1):
        entries[number] = {**entries.get(number, {}), "id": number, "doorNoList": list(doors)}
    return list(entries.values())


ANTI_PASSBACK: Final = Resource(
    "AntiSneakCfg",
    lambda body: AntiPassback(_flag(body.get("enable")), _integer(body.get("startCardReaderNo")) or None),
    {"enabled": Element("enable"), "first_reader": Element("startCardReaderNo")},
)
READER_ANTI_PASSBACK: Final = Resource(
    "CardReaderAntiSneakCfg",
    lambda body: ReaderAntiPassback(_flag(body.get("enable")), _numbers(body.get("followUpCardReader"))),
    {
        "enabled": Element("enable"),
        "next_readers": Element("followUpCardReader", lambda _held, value: list(value)),
    },
)
INTERLOCK: Final = Resource(
    "MultiDoorInterLockCfg",
    lambda body: Interlock(
        _flag(body.get("enable")),
        tuple(
            sorted(
                doors
                for group in _objects(body.get("MultiDoorGroup"))
                if (doors := _numbers(group.get("doorNoList")))
            )
        ),
    ),
    {"enabled": Element("enable"), "groups": Element("MultiDoorGroup", _interlock)},
)


def _read_multi_card(body: dict[str, Any]) -> MultiCard:
    return MultiCard(
        _flag(body.get("enable")),
        _integer(body.get("swipeIntervalTimeout")),
        tuple(
            MultiCardRule(
                number,
                _flag(rule.get("enable")),
                _integer(rule.get("templateNo")) or None,
                tuple(
                    MultiCardStep(
                        _integer(step.get("groupNo")),
                        _integer(step.get("memberNum")),
                        _integer(step.get("sequenceNo")),
                    )
                    for step in _objects(rule.get("GroupCombination"))
                    if _flag(step.get("enable")) is not False
                ),
            )
            for rule in _objects(body.get("GroupCfg"))
            if (number := _integer(rule.get("id"))) is not None
        ),
    )


def _read_group(body: dict[str, Any]) -> PersonGroup:
    valid = _section(body, "ValidPeriodCfg")
    limited = _flag(valid.get("enable")) is True
    return PersonGroup(
        _flag(body.get("enable")),
        _text(body.get("groupName")),
        _moment(valid.get("beginTime")) if limited else None,
        _moment(valid.get("endTime")) if limited else None,
    )


MULTI_CARD: Final = Resource(
    "MultiCardCfg",
    _read_multi_card,
    {"enabled": Element("enable"), "interval": Element("swipeIntervalTimeout")},
)
PERSON_GROUP: Final = Resource(
    "GroupCfg", _read_group, {"enabled": Element("enable"), "name": Element("groupName")}
)


# ---------------------------------------------------------------- periods


def _in_order(periods: Iterable[Period]) -> tuple[Period, ...]:
    """Return periods by weekday and time."""
    return tuple(sorted(periods, key=lambda period: (period.day or 0, period.begin, period.end)))


def _periods(held: object, family: Family) -> tuple[Period, ...]:
    """Return the periods in use of a plan; one switched off, or without its times, is left out."""
    found = []
    for entry in _objects(held):
        segment = _section(entry, "TimeSegment")
        begin, end = _time(segment.get("beginTime")), _time(segment.get("endTime"))
        if begin is None or end is None or _flag(entry.get("enable")) is False:
            continue
        press = _press(entry.get(family.press)) if family.press else None
        found.append(Period(begin, end, _period_mode(entry, family), _day(entry), press))
    return _in_order(found)


def _periods_element(name: str, family: Family) -> Element:
    """Return where the periods of a plan are written.

    A device may list every period it has room for, those in use or not, and may keep one it is
    not sent: each period it holds is sent back, switched off unless it is wanted.
    """

    def encode(held: object, periods: tuple[Period, ...]) -> list[dict[str, Any]]:
        entries = {
            (_day(entry), _integer(entry.get("id"))): {**entry, "enable": False} for entry in _objects(held)
        }
        used: Counter[Day | None] = Counter()
        for period in periods:
            used[period.day] += 1
            key = (period.day, used[period.day])
            entry: dict[str, Any] = entries.get(key, {})
            entry |= {
                "id": used[period.day],
                "enable": True,
                "TimeSegment": {
                    **_section(entry, "TimeSegment"),
                    "beginTime": _written(period.begin),
                    "endTime": _written(period.end),
                },
            }
            if period.day is not None:
                entry["week"] = period.day.name.capitalize()
            _write_mode(entry, period, family)
            entries[key] = entry
        return list(entries.values())

    return Element(name, encode, _same_periods)


def _same_periods(wanted: Iterable[Period], kept: Iterable[Period]) -> bool:
    """Whether a device kept the periods it was sent.

    A DS-KD8003 takes how the button is pressed and never gives it back: that is a short press. A
    long one it does not confirm was not kept, or the door could open by a short press unnoticed.
    """
    return [_pressed(period) for period in wanted] == [_pressed(period) for period in kept]


def _pressed(period: Period) -> Period:
    """Return a period with its press said."""
    return replace(period, press=period.press or ButtonPress.SHORT)


def _period_mode(entry: dict[str, Any], family: Family) -> PlanMode | None:
    """Return what happens during a period: what the device does besides its modes wins over them."""
    besides = _mode(entry.get(family.function), family) if family.function else None
    return besides or (_mode(entry.get(family.mode), family) if family.mode else None)


def _write_mode(entry: dict[str, Any], period: Period, family: Family) -> None:
    """Write what happens during a period, and how its button is pressed."""
    if family.mode is None:
        return
    mode = str(period.mode)
    if family.function is not None:
        entry.pop(family.function, None)
        if mode == ButtonPlanMode.OPEN_DOOR:  # beside a mode, which the device wants all the same
            entry[family.function] = mode
            mode = str(ButtonPlanMode.CALL_NUMBER)
    entry[family.mode] = mode
    if family.press is not None:
        entry[family.press] = str(period.press or ButtonPress.SHORT)


def _press(value: object) -> ButtonPress | None:
    """Return how a button is pressed; None when the device does not say."""
    return next((press for press in ButtonPress if press.value == _text(value)), None)


def _options(body: dict[str, Any], name: str) -> list[object]:
    """Return the options the capabilities give an element, listed or in a text."""
    offered = _section(body, name).get("@opt")
    return offered if isinstance(offered, list) else list((_text(offered) or "").split(","))


def _mode(value: object, family: Family) -> PlanMode | None:
    """Return a mode by the device's spelling; its own text when this library does not know it."""
    spelled = (_text(value) or "").strip()
    known = next((mode for mode in family.modes or () if mode.value == spelled), None)
    return known or spelled or None


def _day(entry: dict[str, Any]) -> Day | None:
    return _DAYS.get((_text(entry.get("week")) or "").strip().capitalize())


def _time(value: object) -> time | None:
    """Return a time of the day; :data:`END_OF_DAY` for ``24:00:00``, None for what is no time."""
    spelled = (_text(value) or "").strip()
    if spelled in _MIDNIGHTS:
        return END_OF_DAY
    try:
        return time.fromisoformat(spelled).replace(tzinfo=None)
    except ValueError:
        return None


def _written(moment: time) -> str:
    """Return a time as a device writes it."""
    return _MIDNIGHT if moment == END_OF_DAY else moment.isoformat(timespec="seconds")


# ---------------------------------------------------------------- values


def _clean(value: object) -> object:
    """Return the document with the spaces around its keys taken away."""
    if isinstance(value, dict):
        return {str(key).strip(): _clean(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_clean(item) for item in value]
    return value


def _root(document: object, name: str) -> dict[str, Any] | None:
    """Return the object a document holds under its root; None when it holds none."""
    body = document.get(name) if isinstance(document, dict) else None
    return body if isinstance(body, dict) else None


def _section(body: dict[str, Any], name: str) -> dict[str, Any]:
    """Return an object of the document; an empty one when it is missing."""
    return _root(body, name) or {}


def _objects(value: object) -> list[dict[str, Any]]:
    """Return the objects of a list; none when it is no list."""
    return [entry for entry in value if isinstance(entry, dict)] if isinstance(value, list) else []


def _highest(body: dict[str, Any], name: str) -> int | None:
    """Return the highest value the capabilities give an element."""
    return _integer(_section(body, name).get("@max"))


def _numbers(value: object) -> tuple[int, ...]:
    """Return the numbers of a list, or of a text (``1,2,3``), in order; 0 stands for none."""
    parts = value if isinstance(value, list) else str(value).split(",")
    return tuple(sorted({number for part in parts if (number := _integer(part))}))


def _joined(held: object, numbers: Sequence[int]) -> object:
    """Return numbers as the device holds them: a list, or a text (``1,2,3``)."""
    return list(numbers) if isinstance(held, list) else ",".join(str(number) for number in numbers)


def _date(value: object) -> date | None:
    moment = _moment(value)
    return moment.date() if moment is not None else None


def _moment(value: object) -> datetime | None:
    try:
        return datetime.fromisoformat((_text(value) or "").strip())
    except ValueError:
        return None
