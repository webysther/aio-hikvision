"""When doors stand open, people may enter, card readers ask for what and call buttons do what.

An access controller, or a door station, keeps the same four parts for its doors, for its
people and for its card readers: week plans (the periods of each weekday), holiday plans (the
periods of some dates, which win over the week), holiday groups (several holiday plans) and
templates (one week plan and its holiday groups). A door, a person or a reader follows one
template. A door station keeps them for its call buttons too. Times are the device's own,
without a zone.
"""

from __future__ import annotations

from calendar import Day
from dataclasses import dataclass, field
from datetime import date, datetime, time
from typing import TYPE_CHECKING, Final

from aiohikvision.models._coded import CodedEnum, coded

if TYPE_CHECKING:
    from collections.abc import Iterable

END_OF_DAY: Final = time.max
"""The end of a period that lasts until midnight: devices write it ``24:00:00``, which
``datetime.time`` cannot hold. Never the same as a period until 23:59:59."""
SUPER_PASSWORD: Final = 65534
"""The group number that stands for the super password in a :class:`MultiCardStep`."""
REMOTE_OPENING: Final = 65535
"""The group number that stands for opening the door remotely in a :class:`MultiCardStep`."""


@coded(NORMAL=1, REMAIN_OPEN=2, REMAIN_CLOSED=3, SLEEP=4, INVALID=5)
class DoorPlanMode(CodedEnum):
    """What a door does during a period. The text is the device's own spelling."""

    NORMAL = "normal"
    """It follows its lock: whoever may enter opens it."""
    REMAIN_OPEN = "remainOpen"
    """It stays unlocked: anyone enters."""
    REMAIN_CLOSED = "remainClosed"
    """It stays locked: nobody enters, whatever their card."""
    SLEEP = "sleep"
    INVALID = "invalid"


@coded(
    CARD=1,
    CARD_AND_PIN=2,
    CARD_OR_PIN=3,
    FINGERPRINT=4,
    FINGERPRINT_AND_PIN=5,
    FINGERPRINT_OR_PIN=6,
    FINGERPRINT_OR_CARD=7,
    FINGERPRINT_AND_CARD=8,
    FINGERPRINT_AND_CARD_AND_PIN=9,
    FACE=10,
    FACE_AND_FINGERPRINT=11,
    FACE_AND_PIN=12,
    FACE_AND_CARD=13,
    FACE_AND_FINGERPRINT_AND_CARD=14,
    FACE_AND_PIN_AND_FINGERPRINT=15,
    FACE_OR_FACE_AND_CARD=16,
    FACE_OR_FINGERPRINT_OR_CARD_OR_PIN=17,
    FINGERPRINT_OR_FACE=18,
    CARD_OR_FACE=19,
    CARD_OR_FACE_OR_PIN=20,
    CARD_OR_FACE_OR_FINGERPRINT=21,
    CARD_OR_FINGERPRINT_OR_PIN=22,
    NUMBER_AND_PIN=23,
    NUMBER_AND_FINGERPRINT=24,
    NUMBER_AND_FINGERPRINT_AND_PIN=25,
    NUMBER_AND_FACE=26,
    SLEEP=27,
    INVALID=28,
)
class ReaderMode(CodedEnum):
    """What a card reader asks for during a period. The text is the device's own spelling.

    ``PIN`` is the person's password, ``NUMBER`` their employee number.
    """

    CARD = "card"
    CARD_AND_PIN = "cardAndPw"
    CARD_OR_PIN = "cardOrPw"
    FINGERPRINT = "fp"
    FINGERPRINT_AND_PIN = "fpAndPw"
    FINGERPRINT_OR_PIN = "fpOrPw"
    FINGERPRINT_OR_CARD = "fpOrCard"
    FINGERPRINT_AND_CARD = "fpAndCard"
    FINGERPRINT_AND_CARD_AND_PIN = "fpAndCardAndPw"
    FACE = "face"
    FACE_AND_FINGERPRINT = "faceAndFp"
    FACE_AND_PIN = "faceAndPw"
    FACE_AND_CARD = "faceAndCard"
    FACE_AND_FINGERPRINT_AND_CARD = "faceAndFpAndCard"
    FACE_AND_PIN_AND_FINGERPRINT = "faceAndPwAndFp"
    FACE_OR_FACE_AND_CARD = "faceOrfaceAndCard"
    FACE_OR_FINGERPRINT_OR_CARD_OR_PIN = "faceOrFpOrCardOrPw"
    FINGERPRINT_OR_FACE = "fpOrface"
    CARD_OR_FACE = "cardOrFace"
    CARD_OR_FACE_OR_PIN = "cardOrfaceOrPw"
    CARD_OR_FACE_OR_FINGERPRINT = "cardOrFaceOrFp"
    CARD_OR_FINGERPRINT_OR_PIN = "cardOrFpOrPw"
    NUMBER_AND_PIN = "employeeNoAndPw"
    NUMBER_AND_FINGERPRINT = "employeeNoAndFp"
    NUMBER_AND_FINGERPRINT_AND_PIN = "employeeNoAndFpAndPw"
    NUMBER_AND_FACE = "employeeNoAndFace"
    SLEEP = "sleep"
    INVALID = "invalid"


