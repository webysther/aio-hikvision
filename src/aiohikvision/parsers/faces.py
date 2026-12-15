"""Face libraries, the faces in them and the faces a device saw: XML, and the JSON of its alerts.

``parse_face_alert`` reads the document of an alert of the event stream, which is JSON, without
any I/O. The libraries, the searches and the comparison of a channel are XML.
"""

from __future__ import annotations

import math
import re
from datetime import UTC, date, datetime
from typing import TYPE_CHECKING, Any, Final

from aiohikvision.isapi.wire.xmlview import RawDocument, escape
from aiohikvision.models.faces import (
    AlarmOn,
    FaceAlert,
    FaceAlertKind,
    FaceComparison,
    FaceLibrary,
    FaceLibraryLimits,
    FaceMatch,
    FaceModel,
    FacePerson,
    Gender,
    LibraryFace,
    LibraryKind,
    Modelling,
    PictureRef,
    RecordKind,
    SeenFace,
)
from aiohikvision.parsers.media import number

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping

    from aiohikvision.isapi.wire.xmlview import XmlNode

LIBRARIES: Final = "/ISAPI/Intelligent/FDLib"
"""The face libraries. A DELETE of this very path removes them all: the library never sends it."""
LIBRARY_LIMITS: Final = "/ISAPI/Intelligent/FDLib/capabilities"
LIBRARY: Final = "/ISAPI/Intelligent/FDLib/{library}"
ROOM: Final = "/ISAPI/Intelligent/FDLib/{library}/picture/surplusCapacity"
CAMERA_UPLOAD: Final = "/ISAPI/Intelligent/FDLib/{library}/picture"
"""Where a camera takes a new face."""
RECORDER_UPLOAD: Final = "/ISAPI/Intelligent/FDLib/pictureUpload"
"""Where a recorder takes a new face: the document names the library."""
FACE: Final = "/ISAPI/Intelligent/FDLib/{library}/picture/{face}"
FACE_SEARCH: Final = "/ISAPI/Intelligent/FDLib/FDSearch"
RECORD_SEARCH: Final = "/ISAPI/Intelligent/FDLib/FCSearch"
PICTURE_MODEL: Final = "/ISAPI/Intelligent/analysisImage/face"
COMPARISONS: Final = "/ISAPI/Intelligent/channels/{channel}/faceContrast"
CAPTURE_RULE: Final = "/ISAPI/Intelligent/channels/{channel}/faceRule"

PERCENT: Final = 100
"""An alert writes how alike two faces are from 0 to 1; everything else writes 0 to 100."""
DATE_LENGTH: Final = 10
"""The characters of ``2000-01-31``: a date of birth may come with a time after it."""

_NAMESPACE: Final = 'version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema"'
_LIBRARY_KINDS: Final = {
    "ordinary": LibraryKind.ORDINARY,
    "private": LibraryKind.PRIVATE,
    "stranger": LibraryKind.STRANGER,
}
# The state of a face's model is written in two elements, each with its own words
_MODELLING: Final = {
    "success": Modelling.READY,
    "modeling": Modelling.READY,
    "none": Modelling.WAITING,
    "unmodeled": Modelling.WAITING,
    "failed": Modelling.FAILED,
    "modelingfailed": Modelling.FAILED,
}
_ALARMS: Final = {
    "facecontrast": AlarmOn.COMPARISON,
    "blacklistfacecontrast": AlarmOn.MATCH,
    "whitelistfacecontrast": AlarmOn.STRANGER,
}
_RECORD_KINDS: Final = {
    RecordKind.ANY: "unlimit",
    RecordKind.COMPARISON: "faceContrast",
    RecordKind.STRANGER: "whiteFaceContrast",
    RecordKind.CAPTURE: "faceCapture",
}
_LIST_NAMES: Final = {"whitelist": "allow", "blacklist": "block"}
_GENDERS: Final = {"male": Gender.MALE, "female": Gender.FEMALE}
_YES_NO: Final = {"yes": True, "true": True, "1": True, "no": False, "false": False, "0": False}
PERSON_ELEMENTS: Final = {
    "born": "bornTime",
    "name": "name",
    "gender": "sex",
    "province": "province",
    "city": "city",
    "document": "certificateType",
    "document_number": "certificateNumber",
    "note": "caseInfo",
    "custom_id": "customHumanID",
    "phone": "phoneNumber",
}
"""The element of each field of a :class:`FacePerson`, in the order the devices write them."""
_COMPARISON: Final = re.compile(r"<FaceContrast\b[^>]*>.*?</FaceContrast\s*>", re.DOTALL)
_COMPARED_LIBRARIES: Final = re.compile(
    r"<FDLibList\b[^>]*/>|<FDLibList\b[^>]*>.*?</FDLibList\s*>", re.DOTALL
)
_PERSON_END: Final = "</FaceAppendData>"


