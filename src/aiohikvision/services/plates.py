"""Number plates: the lists a camera keeps, what it saw, how it reads, and its barrier gate.

Plates are personal data. The models leave them out of their ``repr``, and no message of this
module holds one; what a caller does with them is its own matter.
"""

from __future__ import annotations

import contextlib
import uuid
from typing import TYPE_CHECKING

from aiohikvision.isapi.wire.faults import Forbidden, Unsupported
from aiohikvision.isapi.wire.xmlview import RawDocument, XmlError
from aiohikvision.models.plates import GateCommand, PlateRegion
from aiohikvision.parsers.ids import seg
from aiohikvision.parsers.media import SEARCH, isapi_time, parse_search
from aiohikvision.parsers.plates import (
    CAPTURE,
    CHANNEL_LISTS_FILE,
    DEVICE_LISTS_FILE,
    ENTRANCE,
    ENTRANCE_GATE,
    ENTRANCE_RULES,
    LISTS,
    RECOGNITION,
    REGION_NAMES,
    REPEATS,
    TERMINAL,
    TERMINAL_GATE,
    country_edits,
    entrance_gate_document,
    lists_document,
    parse_capture,
    parse_gate_count,
    parse_gate_rules,
    parse_lists,
    parse_recognition,
    parse_repeats,
    pictures_document,
    terminal_gate_document,
)
from aiohikvision.services._switch import switch
from aiohikvision.services._untried import untried
from aiohikvision.services.write import patch_and_verify, patch_json_and_verify
from aiohikvision.uncovered import not_yet

if TYPE_CHECKING:
    from datetime import datetime

    from aiohikvision.isapi.wire.link import IsapiLink, Reply
    from aiohikvision.isapi.wire.xmlview import XmlNode
    from aiohikvision.models.media import Recording
    from aiohikvision.models.plates import GateRules, ListedPlate, PlateCapture, PlateRecognition
    from aiohikvision.services.media import Recordings


