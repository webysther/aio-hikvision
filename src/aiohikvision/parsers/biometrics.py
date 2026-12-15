"""A person's fingerprints and face, and what a reader captures, from a device's documents.

Fingerprints and the face library are JSON, what a reader captures XML (a card JSON). A
template goes as Base64 in the document; a picture comes beside it, in a multipart answer, or
at an address of the device. Nothing here puts any of them in an error.
"""

from __future__ import annotations

import base64
import binascii
import json
from typing import TYPE_CHECKING, Any, Final
from urllib.parse import urlsplit

from aiohikvision.isapi.wire.feed import MultipartSplitter, boundary_of
from aiohikvision.isapi.wire.xmlview import decode
from aiohikvision.models.biometrics import (
    DONE,
    BiometricSupport,
    CapturedCard,
    CapturedFingerprint,
    Face,
    FaceCapture,
    Fingerprint,
    FingerprintCount,
    FingerprintFault,
    FingerprintType,
)
from aiohikvision.parsers._json import integer, known, text
from aiohikvision.parsers.readers import card_kind, entries, section

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from aiohikvision.isapi.wire.xmlview import XmlNode

CAPABILITIES_PATH: Final = "/ISAPI/AccessControl/capabilities"
COUNT_PATH: Final = "/ISAPI/AccessControl/FingerPrint/Count?format=json&employeeNo={employee}"
READ_PATH: Final = "/ISAPI/AccessControl/FingerPrintUpload?format=json"
"""Read a fingerprint: it is uploaded *by the device*."""
SET_PATH: Final = "/ISAPI/AccessControl/FingerPrint/SetUp?format=json"
APPLY_PATH: Final = "/ISAPI/AccessControl/FingerPrintDownload?format=json"
"""Give a fingerprint to a device without ``SetUp``, which takes the same document."""
APPLIED_PATH: Final = "/ISAPI/AccessControl/FingerPrintProgress?format=json"
REMOVE_PATH: Final = "/ISAPI/AccessControl/FingerPrint/Delete?format=json"
REMOVED_PATH: Final = "/ISAPI/AccessControl/FingerPrint/DeleteProcess?format=json"

CAPTURE_CARD_PATH: Final = "/ISAPI/AccessControl/CaptureCardInfo?format=json"
CAPTURE_FINGERPRINT_PATH: Final = "/ISAPI/AccessControl/CaptureFingerPrint"
CAPTURE_FACE_PATH: Final = "/ISAPI/AccessControl/CaptureFaceData"
FACE_PROGRESS_PATH: Final = "/ISAPI/AccessControl/CaptureFaceData/Progress"

FACE_LIBRARY: Final = "1"
"""The face library of an access-control device (``FDID``): it makes this one by itself."""
FACE_LIBRARY_TYPE: Final = "blackFD"
"""Its type (``faceLibType``), whatever the name suggests: the faces that open the doors."""
_LIBRARY_QUERY: Final = f"format=json&FDID={FACE_LIBRARY}&faceLibType={FACE_LIBRARY_TYPE}"
FACE_SEARCH_PATH: Final = "/ISAPI/Intelligent/FDLib/FDSearch?format=json"
FACE_ADD_PATH: Final = "/ISAPI/Intelligent/FDLib/FaceDataRecord?format=json"
FACE_SET_PATH: Final = "/ISAPI/Intelligent/FDLib/FDSetUp?format=json"
FACE_REMOVE_PATH: Final = f"/ISAPI/Intelligent/FDLib/FDSearch/Delete?{_LIBRARY_QUERY}"
FACE_COUNT_PATH: Final = f"/ISAPI/Intelligent/FDLib/Count?{_LIBRARY_QUERY}"

