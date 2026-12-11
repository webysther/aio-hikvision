"""The persons and cards of a door station: who opens its doors, with which card.

``/ISAPI/AccessControl/UserInfo`` keeps the persons (the residents a card or a password lets
in) and ``CardInfo`` their cards. Both are searched a page at a time until the device no longer
answers ``MORE``. The search gives a person's own password back in clear (``localPassword``):
it never leaves this module, and :class:`Person` only says whether there is one. Names and card
numbers are personal data: the library never logs them, and leaves them out of the ``repr`` of
its models.

Writing (each read back): :meth:`People.set_person` adds a person or changes one
(``UserInfo/SetUp``), starting from what the device holds, so what it is not asked to change
(room, call numbers, the password) stays; :meth:`People.remove_person` removes a person and
their cards; :meth:`People.add_card`, :meth:`People.remove_card` and
:meth:`People.remove_cards`. The documents are those the Hikvision-Addons add-on writes to its
devices; the door stations measured here were only read.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import TYPE_CHECKING, Any, Final

from aiohikvision.isapi.wire.faults import NotIsapi
from aiohikvision.services.intercom._json import block, integer, text
from aiohikvision.services.write import VerifyMismatch

if TYPE_CHECKING:
    from collections.abc import Sequence

    from aiohikvision.isapi.wire.link import IsapiLink

PERSONS_SEARCH_PATH = "/ISAPI/AccessControl/UserInfo/Search?format=json"
PERSON_SETUP_PATH = "/ISAPI/AccessControl/UserInfo/SetUp?format=json"
PERSON_DELETE_PATH = "/ISAPI/AccessControl/UserInfo/Delete?format=json"
CARDS_SEARCH_PATH = "/ISAPI/AccessControl/CardInfo/Search?format=json"
CARD_RECORD_PATH = "/ISAPI/AccessControl/CardInfo/Record?format=json"
CARD_DELETE_PATH = "/ISAPI/AccessControl/CardInfo/Delete?format=json"

PAGE: Final = 30
"""The most a page of a search holds: the ``maxResults`` ``@max`` of a DS-KD8003 (V3.7.3)."""
MAX_PAGES: Final = 200
"""The most pages one search reads: the 6000 cards a DS-KD8003 holds (its ``maxRecordNum``)."""
MORE: Final = "MORE"
"""The ``responseStatusStrg`` of a page with more after it (``OK`` on the last)."""
MAX_ID_LENGTH: Final = 32
"""The longest employee number and card number (``employeeNo``, ``cardNo``: 1 to 32)."""
MAX_NAME_LENGTH: Final = 32
"""The longest name of a person (``name``: 0 to 32)."""
CARD_TYPE: Final = "normalCard"
"""The kind of card added: the only one a DS-KD8003 lists (``cardType``)."""
PERSON_TYPE: Final = "normal"
"""The kind of person added: the only one a DS-KD8003 lists (``userType``)."""
PLAN_TEMPLATE: Final = "1"
"""The plan a new person's doors follow: template 1, the door station's all-day plan."""
TIME_FORMAT: Final = "%Y-%m-%dT%H:%M:%S"
"""How a door station writes the period of a person, in its own time, without a zone."""
ALWAYS_VALID: Final = (datetime(2000, 1, 1), datetime(2037, 12, 31, 23, 59, 59))  # noqa: DTZ001  # the device's own time
"""The period written for a person valid at all times who has none: the whole range a door
station takes."""

# What the device counts for a person: read in the search, never written back.
_COUNTED: Final = frozenset({"numOfFace", "numOfFP", "numOfCard", "dynamicCode"})
# Room and floor 0 mean none in the search, and SetUp refuses them ("roomNoInvalid").
_UNSET_WHEN_ZERO: Final = ("roomNumber", "floorNumber")


@dataclass(frozen=True, slots=True)
class Validity:
    """When a person may open the doors, in the door station's own time (it keeps no zone)."""

    begin: datetime
    """From when."""
    end: datetime
    """Until when."""


