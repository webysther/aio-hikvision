"""What a device answers over each protocol, as a file to attach to an issue: the raw data to map one.

ISAPI's own report is :func:`aiohikvision.report.collect_report`; this module reads what the others
answer, with nothing but reads, and keeps nothing personal:

- ``ISAPI through SDK``: the same report through port 8000, the port of Hikvision's SDK (a device
  answers there some documents its web server does not, and refuses others);
- ``CGI``: each path of the report under its name in CGI, the API of the cameras of before ISAPI, over
  HTTP or through port 8000 (``CGI through SDK``);
- ``Cloud``: ISAPI's report through Hikvision's cloud, with the account of the Hik-Connect app;
- ``RTSP``: each stream read for a few seconds: its codecs, how soon its first pictures come, its
  frame rate, the pictures between two key pictures, the length of its sound packets. Only sizes and
  times are kept, never a picture nor a sound.

Each path goes as written (:func:`~aiohikvision.isapi.wire.link.as_written`): a device of before ISAPI
is not read in CGI when ISAPI is asked for, nor the other way round.

:func:`reading` shows how a document reads: each element with its value and what it offers, as the
library's own reader of XML (or JSON's) finds it; :func:`known_by` names the modules of the library that
write its path, so a path no module knows is one the library does not read yet.

:func:`announcements` reads what the capability documents announce (their ``isSupport…`` flags), and
:func:`announced` whether they announce a path: what a scan of them reads next, and where the device
says one thing and does another.

:func:`profile_of` turns ISAPI's report into a profile of the fake device of the library's tests: the
file a test serves the device's answers from.

The SIP side of a door station is not read: the door calls only a line pointed at us, which would
change its settings.
"""

from __future__ import annotations

import ast
import asyncio
import collections
import functools
import hashlib
import itertools
import json
import re
import statistics
import threading
import time
from enum import Enum, StrEnum
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final
from xml.sax.saxutils import escape

from aiohikvision._uncovered_table import FLAGS
from aiohikvision.cgi.paths import cgi_path
from aiohikvision.errors import HikvisionError
from aiohikvision.isapi.wire.faults import BadCredentials, Forbidden, LockedOut, Unsupported, detail
from aiohikvision.isapi.wire.xmlview import XmlError, XmlNode, parse
from aiohikvision.report import REPORT_PATHS, readable

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from aiohikvision.isapi.wire.anonymize import Anonymizer
    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.patterns.hikvision import Hikvision
    from aiohikvision.rtsp.source import Opened, Packet


class Protocol(StrEnum):
    """A protocol whose answers a report holds, named as the page offers it."""

    ISAPI = "ISAPI"
    ISAPI_SDK = "ISAPI through SDK"
    """ISAPI through port 8000, the port of Hikvision's SDK."""
    CGI = "CGI"
    CGI_SDK = "CGI through SDK"
    """CGI's paths through port 8000."""
    RTSP = "RTSP"
    CLOUD = "Cloud (Hik-Connect)"
    """ISAPI through Hikvision's cloud."""

    @property
    def through_sdk(self) -> bool:
        """Return whether it goes through port 8000."""
        return self in {Protocol.ISAPI_SDK, Protocol.CGI_SDK}

    @property
    def cgi(self) -> bool:
        """Return whether it reads CGI's paths."""
        return self in {Protocol.CGI, Protocol.CGI_SDK}


STREAM_SECONDS: Final = 6.0
"""Seconds each stream is read: a door station sends a key picture every 2 seconds (a GOP of 50 at
25 frames a second), and a camera every 4 at most by default, so this sees two of them, and the
interval between them, on every device measured."""