# ----------------------------------------------------------------- libraries


def parse_limits(document: XmlNode | None) -> FaceLibraryLimits | None:
    """Return what a device can do with face libraries (``FDLibCap``); None when it has none."""
    if document is None:
        return None
    created = document.first("CreateFDLibList")
    faces = document.first("CreateFDLibList/CreateFDLib/faceDataMax")
    return FaceLibraryLimits(
        libraries=number(created.attrs.get("size")) if created is not None else None,
        # A camera writes it as the text, a recorder as ``max``: 0 when it has no such limit
        faces=(number(faces.value) or number(faces.attrs.get("max")) or None) if faces is not None else None,
        name_length=_longest(document, "CreateFDLibList/CreateFDLib/name"),
        person_name_length=_longest(document, "FaceAppendData/name"),
        records=bool(document.flag("isSuportFCSearch")),
        models_pictures=bool(document.flag("isSuportAnalysisFace")),
        counts_room=bool(document.flag("isSupportSurplusCapacity")),
        restart_to_set_threshold=bool(document.flag("Reboot/thresholdValue")),
        restart_to_remove=bool(document.flag("Reboot/delFaceLib")),
    )


def takes_faces_as_a_recorder(limits: XmlNode | None) -> bool:
    """Tell whether a device says it takes new faces at ``RECORDER_UPLOAD``."""
    return limits is not None and bool(limits.flag("isSupportNewlyPictureUpload"))


def parse_libraries(document: XmlNode | None) -> tuple[FaceLibrary, ...]:
    """Return the libraries of a ``FDLibBaseCfgList``; those without an id are left out."""
    if document is None:
        return ()
    return tuple(
        FaceLibrary(
            id=library,
            name=item.text("name"),
            threshold=item.numeric("thresholdValue"),
            kind=_known(_LIBRARY_KINDS, item.text("faceLibType"), LibraryKind.OTHER),
            note=item.text("customInfo"),
        )
        for item in document.all("FDLibBaseCfg")
        if (library := item.text("FDID"))
    )


def library_document(name: str, threshold: int | None, note: str | None) -> str:
    """Return the ``CreateFDLibList`` of one new library."""
    fields = {"name": name, "thresholdValue": threshold, "customInfo": note}
    return (
        f"<CreateFDLibList {_NAMESPACE}><CreateFDLib><id>1</id>{_elements(fields)}"
        "</CreateFDLib></CreateFDLibList>"
    )


def parse_created(document: XmlNode | None) -> tuple[str | None, str | None]:
    """Return the id of the library a device made, and why it made none (``FDLibInfoList``)."""
    made = document.first("FDLibInfo") if document is not None else None
    if made is None:
        return None, None
    library = made.text("FDID")
    return (None if library == "createFailed" else library), made.text("subStatusCode")


def parse_room(document: XmlNode | None) -> int | None:
    """Return how many more faces a library can take (``SurplusCapacity``)."""
    return None if document is None else document.numeric("FDPicturesNumber")


# --------------------------------------------------------------------- faces


def parse_person(document: XmlNode | None) -> FacePerson | None:
    """Return who a face belongs to (``FaceAppendData``); None without a document."""
    return None if document is None else _person(document.text)


def person_values(person: FacePerson) -> dict[str, str]:
    """Return what a person says, by field of :class:`FacePerson`, as a device writes it."""
    written: dict[str, str] = {}
    for field in PERSON_ELEMENTS:
        value = getattr(person, field)
        if value is not None and value is not Gender.UNKNOWN:
            written[field] = value.isoformat() if isinstance(value, date) else str(value)
    return written


def camera_face_document(person: FacePerson) -> str:
    """Return the ``FaceAppendData`` of a new face, for a camera."""
    values = {PERSON_ELEMENTS[field]: value for field, value in person_values(person).items()}
    return f"<FaceAppendData {_NAMESPACE}>{_elements(values)}</FaceAppendData>"