@dataclass(frozen=True, slots=True)
class Person:
    """A person a door station lets in."""

    employee_no: str
    """Their number, which the door station knows them by (``employeeNo``)."""
    name: str | None = field(default=None, repr=False)
    """Their name; None without one."""
    doors: tuple[int, ...] = ()
    """The doors they may open (``doorRight``, else the doors of their ``RightPlan``)."""
    validity: Validity | None = None
    """When they may; None when at all times."""
    room: int | None = None
    """Their room (``roomNumber``); None when the door station has none for them."""
    floor: int | None = None
    """Their floor (``floorNumber``); None when the door station has none for them."""
    call_numbers: tuple[str, ...] = ()
    """The numbers their call button calls (``callNumbers``)."""
    cards: int | None = None
    """How many cards they have (``numOfCard``)."""
    fingerprints: int | None = None
    """How many fingerprints they have (``numOfFP``)."""
    faces: int | None = None
    """How many faces they have (``numOfFace``)."""
    has_password: bool = False
    """Whether they have a password of their own; the door station gives it back, the library
    does not."""


@dataclass(frozen=True, slots=True)
class Card:
    """A card of a person."""

    card_no: str = field(repr=False)
    """Its number, as its reader reads it (``cardNo``)."""
    employee_no: str
    """The number of the person it belongs to (``employeeNo``)."""
    card_type: str | None = None
    """Its kind (``cardType``: ``normalCard``)."""


def _period(raw: object) -> datetime | None:
    """Return a time of a person's period; None when it is none."""
    if not isinstance(raw, str) or not raw:
        return None
    try:
        return datetime.fromisoformat(raw)
    except ValueError:
        return None


def _validity(valid: dict[str, Any]) -> Validity | None:
    """Return the period of a person who has one; None when valid at all times."""
    enabled = valid.get("enable")
    if enabled is not True and str(enabled).lower() != "true":
        return None
    begin, end = _period(valid.get("beginTime")), _period(valid.get("endTime"))
    return Validity(begin, end) if begin is not None and end is not None else None


def _doors(info: dict[str, Any]) -> tuple[int, ...]:
    """Return the doors of a person: ``doorRight`` (``1`` or ``1,2``), else their plans' doors."""
    right = info.get("doorRight")
    if isinstance(right, str) and right.strip():
        return tuple(int(part) for part in right.split(",") if part.strip().isdigit())
    plans = info.get("RightPlan")
    if not isinstance(plans, list):
        return ()
    return tuple(door for plan in plans if isinstance(plan, dict) and (door := integer(plan.get("doorNo"))))


def _set_or_none(value: object) -> int | None:
    """Return a room or floor the device has for a person; None for 0, which means none."""
    number = integer(value)
    return number or None


def parse_person(info: dict[str, Any]) -> Person | None:
    """Return a person of a search; None for an entry without an employee number."""
    employee_no = text(info.get("employeeNo"))
    if employee_no is None:
        return None
    numbers = info.get("callNumbers")
    return Person(
        employee_no=employee_no,
        name=text(info.get("name")),
        doors=_doors(info),
        validity=_validity(block(info, "Valid")),
        room=_set_or_none(info.get("roomNumber")),
        floor=_set_or_none(info.get("floorNumber")),
        call_numbers=tuple(str(n) for n in numbers if isinstance(n, (str, int)))
        if isinstance(numbers, list)
        else (),
        cards=integer(info.get("numOfCard")),
        fingerprints=integer(info.get("numOfFP")),
        faces=integer(info.get("numOfFace")),
        has_password=bool(text(info.get("localPassword"))),
    )


def parse_card(info: dict[str, Any]) -> Card | None:
    """Return a card of a search; None for an entry without a card or employee number."""
    card_no, employee_no = text(info.get("cardNo")), text(info.get("employeeNo"))
    if card_no is None or employee_no is None:
        return None
    return Card(card_no=card_no, employee_no=employee_no, card_type=text(info.get("cardType")))


def _check_id(what: str, value: str) -> None:
    """Refuse an employee or card number the door station would not take, before sending it."""
    if not 1 <= len(value) <= MAX_ID_LENGTH:
        msg = f"{what} must have 1 to {MAX_ID_LENGTH} characters"
        raise ValueError(msg)


def _plan_template(raw: dict[str, Any] | None) -> str:
    """Return the plan a person's doors follow: the one they have, else the all-day plan."""
    plans = raw.get("RightPlan") if raw is not None else None
    if isinstance(plans, list) and plans and isinstance(plans[0], dict) and plans[0].get("planTemplateNo"):
        return str(plans[0]["planTemplateNo"])
    return PLAN_TEMPLATE