MASK: Final = "**REDACTED**"
"""What the report writes in place of what identifies a home."""
PLACEHOLDERS: Final = {
    "serialnumber": "TESTSERIAL001",
    "deviceserial": "TESTSERIAL001",
    "devicesserial": "TESTSERIAL001",
    "fullserial": "TESTSERIAL001",
    "subserialnumber": "TESTSUB01",
    "hddserialnumber": "TESTDISK01",
    "deviceid": "TESTDEVICEID",
    "uuid": "00000000-0000-4000-8000-000000000001",
    "ipaddress": "203.0.113.1",
}
"""The value a profile gives a masked element or JSON key, by its name in lower case, as the profiles of
the tests write them; a MAC address takes the next of :data:`MAC_PREFIX`, anything else ``REDACTED``.
The address is of a documentation range the report never hands out."""
MAC_PREFIX: Final = "00:00:5e:00:53"
"""The MAC addresses of documentation (RFC 7042), numbered in the order met from ``:01``."""
UID_SHOWN: Final = 8
"""The hex digits of its uid a profile's name ends with: enough to tell the reports of a model apart."""
_MASKED_ELEMENT: Final = re.compile(
    r"<(?P<tag>[A-Za-z_][\w.-]*)(?P<attrs>[^<>]*?)>" + re.escape(MASK) + r"</(?P=tag)>"
)
_MASKED_KEY: Final = re.compile(r'"(?P<key>[A-Za-z_][\w-]*)"(?P<colon>\s*:\s*)"' + re.escape(MASK) + '"')
_HTTP_STATUS: Final = re.compile(r"\bHTTP (?P<status>\d{3})(?::\s*(?P<said>.*?))?\)?\s*$")
"""The HTTP status of an error as the report details it, and what the device said."""
STATUS_CODES: Final = {
    "Device Busy": 2,
    "Device Error": 3,
    "Invalid Operation": 4,
    "Invalid XML Format": 5,
    "Invalid XML Content": 6,
}
"""The ``statusCode`` of each ``statusString`` of a failure, as devices number them; another is a
"Device Error"."""


STREAM_SCAN_SECONDS: Final = 1.5
"""Seconds each stream a scan tries is read: enough for a device to answer and send its first pictures
(under a second on every device measured), not to measure them."""
STREAMS_PER_CHANNEL: Final = 4
"""The streams a scan tries on each channel: the main, the sub and the third ones, and one more, which
some devices have (``104``) though they list fewer."""


def scan_targets(protocol: Protocol, paths: tuple[str, ...], channels: tuple[int, ...]) -> tuple[str, ...]:
    """Return what a scan of a protocol reads: the paths, their names in CGI, or the streams to try.

    ISAPI, its port 8000 and the cloud read the documented paths themselves; CGI only those it has a
    name for; RTSP each stream of :data:`STREAMS_PER_CHANNEL` on each channel (``101``, ``102``...).
    """
    if protocol.cgi:
        return tuple(dict.fromkeys(name for path in paths if (name := cgi_path(path)) != path))
    if protocol is Protocol.RTSP:
        return tuple(
            f"{channel}{index:02d}"
            for channel in channels or (1,)
            for index in range(1, STREAMS_PER_CHANNEL + 1)
        )
    return paths


_FLAG: Final = re.compile(r'"?(isSupport\w+)"?(?:\s[^<>]*)?(?:>|\s*:)\s*(true|false)\b', re.IGNORECASE)
"""A capability flag and what it says, in XML (``<isSupportX>true``) or JSON (``"isSupportX": false``)."""


READING_LINES: Final = 300
"""The most lines :func:`reading` gives of one document: a capability document of a recorder has
thousands of elements, and the log keeps only so many lines."""
LIBRARY: Final = Path(__file__).parent
"""The folder of the library's modules, whose paths :func:`known_by` looks for."""
_ANY_SEGMENT: Final = "*"
NOT_READERS: Final = frozenset({"_uncovered_table.py", "api.py", "probe.py", "report.py", "uncovered.py"})
"""Modules that write paths without reading their documents: the guides' tables, the scans, the report."""


def reading(text: str) -> list[str]:
    """Return how a document reads: a line for each element that holds a value or offers some.

    ``Root/List/Item[2]/name = value  [opt: a,b] [min 0] [max 9]``: an element repeated is numbered
    from 1, its attributes (but the namespace and the version) shown next to its value. JSON is read
    the same way, its ``@min``/``@max`` as the elements they are.
    """
    lines: list[str] = []
    try:
        if text.lstrip().startswith(("{", "[")):
            _json_lines(json.loads(text), "", lines)
        else:
            root = parse(text)
            _xml_lines(root, root.name, lines)
    except (XmlError, ValueError) as err:
        return [f"not read: {err}"]
    if len(lines) > READING_LINES:
        return [*lines[:READING_LINES], f"... {len(lines) - READING_LINES} more"]
    return lines