FINGERPRINT_TYPE_WRITTEN: Final = {
    FingerprintType.NORMAL: "normalFP",
    FingerprintType.DURESS: "hijackFP",
    FingerprintType.PATROL: "patrolFP",
    FingerprintType.SUPER: "superFP",
    FingerprintType.DISMISS: "dismissingFP",
}
"""How a device writes the type of a fingerprint."""
_FINGERPRINT_TYPES: Final = {written.lower(): kind for kind, written in FINGERPRINT_TYPE_WRITTEN.items()}
READER_OK: Final = 1
"""The ``cardReaderRecvStatus`` of a reader that took the fingerprint."""
_FAULTS: Final = {
    0: FingerprintFault.NOT_CONNECTED,
    2: FingerprintFault.OFFLINE,
    3: FingerprintFault.POOR_QUALITY,
    4: FingerprintFault.FULL,
    5: FingerprintFault.FINGERPRINT_EXISTS,
    6: FingerprintFault.FINGER_TAKEN,
    7: FingerprintFault.INVALID_FINGER,
    8: FingerprintFault.ALREADY_SET,
    10: FingerprintFault.READER_TOO_OLD,
}
_IN_LIBRARY: Final[dict[str, bool | None]] = {"yes": True, "no": False}
# What a face record says of the person, kept when their picture is replaced.
_KEPT_OF_A_FACE: Final = (
    "name",
    "gender",
    "bornTime",
    "city",
    "certificateType",
    "certificateNumber",
    "caseInfo",
    "tag",
)
_XML: Final = '<?xml version="1.0" encoding="UTF-8"?>'
_NAMESPACE: Final = 'version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema"'


def read_answer(body: bytes, content_type: str) -> tuple[object, tuple[bytes, ...]]:
    """Return the JSON document of an answer, and the files sent beside it.

    A multipart answer holds the document, then a part for each file. ``ValueError`` when there
    is no document in it.
    """
    if not content_type.lower().startswith("multipart/"):
        return _json(body), ()
    boundary = boundary_of(content_type)
    # The splitter ends a part at the next boundary: the closing one tells it the last ended
    closing = f"\r\n--{boundary}--\r\n".encode() if boundary else b""
    parts = list(MultipartSplitter(boundary).push(body + closing))
    document = next((part for part in parts if part.body.lstrip().startswith(b"{")), None)
    files = tuple(part.body for part in parts if part is not document and part.body)
    return _json(document.body if document is not None else b""), files


def _json(body: bytes) -> object:
    """Return the JSON value a body starts with: some firmwares leave the tail of another after it."""
    document: object = json.JSONDecoder().raw_decode(decode(body).lstrip())[0]
    return document


def _template(value: object) -> bytes:
    """Return the template a document holds in Base64; empty when it holds none that reads."""
    try:
        return base64.b64decode(text(value) or "")
    except (binascii.Error, ValueError):
        return b""


def _numbers(value: object) -> tuple[int, ...]:
    """Return the numbers of a list, or the only one written without it."""
    items = value if isinstance(value, list) else [value]
    return tuple(found for item in items if (found := integer(item)) is not None)


def parse_support(document: XmlNode | None) -> BiometricSupport | None:
    """Return what a device says it does, from its access-control capabilities."""
    if document is None:
        return None

    def said(flag: str) -> bool:
        return document.flag(f"isSupport{flag}", default=False) is True

    return BiometricSupport(
        fingerprints=said("FingerPrintCfg"),
        removes_fingerprints=said("FingerPrintDelete"),
        faces=said("FDLib"),
        captures_cards=said("CaptureCardInfo"),
        captures_fingerprints=said("CaptureFingerPrint"),
        captures_faces=said("CaptureFace"),
        captures_infrared_faces=said("CaptureInfraredFace"),
    )


# ------------------------------------------------------------- fingerprints


def parse_counts(document: object) -> tuple[FingerprintCount, ...]:
    """Return a person's fingerprints on each reader (``FingerPrintCountList``)."""
    return tuple(
        FingerprintCount(count, integer(entry.get("cardReaderNo")), _numbers(entry.get("fingerPrintIDs")))
        for entry in entries(document, "FingerPrintCountList")
        if (count := integer(entry.get("numberOfFP"))) is not None
    )


def holds(counts: Iterable[FingerprintCount], reader: int, finger: int) -> bool | None:
    """Return whether a reader holds a finger; None when the device only says how many it holds."""
    on_reader = [count for count in counts if count.reader in {None, reader}]
    if any(finger in count.fingers for count in on_reader):
        return True
    return None if any(count.count and not count.fingers for count in on_reader) else False