def recorder_face_document(library: str, person: FacePerson) -> str:
    """Return the ``PictureUploadData`` of a new face, for a recorder."""
    return (
        f"<PictureUploadData {_NAMESPACE}><FDID>{escape(library)}</FDID>"
        f"{camera_face_document(person)}</PictureUploadData>"
    )


def upload_body(part: str, document: str, jpeg: bytes, boundary: str) -> bytes:
    """Return the form a new face goes in: the document, named ``part``, then the picture."""
    head = (
        f'--{boundary}\r\nContent-Disposition: form-data; name="{part}"\r\n'
        f"Content-Type: text/xml\r\nContent-Length: {len(document.encode())}\r\n\r\n{document}\r\n"
        f'--{boundary}\r\nContent-Disposition: form-data; name="importImage"; filename="face.jpg"\r\n'
        f"Content-Type: image/jpeg\r\nContent-Length: {len(jpeg)}\r\n\r\n"
    )
    return head.encode() + jpeg + f"\r\n--{boundary}--\r\n".encode()


def with_person(text: str, person: FacePerson) -> str | None:
    """Return a ``FaceAppendData`` with what the person says changed, and the rest as it was.

    An element the document lacks is added at its end; None when it has no end to add it at.
    """
    document = RawDocument(text)
    for field, value in person_values(person).items():
        element = PERSON_ELEMENTS[field]
        if document.set(element, value):
            continue
        before, end, after = document.text.rpartition(_PERSON_END)
        if not end:
            return None
        document.text = f"{before}<{element}>{escape(value)}</{element}>{end}{after}"
    return document.text


# ------------------------------------------------------------------ searches


def face_search_document(
    search: str,
    position: int,
    limit: int,
    *,
    library: str | None = None,
    name: str | None = None,
    like: FaceModel | None = None,
    similarity: float | None = None,
) -> str:
    """Return a ``FDSearchDescription`` of one page of the faces of a library, or of all of them."""
    conditions = _elements({"FDID": library, "name": name}) + _likeness(like, similarity)
    return (
        f"<FDSearchDescription {_NAMESPACE}>{_paging(search, position, limit)}{conditions}"
        "</FDSearchDescription>"
    )


def record_search_document(
    search: str,
    position: int,
    limit: int,
    *,
    start: datetime,
    end: datetime,
    kind: RecordKind | None = None,
    libraries: Iterable[str] = (),
    channels: Iterable[int] = (),
    like: FaceModel | None = None,
    similarity: float | None = None,
) -> str:
    """Return a ``FCSearchDescription`` of one page of the faces recorded in a span of time."""
    when = _elements(
        {
            "snapStartTime": start.isoformat(timespec="seconds"),
            "snapEndTime": end.isoformat(timespec="seconds"),
            "eventType": None if kind is None else _RECORD_KINDS[kind],
        }
    )
    seen_by = "".join(f"<Channel><channelID>{channel}</channelID></Channel>" for channel in channels)
    held_in = "".join(f"<FDID>{escape(library)}</FDID>" for library in libraries)
    return (
        f"<FCSearchDescription {_NAMESPACE}>{_paging(search, position, limit)}{when}"
        f"{_likeness(like, similarity)}"
        f"{f'<ChannelList>{seen_by}</ChannelList>' if seen_by else ''}"
        f"{f'<FDIDList>{held_in}</FDIDList>' if held_in else ''}"
        "</FCSearchDescription>"
    )


def search_is_running(document: XmlNode) -> bool:
    """Tell whether a device still searches: what it found comes only once ``progress`` is 100."""
    progress = document.numeric("progress")
    return progress is not None and progress < PERCENT


def next_position(document: XmlNode, position: int) -> int | None:
    """Return where the page after this one starts; None when it is the last.

    A page that brought nothing is the last, whatever the device says of the others.
    """
    end = position + len(document.all("MatchList/MatchElement"))
    total = document.numeric("totalMatches") or 0
    more = (document.text("responseStatusStrg") or "").upper() == "MORE" or end < total
    return end if more and end > position else None