def _xml_lines(node: XmlNode, path: str, lines: list[str]) -> None:
    """Add the line of an element at its path, then those under it."""
    attributes = " ".join(
        f"[{name} {value}]" for name, value in node.attrs.items() if name not in {"version", "xmlns"}
    )
    children = list(node.children())
    if node.value or attributes or not children:
        lines.append(f"{path} = {node.value or ''}  {attributes}".rstrip())
    for child, name in _numbered(children):
        _xml_lines(child, f"{path}/{name}", lines)


def _numbered(children: list[XmlNode]) -> list[tuple[XmlNode, str]]:
    """Return each child with its name, numbered from 1 when the name is repeated."""
    count: dict[str, int] = {}
    for child in children:
        count[child.name] = count.get(child.name, 0) + 1
    seen: dict[str, int] = {}
    numbered: list[tuple[XmlNode, str]] = []
    for child in children:
        seen[child.name] = seen.get(child.name, 0) + 1
        numbered.append((child, f"{child.name}[{seen[child.name]}]" if count[child.name] > 1 else child.name))
    return numbered


def _json_lines(value: Any, path: str, lines: list[str]) -> None:  # noqa: ANN401 - any JSON value
    """Add the line of a JSON value at its path, then those under it."""
    if isinstance(value, dict):
        for key, item in value.items():
            _json_lines(item, f"{path}/{key}" if path else key, lines)
    elif isinstance(value, list):
        for index, item in enumerate(value, 1):
            _json_lines(item, f"{path}[{index}]", lines)
    else:
        lines.append(f"{path} = {value if isinstance(value, str) else json.dumps(value)}")


def known_by(path: str) -> tuple[str, ...]:
    """Return the modules of the library that write a path, those of its parsers first.

    A path written with its ids as fields (``f"/ISAPI/Streaming/channels/{channel}"``) or ``<ID>``
    stands for any id; the query (``?format=json``) is left out on both sides.
    """
    asked = _segments(path)
    return tuple(
        dict.fromkeys(
            module
            for module, written in _library_paths()
            if len(written) == len(asked)
            and all(known in {_ANY_SEGMENT, segment} for known, segment in zip(written, asked, strict=True))
        )
    )


def _segments(path: str) -> tuple[str, ...]:
    """Return the segments of a path in lower case, without its query; an id written out is any."""
    segments = path.partition("?")[0].strip("/").lower().split("/")
    return tuple(_ANY_SEGMENT if "{" in segment or "<" in segment else segment for segment in segments)


@functools.cache
def _library_paths() -> tuple[tuple[str, tuple[str, ...]], ...]:
    """Return each path the library's modules write, with the module, its parsers' first; read once.

    Read from the source (:mod:`ast`), not by importing: a module of an extra not installed is read
    too. A path is a string, an f-string or a sum, a constant of the library standing for its own text
    (``f"{STREAMS}/{stream}/capabilities"``) and any other field for any segment. The modules that
    write paths without reading them (:data:`NOT_READERS`) are left out.
    """
    files = sorted(LIBRARY.rglob("*.py"), key=lambda file: (file.parent.name != "parsers", str(file)))
    trees = {
        file: ast.parse(file.read_text(encoding="utf-8")) for file in files if file.name not in NOT_READERS
    }
    shared: dict[str, str] = {}
    own: dict[Path, dict[str, str]] = {file: {} for file in trees}
    for _ in range(3):  # a constant may be written from another, of a module read later
        for file, tree in trees.items():
            names = collections.ChainMap(own[file], shared)
            for node in ast.walk(tree):
                target, value = _assigned(node)
                if target is not None and (text := _string_of(value, names)) is not None:
                    own[file].setdefault(target, text)
                    shared.setdefault(target, text)
    found: dict[tuple[str, tuple[str, ...]], None] = {}
    for file, tree in trees.items():
        module = ".".join(("aiohikvision", *file.relative_to(LIBRARY).with_suffix("").parts))
        names = collections.ChainMap(own[file], shared)  # the module's own helpers first: many a _path
        for node in ast.walk(tree):
            written = _string_of(node, names)
            if written is not None and written.startswith("/ISAPI/"):
                found[module, _segments(written)] = None
    return tuple(found)


def _assigned(node: ast.AST) -> tuple[str | None, ast.AST | None]:
    """Return the name and the value of a module's assignment of one name; None for anything else."""
    if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
        return node.targets[0].id, node.value
    if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
        return node.target.id, node.value
    if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
        returns = [each.value for each in ast.walk(node) if isinstance(each, ast.Return)]
        if len(returns) == 1:  # a helper that writes a path: what it returns stands for its call
            return f"{node.name}()", returns[0]
    return None, None