class Plates:
    """The number plates of a camera or a recorder, and the barrier gate it commands."""

    def __init__(self, link: IsapiLink, recordings: Recordings) -> None:
        """Talk to the device through its link; ``recordings`` knows the clock of its searches."""
        self.link = link
        self.recordings = recordings

    # -------------------------------------------------------------- lists

    async def lists(self, channel: int = 1) -> tuple[ListedPlate, ...] | None:
        """Return every plate on the allow and block lists of a channel, read page by page.

        None when the device keeps no lists.
        """
        path = _of(LISTS, channel)
        search_id = str(uuid.uuid4())
        found: list[ListedPlate] = []
        last: tuple[ListedPlate, ...] = ()
        while True:
            document = await self._ask(path, lists_document(search_id, len(found)))
            if document is None:
                return tuple(found) if found else None
            page, more = parse_lists(document, len(found))
            if page == last:  # nothing new: a device may repeat its last page
                return tuple(found)
            found.extend(page)
            last = page
            if not more:
                return tuple(found)

    async def lists_file(self, channel: int = 1) -> bytes | None:
        """Return the lists as the spreadsheet (Excel) the device exports, to keep a copy.

        The lists of the whole device, else those of ``channel``; None when it exports neither.
        The file holds every plate.
        """
        for path in (DEVICE_LISTS_FILE, _of(CHANNEL_LISTS_FILE, channel)):
            if (reply := await self._call("GET", path)) is not None:
                return reply.body
        return None

    @not_yet("PUT", "/ISAPI/Traffic/channels/<ID>/licensePlateAuditData")
    async def import_lists(self, file: bytes, channel: int = 1) -> None:
        """Not implemented yet: replace the lists of a channel by a file like that of :meth:`lists_file`."""

    @not_yet("PUT", "/ISAPI/ITC/Entrance/VCL")
    async def import_entrance_lists(self, file: bytes) -> None:
        """Not implemented yet: replace the lists of the entrance a camera watches."""

    # --------------------------------------------------------------- seen

    async def pictures(
        self, start: datetime, end: datetime, *, plate: str | None = None, channel: int = 1
    ) -> tuple[Recording, ...] | None:
        """Return the pictures of vehicles a channel kept in a period, oldest first.

        ``plate`` asks only for those of a plate. The device tells when and where each picture
        is, not the plate read on it; ``Recordings.download`` fetches one. None when the device
        has no such search.
        """
        await self.recordings.learn_basis(f"{channel}01")  # the main stream of the channel
        offset = await self.recordings.wall_offset()
        track = f"{channel}03"  # the pictures of the channel
        first, last = isapi_time(start, offset), isapi_time(end, offset)
        search_id = f"{{{uuid.uuid4()}}}"
        found: dict[str, Recording] = {}
        position = 0
        while True:
            document = await self._ask(
                SEARCH, pictures_document(search_id, track, first, last, position, plate)
            )
            if document is None:
                return None
            page, more = parse_search(document, offset)
            position += len(page)
            fresh = {picture.uri: picture for picture in page if picture.uri not in found}
            found.update(fresh)
            if not more or not fresh:
                return tuple(sorted(found.values(), key=lambda picture: picture.start))

    async def capture(self, channel: int = 1) -> PlateCapture | None:
        """Have the camera read the plate in front of it now; return it with its pictures.

        None when it read nothing, or cannot be asked.
        """
        reply = await self._call("GET", _of(CAPTURE, channel))
        return None if reply is None else parse_capture(reply.content_type, reply.body)

    # -------------------------------------------------------- recognition

    async def recognition(self, channel: int = 1) -> PlateRecognition | None:
        """Return whether a channel reads plates, of where, and what it can be set to."""
        path = _of(RECOGNITION, channel)
        document = await self.link.read_xml(path, optional=True)
        if document is None:
            return None
        return parse_recognition(document, await self.link.read_xml(f"{path}/capabilities", optional=True))

    @untried
    async def switch_recognition(self, *, on: bool, channel: int = 1) -> None:
        """Have a channel read plates, or stop."""
        await switch(self.link, _of(RECOGNITION, channel), on=on)

    @untried
    async def set_region(self, region: PlateRegion, channel: int = 1) -> None:
        """Set the part of the world whose plates a channel reads (see ``PlateRecognition.regions``)."""
        if region is PlateRegion.OTHER:
            msg = "PlateRegion.OTHER stands for a region this library does not know: it cannot be set"
            raise ValueError(msg)
        path = _of(RECOGNITION, channel)
        await patch_and_verify(self.link, path, {"nation": REGION_NAMES[region]})

    @untried
    async def set_country(self, country: int, channel: int = 1) -> None:
        """Set the country whose plates a channel reads, by its number on the camera.

        ``PlateRecognition.countries`` has the numbers the camera takes; 0 is no country in
        particular.
        """
        path = _of(RECOGNITION, channel)
        document = RawDocument(await self.link.read_text(path) or "")
        edits = country_edits(
            country, has_number=document.has("CRIndex"), has_short_number=document.has("countryIndex")
        )
        await patch_and_verify(self.link, path, edits)

    async def ignores_repeats(self, channel: int = 1) -> bool | None:
        """Return whether a plate read again raises no new event; None without that setting."""
        return parse_repeats(await self.link.read_json(_of(REPEATS, channel), optional=True))

    @untried
    async def ignore_repeats(self, *, on: bool, channel: int = 1) -> None:
        """Have a plate read again raise no new event, or every reading raise one."""
        path = _of(REPEATS, channel)
        await patch_json_and_verify(self.link, path, "Filtration", {"enabled": on})

    # ------------------------------------------------------- barrier gate

    async def gates(self) -> int:
        """Return how many barrier gates the device commands, 0 for none.

        Whether a gate is open cannot be asked: a contact wired to an alarm input tells it.
        """
        entrance = await self.link.read_xml(ENTRANCE, optional=True)
        if count := parse_gate_count(entrance, None):
            return count
        return parse_gate_count(None, await self.link.read_xml(TERMINAL, optional=True))

    async def gate_rules(self) -> tuple[GateRules, ...]:
        """Return what the camera does with its gates on its own: whose plates open them."""
        return parse_gate_rules(await self.link.read_xml(ENTRANCE_RULES, optional=True))

    @untried
    async def command_gate(self, command: GateCommand, gate: int = 1) -> None:
        """Move a barrier gate: a physical act, on a real barrier, with no way back.

        Opening lets in whoever is there, and closing may hit a vehicle or a person: send a
        command only when someone asked for it. Returning means the device took the command, not
        that the barrier moved. ``gate`` is the gate of a camera, or the channel of a parking
        terminal. ``Unsupported`` when the device has no gate, or its gate does not take the
        command (``STOP`` is a camera's, ``UNLOCK`` a terminal's).
        """
        commands = [
            (path, document)
            for path, document in (
                (ENTRANCE_GATE, entrance_gate_document(command, gate)),
                (TERMINAL_GATE.format(gate=seg(str(gate))), terminal_gate_document(command)),
            )
            if document is not None
        ]
        *others, (last_path, last_document) = commands
        for path, document in others:
            # A device without this gate did nothing with the command: the other kind may be told
            with contextlib.suppress(Unsupported):
                await self.link.write_xml(path, document)
                return
        await self.link.write_xml(last_path, last_document)

    @not_yet("PUT", "/ISAPI/ITC/Entrance/lampCtrl")
    async def switch_entrance_light(self, *, on: bool) -> None:
        """Not implemented yet: switch the light of an entrance."""

    @not_yet("PUT", "/ISAPI/Parking/channels/<ID>/LEDConfigurations")
    async def show_text(self, text: str, gate: int = 1) -> None:
        """Not implemented yet: write on the LED screen of an entrance."""

    @not_yet("PUT", "/ISAPI/Parking/channels/<ID>/TMEVoiceConfiguration")
    async def set_announcement(self, text: str, gate: int = 1) -> None:
        """Not implemented yet: change what an entrance says aloud."""

    # ------------------------------------------------------------ requests

    async def _call(self, method: str, path: str, body: str | None = None) -> Reply | None:
        """Send a request that only reads; None when the device does not have it, or forbids it."""
        if path in self.link.unsupported:
            return None
        try:
            return await self.link.call(method, path, body=body)
        except (Unsupported, Forbidden):
            return None

    async def _ask(self, path: str, question: str) -> XmlNode | None:
        """Post a question; None when the device does not answer it, or not in XML."""
        reply = await self._call("POST", path, question)
        if reply is None:
            return None
        try:
            return reply.xml()
        except XmlError:
            return None


def _of(template: str, channel: int) -> str:
    """Return the path of a resource of a channel."""
    return template.format(channel=seg(str(channel)))
