"""The faces a camera or a recorder knows, and the ones it saw.

A device compares the faces it sees with libraries of faces: this service lists, makes and
changes the libraries and the faces in them, says which channels compare, and searches what
was recorded. What a device notifies while it happens is read by
:func:`~aiohikvision.parsers.faces.parse_face_alert`. The faces that open a door are not here:
an access controller keeps those with its people.

Faces are personal data. Pictures pass as bytes and are never kept; nothing here logs, or puts
in an error, who a person is.
"""

from __future__ import annotations

import asyncio
import uuid
from typing import TYPE_CHECKING, Final

from aiohikvision.isapi.wire.faults import DeviceRejected, NotIsapi, Unsupported
from aiohikvision.isapi.wire.xmlview import XmlError
from aiohikvision.models.faces import FaceLibrary, FoundPage, LibraryFace, PictureRef
from aiohikvision.parsers.faces import (
    CAMERA_UPLOAD,
    CAPTURE_RULE,
    COMPARISONS,
    FACE,
    FACE_SEARCH,
    LIBRARIES,
    LIBRARY,
    LIBRARY_LIMITS,
    PERSON_ELEMENTS,
    PICTURE_MODEL,
    RECORD_SEARCH,
    RECORDER_UPLOAD,
    ROOM,
    camera_face_document,
    face_search_document,
    library_document,
    next_position,
    parse_captures,
    parse_comparisons,
    parse_created,
    parse_found_faces,
    parse_libraries,
    parse_limits,
    parse_models,
    parse_person,
    parse_records,
    parse_room,
    person_values,
    picture_path,
    record_search_document,
    recorder_face_document,
    search_is_running,
    takes_faces_as_a_recorder,
    upload_body,
    with_comparison,
    with_person,
)
from aiohikvision.parsers.ids import token_id
from aiohikvision.services._switch import switch
from aiohikvision.services._untried import untried
from aiohikvision.services.write import VerifyMismatch, patch_and_verify

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable
    from datetime import datetime

    from aiohikvision.isapi.wire.link import IsapiLink, Reply
    from aiohikvision.isapi.wire.xmlview import XmlNode
    from aiohikvision.models.faces import (
        FaceComparison,
        FaceLibraryLimits,
        FaceModel,
        FacePerson,
        RecordKind,
        SeenFace,
    )

JPEG_MAGIC: Final = b"\xff\xd8"
"""What a JPEG picture starts with: the only format the devices take."""
PICTURE_SECONDS: Final = 60
"""How long a device may take to answer a picture: it makes its model before it answers."""
PAGE: Final = 50
"""How many results a search asks for at once; a device gives at most 500 recorded faces."""
SEARCH_PAUSE: Final = 1.0
"""Seconds before asking again for a search the device has not finished."""
SEARCH_TRIES: Final = 30
"""How many times an unfinished search is asked for before giving up."""


def _library_id(library: str | FaceLibrary) -> str:
    """Return the id of a library for a path; ``ValueError`` when it cannot be one.

    An empty id would name every library of the device: it must never reach a path.
    """
    return _path_id(library.id if isinstance(library, FaceLibrary) else library, "library")


def _face_id(face: str | LibraryFace) -> str:
    """Return the id of a face for a path; ``ValueError`` when it cannot be one."""
    return _path_id(face.id if isinstance(face, LibraryFace) else face, "face")


def _path_id(written: str, what: str) -> str:
    """Return an id made only of letters, digits, ``_`` and ``-``."""
    found = token_id(written)
    if found is None:
        msg = f"not the id of a {what}"
        raise ValueError(msg)
    return found


def _check_jpeg(picture: bytes) -> None:
    """Refuse a picture that is not a JPEG before anything is sent."""
    if not picture.startswith(JPEG_MAGIC):
        msg = "only JPEG pictures"
        raise ValueError(msg)


def _answer(reply: Reply, path: str) -> XmlNode:
    """Return the XML of an answer; ``NotIsapi`` when it is not XML."""
    try:
        return reply.xml()
    except XmlError as err:
        msg = f"{path}: {err}"
        raise NotIsapi(msg) from err