def _call_of(node: ast.Call, constants: Mapping[str, str]) -> str | None:
    """Return the text a call writes: a template's ``.format()``, or a helper's that returns a path."""
    if isinstance(node.func, ast.Attribute) and node.func.attr == "format":
        return _string_of(node.func.value, constants)  # its fields stand for any segment
    called = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", "")
    return constants.get(f"{called}()")


def _string_of(node: ast.AST | None, constants: Mapping[str, str]) -> str | None:
    """Return the text a string, an f-string, a sum or a constant writes, its other fields as ``{}``."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.Name):
        return constants.get(node.id)
    if isinstance(node, ast.Call):
        return _call_of(node, constants)
    if isinstance(node, ast.JoinedStr):
        return "".join(
            part.value
            if isinstance(part, ast.Constant) and isinstance(part.value, str)
            else (_string_of(part.value, constants) if isinstance(part, ast.FormattedValue) else None) or "{}"
            for part in node.values
        )
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left, right = _string_of(node.left, constants), _string_of(node.right, constants)
        return None if left is None or right is None else left + right
    return None


def is_capabilities(path: str) -> bool:
    """Return whether a path is a capability document: its last segment says so (``.../capabilities``)."""
    return path.partition("?")[0].rstrip("/").rpartition("/")[2].lower().endswith("capabilities")


def announcements(documents: Iterable[str]) -> dict[str, bool]:
    """Return each capability flag the documents say, in lower case: true when any of them says true.

    A device repeats a flag in several documents (a channel's, the whole device's); one that says true
    is enough for the path to be tried.
    """
    said: dict[str, bool] = {}
    for document in documents:
        for flag, value in _FLAG.findall(document):
            said[flag.lower()] = said.get(flag.lower(), False) or value.lower() == "true"
    return said


def announced(path: str, said: dict[str, bool]) -> bool | None:
    """Return whether the flags said announce a path: None when none of its flags is known or was said."""
    values = [said[flag.lower()] for flag in FLAGS.get(path, ()) if flag.lower() in said]
    return any(values) if values else None


async def read_one(link: IsapiLink, path: str, anonymizer: Anonymizer, *, private: bool) -> dict[str, Any]:
    """Return what one GET answered: its document anonymized, or only its size when ``private``.

    A refused account raises: every other path would be refused as well, and the device locks an
    account that keeps failing.
    """
    try:
        text = await link.read_text(path)
    except (BadCredentials, LockedOut):
        raise
    except Unsupported:
        return {"outcome": "unsupported"}
    except Forbidden:
        return {"outcome": "forbidden"}
    except HikvisionError as err:
        return {"outcome": "failed", "error": anonymizer.text(detail(err))}
    if private:
        withheld = {"outcome": "answered", "bytes": len(text or ""), "document": "withheld: personal data"}
        if is_capabilities(path):  # its flags are no one's data, and say what the device has
            withheld["announces"] = announcements((text or "",))
        return withheld
    return {"outcome": "answered", "document": anonymizer.text(text or "")}


async def cgi_report(
    hik: Hikvision, anonymizer: Anonymizer, protocol: Protocol = Protocol.CGI
) -> dict[str, Any]:
    """Return what each path of ISAPI's report answers under its name in CGI."""
    paths: dict[str, Any] = {}
    for path, _ in REPORT_PATHS:
        name = cgi_path(path)
        if name == path:
            continue  # CGI has no name for it: the same path would be ISAPI's
        paths[name] = await read_one(hik.device.link, name, anonymizer, private=not readable(path))
    return {**_who(hik), "protocol": protocol.value, "paths": paths}


async def rtsp_report(hik: Hikvision, anonymizer: Anonymizer) -> dict[str, Any]:
    """Return what each stream of each camera carries, as reading it for :data:`STREAM_SECONDS` showed."""
    streams: dict[str, Any] = {}
    for camera in hik.cameras:
        for stream in camera.streams:
            described: dict[str, Any] = {
                "video": None if stream.video is None else _plain(stream.video),
                "audio": None if stream.audio is None else _text(stream.audio),
            }
            try:
                url = await camera.stream_url(stream.id)
                read = await read_stream(url)
            except (BadCredentials, LockedOut):
                raise
            except HikvisionError as err:
                read = {"outcome": "failed", "error": detail(err)}
            if "error" in read:
                read["error"] = anonymizer.text(read["error"])
            streams[str(stream.id)] = {"described": described, **read}
    return {**_who(hik), "protocol": Protocol.RTSP.value, "streams": streams}


