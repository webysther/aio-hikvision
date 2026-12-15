"""The touch screen of a door station: its sub modules, and the pictures its screen saver shows.

A door station lists its sub modules at ``/ISAPI/VideoIntercom/SubModules`` (a DS-KD8003 with a
DS-KD-TDM touch screen: one, online, with its firmware). The pictures the screen shows while
nobody uses it are ISAPI publishing (``/ISAPI/Publish``):

- the pictures it keeps (``MaterialMgr/material``: JPG only, up to 5 of at most 1 MB on a
  DS-KD8003), each added in two steps: its description, which gives its id, then the file;
- the program that shows them (``ProgramMgr/program/<id>/page/1``): which pictures, in which
  order, and for how long each (one picture at a time on a DS-KD8003, 1 to 120 s);
- a text it can show over them (``TerminalMgr/CustomText``).

The door station does not give its pictures back (their ``materialURL`` answers 404, even to
its own web page): whoever adds one keeps it if it wants to show it.
"""

from __future__ import annotations

import contextlib
import json
import re
import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final
from xml.sax.saxutils import escape

from aiohikvision.errors import HikvisionError
from aiohikvision.isapi.wire.faults import DeviceRejected
from aiohikvision.parsers._json import text
from aiohikvision.parsers.intercom import root
from aiohikvision.parsers.media import limits, number
from aiohikvision.services._untried import untried
from aiohikvision.services.write import VerifyMismatch

if TYPE_CHECKING:
    from collections.abc import Sequence

    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.isapi.wire.xmlview import XmlNode

SUB_MODULES = "/ISAPI/VideoIntercom/SubModules?format=json"
MODULE_PICTURE = "/ISAPI/VideoIntercom/SubModuleMgr/GetSubModulePicture?format=json"
PUBLISH_CAPABILITIES = "/ISAPI/Publish/capabilities"
PICTURE_CAPABILITIES = "/ISAPI/Publish/material/1/capabilities"
PICTURES = "/ISAPI/Publish/MaterialMgr/material"
PROGRAMS = "/ISAPI/Publish/ProgramMgr/program"
PAGE = "/ISAPI/Publish/ProgramMgr/program/{program}/page/1"
TEXT = "/ISAPI/Publish/TerminalMgr/CustomText?format=json"
# What a door station that does not say takes: a DS-KD8003's publishing capabilities.
DEFAULT_MAX_BYTES: Final = 1_048_576
DEFAULT_SECONDS: Final = (1, 120)
# How long each picture shows when the program does not say (the default of its capabilities).
DEFAULT_SHOW_SECONDS: Final = 5
JPEG_MAGIC: Final = b"\xff\xd8\xff"
# How long a door station may take to answer the upload of a picture: a DS-KD8003 answered
# a 300 KB one after 30 s (it processes the picture first); 1 MB, its limit, takes longer.
UPLOAD_TIMEOUT: Final = 150


@dataclass(frozen=True, slots=True)
class SubModule:
    """A module plugged into a door station: a touch screen, a keypad, a card reader."""

    id: int
    """Its id on the door station, as it lists its sub modules."""
    type: str
    """Its model: ``DS-KD-TDM`` for the touch screen; empty when the door station does not say."""
    online: bool
    """Whether the door station reaches it now."""
    firmware: str | None = None
    """Its firmware as it writes it (``V1.0.3 build250519``); None when it does not say."""


@dataclass(frozen=True, slots=True)
class ScreenLimits:
    """What the screen saver of a door station takes."""

    max_pictures: int
    """How many pictures the door station keeps at once."""
    max_bytes: int
    """The largest size of one picture, in bytes (:data:`DEFAULT_MAX_BYTES` when it does not say)."""
    width: int | None
    """The width of the screen saver's window, in pixels; None when the door station does not say."""
    height: int | None
    """The height of the screen saver's window, in pixels; None when the door station does not say."""
    shown_at_once: int
    """How many pictures one program cycles through."""
    seconds: tuple[int, int]
    """The shortest and longest time one picture may show, in seconds (:data:`DEFAULT_SECONDS`
    when the door station does not say)."""