class Faces:
    """The face libraries of a camera or a recorder, and the faces it saw.

    A library is given as a :class:`~aiohikvision.models.faces.FaceLibrary` or its id, a face
    as a :class:`~aiohikvision.models.faces.LibraryFace` or its id.
    """

    def __init__(self, link: IsapiLink) -> None:
        """Talk to the device through its link."""
        self.link = link

    # ----------------------------------------------------------- libraries

    async def limits(self) -> FaceLibraryLimits | None:
        """Return what the device can do with face libraries; None when it has none."""
        return parse_limits(await self.link.read_xml(LIBRARY_LIMITS, optional=True))

    async def libraries(self) -> tuple[FaceLibrary, ...]:
        """Return the libraries of the device."""
        return parse_libraries(await self.link.read_xml(LIBRARIES, optional=True))

    @untried
    async def create_library(
        self, name: str, *, threshold: int | None = None, note: str | None = None
    ) -> FaceLibrary:
        """Make an empty library and return it, with the id the device gave it.

        ``threshold`` is how alike a face must be to match, in percent: for a camera, a recorder
        keeps it for each channel (:meth:`set_comparison`).
        """
        reply = await self.link.write_xml(LIBRARIES, library_document(name, threshold, note), "POST")
        library, reason = parse_created(_answer(reply, LIBRARIES))
        if library is None:
            msg = "the device made no library"
            raise DeviceRejected(msg, reply.status, reason)
        return FaceLibrary(library, name=name, threshold=threshold, note=note)

    @untried
    async def change_library(
        self, library: str | FaceLibrary, *, name: str | None = None, threshold: int | None = None
    ) -> None:
        """Rename a library, or change how alike a face must be to match, in percent.

        Some devices count with the new threshold only after a restart
        (``FaceLibraryLimits.restart_to_set_threshold``); those that keep no threshold with a
        library raise ``Unsupported``.
        """
        wanted = {"name": name, "thresholdValue": threshold}
        edits = {element: str(value) for element, value in wanted.items() if value is not None}
        if not edits:
            msg = "nothing to change"
            raise ValueError(msg)
        await patch_and_verify(self.link, LIBRARY.format(library=_library_id(library)), edits)

    @untried
    async def remove_library(self, library: str | FaceLibrary) -> None:
        """Remove one library and every face in it: nothing brings them back.

        Some devices still show it until they restart (``FaceLibraryLimits.restart_to_remove``).
        """
        await self.link.call("DELETE", LIBRARY.format(library=_library_id(library)))

    async def room(self, library: str | FaceLibrary) -> int | None:
        """Return how many more faces a library can take; None when the device does not say."""
        path = ROOM.format(library=_library_id(library))
        return parse_room(await self.link.read_xml(path, optional=True))

    # --------------------------------------------------------------- faces

    async def faces(
        self,
        library: str | FaceLibrary | None = None,
        *,
        name: str | None = None,
        like: FaceModel | None = None,
        similarity: float | None = None,
        limit: int = PAGE,
        after: FoundPage[LibraryFace] | None = None,
    ) -> FoundPage[LibraryFace]:
        """Return one page of the faces of a library, or of every library with None.

        ``name`` keeps the people whose name holds it, and ``like`` (from :meth:`model`) the
        faces that look like one, at least ``similarity`` percent. For the next page, give the
        same conditions and the page before as ``after``, until its ``next`` is None. A device
        without face libraries gives an empty page.
        """
        held_in = None if library is None else _library_id(library)

        def document(search: str, position: int) -> str:
            return face_search_document(
                search, position, limit, library=held_in, name=name, like=like, similarity=similarity
            )

        return await self._search(FACE_SEARCH, document, parse_found_faces, after)

    async def person(self, library: str | FaceLibrary, face: str | LibraryFace) -> FacePerson | None:
        """Return who a face belongs to; None when the device has no such face."""
        path = FACE.format(library=_library_id(library), face=_face_id(face))
        return parse_person(await self.link.read_xml(path, optional=True))

    @untried
    async def add_face(self, library: str | FaceLibrary, picture: bytes, person: FacePerson) -> str | None:
        """Add a person and their picture to a library; return the id of the face, when the device says it.

        ``picture`` is a JPEG of one face, 300 kB at most for most devices; anything else, or a
        person without a name, raises ``ValueError`` before anything is sent. A recorder may
        give no id: :meth:`faces` finds the new one. Whether the device could make a model of
        the picture, without which it never recognises the face, is in
        ``LibraryFace.modelling``.
        """
        _check_jpeg(picture)
        if not person.name:
            msg = "a face needs the name of its person"
            raise ValueError(msg)
        held_in = _library_id(library)
        ways = [
            (CAMERA_UPLOAD.format(library=held_in), "FaceAppendData", camera_face_document(person)),
            (RECORDER_UPLOAD, "PictureUploadData", recorder_face_document(held_in, person)),
        ]
        if takes_faces_as_a_recorder(await self.link.read_xml(LIBRARY_LIMITS, optional=True)):
            ways.reverse()
        (path, part, document), other = ways
        try:
            return await self._upload(path, part, document, picture)
        except Unsupported:
            # Not every recorder says so: the device has the other way, or none
            path, part, document = other
            return await self._upload(path, part, document, picture)

    @untried
    async def change_face(
        self, library: str | FaceLibrary, face: str | LibraryFace, person: FacePerson
    ) -> None:
        """Change what a library says of a person; their picture stays.

        Only what ``person`` says is changed: a field that is None stays as it is, and an empty
        text clears it. A value the device did not keep raises ``VerifyMismatch``, which names
        its element and never the value.
        """
        wanted = person_values(person)
        if not wanted:
            msg = "nothing to change"
            raise ValueError(msg)
        path = FACE.format(library=_library_id(library), face=_face_id(face))
        changed = with_person(await self.link.read_text(path) or "", person)
        if changed is None:
            msg = f"{path} does not say who the face belongs to"
            raise Unsupported(msg)
        await self.link.write_xml(path, changed)
        kept = person_values(parse_person(await self.link.read_xml(path)) or type(person)())
        for field, value in wanted.items():
            if kept.get(field, "") != value.strip():
                element = PERSON_ELEMENTS[field]
                msg = f"{element} did not stick"
                raise VerifyMismatch(msg, 200, "verify", element=element)

    @untried
    async def remove_face(self, library: str | FaceLibrary, face: str | LibraryFace) -> None:
        """Remove one face, its picture and who it belongs to: nothing brings it back."""
        await self.link.call("DELETE", FACE.format(library=_library_id(library), face=_face_id(face)))

    async def picture(self, picture: PictureRef | str) -> bytes | None:
        """Return a picture a face, a match or a record names; None when the device has it no more.

        Only the device is asked, whatever host the address names. A picture without an address
        there (it came with its alert) raises ``ValueError``.
        """
        url = picture.url if isinstance(picture, PictureRef) else picture
        path = picture_path(url or "")
        if path is None:
            msg = "the picture has no address on the device"
            raise ValueError(msg)
        try:
            return (await self.link.read_bytes(path)).body
        except Unsupported:
            return None

    async def model(self, picture: bytes) -> tuple[FaceModel, ...]:
        """Return what the device makes of each face in a JPEG picture, to search with (``like``).

        Nothing is kept on the device. One that cannot (``FaceLibraryLimits.models_pictures``)
        raises ``Unsupported``.
        """
        _check_jpeg(picture)
        reply = await self.link.call(
            "POST", PICTURE_MODEL, body=picture, content_type="image/jpeg", answer_within=PICTURE_SECONDS
        )
        return parse_models(_answer(reply, PICTURE_MODEL))

    # ------------------------------------------------------------ channels

    async def comparisons(self, channel: int) -> tuple[FaceComparison, ...]:
        """Return the comparisons of a channel: whether it compares, and with which libraries."""
        return parse_comparisons(await self.link.read_xml(COMPARISONS.format(channel=channel), optional=True))

    @untried
    async def set_comparison(
        self,
        channel: int,
        comparison: int | FaceComparison = 1,
        *,
        enabled: bool | None = None,
        threshold: int | None = None,
        libraries: Iterable[str | FaceLibrary] | None = None,
    ) -> None:
        """Change a comparison of a channel, by its number; what is None stays as it is.

        ``threshold`` is how alike a face must be to match, in percent. ``libraries`` replaces
        the ones it compares with. A comparison the channel does not have, or a threshold it
        does not keep, raises ``Unsupported``; a change the device did not keep, ``VerifyMismatch``.
        """
        number = comparison if isinstance(comparison, int) else comparison.id
        held_in = None if libraries is None else tuple(_library_id(library) for library in libraries)
        edits: dict[str, str] = {}
        if enabled is not None:
            edits["enable"] = "true" if enabled else "false"
        if threshold is not None:
            edits["thresholdValue"] = str(threshold)
        if not edits and held_in is None:
            msg = "nothing to change"
            raise ValueError(msg)
        path = COMPARISONS.format(channel=channel)
        changed = with_comparison(await self.link.read_text(path) or "", number, edits, held_in)
        if changed is None:
            msg = f"{path} has no comparison {number} with {', '.join(edits) or 'libraries'}"
            raise Unsupported(msg)
        await self.link.write_xml(path, changed)
        kept = next((one for one in await self.comparisons(channel) if one.id == number), None)
        checks = (
            ("enable", enabled, kept and kept.enabled),
            ("thresholdValue", threshold, kept and kept.threshold),
            ("FDLibList", None if held_in is None else set(held_in), kept and set(kept.libraries)),
        )
        for element, wanted, actual in checks:
            if wanted is not None and actual != wanted:
                msg = f"{element} did not stick"
                raise VerifyMismatch(msg, 200, "verify", element=element)

    async def captures(self, channel: int) -> bool | None:
        """Return whether a channel takes pictures of the faces it sees; None when it cannot."""
        return parse_captures(await self.link.read_xml(CAPTURE_RULE.format(channel=channel), optional=True))

    @untried
    async def set_captures(self, channel: int, *, on: bool) -> None:
        """Have a channel take pictures of the faces it sees, or stop; its area stays as it is."""
        await switch(self.link, CAPTURE_RULE.format(channel=channel), on=on)

    # ------------------------------------------------------------- records

    async def records(
        self,
        start: datetime,
        end: datetime,
        *,
        kind: RecordKind | None = None,
        libraries: Iterable[str | FaceLibrary] = (),
        channels: Iterable[int] = (),
        like: FaceModel | None = None,
        similarity: float | None = None,
        limit: int = PAGE,
        after: FoundPage[SeenFace] | None = None,
    ) -> FoundPage[SeenFace]:
        """Return one page of the faces the device recorded between two times.

        Each face comes with the ones of the libraries it matched. ``kind``, ``libraries``,
        ``channels`` and ``like`` (from :meth:`model`, at least ``similarity`` percent) narrow
        the search; without ``kind`` the device decides, as a camera may not know it. The pages
        go as those of :meth:`faces`. Times are sent with their offset: give them in the
        device's time zone, so a device that ignores the offset still reads them right. Most
        devices answer only an administrator's account, others raise ``Forbidden``.
        """
        # A time without an offset is taken as this computer's: it goes with that one
        since, until = start.astimezone(start.tzinfo), end.astimezone(end.tzinfo)
        held_in = tuple(_library_id(library) for library in libraries)
        seen_by = tuple(channels)

        def document(search: str, position: int) -> str:
            return record_search_document(
                search,
                position,
                limit,
                start=since,
                end=until,
                kind=kind,
                libraries=held_in,
                channels=seen_by,
                like=like,
                similarity=similarity,
            )

        return await self._search(RECORD_SEARCH, document, parse_records, after)

    # ------------------------------------------------------------- helpers

    async def _search[T](
        self,
        path: str,
        document: Callable[[str, int], str],
        read: Callable[[XmlNode], tuple[T, ...]],
        after: FoundPage[T] | None,
    ) -> FoundPage[T]:
        """Ask for one page of a search, again while the device is still searching."""
        page = after or FoundPage(next=0, search=str(uuid.uuid4()).upper())
        if page.next is None:
            return FoundPage(total=page.total, search=page.search)
        for attempt in range(SEARCH_TRIES):
            if attempt:
                await asyncio.sleep(SEARCH_PAUSE)
            try:
                reply = await self.link.write_xml(path, document(page.search, page.next), "POST")
            except Unsupported:
                return FoundPage(search=page.search)
            found = _answer(reply, path)
            if not search_is_running(found):
                break
        else:
            msg = "the device did not finish the search in time"
            raise DeviceRejected(msg, reply.status, "deviceBusy")
        items = read(found)
        # Positions start from 0 on some devices and from 1 on others, where a page starts with
        # the last result of the page before it: that one is left out
        repeated = bool(items and page.items and items[0] == page.items[-1])
        return FoundPage(
            items=items[repeated:],
            total=found.numeric("totalMatches"),
            next=next_position(found, page.next),
            search=page.search,
        )

    async def _upload(self, path: str, part: str, document: str, picture: bytes) -> str | None:
        """Send a new face as a form; return its id, when the device gives it."""
        boundary = uuid.uuid4().hex
        reply = await self.link.call(
            "POST",
            path,
            body=upload_body(part, document, picture, boundary),
            content_type=f"multipart/form-data; boundary={boundary}",
            answer_within=PICTURE_SECONDS,
        )
        return _answer(reply, path).text("PID") if reply.body else None
