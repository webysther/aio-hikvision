"""The readers of an access-control device: what each one reads, and how the device uses them.

A field the device leaves out is None (or empty); a value spelled in a way this library does
not know is ``OTHER``.
"""

from __future__ import annotations

from dataclasses import dataclass

from aiohikvision.models._coded import CodedEnum, coded


@coded(CARD=1, FINGERPRINT=2, FACE=3, FINGER_VEIN=4, OTHER=5)
class ReaderFunction(CodedEnum):
    """What a reader reads."""

    CARD = "card"
    FINGERPRINT = "fingerprint"
    FACE = "face"
    FINGER_VEIN = "finger_vein"
    OTHER = "other"
    """Something this library does not know."""


@coded(EM=1, M1=2, CPU=3, ID=4, DESFIRE=5, FELICA=6, TYPE_B=7, LOW_FREQUENCY=8, OTHER=9)
class CardKind(CodedEnum):
    """The technology of a card, as a reader recognises it."""

    EM = "em"
    """An EM card (``EMCard``)."""
    M1 = "m1"
    """A Mifare Classic card (``M1Card``; ``TypeA_M1`` when read)."""
    CPU = "cpu"
    """A card with a processor (``CPUCard``; ``TypeA_CPU`` when read)."""
    ID = "id"
    """An identity card (``IDCard``)."""
    DESFIRE = "desfire"
    FELICA = "felica"
    TYPE_B = "type_b"
    """A card of ISO 14443 type B, only seen when one is read (``TypeB``)."""
    LOW_FREQUENCY = "low_frequency"
    """A 125 kHz card, only seen when one is read (``ID_125K``)."""
    OTHER = "other"
    """A kind this library does not know."""


@coded(NORMAL=1, DEEP=2, OTHER=3)
class FaceMode(CodedEnum):
    """With which light a terminal recognises faces."""

    NORMAL = "normal"
    """By the visible light camera (``normalMode``)."""
    DEEP = "deep"
    """By the infrared camera too, which needs an infrared picture of each person (``deepMode``)."""
    OTHER = "other"
    """A mode this library does not know."""


@coded(OPEN=1, REMIND_AND_OPEN=2, REMIND_AND_REFUSE=3, OTHER=4)
class NoMask(CodedEnum):
    """What a terminal does with somebody who wears no mask."""

    OPEN = "open"
    """It opens the door and says nothing (``noTipsAndOpenDoor``)."""
    REMIND_AND_OPEN = "remind_and_open"
    """It reminds them, and opens the door (``tipsAndOpenDoor``)."""
    REMIND_AND_REFUSE = "remind_and_refuse"
    """It reminds them, and keeps the door closed (``tipsAndNotOpenDoor``)."""
    OTHER = "other"
    """An answer this library does not know."""


@coded(RECEIVE=1, SEND=2, OTHER=3)
class WiegandDirection(CodedEnum):
    """Which way the codes of a Wiegand interface go."""

    RECEIVE = "receive"
    """A reader wired to it sends its cards to this device."""
    SEND = "send"
    """This device sends what it reads to a controller wired to it."""
    OTHER = "other"
    """A direction this library does not know."""


@dataclass(frozen=True, slots=True)
class Reader:
    """A card reader of an access-control device, the built-in one of a door station included."""

    number: int
    """Its number, from 1."""
    enabled: bool | None = None
    """Whether the device takes what it reads."""
    functions: tuple[ReaderFunction, ...] = ()
    """What it reads, in the device's order (``cardReaderFunction``)."""
    description: str | None = None
    """How the device describes it: a model, ``Wiegand``, or ``485Offline`` when it is silent."""
    version: str | None = None
    """Its firmware (``cardReaderVersion``)."""
    default_mode: str | None = None
    """What it asks for as it left the factory, as written (``cardOrFace``, ``fpAndPw``…)."""
    fingerprints: int | None = None
    """How many fingerprints it holds (``fingerPrintNum``)."""
    fingerprint_capacity: int | None = None
    """How many it can hold (``fingerPrintCapacity``)."""
    removes_one_fingerprint: bool | None = None
    """Whether it removes a fingerprint by its finger (``supportDelFPByID``)."""


@dataclass(frozen=True, slots=True)
class CardRecognition:
    """A kind of card, and whether the device takes it."""

    kind: CardKind
    """The kind of card."""
    enabled: bool
    """Whether its readers take it."""
    raw: str
    """The kind as the device writes it (``EMCard``)."""


@dataclass(frozen=True, slots=True)
class MaskDetection:
    """Whether a terminal looks for masks, and what it does without one."""

    enabled: bool | None = None
    """Whether it looks for a mask."""
    without_mask: NoMask | None = None
    """What it does with somebody who wears none."""


@dataclass(frozen=True, slots=True)
class Wiegand:
    """A Wiegand interface: two data wires between a reader and a controller."""

    number: int
    """Its number, from 1."""
    enabled: bool | None = None
    """Whether it is used."""
    direction: WiegandDirection | None = None
    """Which way the codes go."""
    bits: int | None = None
    """The length of the codes it sends (26, 27, 34 or 35); None while it receives."""
    interval: int | None = None
    """The milliseconds between two codes it sends."""


@dataclass(frozen=True, slots=True)
class SecurityModule:
    """The secure door control unit of a door: the relay kept on the safe side of the wall."""

    door: int
    """The number of its door, from 1."""
    online: bool
    """Whether the device reaches it."""
    tampered: bool | None = None
    """Whether somebody opened it; None when the device does not say."""
