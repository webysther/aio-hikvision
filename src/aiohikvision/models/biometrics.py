"""The fingerprints and the face of a person, and what a reader captures.

Templates, pictures and card numbers are personal: none of these models shows them in its
``repr``, only whether the person has them.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Final

from aiohikvision.models._coded import CodedEnum, coded
from aiohikvision.models.readers import CardKind  # the dataclasses read their annotations

DONE: Final = 100
"""The progress of a face capture that has its picture (``captureProgress``, in percent)."""


@coded(NORMAL=1, DURESS=2, PATROL=3, SUPER=4, DISMISS=5, OTHER=6)
class FingerprintType(CodedEnum):
    """What a fingerprint does when its reader recognises it."""

    NORMAL = "normal"
    """It opens the door (``normalFP``)."""
    DURESS = "duress"
    """It opens the door and raises a silent alarm: its owner is forced to (``hijackFP``)."""
    PATROL = "patrol"
    """It records a guard's round (``patrolFP``)."""
    SUPER = "super"
    """It opens the door whatever its schedule (``superFP``)."""
    DISMISS = "dismiss"
    """It ends an alarm (``dismissingFP``)."""
    OTHER = "other"
    """A type this library does not know."""


@coded(
    NOT_CONNECTED=1,
    OFFLINE=2,
    POOR_QUALITY=3,
    FULL=4,
    FINGERPRINT_EXISTS=5,
    FINGER_TAKEN=6,
    INVALID_FINGER=7,
    ALREADY_SET=8,
    READER_TOO_OLD=9,
    OTHER=10,
)
class FingerprintFault(CodedEnum):
    """Why a reader did not take a fingerprint."""

    NOT_CONNECTED = "not_connected"
    """The device did not reach the reader (``0``)."""
    OFFLINE = "offline"
    """The reader is offline (``2``)."""
    POOR_QUALITY = "poor_quality"
    """The fingerprint is not clear enough: capture it again (``3``)."""
    FULL = "full"
    """The reader holds no more fingerprints (``4``)."""
    FINGERPRINT_EXISTS = "fingerprint_exists"
    """The reader already holds this fingerprint (``5``)."""
    FINGER_TAKEN = "finger_taken"
    """The finger's number is taken (``6``)."""
    INVALID_FINGER = "invalid_finger"
    """The reader does not know the finger's number (``7``)."""
    ALREADY_SET = "already_set"
    """The reader is already set up (``8``)."""
    READER_TOO_OLD = "reader_too_old"
    """The reader's firmware is too old for employee numbers (``10``)."""
    OTHER = "other"
    """A reason this library does not know."""


@dataclass(frozen=True, slots=True)
class BiometricSupport:
    """What a device says it does with fingerprints, faces and captures.

    From the flags of its access-control capabilities, where a missing flag means no.
    """

    fingerprints: bool = False
    """It keeps fingerprints of persons (``isSupportFingerPrintCfg``)."""
    removes_fingerprints: bool = False
    """It removes them (``isSupportFingerPrintDelete``)."""
    faces: bool = False
    """It keeps faces of persons (``isSupportFDLib``)."""
    captures_cards: bool = False
    """Its reader gives the number of a card shown to it (``isSupportCaptureCardInfo``)."""
    captures_fingerprints: bool = False
    """Its reader gives the fingerprint of a finger put on it (``isSupportCaptureFingerPrint``)."""
    captures_faces: bool = False
    """Its camera gives the picture of a face (``isSupportCaptureFace``)."""
    captures_infrared_faces: bool = False
    """Its camera gives the infrared picture too (``isSupportCaptureInfraredFace``)."""


@dataclass(frozen=True, slots=True)
class FingerprintCount:
    """The fingerprints of a person on one reader."""

    count: int
    """How many (``numberOfFP``)."""
    reader: int | None = None
    """The number of the reader (``cardReaderNo``); None when the device does not say."""
    fingers: tuple[int, ...] = ()
    """Which fingers, by number from 1 to 10; empty when the device only counts them."""


@dataclass(frozen=True, slots=True)
class Fingerprint:
    """A fingerprint of a person, with its template."""

    finger: int
    """The number of the finger, from 1 to 10."""
    template: bytes = field(repr=False)
    """The template the reader compares with, in the device's own format."""
    type: FingerprintType | None = None
    """What it does when recognised."""
    reader: int | None = None
    """The number of the reader that holds it."""


@dataclass(frozen=True, slots=True)
class Face:
    """The face of a person in the device's face library."""

    employee_no: str
    """The number of the person (``FPID``, which is their employee number)."""
    name: str | None = field(default=None, repr=False)
    """The name kept with the picture; None without one."""
    recognisable: bool | None = None
    """Whether the device made its model of the picture, without which it recognises nobody
    (``isInLibrary``); None when it does not say."""
    picture: bytes | None = field(default=None, repr=False)
    """The picture, when the device sends it along (video intercom devices do)."""
    picture_path: str | None = field(default=None, repr=False)
    """Where the device serves the picture, when it does not send it along."""


@dataclass(frozen=True, slots=True)
class CapturedCard:
    """A card shown to a reader."""

    card_no: str = field(repr=False)
    """Its number, as :meth:`People.add_card` takes it."""
    kind: CardKind | None = None
    """Its technology; None when the device does not say."""


@dataclass(frozen=True, slots=True)
class CapturedFingerprint:
    """The fingerprint of a finger put on a reader."""

    finger: int
    """The number of the finger that was asked for, from 1 to 10."""
    template: bytes = field(repr=False)
    """Its template, as :meth:`Biometrics.set_fingerprint` takes it."""
    quality: int | None = None
    """How clear it is, from 1 to 100."""


@dataclass(frozen=True, slots=True)
class FaceCapture:
    """How far the capture of a face is."""

    progress: int
    """From 0 (no face yet) to 100 (captured)."""
    over: bool | None = None
    """Whether the device ended it, with a picture or not; None when it does not say."""
    picture_path: str | None = field(default=None, repr=False)
    """Where the device serves the picture, once captured."""
    infrared_path: str | None = field(default=None, repr=False)
    """Where it serves the infrared picture, when it took one."""

    @property
    def done(self) -> bool:
        """Whether there is nothing more to wait for."""
        return self.progress >= DONE or self.over is True


@dataclass(frozen=True, slots=True)
class CapturedFace:
    """The face the camera of a terminal took."""

    picture: bytes = field(repr=False)
    """The picture (JPG), as :meth:`Biometrics.set_face` takes it."""
    infrared: bytes | None = field(default=None, repr=False)
    """The infrared picture, when it was asked for and taken."""
