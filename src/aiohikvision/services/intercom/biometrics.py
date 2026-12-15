"""The fingerprints and the face of a person, and what a reader captures to make them.

A person (:class:`~aiohikvision.services.intercom.people.Person`) opens a door with a card, a
fingerprint or their face. :class:`Biometrics` reads, sets and removes the last two, one person
and one item at a time, and has the reader capture a card, a finger or a face to set::

    captured = await biometrics.capture_fingerprint(finger=1)
    if captured is not None:
        await biometrics.set_fingerprint("7", captured.finger, captured.template)

A template and a picture are personal: they pass through as bytes, and never go in a log, an
error or the ``repr`` of a model. A template is in the device's own format, good for its
readers; a picture is a JPG.

A finger has a number from 1 to 10. A device with one reader (a door station, a terminal)
calls it reader 1.

Nothing of this was tried on a device yet: a DS-KD8003 (V3.7.3) says it keeps fingerprints and
captures cards and fingers, and no more.
"""

from __future__ import annotations

import asyncio
import json
import uuid
from typing import TYPE_CHECKING, Any, Final

from aiohikvision.isapi.wire.codes import sub_status_of
from aiohikvision.isapi.wire.faults import DeviceRejected, NotIsapi, Unsupported
from aiohikvision.isapi.wire.xmlview import XmlError
from aiohikvision.models.biometrics import CapturedFace, FingerprintFault, FingerprintType
from aiohikvision.parsers.biometrics import (
    APPLIED_PATH,
    APPLY_PATH,
    CAPABILITIES_PATH,
    CAPTURE_CARD_PATH,
    CAPTURE_FACE_PATH,
    CAPTURE_FINGERPRINT_PATH,
    COUNT_PATH,
    FACE_ADD_PATH,
    FACE_COUNT_PATH,
    FACE_PROGRESS_PATH,
    FACE_REMOVE_PATH,
    FACE_SEARCH_PATH,
    FACE_SET_PATH,
    READ_PATH,
    REMOVE_PATH,
    REMOVED_PATH,
    SET_PATH,
    face_capture_document,
    face_condition,
    face_entry,
    face_form,
    face_record,
    face_removal,
    fingerprint_capture_document,
    fingerprint_condition,
    fingerprint_document,
    holds,
    parse_applied,
    parse_captured_card,
    parse_captured_fingerprint,
    parse_counts,
    parse_face,
    parse_face_capture,
    parse_face_count,
    parse_fingerprint,
    parse_removal,
    parse_support,
    read_answer,
    removal_document,
)
from aiohikvision.parsers.ids import seg
from aiohikvision.services._untried import untried
from aiohikvision.services.intercom.people import MAX_ID_LENGTH, MAX_NAME_LENGTH
from aiohikvision.services.intercom.screen import JPEG_MAGIC, PictureRefused
from aiohikvision.services.write import VerifyMismatch

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from aiohikvision.isapi.wire.link import IsapiLink, Reply
    from aiohikvision.isapi.wire.xmlview import XmlNode
    from aiohikvision.models.biometrics import (
        BiometricSupport,
        CapturedCard,
        CapturedFingerprint,
        Face,
        FaceCapture,
        Fingerprint,
        FingerprintCount,
    )

FINGERS: Final = 10
"""The highest number of a finger (``fingerPrintID``: 1 to 10)."""
CAPTURE_WAIT: Final = 30.0
"""The seconds a capture waits for somebody to show a card or a finger, unless told otherwise."""
PICTURE_TIMEOUT: Final = 60.0
"""The seconds a device may take to answer a picture: it makes its model of the face first."""
POLL_SECONDS: Final = 1.0
"""The seconds between two questions on how far a device is."""
MAX_POLLS: Final = 60
"""The questions asked before giving up: about a minute."""
NOBODY: Final = "captureTimeout"
"""The ``subStatusCode`` of a capture nobody came for."""


class FingerprintRefused(DeviceRejected):
    """A reader did not take a fingerprint: not clear enough, already there, no room left."""

    translation_key = "fingerprint_refused"

    def __init__(self, reader: int | None, fault: FingerprintFault) -> None:
        """Say which reader (None when the device does not), and why."""
        where = "a reader" if reader is None else f"reader {reader}"
        super().__init__(f"{where} did not take the fingerprint: {fault}", 200)
        self.reader = reader
        self.fault = fault