def fingerprint_condition(search_id: str, employee_no: str, finger: int, reader: int) -> dict[str, Any]:
    """Return what asks for one fingerprint of a person."""
    return {
        "FingerPrintCond": {
            "searchID": search_id,
            "employeeNo": employee_no,
            "cardReaderNo": reader,
            "fingerPrintID": finger,
        }
    }


def parse_fingerprint(document: object, files: Sequence[bytes], finger: int) -> Fingerprint | None:
    """Return the fingerprint asked for (``FingerPrintInfo``); None when the person has none there.

    Its template is in the document, or in the file sent beside it.
    """
    for entry in entries(section(document, "FingerPrintInfo"), "FingerPrintList"):
        if integer(entry.get("fingerPrintID")) != finger:
            continue
        return Fingerprint(
            finger=finger,
            template=_template(entry.get("fingerData")) or (files[0] if files else b""),
            type=known(_FINGERPRINT_TYPES, entry.get("fingerType"), FingerprintType.OTHER),
            reader=integer(entry.get("cardReaderNo")),
        )
    return None


def fingerprint_document(
    employee_no: str, finger: int, template: bytes, readers: Sequence[int], kind: FingerprintType
) -> dict[str, Any]:
    """Return what gives a person a fingerprint, on each reader."""
    return {
        "FingerPrintCfg": {
            "employeeNo": employee_no,
            "enableCardReader": list(readers),
            "fingerPrintID": finger,
            "fingerType": FINGERPRINT_TYPE_WRITTEN[kind],
            "fingerData": base64.b64encode(template).decode(),
        }
    }


def removal_document(employee_no: str, finger: int, readers: Sequence[int]) -> dict[str, Any]:
    """Return what removes one finger of one person: without the finger it would remove them all."""
    return {
        "FingerPrintDelete": {
            "mode": "byEmployeeNo",
            "EmployeeNoDetail": {
                "employeeNo": employee_no,
                "enableCardReader": list(readers),
                "fingerPrintID": [finger],
            },
        }
    }


def parse_applied(document: object) -> tuple[bool, tuple[tuple[int | None, FingerprintFault], ...]]:
    """Return whether every reader answered, and the reader and reason of each refusal.

    From ``FingerPrintStatus``: each reader answers with a number, 1 when it took the
    fingerprint. A device that refuses without naming a reader says ``failed``.
    """
    status = section(document, "FingerPrintStatus")
    said = text(status.get("status"))
    refusals = tuple(
        (integer(entry.get("id")), _FAULTS.get(answer, FingerprintFault.OTHER))
        for entry in entries(status, "StatusList")
        if (answer := integer(entry.get("cardReaderRecvStatus"))) is not None and answer != READER_OK
    )
    if said == "failed" and not refusals:
        refusals = ((None, FingerprintFault.OTHER),)
    return integer(status.get("totalStatus")) == 1 or said is not None, refusals


def parse_removal(document: object) -> str | None:
    """Return how far a removal is: ``processing``, ``success`` or ``failed``."""
    return text(section(document, "FingerPrintDeleteProcess").get("status"))


# -------------------------------------------------------------------- faces


def face_condition(employee_no: str) -> dict[str, Any]:
    """Return what asks for the face of one person; one result, which may bring its picture."""
    return {
        "searchResultPosition": 0,
        "maxResults": 1,
        "faceLibType": FACE_LIBRARY_TYPE,
        "FDID": FACE_LIBRARY,
        "FPID": employee_no,
    }


def face_entry(document: object, employee_no: str) -> dict[str, Any] | None:
    """Return the record of a person's face among the results; None without one.

    A result of somebody else is not theirs: a device may take the condition loosely.
    """
    return next(
        (entry for entry in entries(document, "MatchList") if text(entry.get("FPID")) in {None, employee_no}),
        None,
    )


def parse_face(entry: dict[str, Any], files: Sequence[bytes], employee_no: str) -> Face:
    """Return the face of a person from its record, and the picture sent beside it."""
    return Face(
        employee_no=employee_no,
        name=text(entry.get("name")),
        recognisable=known(_IN_LIBRARY, entry.get("isInLibrary"), None),
        picture=files[0] if files else None,
        picture_path=local_path(text(entry.get("faceURL"))),
    )