@dataclass(frozen=True, slots=True)
class ScreenPicture:
    """A picture the door station keeps for its screen."""

    id: int
    """Its id on the door station, which a program lists and :meth:`Screen.show` takes."""
    name: str
    """The name it was added with; empty when it has none."""
    size: int
    """The size of its file, in bytes; 0 when the door station does not say."""


@dataclass(frozen=True, slots=True)
class ScreenProgram:
    """What the screen saver shows: which pictures, in order, and how long each."""

    id: int
    """Its id on the door station."""
    name: str
    """Its name; empty when it has none."""
    pictures: tuple[int, ...]
    """The ids of its pictures (:attr:`ScreenPicture.id`), in the order they show."""
    seconds: int | None
    """How long each picture shows, in seconds; None when its page has no picture."""


@dataclass(frozen=True, slots=True)
class ScreenText:
    """The text the screen can show over its pictures."""

    enabled: bool
    """Whether the screen shows the text."""
    content: str
    """The text; empty when none is set."""


def parse_sub_modules(document: Any) -> tuple[SubModule, ...]:  # noqa: ANN401  # JSON
    """Return the sub modules a door station lists."""
    listed = document.get("SubModules") if isinstance(document, dict) else None
    if not isinstance(listed, list):
        return ()
    return tuple(
        SubModule(
            id=module_id,
            type=str(entry.get("moduleType") or ""),
            online=str(entry.get("status")).lower() == "online",
            firmware=str(entry["version"]) if entry.get("version") else None,
        )
        for entry in listed
        if isinstance(entry, dict) and (module_id := number(str(entry.get("id")))) is not None
    )


def parse_limits(
    publishing: XmlNode | None, picture: XmlNode | None, page: XmlNode | None
) -> ScreenLimits | None:
    """Return what the screen saver takes; None when the door station publishes nothing."""
    if publishing is None or publishing.flag("isSupportProgramMgr") is False:
        return None
    size = picture.first("StaticMaterial/picFileSize") if picture is not None else None
    window = page.first("WindowsList/Windows") if page is not None else None
    items = window.first("PlayItemList") if window is not None else None
    duration = items.first("PlayItem/PlayDuration/duration") if items is not None else None
    low, high, _ = limits(duration) if duration is not None else (None, None, ())
    return ScreenLimits(
        max_pictures=publishing.numeric("maxPictureNum") or publishing.numeric("maxStaticMaterialNum") or 1,
        max_bytes=(number(size.attrs.get("max")) if size is not None else None) or DEFAULT_MAX_BYTES,
        width=_bound(window, "Position/width"),
        height=_bound(window, "Position/height"),
        shown_at_once=(number(items.attrs.get("size")) if items is not None else None) or 1,
        seconds=(low, high) if low is not None and high is not None and low <= high else DEFAULT_SECONDS,
    )


def _bound(window: XmlNode | None, path: str) -> int | None:
    """Return the largest value the window's capabilities allow at a path (its ``max``)."""
    node = window.first(path) if window is not None else None
    return number(node.attrs.get("max")) if node is not None else None


def parse_pictures(document: XmlNode | None) -> tuple[ScreenPicture, ...]:
    """Return the pictures a door station keeps."""
    if document is None:
        return ()
    return tuple(
        ScreenPicture(
            picture_id, node.text("materialName") or "", node.numeric("StaticMaterial/fileSize") or 0
        )
        for node in document.all("Material")
        if (picture_id := node.numeric("id")) is not None
        and (node.text("StaticMaterial/staticMaterialType") or "picture") == "picture"
    )


def parse_program(program: XmlNode | None, page: XmlNode | None) -> ScreenProgram | None:
    """Return a program and what its page shows."""
    if program is None or (program_id := program.numeric("id")) is None:
        return None
    items = page.all("WindowsList/Windows/PlayItemList/PlayItem") if page is not None else []
    ordered = sorted(items, key=lambda item: item.numeric("id") or 0)
    pictures = tuple(picture for item in ordered if (picture := item.numeric("materialNo")) is not None)
    seconds = next((s for item in ordered if (s := item.numeric("PlayDuration/duration")) is not None), None)
    return ScreenProgram(program_id, program.text("programName") or "", pictures, seconds)