def person_document(
    raw: dict[str, Any] | None,
    employee_no: str,
    name: str,
    doors: Sequence[int],
    validity: Validity | None,
) -> dict[str, Any]:
    """Return the ``UserInfo`` that sets up a person, from what the device holds of them.

    What the device counts is left out, and a room or floor of 0 (which SetUp refuses); the
    rest of what it holds is kept. A person valid at all times keeps the period they had.
    """
    document = {
        key: value for key, value in (raw or {"userType": PERSON_TYPE}).items() if key not in _COUNTED
    }
    for key in _UNSET_WHEN_ZERO:
        if not document.get(key):
            document.pop(key, None)
    kept = block(raw, "Valid") if raw is not None else {}
    if validity is not None:
        begin, end = validity.begin.strftime(TIME_FORMAT), validity.end.strftime(TIME_FORMAT)
    else:
        begin = text(kept.get("beginTime")) or ALWAYS_VALID[0].strftime(TIME_FORMAT)
        end = text(kept.get("endTime")) or ALWAYS_VALID[1].strftime(TIME_FORMAT)
    template = _plan_template(raw)
    document.update(
        {
            "employeeNo": employee_no,
            "name": name,
            "doorRight": ",".join(str(door) for door in doors),
            "RightPlan": [{"doorNo": door, "planTemplateNo": template} for door in doors],
            "Valid": {
                "enable": validity is not None,
                "beginTime": begin,
                "endTime": end,
                "timeType": text(kept.get("timeType")) or "local",
            },
        }
    )
    return document