def parse_found_faces(document: XmlNode) -> tuple[LibraryFace, ...]:
    """Return the faces of a ``FDSearchResult``; those without an id are left out."""
    return tuple(
        LibraryFace(
            id=face,
            library=item.text("FDID"),
            person=_person(item.text, item.first("ModelingStatus")),
            picture_url=item.text("picURL"),
            modelling=_known(
                _MODELLING, item.text("ModelingStatus/status") or item.text("modelStatus"), Modelling.OTHER
            ),
            failure=item.text("ModelingStatus/reason"),
            similarity=_decimal(item.text("similarity")),
        )
        for item in document.all("MatchList/MatchElement")
        if (face := item.text("PID"))
    )


def parse_records(document: XmlNode) -> tuple[SeenFace, ...]:
    """Return the faces of a ``FCSearchResult``, each with the faces of the libraries it matched."""
    return tuple(
        SeenFace(
            time=_aware(_moment(item.text("snapTime"))),
            channel=item.numeric("channelID"),
            matches=_ranked(_recorded_match(found) for found in item.all("FaceMatchInfoList/FaceMatchInfo")),
            compared=item.flag("contrastStatus"),
            picture=_picture(item.text("facePicURL")),
            scene=_picture(item.text("snapPicURL")),
            score=item.numeric("imageQuality"),
            gender=_gender(item.text("sex")),
            age_group=item.text("ageGroup"),
            glasses=_yes_no(item.text("glass")),
            mask=_yes_no(item.text("mask")),
            smiling=_yes_no(item.text("smile")),
        )
        for item in document.all("MatchList/MatchElement")
    )


def parse_models(document: XmlNode | None) -> tuple[FaceModel, ...]:
    """Return what a device made of the faces of a picture (``FaceContrastTargetsList``)."""
    if document is None:
        return ()
    return tuple(
        FaceModel(data) for item in document.all("FaceContrastTarget") if (data := item.text("modeData"))
    )


def picture_path(url: str) -> str | None:
    """Return the path of a picture on the device that gave its address; None when it is no address.

    The host is left out on purpose: a picture is asked of the device the library talks to, so
    the account never goes to another host.
    """
    found = re.fullmatch(r"(?:https?://[^/?#\s]+)?(/[^#\s]*)", url, re.IGNORECASE)
    return found[1] if found else None


def _recorded_match(item: XmlNode) -> FaceMatch:
    """Return a ``FaceMatchInfo`` of a recorded face."""
    return FaceMatch(
        library=item.text("FDID"),
        face=item.text("PID"),
        similarity=_decimal(item.text("similarity")),
        person=_person(item.text, item.first("ModelingStatus")),
        library_name=item.text("FDname"),
        threshold=item.numeric("thresholdValue"),
        picture=_picture(item.text("picURL")),
    )


def _paging(search: str, position: int, limit: int) -> str:
    """Return which page of which search is asked for."""
    return _elements({"searchID": search, "searchResultPosition": position, "maxResults": limit})


def _likeness(like: FaceModel | None, similarity: float | None) -> str:
    """Return the face searched for, and how alike the ones found must be."""
    if like is None:
        return ""
    wanted = _elements({"similarity": similarity, "modeData": like.data})
    return f"<FaceModeList><FaceMode><ModeInfo>{wanted}</ModeInfo></FaceMode></FaceModeList>"


# -------------------------------------------------------------- comparison


def parse_comparisons(document: XmlNode | None) -> tuple[FaceComparison, ...]:
    """Return the comparisons of a channel (``FaceContrastList``); those without a number are left out."""
    if document is None:
        return ()
    return tuple(
        FaceComparison(
            id=comparison,
            enabled=item.flag("enable"),
            alarms=tuple(
                _ALARMS.get(alarm.strip().lower(), AlarmOn.OTHER)
                for written in item.all("faceContrastType")
                for alarm in (written.value or "").split(",")
                if alarm.strip()
            ),
            threshold=item.numeric("thresholdValue"),
            libraries=tuple(
                library for held in item.all("FDLibList/FDLib") if (library := held.text("FDID"))
            ),
        )
        for item in document.all("FaceContrast")
        if (comparison := item.numeric("id")) is not None
    )


def with_comparison(
    text: str, comparison: int, values: Mapping[str, str], libraries: Iterable[str] | None
) -> str | None:
    """Return a ``FaceContrastList`` with one comparison changed, and the rest as it was.

    ``values`` are the texts of its elements, and ``libraries`` the ids of those it compares
    with (None leaves them). None when the document has no such comparison, or the comparison
    lacks one of the elements.
    """
    for found in _COMPARISON.finditer(text):
        document = RawDocument(found[0])
        if document.get("id") != str(comparison):
            continue
        if not all(document.set(element, value) for element, value in values.items()):
            return None
        if libraries is not None:
            _set_libraries(document, libraries)
        return text[: found.start()] + document.text + text[found.end() :]
    return None