def page_document(pictures: Sequence[int], seconds: int) -> str:
    """Return the page of a program that shows these pictures in turn, each for ``seconds``."""
    items = "".join(
        f"<PlayItem><id>{index}</id><materialNo>{picture}</materialNo><playEffect>none</playEffect>"
        f"<PlayDuration><durationType>materialTime</durationType><duration>{seconds}</duration>"
        "</PlayDuration></PlayItem>"
        for index, picture in enumerate(pictures, start=1)
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Page version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema"><id>1</id>'
        "<PageBasicInfo><pageName>1</pageName><playDurationMode>1</playDurationMode>"
        f"<switchDuration>{seconds}</switchDuration><switchEffect>none</switchEffect></PageBasicInfo>"
        "<WindowsList><Windows><id>1</id><WinMaterialInfo><materialType>static</materialType>"
        "<staticMaterialType>picture</staticMaterialType></WinMaterialInfo>"
        f"<PlayItemList>{items}</PlayItemList></Windows></WindowsList></Page>"
    )


def picture_document(name: str, size: int) -> str:
    """Return the description of a JPG picture to add, before its file."""
    return (
        "<Material><id>0</id>"
        f"<materialName>{escape(name)}</materialName><materialType>static</materialType>"
        "<StaticMaterial><staticMaterialType>picture</staticMaterialType><picFormat>jpg</picFormat>"
        f"<fileSize>{size}</fileSize></StaticMaterial></Material>"
    )


def upload_body(name: str, jpeg: bytes, boundary: str) -> bytes:
    """Return the form the file of a picture goes in: its name, type and size, then the file."""
    fields = {"name": name, "type": "image/jpeg", "size": str(len(jpeg))}
    head = "".join(
        f'--{boundary}\r\nContent-Disposition: form-data; name="{field}"\r\n\r\n{value}\r\n'
        for field, value in fields.items()
    )
    file_head = (
        f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\n'
        "Content-Type: image/jpeg\r\n\r\n"
    )
    return (head + file_head).encode() + jpeg + f"\r\n--{boundary}--\r\n".encode()


def parse_text(document: Any) -> ScreenText | None:  # noqa: ANN401  # JSON
    """Return the text of the screen; None when the door station has none."""
    body = document.get("CustomText") if isinstance(document, dict) else None
    if not isinstance(body, dict):
        return None
    return ScreenText(bool(body.get("enabled")), str(body.get("content") or ""))


class PictureRefused(DeviceRejected):
    """The door station refused a picture: not a JPG, too large, or no room left."""

    translation_key = "picture_refused"