class People:
    """The persons and cards of a door station, on the link of its device."""

    def __init__(self, link: IsapiLink) -> None:
        """Search and change the persons of the door station through the link of its device."""
        self.link = link

    async def _call_json(self, method: str, path: str, document: dict[str, Any]) -> object:
        """Send a JSON document and return the JSON answer; NotIsapi when it is none."""
        reply = await self.link.call(method, path, body=json.dumps(document), content_type="application/json")
        try:
            return json.loads(reply.text) if reply.text.strip() else {}
        except ValueError as err:
            msg = f"{path.split('?', maxsplit=1)[0]}: invalid JSON"
            raise NotIsapi(msg) from err

    async def _search(
        self, path: str, root: str, items: str, condition: dict[str, Any]
    ) -> list[dict[str, Any]]:
        """Return every entry of a search, a page at a time, until the device has no ``MORE``."""
        found: list[dict[str, Any]] = []
        search_id = uuid.uuid4().hex
        for _ in range(MAX_PAGES):
            cond = {
                "searchID": search_id,
                "searchResultPosition": len(found),
                "maxResults": PAGE,
                **condition,
            }
            result = block(await self._call_json("POST", path, {f"{root}Cond": cond}), root)
            entries = result.get(items)
            page = (
                [entry for entry in entries if isinstance(entry, dict)] if isinstance(entries, list) else []
            )
            found.extend(page)
            if not page or result.get("responseStatusStrg") != MORE:
                break
        return found

    async def _raw_persons(self, condition: dict[str, Any]) -> list[dict[str, Any]]:
        return await self._search(PERSONS_SEARCH_PATH, "UserInfoSearch", "UserInfo", condition)

    async def _raw_cards(self, condition: dict[str, Any]) -> list[dict[str, Any]]:
        return await self._search(CARDS_SEARCH_PATH, "CardInfoSearch", "CardInfo", condition)

    async def _raw_person(self, employee_no: str) -> dict[str, Any] | None:
        """Return what the device holds of a person; None when it holds no such person."""
        found = await self._raw_persons({"EmployeeNoList": [{"employeeNo": employee_no}]})
        return next((info for info in found if text(info.get("employeeNo")) == employee_no), None)

    async def persons(self) -> tuple[Person, ...]:
        """Read every person the door station holds."""
        return tuple(person for info in await self._raw_persons({}) if (person := parse_person(info)))

    async def person(self, employee_no: str) -> Person | None:
        """Read one person by their number; None when the door station holds no such person."""
        raw = await self._raw_person(employee_no)
        return parse_person(raw) if raw is not None else None

    async def cards(self, employee_no: str | None = None) -> tuple[Card, ...]:
        """Read every card the door station holds, or only a person's."""
        condition = {"EmployeeNoList": [{"employeeNo": employee_no}]} if employee_no is not None else {}
        return tuple(card for info in await self._raw_cards(condition) if (card := parse_card(info)))

    async def card(self, card_no: str) -> Card | None:
        """Read one card by its number (whose is it); None when the door station holds no such card."""
        found = await self._raw_cards({"CardNoList": [{"cardNo": card_no}]})
        return next((card for info in found if (card := parse_card(info)) and card.card_no == card_no), None)

    async def set_person(
        self,
        employee_no: str,
        name: str,
        *,
        doors: Sequence[int] = (1,),
        validity: Validity | None = None,
    ) -> Person:
        """Add a person, or change one, and read them back (a write).

        ``validity`` None means at all times. ``ValueError`` before anything is sent for a
        number or name the door station would not take, no door, or a period that ends before
        it begins; ``VerifyMismatch`` when the door station does not keep what was written.
        """
        _check_id("employee_no", employee_no)
        if len(name) > MAX_NAME_LENGTH:
            msg = f"name must have at most {MAX_NAME_LENGTH} characters"
            raise ValueError(msg)
        if not doors:
            msg = "a person needs a door"
            raise ValueError(msg)
        if validity is not None and validity.begin >= validity.end:
            msg = "validity must begin before it ends"
            raise ValueError(msg)
        raw = await self._raw_person(employee_no)
        document = person_document(raw, employee_no, name, doors, validity)
        await self._call_json("PUT", PERSON_SETUP_PATH, {"UserInfo": document})
        person = await self.person(employee_no)
        if person is None:
            msg = "the person did not stick"
            raise VerifyMismatch(msg, 200, "verify", element="employeeNo")
        wanted = Person(employee_no, name or None, tuple(doors), validity)
        for element in ("name", "doors", "validity"):
            if getattr(person, element) != getattr(wanted, element):
                # The values are personal data: only the element is named
                msg = f"the person's {element} did not stick"
                raise VerifyMismatch(msg, 200, "verify", element=element)
        return person

    async def remove_person(self, employee_no: str) -> None:
        """Remove a person and their cards (a card without its person would stay), and check it."""
        _check_id("employee_no", employee_no)
        if await self.cards(employee_no):
            await self.remove_cards(employee_no)
        await self._call_json(
            "PUT", PERSON_DELETE_PATH, {"UserInfoDelCond": {"EmployeeNoList": [{"employeeNo": employee_no}]}}
        )
        if await self.person(employee_no) is not None:
            msg = "the person is still there"
            raise VerifyMismatch(msg, 200, "verify", element="employeeNo")

    async def add_card(self, employee_no: str, card_no: str) -> None:
        """Give a person a card, and check the door station keeps it (a write)."""
        _check_id("employee_no", employee_no)
        _check_id("card_no", card_no)
        await self._call_json(
            "POST",
            CARD_RECORD_PATH,
            {"CardInfo": {"employeeNo": employee_no, "cardNo": card_no, "cardType": CARD_TYPE}},
        )
        card = await self.card(card_no)
        if card is None or card.employee_no != employee_no:
            msg = "the card did not stick"
            raise VerifyMismatch(msg, 200, "verify", element="cardNo")

    async def remove_card(self, card_no: str) -> None:
        """Remove one card by its number, and check it (a write).

        By ``CardNoList``, as the Hikvision-Addons add-on does; a DS-KD8003 (V3.7.3) lists only
        removing a person's cards in its capabilities (:meth:`remove_cards`).
        """
        _check_id("card_no", card_no)
        await self._call_json(
            "PUT", CARD_DELETE_PATH, {"CardInfoDelCond": {"CardNoList": [{"cardNo": card_no}]}}
        )
        if await self.card(card_no) is not None:
            msg = "the card is still there"
            raise VerifyMismatch(msg, 200, "verify", element="cardNo")

    async def remove_cards(self, employee_no: str) -> None:
        """Remove every card of a person, and check it (a write)."""
        _check_id("employee_no", employee_no)
        await self._call_json(
            "PUT", CARD_DELETE_PATH, {"CardInfoDelCond": {"EmployeeNoList": [{"employeeNo": employee_no}]}}
        )
        if await self.cards(employee_no):
            msg = "the person still has cards"
            raise VerifyMismatch(msg, 200, "verify", element="cardNo")