def _set_libraries(comparison: RawDocument, libraries: Iterable[str]) -> None:
    """Write the libraries of a comparison, where it lists them or after its threshold."""
    held = "".join(
        f"<FDLib><id>{position}</id><FDID>{escape(library)}</FDID></FDLib>"
        for position, library in enumerate(libraries, 1)
    )
    if not comparison.has("FDLibList"):
        after = "thresholdValue" if comparison.has("thresholdValue") else "id"
        comparison.insert_after(after, "FDLibList", "")
    comparison.text = _COMPARED_LIBRARIES.sub(
        lambda _: f"<FDLibList>{held}</FDLibList>", comparison.text, count=1
    )


def parse_captures(document: XmlNode | None) -> bool | None:
    """Return whether a channel takes pictures of the faces it sees (``FaceRule``)."""
    return None if document is None else document.flag("enabled")


# -------------------------------------------------------------------- alerts


def parse_face_alert(document: object) -> FaceAlert | None:
    """Return what an alert of the event stream says about faces; None when it is not about any.

    ``document`` is the JSON of the alert: the one of faces seen lists them in ``faceCapture``,
    the one of faces compared in ``alarmResult``. How alike two faces are goes from 0 to 1 there,
    and comes out in percent, as everywhere else.
    """
    alert = _object(document)
    kind, results = FaceAlertKind.COMPARISON, _objects(alert.get("alarmResult"))
    if not results:
        kind, results = FaceAlertKind.CAPTURE, _objects(alert.get("faceCapture"))
    if not results:
        return None
    time, channel = _moment(_text(alert.get("dateTime"))), number(_text(alert.get("channelID")))
    return FaceAlert(
        kind=kind,
        channel=channel,
        time=_aware(time),
        faces=tuple(
            _alerted_face(face, _object(result.get("targetAttrs")), time, channel)
            for result in results
            for face in _objects(result.get("faces"))
        ),
        resent=bool(_yes_no(_text(alert.get("isDataRetransmission")))),
    )


def _alerted_face(
    face: dict[str, Any], target: dict[str, Any], alerted: datetime | None, channel: int | None
) -> SeenFace:
    """Return a face of an alert, with the picture it was seen in (``target``)."""
    seen = _moment(_text(target.get("faceTime")))
    if seen is not None and seen.tzinfo is None:
        # On the device's clock, without its offset: the time of the alert says more
        seen = alerted or seen
    age = _object(face.get("age"))
    return SeenFace(
        time=_aware(seen or alerted),
        channel=channel if channel is not None else number(_text(target.get("deviceChannel"))),
        matches=_ranked(
            _alerted_match(candidate)
            for identified in _objects(face.get("identify"))
            for candidate in _objects(identified.get("candidate"))
        ),
        compared=_yes_no(_text(face.get("contrastStatus"))),
        picture=_picture(_text(face.get("URL")), face),
        scene=_picture(_text(target.get("bkgUrl")), target),
        score=_whole(face.get("faceScore")),
        gender=_gender(_guess(face, "gender")),
        age=_whole(age.get("value")),
        age_group=_text(age.get("ageGroup")),
        glasses=_yes_no(_guess(face, "glass")),
        mask=_yes_no(_guess(face, "mask")),
        hat=_yes_no(_guess(face, "hat")),
        smiling=_yes_no(_guess(face, "smile")),
    )


def _alerted_match(candidate: dict[str, Any]) -> FaceMatch:
    """Return a ``candidate``: a face of a library the one seen looks like."""
    known = {**candidate, **_object(candidate.get("reserve_field"))}
    picture = next(iter(_objects(candidate.get("human_data"))), {})
    listed = _text(candidate.get("listType"))
    similarity = _decimal(_text(candidate.get("similarity")))
    if similarity is not None and similarity <= 1:
        similarity = round(similarity * PERCENT, 2)
    return FaceMatch(
        library=_text(candidate.get("blacklist_id")),
        face=_text(candidate.get("human_id")),
        similarity=similarity,
        person=_person(lambda name: _text(known.get(name))),
        library_name=_text(candidate.get("FDLibName")),
        threshold=_whole(candidate.get("FDLibThreshold")),
        list_name=None if listed is None else _LIST_NAMES.get(listed.lower(), listed),
        picture=_picture(_text(picture.get("face_picurl")), picture),
    )