def face_record(kept: dict[str, Any] | None, employee_no: str, name: str | None) -> dict[str, Any]:
    """Return the record that goes with a picture, keeping what the device says of the person."""
    record: dict[str, Any] = {
        "faceLibType": FACE_LIBRARY_TYPE,
        "FDID": FACE_LIBRARY,
        "FPID": employee_no,
        "name": "",
    }
    record.update({key: value for key, value in (kept or {}).items() if key in _KEPT_OF_A_FACE})
    return record if name is None else {**record, "name": name}


def face_form(record: dict[str, Any], jpeg: bytes, boundary: str) -> bytes:
    """Return the form a face goes in: its record, then its picture."""
    document = json.dumps(record, ensure_ascii=False).encode()
    head = (
        f'--{boundary}\r\nContent-Disposition: form-data; name="FaceDataRecord"\r\n'
        f"Content-Type: application/json\r\nContent-Length: {len(document)}\r\n\r\n"
    )
    picture_head = (
        f'\r\n--{boundary}\r\nContent-Disposition: form-data; name="FaceImage"\r\n'
        f"Content-Type: image/jpeg\r\nContent-Length: {len(jpeg)}\r\n\r\n"
    )
    return head.encode() + document + picture_head.encode() + jpeg + f"\r\n--{boundary}--\r\n".encode()


def face_removal(employee_no: str) -> dict[str, Any]:
    """Return what removes the face of one person."""
    return {"FPID": [{"value": employee_no}]}


def parse_face_count(document: object) -> int | None:
    """Return how many faces the library holds (``recordDataNumber``)."""
    return integer(document.get("recordDataNumber")) if isinstance(document, dict) else None


def local_path(url: str | None) -> str | None:
    """Return where a picture is on the device, from the address it gives.

    Only the path and the query: whatever host the address names, the picture is asked of the
    device itself, so the account never goes anywhere else. None when that is no path.
    """
    if url is None:
        return None
    try:
        parts = urlsplit(url)
    except ValueError:
        return None
    path = f"{parts.path}?{parts.query}" if parts.query else parts.path
    return path if path.startswith("/") else None


# ----------------------------------------------------------------- captures


def parse_captured_card(document: object) -> CapturedCard | None:
    """Return the card shown to a reader (``CardInfo``); None without a number."""
    card = section(document, "CardInfo")
    card_no = text(card.get("cardNo"))
    return CapturedCard(card_no, card_kind(card.get("cardType"))) if card_no is not None else None


def fingerprint_capture_document(finger: int) -> str:
    """Return what has a reader capture a finger."""
    return (
        f"{_XML}<CaptureFingerPrintCond {_NAMESPACE}><fingerNo>{finger}</fingerNo></CaptureFingerPrintCond>"
    )


def parse_captured_fingerprint(document: XmlNode, finger: int) -> CapturedFingerprint | None:
    """Return the fingerprint a reader captured; None when it holds none."""
    template = _template(document.text("fingerData"))
    if not template:
        return None
    return CapturedFingerprint(finger, template, document.numeric("fingerPrintQuality"))


def face_capture_document(*, infrared: bool) -> str:
    """Return what has a terminal capture a face; its answer says where the picture is."""
    return (
        f"{_XML}<CaptureFaceDataCond {_NAMESPACE}>"
        f"<captureInfrared>{'true' if infrared else 'false'}</captureInfrared></CaptureFaceDataCond>"
    )


def parse_face_capture(document: XmlNode) -> FaceCapture:
    """Return how far the capture of a face is; its pictures count only once it is complete."""
    progress = document.numeric("captureProgress") or 0
    complete = progress >= DONE
    return FaceCapture(
        progress=progress,
        over=document.flag("isCurRequestOver"),
        picture_path=local_path(document.text("faceDataUrl")) if complete else None,
        infrared_path=local_path(document.text("infraredFaceDataUrl")) if complete else None,
    )
