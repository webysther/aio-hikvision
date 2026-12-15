"""The call buttons of a door station: whom each one calls, when, and the text on it.

Three kinds of buttons, all on a DS-KD8003 with a DS-KD-TDM touch screen:

- the buttons of the door station itself (``/ISAPI/VideoIntercom/keyCfg``: one, id 1);
- those the touch screen draws (``keyCfg?type=virtualKey``: ten, ids 21 to 30), each with the
  room it calls and the text it shows; one without a room is not drawn;
- those of a nametag module (``SubModules/<n>/CallCfg``), each with the room it calls.

A button may follow a template of :attr:`CallButtons.plans`, which says when it calls its number,
calls the management center or opens the door.

A read gives None, or nothing, on a device without the document. A write reads it back:
``Unsupported`` on a device without it, ``VerifyMismatch`` when the device does not keep it,
``ValueError`` before anything is sent for what no device takes.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Final

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.isapi.wire.xmlview import RawDocument
from aiohikvision.isapi.wire.xmlview import parse as parse_xml
from aiohikvision.models.plans import ButtonPlanMode
from aiohikvision.parsers import intercom as parse
from aiohikvision.parsers import plans as parse_plans
from aiohikvision.parsers._json import integer
from aiohikvision.parsers.ids import seg
from aiohikvision.services._untried import untried
from aiohikvision.services.intercom.plans import PlanSet
from aiohikvision.services.write import VerifyMismatch

if TYPE_CHECKING:
    from collections.abc import Mapping

    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.models.intercom import CallButton, Nametag
    from aiohikvision.models.plans import HolidayPlan

BUTTONS: Final = "/ISAPI/VideoIntercom/keyCfg"
SCREEN_BUTTONS: Final = "/ISAPI/VideoIntercom/keyCfg?type=virtualKey"
HOLIDAY_PLANS: Final = "/ISAPI/VideoIntercom/keyCfg/holidayPlan?format=json"
CLEAR: Final = "/ISAPI/VideoIntercom/ClearKeyCfg?format=json"
NAMETAGS: Final = "/ISAPI/VideoIntercom/SubModules/{module}/CallCfg?format=json"
MAX_LABEL: Final = 32
"""The longest text of a button (``customInfo``)."""
_ORDER: Final = ("customInfo", "templateNo", "enableCallCenter", "callNumber", "callMethod", "id")
"""What a missing element is written after: the first of these the document has."""


class CallButtons:
    """The call buttons of a door station, of its touch screen and of its nametag modules."""

    def __init__(self, link: IsapiLink) -> None:
        """Read and change them through the link of the door station."""
        self.link = link
        self.plans = PlanSet(link, parse_plans.BUTTONS)
        """When the buttons call a number, call the management center or open the door."""

    async def all(self) -> tuple[CallButton, ...]:
        """Read the buttons of the door station itself."""
        return parse.parse_buttons(await self.link.read_xml(BUTTONS, optional=True))

    async def on_screen(self) -> tuple[CallButton, ...]:
        """Read the buttons its touch screen draws; one without a number is not drawn."""
        buttons = parse.parse_buttons(await self.link.read_xml(SCREEN_BUTTONS, optional=True))
        # A door station without such buttons may ignore the query and list its own
        return tuple(button for button in buttons if button.sub_module is not None)

    async def read(self, button: int) -> CallButton | None:
        """Read one button, of the door station or of its touch screen, by its id."""
        return parse.parse_button(await self.link.read_xml(f"{BUTTONS}/{seg(str(button))}", optional=True))

    async def change(  # the fields of a button
        self,
        button: int,
        *,
        number: int | None = None,
        label: str | None = None,
        mode: ButtonPlanMode | None = None,
        calls_center: bool | None = None,
        template: int | None = None,
    ) -> CallButton:
        """Change a button and return it as it reads back; what is None stays as it is.

        ``number`` is the room it calls, 0 for none (the touch screen then does not draw it);
        ``label`` its text, empty for none; ``template`` its plan, 0 for none.
        """
        if mode is ButtonPlanMode.OPEN_DOOR:
            msg = "a button opens the door only in a plan: have it follow a template"
            raise ValueError(msg)
        if label is not None and len(label) > MAX_LABEL:
            msg = f"the text of a button has at most {MAX_LABEL} characters"
            raise ValueError(msg)
        asked: dict[str, object] = {
            "callMethod": mode,
            "callNumber": "" if number == 0 else number,
            "enableCallCenter": None if calls_center is None else str(calls_center).lower(),
            "templateNo": template,
            "customInfo": label,
        }
        edits = {name: str(value) for name, value in asked.items() if value is not None}
        if not edits:
            msg = "nothing to change"
            raise ValueError(msg)
        path = f"{BUTTONS}/{seg(str(button))}"
        document = RawDocument((await self.link.call("GET", path)).text)
        for name, value in edits.items():
            # One never set may be missing, and is taken all the same: the text of a button
            if not document.set(name, value) and not any(
                document.insert_after(before, name, value) for before in _ORDER
            ):
                msg = f"{path} is no button"
                raise Unsupported(msg)
        await self.link.write_xml(path, document.text)
        kept = await self.read(button)
        if kept is None or kept != parse.parse_button(parse_xml(document.text)):
            msg = f"the door station did not keep button {button}"
            raise VerifyMismatch(msg, 200, "verify", element="KeyCfg")
        return kept

    async def nametags(self, sub_module: int) -> tuple[Nametag, ...] | None:
        """Read the room each button of a nametag module calls."""
        path = NAMETAGS.format(module=seg(str(sub_module)))
        return parse.parse_nametags(await self.link.read_json(path, optional=True))

    @untried
    async def set_nametags(self, sub_module: int, rooms: Mapping[int, int | None]) -> tuple[Nametag, ...]:
        """Change the room some buttons of a nametag module call, by button; None for none."""
        path = NAMETAGS.format(module=seg(str(sub_module)))
        document = await self.link.read_json(path)
        body = parse.root(document, "CallCfg")
        entries = {
            integer(entry.get("buttonNumber")): entry
            for entry in parse.objects((body or {}).get("KeyBindings"))
        }
        if missing := sorted(set(rooms) - {button for button in entries if button is not None}):
            msg = f"sub module {sub_module} has no button {missing[0]}"
            raise Unsupported(msg)
        if not rooms:
            msg = "nothing to change"
            raise ValueError(msg)
        for button, room in rooms.items():
            entries[button]["roomNumber"] = room or 0
        await self.link.call("PUT", path, body=json.dumps(document), content_type="application/json")
        kept = await self.nametags(sub_module)
        if kept is None or kept != parse.parse_nametags(document):
            msg = f"the door station did not keep the buttons of sub module {sub_module}"
            raise VerifyMismatch(msg, 200, "verify", element="KeyBindings")
        return kept

    async def holiday_plans(self) -> dict[int, HolidayPlan]:
        """Read every holiday plan in use, by its number; empty with none, or when it does not say."""
        document = await self.link.read_json(HOLIDAY_PLANS, optional=True)
        entries = parse.objects(document.get("KeyCfgHolidayPlanList")) if isinstance(document, dict) else []
        read = parse_plans.holiday_plan(parse_plans.BUTTONS).read
        # The plans in use come in order; one may say its own number
        return {
            integer(entry.get("id")) or place: read(entry) for place, entry in enumerate(entries, start=1)
        }

    async def clear_holiday_plans(self) -> None:
        """Remove every holiday plan of the buttons, those switched off included.

        A DS-KD8003 leaves each without dates, which then reads as None.
        """
        body = json.dumps({"ClearKeyCfg": {"ClearFlags": {"keyCfgHolidayPlan": True}}})
        await self.link.call("PUT", CLEAR, body=body, content_type="application/json")
        if any(plan.enabled is not False for plan in (await self.holiday_plans()).values()):
            msg = "the door station kept holiday plans"
            raise VerifyMismatch(msg, 200, "verify", element="KeyCfgHolidayPlanList")


__all__ = ["CallButtons"]
