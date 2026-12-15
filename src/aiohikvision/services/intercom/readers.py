"""The readers of a door station, a terminal or an access controller, and what they take.

- each reader: what it reads, its firmware, how many fingerprints it holds (:meth:`Readers.reader`);
  what can be changed of one is a setting (``services.settings.readers``);
- which cards the device takes: NFC, and each kind of RF card;
- what a terminal asks of a face: with which light it recognises one, and a mask;
- its wiring: the Wiegand interfaces, the OSDP readers, the secure door control units.

Every read gives None (or an empty tuple) on a device without the feature. Every write changes
only what it is asked to, reads it back (``VerifyMismatch`` when it did not stick) and raises
``Unsupported`` on a device without it.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Final

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.models.readers import CardKind, NoMask
from aiohikvision.parsers.readers import (
    BUZZER_PATH,
    CARDS_PATH,
    CARDS_ROOT,
    FACE_MODE_PATH,
    MASK_PATH,
    MASK_ROOT,
    MODULES_PATH,
    NFC_PATH,
    NFC_ROOT,
    NO_MASK_WRITTEN,
    OSDP_PATH,
    READER_PATH,
    TERMINAL_PATH,
    WIEGAND_PATH,
    as_written,
    card_kind,
    entries,
    parse_cards,
    parse_face_mode,
    parse_mask_detection,
    parse_nfc,
    parse_osdp_online,
    parse_qr_codes,
    parse_reader,
    parse_security_modules,
    parse_wiegand,
    wiegand_mode,
)
from aiohikvision.services._untried import untried
from aiohikvision.services.settings.readers import change_json
from aiohikvision.services.write import VerifyMismatch, patch_and_verify
from aiohikvision.uncovered import not_yet

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.models.readers import (
        CardRecognition,
        FaceMode,
        MaskDetection,
        Reader,
        SecurityModule,
        Wiegand,
    )

ALL_BUZZERS: Final = 65535
"""The number that stands for every buzzer of the device: never sent."""
MAX_OSDP_ADDRESS: Final = 126
"""The highest address of an OSDP reader; 127 speaks to all of them."""
WIEGAND_BITS: Final = (26, 27, 34, 35)
"""The lengths of code a Wiegand interface sends."""
WIEGAND_INTERVAL: Final = (1, 20)
"""The shortest and longest time between two Wiegand codes, in milliseconds."""


def _check_number(what: str, value: int, low: int, high: int) -> None:
    """Refuse a number the device would not take, before anything is sent."""
    if not low <= value <= high:
        msg = f"{what} goes from {low} to {high}, not {value}"
        raise ValueError(msg)


class Readers:
    """The readers of a device and what they take, on the link of the device."""

    def __init__(self, link: IsapiLink) -> None:
        """Talk to the device through its link."""
        self.link = link

    async def reader(self, reader: int = 1) -> Reader | None:
        """Return a reader; a door station and a terminal have one, number 1."""
        return parse_reader(
            await self.link.read_json(READER_PATH.format(reader=reader), optional=True), reader
        )

    @untried
    async def set_buzzer(self, reader: int = 1, *, on: bool) -> None:
        """Make the buzzer of a reader sound, or stop it (a write that changes no setting)."""
        _check_number("reader", reader, 1, ALL_BUZZERS - 1)
        body = json.dumps({"RemoteControlBuzzer": {"cmd": "start" if on else "stop"}})
        await self.link.call(
            "PUT", BUZZER_PATH.format(reader=reader), body=body, content_type="application/json"
        )

    # --------------------------------------------------------------- cards

    async def nfc(self) -> bool | None:
        """Return whether the readers take NFC: phones, and the cards they imitate."""
        return parse_nfc(await self.link.read_json(NFC_PATH, optional=True))

    @untried
    async def set_nfc(self, *, on: bool) -> None:
        """Have the readers take NFC, or not."""
        await change_json(self.link, NFC_PATH, NFC_ROOT, {"enable": on})

    async def cards(self) -> tuple[CardRecognition, ...]:
        """Return each kind of RF card the device can take, and whether it does."""
        return parse_cards(await self.link.read_json(CARDS_PATH, optional=True))

    @untried
    async def set_card(self, kind: CardKind, *, on: bool) -> None:
        """Have the readers take a kind of RF card, or not; the other kinds stay as they are.

        Switching off the kind a household uses locks its cards out until it is on again.
        ``Unsupported`` for a kind the device does not list.
        """
        if kind is CardKind.OTHER:
            msg = "name a kind of card"
            raise ValueError(msg)
        document = await self.link.read_json(CARDS_PATH)
        kinds = entries(document, CARDS_ROOT)
        changed = [entry for entry in kinds if card_kind(entry.get("cardType")) is kind]
        if not changed:
            msg = f"the device lists no {kind} card"
            raise Unsupported(msg)
        for entry in changed:
            entry["enabled"] = as_written(entry.get("enabled"), on)
        body = json.dumps({CARDS_ROOT: kinds})
        await self.link.call("PUT", CARDS_PATH, body=body, content_type="application/json")
        if any(card.kind is kind and card.enabled is not on for card in await self.cards()):
            msg = f"{kind} cards kept their old state"
            raise VerifyMismatch(msg, 200, "verify", element="enabled")

    async def qr_codes(self) -> bool | None:
        """Return whether a terminal reads QR codes."""
        return parse_qr_codes(await self.link.read_xml(TERMINAL_PATH, optional=True))

    @untried
    async def set_qr_codes(self, *, on: bool) -> None:
        """Have a terminal read QR codes, or not."""
        await patch_and_verify(self.link, TERMINAL_PATH, {"twoDimensionCode": "enable" if on else "disable"})

    # --------------------------------------------------------------- faces

    async def face_mode(self) -> FaceMode | None:
        """Return with which light a terminal recognises faces.

        Read only: a device told to change it restarts, and no longer lets in by their face the
        persons it knows.
        """
        return parse_face_mode(await self.link.read_json(FACE_MODE_PATH, optional=True))

    async def mask_detection(self) -> MaskDetection | None:
        """Return whether a terminal looks for a mask, and what it does without one."""
        return parse_mask_detection(await self.link.read_json(MASK_PATH, optional=True))

    @untried
    async def set_mask_detection(
        self, *, enabled: bool | None = None, without_mask: NoMask | None = None
    ) -> None:
        """Change whether a terminal looks for a mask, or what it does without one.

        What is not given stays as it is.
        """
        edits: dict[str, bool | int | str] = {}
        if enabled is not None:
            edits["enable"] = enabled
        if without_mask is not None:
            if without_mask is NoMask.OTHER:
                msg = "name what to do without a mask"
                raise ValueError(msg)
            edits["noMaskStrategy"] = NO_MASK_WRITTEN[without_mask]
        _check_asked(edits)
        await change_json(self.link, MASK_PATH, MASK_ROOT, edits)

    @not_yet("PUT", "/ISAPI/AccessControl/Verification/ttsText")
    async def set_spoken_result(self, *, accepted: str | None = None, refused: str | None = None) -> None:
        """Not implemented yet: change what a terminal says to who is let in or refused."""

    # -------------------------------------------------------------- wiring

    async def wiegand(self, interface: int = 1) -> Wiegand | None:
        """Return a Wiegand interface, by its number from 1."""
        path = WIEGAND_PATH.format(number=interface)
        return parse_wiegand(await self.link.read_xml(path, optional=True), interface)

    @untried
    async def set_wiegand(
        self,
        interface: int = 1,
        *,
        enabled: bool | None = None,
        bits: int | None = None,
        interval: int | None = None,
    ) -> None:
        """Change a Wiegand interface; what is not given stays as it is.

        ``bits`` is the length of the codes it sends (26, 27, 34 or 35) and ``interval`` the
        milliseconds between two (1 to 20). Its direction is how it is wired, and is only read.
        """
        edits: dict[str, str] = {}
        if enabled is not None:
            edits["enable"] = "true" if enabled else "false"
        if bits is not None:
            if bits not in WIEGAND_BITS:
                msg = f"a Wiegand code has {', '.join(map(str, WIEGAND_BITS))} bits, not {bits}"
                raise ValueError(msg)
            edits["wiegandMode"] = wiegand_mode(bits)
        if interval is not None:
            _check_number("interval", interval, *WIEGAND_INTERVAL)
            edits["signalInterval"] = str(interval)
        _check_asked(edits)
        await patch_and_verify(self.link, WIEGAND_PATH.format(number=interface), edits)

    async def security_modules(self) -> tuple[SecurityModule, ...]:
        """Return the secure door control unit of each door: whether it answers, and was opened."""
        return parse_security_modules(await self.link.read_xml(MODULES_PATH, optional=True))

    async def osdp_online(self, address: int) -> bool | None:
        """Return whether the OSDP reader at an address (0 to 126) answers the device."""
        _check_number("address", address, 0, MAX_OSDP_ADDRESS)
        return parse_osdp_online(await self.link.read_json(OSDP_PATH.format(address=address), optional=True))


def _check_asked(edits: dict[str, bool | int | str] | dict[str, str]) -> None:
    """Refuse a write that changes nothing."""
    if not edits:
        msg = "nothing to change"
        raise ValueError(msg)