def _check_employee(employee_no: str) -> None:
    """Refuse an employee number the device would not take, before anything is sent."""
    if not 1 <= len(employee_no) <= MAX_ID_LENGTH:
        msg = f"employee_no must have 1 to {MAX_ID_LENGTH} characters"
        raise ValueError(msg)


def _check_finger(finger: int) -> None:
    """Refuse a finger that does not exist, before anything is sent."""
    if not 1 <= finger <= FINGERS:
        msg = f"a finger goes from 1 to {FINGERS}, not {finger}"
        raise ValueError(msg)


def _check_readers(readers: Sequence[int]) -> None:
    """Refuse no reader at all, which a device may take for every one."""
    if not readers or min(readers) < 1:
        msg = "name the readers, from 1"
        raise ValueError(msg)


def _nobody_came(err: DeviceRejected) -> bool:
    """Whether a capture was refused because nobody came in time."""
    said = err.sub_status or sub_status_of(err.error_code) or ""
    return said.lower() == NOBODY.lower()


class Biometrics:
    """The fingerprints and faces of persons, and the captures of a reader, on a device's link."""

    def __init__(self, link: IsapiLink) -> None:
        """Talk to the device through its link."""
        self.link = link

    async def support(self) -> BiometricSupport | None:
        """Return what the device says it does; None when it is no access-control device."""
        return parse_support(await self.link.read_xml(CAPABILITIES_PATH, optional=True))

    # -------------------------------------------------------- fingerprints

    async def fingerprints(self, employee_no: str) -> tuple[FingerprintCount, ...] | None:
        """Return how many fingerprints a person has on each reader, and which fingers.

        Empty when they have none; None when the device keeps no fingerprints.
        """
        _check_employee(employee_no)
        document = await self.link.read_json(COUNT_PATH.format(employee=seg(employee_no)), optional=True)
        return parse_counts(document) if document is not None else None

    async def fingerprint(self, employee_no: str, finger: int, *, reader: int = 1) -> Fingerprint | None:
        """Return a fingerprint of a person with its template, to keep or to give another device.

        None when the person has none for that finger, or the device keeps no fingerprints.
        """
        _check_employee(employee_no)
        _check_finger(finger)
        condition = fingerprint_condition(uuid.uuid4().hex, employee_no, finger, reader)
        try:
            document, files = await self._ask(READ_PATH, condition)
        except Unsupported:
            return None
        return parse_fingerprint(document, files, finger)

    @untried
    async def set_fingerprint(
        self,
        employee_no: str,
        finger: int,
        template: bytes,
        *,
        readers: Sequence[int] = (1,),
        kind: FingerprintType = FingerprintType.NORMAL,
    ) -> None:
        """Give a person a fingerprint, or replace that of the finger, and check it (a write).

        ``template`` is what :meth:`capture_fingerprint` or :meth:`fingerprint` gave. Returns
        once the readers hold it: ``FingerprintRefused`` says why one does not, and
        ``VerifyMismatch`` that the device does not list it afterwards.
        """
        _check_employee(employee_no)
        _check_finger(finger)
        _check_readers(readers)
        if not template:
            msg = "a fingerprint needs its template"
            raise ValueError(msg)
        if kind is FingerprintType.OTHER:
            msg = "name the type of the fingerprint"
            raise ValueError(msg)
        document = fingerprint_document(employee_no, finger, template, readers, kind)
        try:
            answer, _ = await self._ask(SET_PATH, document)
        except Unsupported:
            answer, _ = await self._ask(APPLY_PATH, document)
        await self._wait_applied(answer)
        counts = await self.fingerprints(employee_no)
        if counts is not None and any(holds(counts, reader, finger) is False for reader in readers):
            msg = "the fingerprint did not stick"
            raise VerifyMismatch(msg, 200, "verify", element="fingerPrintID")

    @untried
    async def remove_fingerprint(
        self, employee_no: str, finger: int, *, readers: Sequence[int] = (1,)
    ) -> None:
        """Remove one fingerprint of a person, and check it (a write)."""
        _check_employee(employee_no)
        _check_finger(finger)
        _check_readers(readers)
        await self._send("PUT", REMOVE_PATH, removal_document(employee_no, finger, readers))
        await self._wait_removed()
        counts = await self.fingerprints(employee_no)
        if counts is not None and any(holds(counts, reader, finger) for reader in readers):
            msg = "the fingerprint is still there"
            raise VerifyMismatch(msg, 200, "verify", element="fingerPrintID")

    async def _wait_applied(self, answer: object) -> None:
        """Wait until every reader took a fingerprint or refused it; raise the first refusal.

        A device answers the write once they all did, or says how far it is when asked; one that
        says neither is checked by what it lists afterwards.
        """
        for _ in range(MAX_POLLS):
            over, refusals = parse_applied(answer)
            if over:
                if refusals:
                    raise FingerprintRefused(*refusals[0])
                return
            await asyncio.sleep(POLL_SECONDS)
            answer = await self.link.read_json(APPLIED_PATH, optional=True)
            if answer is None:
                return
        msg = "the device is still giving the fingerprint to its readers"
        raise VerifyMismatch(msg, 200, "verify", element="totalStatus")

    async def _wait_removed(self) -> None:
        """Wait until the device removed a fingerprint; one that does not say is checked afterwards."""
        for _ in range(MAX_POLLS):
            status = parse_removal(await self.link.read_json(REMOVED_PATH, optional=True))
            if status == "failed":
                msg = "the device did not remove the fingerprint"
                raise DeviceRejected(msg, 200)
            if status != "processing":
                return
            await asyncio.sleep(POLL_SECONDS)
        msg = "the device is still removing the fingerprint"
        raise VerifyMismatch(msg, 200, "verify", element="status")

    # --------------------------------------------------------------- faces

    async def face(self, employee_no: str) -> Face | None:
        """Return the face the device keeps of a person.

        None when it keeps none of them, or no faces at all.
        """
        _check_employee(employee_no)
        try:
            entry, files = await self._face_entry(employee_no)
        except Unsupported:
            return None
        return parse_face(entry, files, employee_no) if entry is not None else None

    async def face_picture(self, employee_no: str) -> bytes | None:
        """Return the picture of a person's face (JPG); None when the device keeps or gives none."""
        face = await self.face(employee_no)
        if face is None or face.picture is not None or face.picture_path is None:
            return face.picture if face is not None else None
        return (await self.link.read_bytes(face.picture_path)).body

    async def face_count(self) -> int | None:
        """Return how many faces the device keeps; None when it keeps none at all."""
        return parse_face_count(await self.link.read_json(FACE_COUNT_PATH, optional=True))

    @untried
    async def set_face(self, employee_no: str, jpeg: bytes, *, name: str | None = None) -> None:
        """Give a person a face, or replace the picture of theirs, and check it (a write).

        ``name`` goes with the picture; without it, the one the device keeps stays, as the rest
        of what it says of the person. ``PictureRefused`` for a picture that is not a JPG,
        before anything is sent, and for one the device refuses (no face in it, too large).
        """
        _check_employee(employee_no)
        if name is not None and len(name) > MAX_NAME_LENGTH:
            msg = f"name must have at most {MAX_NAME_LENGTH} characters"
            raise ValueError(msg)
        if not jpeg.startswith(JPEG_MAGIC):
            msg = "only JPG pictures"
            raise PictureRefused(msg, 0, "notJpeg")
        kept, _ = await self._face_entry(employee_no)
        method, path = ("POST", FACE_ADD_PATH) if kept is None else ("PUT", FACE_SET_PATH)
        boundary = uuid.uuid4().hex
        try:
            await self.link.call(
                method,
                path,
                body=face_form(face_record(kept, employee_no, name), jpeg, boundary),
                content_type=f"multipart/form-data; boundary={boundary}",
                answer_within=PICTURE_TIMEOUT,
            )
        except DeviceRejected as err:
            raise PictureRefused(str(err), err.status, err.sub_status) from err
        if await self.face(employee_no) is None:
            msg = "the face did not stick"
            raise VerifyMismatch(msg, 200, "verify", element="FPID")

    @untried
    async def remove_face(self, employee_no: str) -> None:
        """Remove the face of one person, and check it (a write)."""
        _check_employee(employee_no)
        await self._send("PUT", FACE_REMOVE_PATH, face_removal(employee_no))
        if await self.face(employee_no) is not None:
            msg = "the face is still there"
            raise VerifyMismatch(msg, 200, "verify", element="FPID")

    # ------------------------------------------------------------ captures

    async def capture_card(self, *, wait: float = CAPTURE_WAIT) -> CapturedCard | None:
        """Have the reader read a card, and return its number; None when nobody showed one.

        The device answers when a card is shown or it gives up. ``Unreachable`` when it says
        nothing for ``wait`` seconds, ``Unsupported`` when its reader gives no cards.
        """
        try:
            reply = await self.link.call("GET", CAPTURE_CARD_PATH, answer_within=wait)
        except DeviceRejected as err:
            if _nobody_came(err):
                return None
            raise
        return parse_captured_card(_document(reply, CAPTURE_CARD_PATH)[0])

    @untried
    async def capture_fingerprint(
        self, finger: int, *, wait: float = CAPTURE_WAIT
    ) -> CapturedFingerprint | None:
        """Have the reader read a finger, and return its template; None when nobody put one on it.

        As :meth:`capture_card`. A door opened through the same link meanwhile does not wait for it.
        """
        _check_finger(finger)
        try:
            document = await self._post_xml(
                CAPTURE_FINGERPRINT_PATH, fingerprint_capture_document(finger), waiting=wait
            )
        except DeviceRejected as err:
            if _nobody_came(err):
                return None
            raise
        return parse_captured_fingerprint(document, finger)

    @untried
    async def start_face_capture(self, *, infrared: bool = False) -> FaceCapture:
        """Have the terminal capture a face, and return how far it is at once.

        :meth:`face_capture` says how it goes on. ``infrared`` asks for the infrared picture too.
        """
        return parse_face_capture(
            await self._post_xml(CAPTURE_FACE_PATH, face_capture_document(infrared=infrared))
        )

    async def face_capture(self) -> FaceCapture | None:
        """Return how far the capture of a face is; None when the device captures none."""
        document = await self.link.read_xml(FACE_PROGRESS_PATH, optional=True)
        return parse_face_capture(document) if document is not None else None

    async def capture_face(
        self, *, infrared: bool = False, on_progress: Callable[[int], object] | None = None
    ) -> CapturedFace | None:
        """Have the terminal capture a face, and return its picture; None when nobody came.

        Waits about a minute (:data:`MAX_POLLS`). ``on_progress`` is told how far it is, from 0
        to 100, each time the device says.
        """
        state: FaceCapture | None
        try:
            state = await self.start_face_capture(infrared=infrared)
        except DeviceRejected as err:
            if _nobody_came(err):
                return None
            raise
        for _ in range(MAX_POLLS):
            if state is None:
                msg = "the device does not say how far a capture is"
                raise Unsupported(msg)
            if on_progress is not None:
                on_progress(state.progress)
            if state.done:
                break
            await asyncio.sleep(POLL_SECONDS)
            state = await self.face_capture()
        if state is None or state.picture_path is None:
            return None
        picture = (await self.link.read_bytes(state.picture_path)).body
        second = state.infrared_path
        return CapturedFace(
            picture, (await self.link.read_bytes(second)).body if second is not None else None
        )

    # ------------------------------------------------------------ requests

    async def _send(self, method: str, path: str, document: dict[str, Any]) -> Reply:
        """Send a JSON document."""
        return await self.link.call(method, path, body=json.dumps(document), content_type="application/json")

    async def _ask(self, path: str, document: dict[str, Any]) -> tuple[object, tuple[bytes, ...]]:
        """POST a JSON document and return the one it is answered with, and the files beside it."""
        return _document(await self._send("POST", path, document), path)

    async def _face_entry(self, employee_no: str) -> tuple[dict[str, Any] | None, tuple[bytes, ...]]:
        """Return the record of a person's face, and the picture sent beside it."""
        document, files = await self._ask(FACE_SEARCH_PATH, face_condition(employee_no))
        return face_entry(document, employee_no), files

    async def _post_xml(self, path: str, document: str, *, waiting: float | None = None) -> XmlNode:
        """POST an XML document and return the one it is answered with.

        ``waiting`` is how long someone has to do what it asks for: other writes pass meanwhile.
        """
        reply = await self.link.call(
            "POST", path, body=document, answer_within=waiting, waits_for_someone=waiting is not None
        )
        try:
            return reply.xml()
        except XmlError as err:
            msg = f"{path}: invalid XML"
            raise NotIsapi(msg) from err


def _document(reply: Reply, path: str) -> tuple[object, tuple[bytes, ...]]:
    """Return the JSON document of an answer and the files beside it; NotIsapi when it has none."""
    if not reply.body.strip():
        return {}, ()
    try:
        return read_answer(reply.body, reply.content_type)
    except ValueError:
        # Not chained: a JSON error keeps the text it was reading, which may hold a template
        msg = f"{path.split('?', maxsplit=1)[0]}: invalid JSON"
        raise NotIsapi(msg) from None