async def read_stream(url: str, seconds: float = STREAM_SECONDS) -> dict[str, Any]:
    """Read a stream for ``seconds`` and return what it carried (needs the ``rtsp`` extra)."""
    from aiohikvision.rtsp.source import read  # noqa: PLC0415 - PyAV only when a stream is read

    came: list[tuple[float, Opened | Packet]] = []
    stop = threading.Event()
    started = time.monotonic()

    def deliver(item: Opened | Packet) -> None:
        came.append((time.monotonic() - started, item))
        if came[-1][0] >= seconds:
            stop.set()

    try:
        await asyncio.to_thread(read, url, deliver, stop)
    except HikvisionError as err:
        # The reader takes the account out of its messages; the caller masks the address
        return {"outcome": "failed", "error": f"{type(err).__name__}: {err}"}
    finally:
        stop.set()
    return summarize(came)


def summarize(came: list[tuple[float, Opened | Packet]]) -> dict[str, Any]:
    """Return what a stream's packets say of it, from each packet and when it came (pure).

    ``came`` begins with what the stream carries (:class:`~aiohikvision.rtsp.source.Opened`), then its
    packets, each with the seconds since the stream was asked for.
    """
    from aiohikvision.rtsp.source import Opened  # noqa: PLC0415 - PyAV only when a stream is read

    opened = next((item for _, item in came if isinstance(item, Opened)), None)
    if opened is None:
        return {"outcome": "no answer"}
    pictures = [(at, item) for at, item in came if not isinstance(item, Opened) and item.video]
    sounds = [item for _, item in came if not isinstance(item, Opened) and not item.video]
    keys = [index for index, (_, item) in enumerate(pictures) if item.keyframe]
    times = [item.time_us for _, item in pictures if item.time_us is not None]
    sound_times = [item.time_us for item in sounds if item.time_us is not None]
    return {
        "outcome": "answered",
        "video_codec": opened.codec,
        "parameter_set_bytes": len(opened.parameter_sets),
        "audio": None
        if opened.audio is None
        else {
            "codec": opened.audio.codec,
            "sample_rate": opened.audio.sample_rate,
            "channels": opened.audio.channels,
        },
        "seconds_to_first_picture": round(pictures[0][0], 3) if pictures else None,
        "seconds_to_first_key_picture": round(pictures[keys[0]][0], 3) if keys else None,
        "pictures": len(pictures),
        "key_pictures": len(keys),
        "frames_per_second": _rate(times),
        "pictures_between_key_pictures": statistics.median(_gaps(keys)) if len(keys) > 1 else None,
        "picture_bytes": _sizes([item.data for _, item in pictures]),
        "sound_packets": len(sounds),
        "sound_packet_ms": statistics.median(_gaps(sound_times)) / 1000 if len(sound_times) > 1 else None,
        "sound_packet_bytes": _sizes([item.data for item in sounds]),
    }


def profile_of(report: str) -> tuple[str, str]:
    """Return the name and text of the profile of ISAPI's report (its JSON, as downloaded).

    Its uid is the sha256 of the report as given, and its name the model and the start of the uid:
    the file a test serves the device from (``tests/fakes/fixtures/reports/<name>.json``). Each answered
    document is kept as the device wrote it, its masks given the values of :data:`PLACEHOLDERS`; one
    the account may not read is a 403 without a body; one that failed with an HTTP status, that status
    and the ``ResponseStatus`` its error names. An unsupported one is left out (the fake device answers
    ``notSupport`` to any path it lacks), and so is one that failed without an answer.
    """
    data = json.loads(report)
    uid = hashlib.sha256(report.encode()).hexdigest()
    device = data["device"]
    unmask = _Unmasker()
    documents: dict[str, tuple[int, str]] = {}
    for document in data["documents"]:
        path, outcome = document["path"], document["outcome"]
        if outcome == "answered":
            documents[path] = (200, unmask.text(document.get("body") or ""))
        elif outcome == "forbidden":
            documents[path] = (403, "")
        elif outcome == "failed" and (failed := _failure(path, document.get("error") or "")) is not None:
            documents[path] = failed
    profile = {
        "uid": uid,
        "model": device["model"],
        "firmware": device["firmware"],
        "library": data["library"],
        "documents": {path: _written(*documents[path]) for path in sorted(documents)},
    }
    name = re.sub(r"[^A-Za-z0-9.-]+", "-", device["model"] or "device").strip("-")
    return f"{name}_{uid[:UID_SHOWN]}", json.dumps(profile, indent=1, ensure_ascii=False) + "\n"


