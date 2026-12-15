"""The face libraries of a camera or a recorder, the faces in them, and the faces it saw.

Faces are personal data: the ``repr`` of these models leaves out who a person is and where
their pictures are, so that a model written to a log says nothing about anybody.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime

from aiohikvision.models._coded import CodedEnum, coded


@coded(ORDINARY=1, PRIVATE=2, STRANGER=3, OTHER=4)
class LibraryKind(CodedEnum):
    """What a face library is for."""

    ORDINARY = "ordinary"
    """Faces somebody added."""
    PRIVATE = "private"
    """Faces kept behind a key of their own."""
    STRANGER = "stranger"
    """Faces the device gathers itself, of people in no other library."""
    OTHER = "other"
    """A kind the library does not know."""


@coded(READY=1, WAITING=2, FAILED=3, OTHER=4)
class Modelling(CodedEnum):
    """Whether the device can recognise a face: it compares models it makes of the pictures."""

    READY = "ready"
    """Its model is made: the face is recognised."""
    WAITING = "waiting"
    """No model yet: the face is not recognised."""
    FAILED = "failed"
    """No model could be made of its picture: the face is never recognised."""
    OTHER = "other"
    """A state the library does not know."""


@coded(COMPARISON=1, MATCH=2, STRANGER=3, OTHER=4)
class AlarmOn(CodedEnum):
    """What a comparison of faces notifies."""

    COMPARISON = "comparison"
    """A face compared with the libraries (``faceContrast``)."""
    MATCH = "match"
    """A face found in the libraries (``blacklistFaceContrast``)."""
    STRANGER = "stranger"
    """A face in none of the libraries (``whitelistFaceContrast``)."""
    OTHER = "other"
    """An alarm the library does not know."""


@coded(CAPTURE=1, COMPARISON=2)
class FaceAlertKind(CodedEnum):
    """What an alert about faces says."""

    CAPTURE = "capture"
    """Faces were seen (``faceCapture``)."""
    COMPARISON = "comparison"
    """Faces were compared with the libraries (``alarmResult``)."""


@coded(ANY=1, COMPARISON=2, STRANGER=3, CAPTURE=4)
class RecordKind(CodedEnum):
    """Which of the recorded faces a search looks for."""

    ANY = "any"
    """All of them."""
    COMPARISON = "comparison"
    """Faces compared with the libraries."""
    STRANGER = "stranger"
    """Faces in none of the libraries."""
    CAPTURE = "capture"
    """Faces seen, compared or not."""


@coded(MALE=1, FEMALE=2, UNKNOWN=3)
class Gender(CodedEnum):
    """The gender a person was given, or the device guessed from a face."""

    MALE = "male"
    FEMALE = "female"
    UNKNOWN = "unknown"
    """The device cannot tell, or wrote something else. Never written to a device."""


@dataclass(frozen=True, slots=True)
class FaceLibrary:
    """A library of faces a device compares the ones it sees with."""

    id: str
    """Its id on the device: a number on a camera, 32 letters and digits on a recorder."""
    name: str | None = field(default=None, repr=False)
    """Its name. A library may be named after a person: kept out of the ``repr``."""
    threshold: int | None = None
    """How alike a face must be to match, in percent; None on a recorder, which keeps it for
    each channel (``FaceComparison.threshold``)."""
    kind: LibraryKind | None = None
    """What it is for; None when the device does not say."""
    note: str | None = field(default=None, repr=False)
    """A free text kept with it (``customInfo``)."""


@dataclass(frozen=True, slots=True)
class FaceLibraryLimits:
    """What a device can do with face libraries (``/ISAPI/Intelligent/FDLib/capabilities``)."""

    libraries: int | None = None
    """How many libraries it can hold, the ones for strangers left out."""
    faces: int | None = None
    """How many faces a library can hold; None when it does not say."""
    name_length: int | None = None
    """The longest name a library can have."""
    person_name_length: int | None = None
    """The longest name a person can have."""
    records: bool = False
    """It keeps the faces it saw and searches them (``Faces.records``)."""
    models_pictures: bool = False
    """It takes a picture to search its libraries with (``Faces.model``)."""
    counts_room: bool = False
    """It tells how many more faces a library can take (``Faces.room``)."""
    restart_to_set_threshold: bool = False
    """A library's new threshold counts only after the device restarts."""
    restart_to_remove: bool = False
    """A library is gone only after the device restarts."""


@dataclass(frozen=True, slots=True)
class FacePerson:
    """Who a face belongs to; what is None is not said, or left as it is in a change.

    An empty text clears what the device has. Nothing of it is in the ``repr``.
    """

    name: str | None = field(default=None, repr=False)
    """Their name; a device wants one to add a face."""
    gender: Gender | None = field(default=None, repr=False)
    """Their gender. ``Gender.UNKNOWN`` is not written to a device."""
    born: date | None = field(default=None, repr=False)
    """Their date of birth."""
    province: str | None = field(default=None, repr=False)
    """Where they are from: the province or state, a name or the device's code."""
    city: str | None = field(default=None, repr=False)
    """Where they are from: the city, a name or the device's code."""
    document: str | None = field(default=None, repr=False)
    """The kind of their document, as the device names it (``ID``, ``passportID``, ``officerID``)."""
    document_number: str | None = field(default=None, repr=False)
    """The number of that document."""
    phone: str | None = field(default=None, repr=False)
    """Their phone number."""
    note: str | None = field(default=None, repr=False)
    """A free text kept with them (``caseInfo``)."""
    custom_id: str | None = field(default=None, repr=False)
    """An id of the caller's own for the face (``customHumanID``)."""