@coded(CALL_NUMBER=1, CALL_CENTER=2, OPEN_DOOR=3)
class ButtonPlanMode(CodedEnum):
    """What a call button does during a period. The text is the device's own spelling."""

    CALL_NUMBER = "callNumber"
    """It calls the room of its number."""
    CALL_CENTER = "manageCenter"
    """It calls the management center."""
    OPEN_DOOR = "openLock"
    """It opens the door, without calling anyone: whoever presses it enters."""


@coded(SHORT=1, LONG=2)
class ButtonPress(CodedEnum):
    """How a call button is pressed for a period to hold. The text is the device's own spelling."""

    SHORT = "short"
    LONG = "long"


type PlanMode = DoorPlanMode | ReaderMode | ButtonPlanMode | str
"""What happens during a period; the device's own text for a mode this library does not know."""


@dataclass(frozen=True, slots=True)
class Period:
    """A part of a day in a plan."""

    begin: time
    """From when, in the device's own time."""
    end: time
    """Until when; :data:`END_OF_DAY` for midnight."""
    mode: PlanMode | None = None
    """What the door does (:class:`DoorPlanMode`), the reader asks for (:class:`ReaderMode`) or the
    call button does (:class:`ButtonPlanMode`); the device's own text for a mode this library does
    not know. None in a plan of people, who may enter during the period."""
    day: Day | None = None
    """The weekday, in a week plan; None in a holiday plan, whose periods hold on all its dates."""
    press: ButtonPress | None = None
    """In a plan of call buttons, how the button is pressed: a short press unless it is given."""


def weekly(
    begin: time,
    end: time,
    mode: PlanMode | None = None,
    *,
    days: Iterable[Day] = tuple(Day),
    press: ButtonPress | None = None,
) -> tuple[Period, ...]:
    """Return the same period on several weekdays, every day by default, for a week plan."""
    return tuple(Period(begin, end, mode, day, press) for day in days)


@dataclass(frozen=True, slots=True)
class WeekPlan:
    """The periods of each weekday."""

    enabled: bool | None
    """Whether the plan is in use; None when the device does not say."""
    periods: tuple[Period, ...] = ()
    """The periods in use, by weekday and time; those switched off are left out."""


@dataclass(frozen=True, slots=True)
class HolidayPlan:
    """The periods of some dates, which win over those of the week."""

    enabled: bool | None
    """Whether the plan is in use; None when the device does not say."""
    begin: date | None = None
    """The first day; None when the device gives none."""
    end: date | None = None
    """The last day; None when the device gives none."""
    periods: tuple[Period, ...] = ()
    """The periods in use on each of those days, by time; those switched off are left out."""