class _Unmasker:
    """Gives the report's masks the values of the profiles, the same in every document."""

    def __init__(self) -> None:
        self.macs = 0
        """The MAC addresses handed out so far."""

    def text(self, body: str) -> str:
        """Return a document with its masked elements and keys valued, the rest ``REDACTED``."""
        body = _MASKED_ELEMENT.sub(
            lambda found: f"<{found['tag']}{found['attrs']}>{self.value(found['tag'])}</{found['tag']}>", body
        )
        body = _MASKED_KEY.sub(
            lambda found: f'"{found["key"]}"{found["colon"]}"{self.value(found["key"])}"', body
        )
        return body.replace(MASK, "REDACTED")

    def value(self, name: str) -> str:
        """Return the value of a masked element or key of this name."""
        if name.lower() == "macaddress":
            self.macs += 1
            return f"{MAC_PREFIX}:{self.macs:02x}"
        return PLACEHOLDERS.get(name.lower(), "REDACTED")


def _failure(path: str, error: str) -> tuple[int, str] | None:
    """Return the HTTP status and ``ResponseStatus`` of a document that failed; None without an answer.

    The report details a refusal as ``HTTP <status>: <statusString> <subStatusCode>``: a sub status is
    one word that begins in lower case (``deviceError``).
    """
    found = _HTTP_STATUS.search(error)
    if found is None:
        return None
    status, words = int(found["status"]), (found["said"] or "").split()
    sub_status = words.pop() if words and words[-1][:1].islower() else None
    said = " ".join(words)
    lines = [
        f"<requestURL>{escape(path)}</requestURL>",
        f"<statusCode>{STATUS_CODES.get(said, 3)}</statusCode>",
    ]
    if said:
        lines.append(f"<statusString>{escape(said)}</statusString>")
    if sub_status:
        lines.append(f"<subStatusCode>{escape(sub_status)}</subStatusCode>")
    body = "\n".join(
        (
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<ResponseStatus version="2.0" xmlns="http://www.hikvision.com/ver20/XMLSchema">',
            *lines,
            "</ResponseStatus>",
            "",
        )
    )
    return status, body


def _written(status: int, body: str) -> dict[str, Any]:
    """Return a document as a profile writes it: its body cut into lines, their ending named."""
    eol = "\r\n" if "\r\n" in body else "\n"
    written: dict[str, Any] = {
        "status": status,
        "content_type": "application/json" if body.lstrip().startswith("{") else "application/xml",
    }
    if eol != "\n":
        written["eol"] = eol
    written["body"] = body.split(eol) if body else []
    return written


def _who(hik: Hikvision) -> dict[str, str]:
    """Return the model and firmware a report names."""
    return {"model": hik.model or "", "firmware": str(hik.firmware or "")}


def _plain(value: Any) -> dict[str, Any]:  # noqa: ANN401 - a dataclass of the models
    """Return a dataclass's fields that are set, as text or numbers."""
    fields = ((name, getattr(value, name)) for name in value.__dataclass_fields__)
    return {
        name: each if isinstance(each, int | float) else _text(each)
        for name, each in fields
        if each is not None
    }


def _text(value: object) -> str:
    """Return an enum's value, or anything else as text."""
    return str(value.value) if isinstance(value, Enum) else str(value)


def _gaps(values: list[int]) -> list[int]:
    """Return the differences between each value and the next."""
    return [after - before for before, after in itertools.pairwise(values)]


def _rate(times_us: list[int]) -> float | None:
    """Return the pictures a second, from their times in microseconds."""
    if not times_us or times_us[-1] <= times_us[0]:
        return None  # one picture, or times that do not move on
    return round((len(times_us) - 1) * 1_000_000 / (times_us[-1] - times_us[0]), 2)


def _sizes(data: list[bytes]) -> dict[str, int] | None:
    """Return the smallest, middle and largest size of packets, in bytes."""
    if not data:
        return None
    sizes = sorted(len(each) for each in data)
    return {"min": sizes[0], "median": sizes[len(sizes) // 2], "max": sizes[-1]}