def _guess(face: dict[str, Any], name: str) -> str | None:
    """Return what the device guessed of a face: the ``value`` beside its confidence."""
    return _text(_object(face.get(name)).get("value"))


# ------------------------------------------------------------------- values


def _person(read: Callable[[str], str | None], model: XmlNode | None = None) -> FacePerson:
    """Return a person from the fields ``read`` finds by name, in XML or in JSON.

    The caller's own id of a face may be only in the state of its ``model``.
    """
    return FacePerson(
        name=read("name"),
        gender=_gender(read("sex") or read("gender")),
        born=_day(read("bornTime")),
        province=read("province"),
        city=read("city"),
        document=read("certificateType"),
        document_number=read("certificateNumber"),
        phone=read("phoneNumber"),
        note=read("caseInfo"),
        custom_id=read("customHumanID") or (None if model is None else model.text("customHumanID")),
    )


def _ranked(matches: Iterable[FaceMatch]) -> tuple[FaceMatch, ...]:
    """Return the matches, the most alike first and those that do not say last."""
    return tuple(
        sorted(
            matches, key=lambda match: -1.0 if match.similarity is None else match.similarity, reverse=True
        )
    )


def _picture(url: str | None, parts: Mapping[str, object] | None = None) -> PictureRef | None:
    """Return where a picture is; None when nothing says it."""
    named = parts or {}
    content_id, part = _text(named.get("contentID")), _text(named.get("pId"))
    if url is None and content_id is None and part is None:
        return None
    return PictureRef(url, content_id, part)


def _elements(values: Mapping[str, object]) -> str:
    """Write an element for each value that is not None."""
    return "".join(
        f"<{name}>{escape(str(value))}</{name}>" for name, value in values.items() if value is not None
    )


def _longest(document: XmlNode, path: str) -> int | None:
    """Return the longest text an element of the capabilities allows (``max``)."""
    node = document.first(path)
    return None if node is None else number(node.attrs.get("max"))


def _known[T](values: Mapping[str, T], written: str | None, other: T) -> T | None:
    """Return what a text stands for: ``other`` for one nobody knows, None without a text."""
    return None if written is None else values.get(written.lower(), other)


def _gender(written: str | None) -> Gender | None:
    """Return a gender as the device writes it."""
    return _known(_GENDERS, written, Gender.UNKNOWN)


def _yes_no(written: str | None) -> bool | None:
    """Return a ``yes`` or a ``no``; None for ``unknown``, or anything else."""
    return _YES_NO.get((written or "").lower())


def _moment(written: str | None) -> datetime | None:
    """Return a time as the device writes it, without an offset when it gives none."""
    try:
        return datetime.fromisoformat(written or "")
    except ValueError:
        return None


def _aware(moment: datetime | None) -> datetime | None:
    """Return a time with its offset: UTC when the device gave none."""
    return moment.replace(tzinfo=UTC) if moment is not None and moment.tzinfo is None else moment


def _day(written: str | None) -> date | None:
    """Return a date of birth, which may come with a time."""
    try:
        return date.fromisoformat((written or "")[:DATE_LENGTH])
    except ValueError:
        return None


def _decimal(written: str | None) -> float | None:
    """Return a number; None for nothing, or anything else (``nan`` too)."""
    try:
        value = float(written or "")
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def _whole(value: object) -> int | None:
    """Return a number without its decimals, whether it came as one or as text."""
    found = _decimal(_text(value))
    return None if found is None else int(found)


def _text(value: object) -> str | None:
    """Return a value of a JSON document as text; None for nothing, a list or an object."""
    return None if value is None or isinstance(value, dict | list) else str(value).strip() or None


def _object(value: object) -> dict[str, Any]:
    """Return an object of a JSON document, its names without the spaces some firmware leaves."""
    return {str(name).strip(): held for name, held in value.items()} if isinstance(value, dict) else {}


def _objects(value: object) -> tuple[dict[str, Any], ...]:
    """Return the objects of a list; one alone counts as a list of one."""
    items = value if isinstance(value, list) else [value]
    return tuple(_object(item) for item in items if isinstance(item, dict) and item)