@dataclass(frozen=True, slots=True)
class HolidayGroup:
    """Several holiday plans under one number."""

    enabled: bool | None
    """Whether the group is in use; None when the device does not say."""
    name: str | None = None
    """Its name; None without one."""
    plans: tuple[int, ...] = ()
    """The numbers of its holiday plans."""


@dataclass(frozen=True, slots=True)
class PlanTemplate:
    """A week plan and its holidays: what a door, a person or a reader follows."""

    enabled: bool | None
    """Whether the template is in use; None when the device does not say."""
    name: str | None = None
    """Its name; None without one."""
    week_plan: int | None = None
    """The number of its week plan; None without one."""
    holiday_groups: tuple[int, ...] = ()
    """The numbers of its holiday groups."""


@dataclass(frozen=True, slots=True)
class PlanLimits:
    """How many plans a device holds, each numbered from 1; None for what it does not say."""

    week_plans: int | None = None
    holiday_plans: int | None = None
    holiday_groups: int | None = None
    templates: int | None = None
    periods: int | None = None
    """How many periods a day takes."""
    modes: tuple[PlanMode, ...] = ()
    """The modes a period may take, as the device lists them; empty for people."""


@dataclass(frozen=True, slots=True)
class Following:
    """Which template a door or a card reader follows."""

    template: int | None
    """The number of the template, 0 for none; None when the device does not say."""


@dataclass(frozen=True, slots=True)
class AntiPassback:
    """Whether a person must leave before they enter again (``AntiSneakCfg``)."""

    enabled: bool | None
    """Whether the device checks it; None when it does not say."""
    first_reader: int | None = None
    """The card reader everyone starts at; None without one."""


@dataclass(frozen=True, slots=True)
class ReaderAntiPassback:
    """Where a person may go after a card reader (``CardReaderAntiSneakCfg``)."""

    enabled: bool | None
    """Whether the reader takes part; None when the device does not say."""
    next_readers: tuple[int, ...] = ()
    """The card readers that take a person who passed this one."""


@dataclass(frozen=True, slots=True)
class Interlock:
    """Doors of which only one opens at a time (``MultiDoorInterLockCfg``)."""

    enabled: bool | None
    """Whether the device interlocks them; None when it does not say."""
    groups: tuple[tuple[int, ...], ...] = ()
    """The doors of each group."""


@dataclass(frozen=True, slots=True)
class MultiCardStep:
    """A part of a multi-card rule: so many people of one group."""

    group: int | None
    """The group of people (:class:`PersonGroup`), :data:`SUPER_PASSWORD` or
    :data:`REMOTE_OPENING`."""
    people: int | None = None
    """How many of them present their card."""
    order: int | None = None
    """When, among the steps of the rule, from 1."""


@dataclass(frozen=True, slots=True)
class MultiCardRule:
    """One way to open a door that needs several people."""

    id: int
    """The rule's number, from 1."""
    enabled: bool | None
    """Whether it is in use; None when the device does not say."""
    template: int | None = None
    """The template that says when it holds; None without one."""
    steps: tuple[MultiCardStep, ...] = ()
    """Who presents their card; the steps switched off are left out."""


@dataclass(frozen=True, slots=True)
class MultiCard:
    """Whether a door needs the cards of several people (``MultiCardCfg``)."""

    enabled: bool | None
    """Whether the door needs them; None when the device does not say."""
    interval: int | None = None
    """How long the door waits for the next card, in seconds."""
    rules: tuple[MultiCardRule, ...] = ()
    """Who opens it together."""


@dataclass(frozen=True, slots=True)
class PersonGroup:
    """A group of people, for the rules of :class:`MultiCard` (``GroupCfg``)."""

    enabled: bool | None
    """Whether the group is in use; None when the device does not say."""
    name: str | None = field(default=None, repr=False)
    """Its name; None without one."""
    begin: datetime | None = None
    """From when the group is valid, as the device writes it; None when at all times."""
    end: datetime | None = None
    """Until when the group is valid, as the device writes it; None when at all times."""
