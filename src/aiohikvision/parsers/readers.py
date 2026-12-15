"""The readers of an access-control device, from its JSON and XML documents.

Devices are loose with types: a flag may come as ``true`` or ``"true"``, a number as ``3`` or
``"3"``. Each value is read for what it means; anything else is None.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

from aiohikvision.models.readers import (
    CardKind,
    CardRecognition,
    FaceMode,
    MaskDetection,
    NoMask,
    Reader,
    ReaderFunction,
    SecurityModule,
    Wiegand,
    WiegandDirection,
)

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.xmlview import XmlNode

READER_PATH: Final = "/ISAPI/AccessControl/CardReaderCfg/{reader}?format=json"
READER_CAPABILITIES_PATH: Final = "/ISAPI/AccessControl/CardReaderCfg/capabilities?format=json"
NFC_PATH: Final = "/ISAPI/AccessControl/Configuration/NFCCfg?format=json"
CARDS_PATH: Final = "/ISAPI/AccessControl/Configuration/RFCardCfg?format=json"
FACE_MODE_PATH: Final = "/ISAPI/AccessControl/FaceRecognizeMode?format=json"
MASK_PATH: Final = "/ISAPI/AccessControl/maskDetection?format=json"
TERMINAL_PATH: Final = "/ISAPI/AccessControl/IdentityTerminal"
WIEGAND_PATH: Final = "/ISAPI/AccessControl/WiegandCfg/wiegandNo/{number}"
MODULES_PATH: Final = "/ISAPI/AccessControl/DoorSecurityModule/moduleStatus"
OSDP_PATH: Final = "/ISAPI/AccessControl/OSDPStatus/{address}?format=json"
BUZZER_PATH: Final = "/ISAPI/AccessControl/RemoteControl/buzzer/{reader}?format=json"

READER_ROOT: Final = "CardReaderCfg"
NFC_ROOT: Final = "NFCCfg"
CARDS_ROOT: Final = "RFCardCfg"
MASK_ROOT: Final = "MaskDetection"

_WIEGAND: Final = "wiegand"
"""What a Wiegand mode starts with, before its length in bits (``wiegand26``)."""

_FUNCTIONS: Final = {
    "card": ReaderFunction.CARD,
    "fingerprint": ReaderFunction.FINGERPRINT,
    "face": ReaderFunction.FACE,
    "fingervein": ReaderFunction.FINGER_VEIN,
}
# A card type is spelled one way in the kinds a reader takes, and another when one is read.
_CARD_KINDS: Final = {
    "emcard": CardKind.EM,
    "m1card": CardKind.M1,
    "typea_m1": CardKind.M1,
    "cpucard": CardKind.CPU,
    "typea_cpu": CardKind.CPU,
    "idcard": CardKind.ID,
    "desfirecard": CardKind.DESFIRE,
    "felicacard": CardKind.FELICA,
    "typeb": CardKind.TYPE_B,
    "id_125k": CardKind.LOW_FREQUENCY,
}
_FACE_MODES: Final = {"normalmode": FaceMode.NORMAL, "deepmode": FaceMode.DEEP}
NO_MASK_WRITTEN: Final = {
    NoMask.OPEN: "noTipsAndOpenDoor",
    NoMask.REMIND_AND_OPEN: "tipsAndOpenDoor",
    NoMask.REMIND_AND_REFUSE: "tipsAndNotOpenDoor",
}
"""How a device writes what it does without a mask."""
_NO_MASK: Final = {written.lower(): action for action, written in NO_MASK_WRITTEN.items()}
_ONLINE: Final[dict[str, bool | None]] = {"online": True, "offline": False}
_DIRECTIONS: Final = {"receive": WiegandDirection.RECEIVE, "send": WiegandDirection.SEND}


# ------------------------------------------------------------- loose values


def section(document: object, name: str) -> dict[str, Any]:
    """Return an object of a JSON document; an empty one when it is missing or not an object."""
    found = document.get(name) if isinstance(document, dict) else None
    return found if isinstance(found, dict) else {}


def entries(document: object, name: str) -> list[dict[str, Any]]:
    """Return the objects of a list of a JSON document; one written without its list counts too."""
    found = document.get(name) if isinstance(document, dict) else None
    if isinstance(found, dict):
        return [found]
    return [item for item in found if isinstance(item, dict)] if isinstance(found, list) else []


def flag(value: object) -> bool | None:
    """Return a flag, written as one or as its text."""
    if isinstance(value, bool):
        return value
    written = value.strip().lower() if isinstance(value, str) else ""
    return written == "true" if written in {"true", "false"} else None


def number(value: object) -> int | None:
    """Return a whole number, written as one or as its digits; a flag is none."""
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    return int(value) if isinstance(value, str) and value.strip().isdecimal() else None


def word(value: object) -> str | None:
    """Return a text, or a number written where a text goes; None when empty."""
    if isinstance(value, int) and not isinstance(value, bool):
        return str(value)
    return (value.strip() or None) if isinstance(value, str) else None


def known[E](table: dict[str, E], value: object, other: E) -> E | None:
    """Return the member a spelling names, whatever its case; ``other`` when unknown, None for none."""
    written = word(value)
    return None if written is None else table.get(written.lower(), other)


def as_written(current: object, value: bool | int | str) -> bool | int | str:  # noqa: FBT001  # the value of a switch
    """Return a value in the type the device keeps it in: a device that writes "true" is sent "true"."""
    if isinstance(current, str):
        return str(value).lower() if isinstance(value, bool) else str(value)
    if isinstance(current, int) and not isinstance(current, bool):
        found = number(value)
        return value if found is None else found
    return value


# ---------------------------------------------------------------- documents


def card_kind(value: object) -> CardKind | None:
    """Return the kind of a card, from either spelling; None when the device does not say."""
    return known(_CARD_KINDS, value, CardKind.OTHER)


def parse_reader(document: object, reader: int) -> Reader | None:
    """Return a reader (``CardReaderCfg``); None when the document holds none."""
    body = section(document, READER_ROOT)
    if not body:
        return None
    functions = body.get("cardReaderFunction")
    return Reader(
        number=reader,
        enabled=flag(body.get("enable")),
        functions=tuple(
            function
            for item in (functions if isinstance(functions, list) else [functions])
            if (function := known(_FUNCTIONS, item, ReaderFunction.OTHER)) is not None
        ),
        description=word(body.get("cardReaderDescription")),
        version=word(body.get("cardReaderVersion")),
        default_mode=word(body.get("defaultVerifyMode")),
        fingerprints=number(body.get("fingerPrintNum")),
        fingerprint_capacity=number(body.get("fingerPrintCapacity")),
        removes_one_fingerprint=flag(body.get("supportDelFPByID")),
    )


def parse_nfc(document: object) -> bool | None:
    """Return whether the readers take phones and cards over NFC (``NFCCfg``)."""
    return flag(section(document, NFC_ROOT).get("enable"))


def parse_cards(document: object) -> tuple[CardRecognition, ...]:
    """Return each kind of card a device can take, and whether it does (``RFCardCfg``)."""
    return tuple(
        CardRecognition(kind, enabled, raw)
        for entry in entries(document, CARDS_ROOT)
        if (raw := word(entry.get("cardType")))
        and (kind := card_kind(raw))
        and (enabled := flag(entry.get("enabled"))) is not None
    )


def parse_face_mode(document: object) -> FaceMode | None:
    """Return with which light faces are recognised (``FaceRecognizeMode``)."""
    return known(_FACE_MODES, section(document, "FaceRecognizeMode").get("mode"), FaceMode.OTHER)


def parse_mask_detection(document: object) -> MaskDetection | None:
    """Return the mask detection of a terminal (``MaskDetection``); None when it has none."""
    body = section(document, MASK_ROOT)
    if not body:
        return None
    return MaskDetection(flag(body.get("enable")), known(_NO_MASK, body.get("noMaskStrategy"), NoMask.OTHER))


def parse_qr_codes(document: XmlNode | None) -> bool | None:
    """Return whether a terminal reads QR codes (``twoDimensionCode``: ``enable`` or ``disable``)."""
    return document.flag("twoDimensionCode") if document is not None else None


def parse_wiegand(document: XmlNode | None, interface: int) -> Wiegand | None:
    """Return a Wiegand interface (``WiegandCfg``)."""
    if document is None:
        return None
    mode = (document.text("wiegandMode") or "").lower()
    return Wiegand(
        number=interface,
        enabled=document.flag("enable"),
        direction=known(_DIRECTIONS, document.text("communicateDirection"), WiegandDirection.OTHER),
        bits=number(mode.removeprefix(_WIEGAND)),
        interval=document.numeric("signalInterval"),
    )


def wiegand_mode(bits: int) -> str:
    """Return how a device writes the length of the codes it sends: ``wiegand26``."""
    return f"{_WIEGAND}{bits}"


def parse_security_modules(document: XmlNode | None) -> tuple[SecurityModule, ...]:
    """Return the secure door control unit of each door (``ModuleStatus``).

    Each state is a row of digits, one per door from the first: ``10`` is door 1 on, door 2 off.
    """
    if document is None:
        return ()
    online, tampered = (_digits(document.text(name)) for name in ("onlineStatus", "desmantelStatus"))
    return tuple(
        SecurityModule(door, state, tampered[door - 1] if door <= len(tampered) else None)
        for door, state in enumerate(online, start=1)
    )


def _digits(states: str | None) -> list[bool]:
    """Return a row of 0 and 1 as flags; what separates them does not count."""
    return [digit == "1" for digit in states or "" if digit in "01"]


def parse_osdp_online(document: object) -> bool | None:
    """Return whether an OSDP reader answers (``OSDPStatus``)."""
    return known(_ONLINE, section(document, "OSDPStatus").get("status"), None)


# ------------------------------------------------------------- capabilities


def choices(entry: object) -> tuple[str, ...]:
    """Return the options of a capability: a list, or a text of commas, alone or under ``@opt``."""
    offered = entry.get("@opt") if isinstance(entry, dict) else entry
    items = offered.split(",") if isinstance(offered, str) else offered if isinstance(offered, list) else []
    return tuple(
        written
        for item in items
        if (written := str(item).lower() if isinstance(item, bool) else word(item)) is not None
    )


def bounds(entry: object) -> tuple[int, int] | None:
    """Return the ``@min`` and ``@max`` of a capability; None when they make no range."""
    if not isinstance(entry, dict):
        return None
    low, high = number(entry.get("@min")), number(entry.get("@max"))
    return (low, high) if low is not None and high is not None and high > low else None