@dataclass(frozen=True, slots=True)
class LibraryFace:
    """A face kept in a library."""

    id: str
    """Its id in its library."""
    library: str | None = None
    """The id of its library."""
    person: FacePerson = field(default_factory=FacePerson)
    """Who it is."""
    picture_url: str | None = field(default=None, repr=False)
    """Where its picture is on the device (``Faces.picture``)."""
    modelling: Modelling | None = None
    """Whether the device can recognise it; None when it does not say."""
    failure: str | None = None
    """Why no model could be made of its picture, as the device says it (``noface``, ``faceSizeSmall``…)."""
    similarity: float | None = None
    """How alike it is to the face searched for, in percent; None in a search without one."""


@dataclass(frozen=True, slots=True)
class FaceModel:
    """What a device made of a face in a picture, to search its libraries with.

    It is of use only to the device that made it.
    """

    data: str = field(repr=False)
    """The model as the device wrote it."""


@dataclass(frozen=True, slots=True)
class FaceComparison:
    """Whether a channel compares the faces it sees, with which libraries, and what it notifies."""

    id: int
    """Its number on the channel, from 1: a channel may have several."""
    enabled: bool | None
    """Whether it compares; None when the device does not say."""
    alarms: tuple[AlarmOn, ...] = ()
    """What it notifies."""
    threshold: int | None = None
    """How alike a face must be to match, in percent; None on a camera that keeps it for each
    library (``FaceLibrary.threshold``)."""
    libraries: tuple[str, ...] = ()
    """The ids of the libraries it compares with."""


@dataclass(frozen=True, slots=True)
class PictureRef:
    """Where a picture is: an address on the device, or a part that came with the alert."""

    url: str | None = field(default=None, repr=False)
    """Its address (``Faces.picture``)."""
    content_id: str | None = None
    """The ``Content-ID`` of the part of the alert that holds it (``faceImage``)."""
    part: str | None = None
    """The id the device gives the picture (``pId``), which names its part."""


@dataclass(frozen=True, slots=True)
class FaceMatch:
    """A face of a library that looks like one the device saw."""

    library: str | None
    """The id of the library."""
    face: str | None
    """The id of the face in it."""
    similarity: float | None = None
    """How alike the two are, in percent."""
    person: FacePerson = field(default_factory=FacePerson)
    """Who it is, as the library says."""
    library_name: str | None = field(default=None, repr=False)
    """The name of the library."""
    threshold: int | None = None
    """How alike a face had to be to match, in percent."""
    list_name: str | None = None
    """``allow`` or ``block`` when the library is such a list (the devices' ``whitelist`` and
    ``blacklist``); else as the device names it."""
    picture: PictureRef | None = None
    """The picture the library keeps of them."""


@dataclass(frozen=True, slots=True)
class SeenFace:
    """A face a device saw, whether it knew it or not."""

    time: datetime | None = None
    """When. A time the device gives without an offset is taken as UTC."""
    channel: int | None = None
    """The channel that saw it."""
    matches: tuple[FaceMatch, ...] = ()
    """The faces of the libraries it looks like, the most alike first; empty for a stranger."""
    compared: bool | None = None
    """Whether the comparison succeeded, as the device says it (``contrastStatus``)."""
    picture: PictureRef | None = None
    """The picture of the face."""
    scene: PictureRef | None = None
    """The whole picture it was seen in."""
    score: int | None = None
    """How good the picture of the face is, 0 to 100."""
    gender: Gender | None = field(default=None, repr=False)
    """The gender the device guessed."""
    age: int | None = field(default=None, repr=False)
    """The age the device guessed."""
    age_group: str | None = field(default=None, repr=False)
    """The age group the device guessed, as it names it (``child``, ``young``, ``middle``, ``old``)."""
    glasses: bool | None = None
    """Whether they wear glasses."""
    mask: bool | None = None
    """Whether they wear a mask."""
    hat: bool | None = None
    """Whether they wear a hat."""
    smiling: bool | None = None
    """Whether they smile."""

    @property
    def best(self) -> FaceMatch | None:
        """The face of the libraries it looks most like; None for a stranger."""
        return self.matches[0] if self.matches else None


@dataclass(frozen=True, slots=True)
class FaceAlert:
    """What an alert of the event stream says about faces."""

    kind: FaceAlertKind
    """Whether faces were seen, or compared with the libraries."""
    channel: int | None = None
    """The channel that saw them."""
    time: datetime | None = None
    """When the alert was raised. A time without an offset is taken as UTC."""
    faces: tuple[SeenFace, ...] = ()
    """The faces, each with what it matched."""
    resent: bool = False
    """The device kept the alert while nobody listened, and sends it late."""


@dataclass(frozen=True, slots=True)
class FoundPage[T]:
    """One page of a search, handed back to the search (``after=``) for the next one."""

    items: tuple[T, ...] = ()
    """What was found."""
    total: int | None = None
    """How many there are in all, when the device says."""
    next: int | None = None
    """Where the next page starts; None on the last page."""
    search: str = ""
    """The id of the search: the next pages name it, so the device need not search again."""