class Screen:
    """The touch screen of a door station, on the link of its device."""

    def __init__(self, link: IsapiLink) -> None:
        """Talk to the door station through the link of its device."""
        self.link = link

    async def sub_modules(self) -> tuple[SubModule, ...]:
        """Return the sub modules plugged into the door station; empty when it lists none."""
        return parse_sub_modules(await self.link.read_json(SUB_MODULES, optional=True))

    @untried
    async def module_picture(self) -> str | None:
        """Ask for the picture of its sub modules, and return where it keeps it; None without one.

        The answer is a path on the door station, as it writes it.
        """
        reply = await self.link.call(
            "POST",
            MODULE_PICTURE,
            body=json.dumps({"filePathType": "localPath"}),
            content_type="application/json",
        )
        return text((root(reply.json(), "subModulePicture") or {}).get("filePath"))

    async def limits(self) -> ScreenLimits | None:
        """Return what its screen saver takes; None when it shows no pictures."""
        publishing = await self.link.read_xml(PUBLISH_CAPABILITIES, optional=True)
        if publishing is None:
            return None
        picture = await self.link.read_xml(PICTURE_CAPABILITIES, optional=True)
        program = await self.program()
        page = (
            await self.link.read_xml(f"{PAGE.format(program=program.id)}/capabilities", optional=True)
            if program is not None
            else None
        )
        return parse_limits(publishing, picture, page)

    async def pictures(self) -> tuple[ScreenPicture, ...]:
        """Return the pictures the door station keeps for its screen."""
        return parse_pictures(await self.link.read_xml(PICTURES, optional=True))

    async def program(self) -> ScreenProgram | None:
        """Return the first program of its screen saver, and what it shows; None without one."""
        programs = await self.link.read_xml(PROGRAMS, optional=True)
        program = programs.first("Program") if programs is not None else None
        if program is None or (program_id := program.numeric("id")) is None:
            return None
        page = await self.link.read_xml(PAGE.format(program=program_id), optional=True)
        return parse_program(program, page)

    async def show(self, pictures: Sequence[int], seconds: int | None = None) -> None:
        """Have the screen saver show these pictures in turn, and read it back.

        ``seconds`` is how long each shows; it keeps the program's when not given.
        """
        program = await self.program()
        if program is None:
            msg = "the door station has no program for its screen"
            raise DeviceRejected(msg, 0)
        each = seconds or program.seconds or DEFAULT_SHOW_SECONDS
        path = PAGE.format(program=program.id)
        await self.link.write_xml(path, page_document(pictures, each))
        shown = await self.program()
        if shown is None or shown.pictures != tuple(pictures) or (pictures and shown.seconds != each):
            msg = "the screen kept its old pictures"
            raise VerifyMismatch(msg, 200, element="PlayItemList")

    async def add_picture(self, name: str, jpeg: bytes) -> ScreenPicture:
        """Add a JPG picture to those the door station keeps, and return it as it lists it.

        ``name`` goes without its extension, as its web page sends it: the door station adds
        ``.jpg`` itself (a DS-KD8003 refused ``ha-test.jpg`` as ``fileNameIncorrect`` and took
        ``hatest``, listed as ``hatest.jpg``). A picture that
        is not a JPG raises ``PictureRefused`` before anything is sent; one the door station
        refuses (a name it does not take, too large, too many) raises it with the door
        station's reason, and leaves no description behind; so does an upload not answered.
        """
        if not jpeg.startswith(JPEG_MAGIC):
            msg = "only JPG pictures"
            raise PictureRefused(msg, 0, "notJpeg")
        stem = re.sub(r"\.jpe?g$", "", name, flags=re.IGNORECASE)
        try:
            reply = await self.link.write_xml(PICTURES, picture_document(stem, len(jpeg)), method="POST")
        except DeviceRejected as err:
            raise PictureRefused(str(err), err.status, err.sub_status) from err
        picture_id = number(reply.xml().text("ID") or reply.xml().text("id")) if reply.body else None
        if picture_id is None:
            msg = "the door station gave the picture no id"
            raise PictureRefused(msg, 0)
        boundary = uuid.uuid4().hex
        try:
            await self.link.call(
                "POST",
                f"{PICTURES}/{picture_id}/upload",
                body=upload_body(stem, jpeg, boundary),
                content_type=f"multipart/form-data; boundary={boundary}",
                answer_within=UPLOAD_TIMEOUT,
            )
        except DeviceRejected as err:
            await self.remove_picture(picture_id)
            raise PictureRefused(str(err), err.status, err.sub_status) from err
        except HikvisionError:
            # Not answered (in time): its description is not left behind, if it can be helped
            with contextlib.suppress(HikvisionError):
                await self.remove_picture(picture_id)
            raise
        listed = next((picture for picture in await self.pictures() if picture.id == picture_id), None)
        return listed or ScreenPicture(picture_id, f"{stem}.jpg", len(jpeg))

    async def remove_picture(self, picture_id: int) -> None:
        """Delete a picture the door station keeps (a program showing it stops showing it)."""
        await self.link.call("DELETE", f"{PICTURES}/{picture_id}")

    async def text(self) -> ScreenText | None:
        """Return the text the screen can show; None when it has none."""
        return parse_text(await self.link.read_json(TEXT, optional=True))

    async def set_text(self, *, enabled: bool | None = None, content: str | None = None) -> None:
        """Change the text of the screen, or whether it shows, and read it back."""
        current = await self.text()
        if current is None:
            msg = "the door station has no text for its screen"
            raise DeviceRejected(msg, 0)
        wanted = ScreenText(
            current.enabled if enabled is None else enabled, current.content if content is None else content
        )
        body = {"CustomText": {"enabled": wanted.enabled, "content": wanted.content}}
        await self.link.call("PUT", TEXT, body=json.dumps(body), content_type="application/json")
        if await self.text() != wanted:
            msg = "the screen kept its old text"
            raise VerifyMismatch(msg, 200, element="CustomText")
