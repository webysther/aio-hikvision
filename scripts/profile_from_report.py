"""Turn a stored device report into a profile of the fake device, once.

Run from the repository root::

    python scripts/profile_from_report.py data/reports/<model>_<firmware>.json [more reports]

A report (``python -m aiohikvision report``) attached to an issue is kept as it came in
``data/reports/``, named by :func:`name_of`. This writes its profile into
``tests/fakes/fixtures/reports/`` under the same name, in the format ``FakeIsapiDevice`` serves
(``_index.json``, the path of each document with its file and HTTP status, and one file per
document), with only what the fake serves:

- each answered document, byte for byte (its CRLF kept) but for the anonymizer's masks, which
  become the values the other profiles use (:class:`Unmasker`), with status 200;
- each document refused with an HTTP status, with that status: 403 and no body for one the account
  may not read, as the library reads it; for one that failed, the ``ResponseStatus`` its error names
  (``DeviceRejected (HTTP 500: Device Error deviceError)``: its ``statusString`` and
  ``subStatusCode``), so that the library classifies it as it did, a firmware's 200 that says a
  failure included; 503 and the busy device's ``serviceUnavailable`` for one that stayed busy. One
  that failed without an answer (a time-out) is left out, and said;
- an unsupported one is left out: the fake answers ``notSupport`` to any path it does not have.

It reads the reports of every version of the library since 0.2.11 (whose report holds
``library``, ``device``, ``domains``, ``coverage``, ``behaviours``, ``unknown``, ``failed`` and
``documents``): only ``device`` and ``documents`` are read, so no test has to convert a report.
What it cannot read (an outcome it does not know, an answer without a body, a failure with a 2xx
status that names no sub status) stops it, naming the document. A profile made again replaces the
one there: run it over every report when the format of the profiles changes.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final
from xml.sax.saxutils import escape

from aiohikvision.__main__ import file_safe

if TYPE_CHECKING:
    from collections.abc import Iterator

ROOT: Final = Path(__file__).resolve().parents[1]
PROFILES: Final = ROOT / "tests" / "fakes" / "fixtures" / "reports"
"""Where the profiles made from reports go: a folder each, named as its report."""

MASK: Final = "**REDACTED**"
"""What the anonymizer of the library writes in place of what identifies a household."""

_MASKED_ELEMENT: Final = re.compile(
    r"<(?P<tag>[A-Za-z_][\w.-]*)(?P<attrs>[^<>]*?)>" + re.escape(MASK) + r"</(?P=tag)>"
)
_MASKED_KEY: Final = re.compile(r'"(?P<key>[A-Za-z_][\w-]*)"(?P<colon>\s*:\s*)"' + re.escape(MASK) + '"')
_HTTP_STATUS: Final = re.compile(r"\bHTTP (?P<status>\d{3})(?::\s*(?P<said>.*?))?\)?\s*$")
"""The HTTP status of an error as the library details it, and what the device said with it."""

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
"""The value the profiles give a masked element (or JSON key), by its name in lower case, as the
other profiles write them; a MAC address takes the next of :data:`MAC_PREFIX`, the rest ``REDACTED``
(names, salts, secrets). The address is of the range the anonymizer never hands out."""

MAC_PREFIX: Final = "00:00:5e:00:53"
"""The MAC addresses of documentation (RFC 7042), numbered in the order met from ``:01``."""

REDACTED: Final = "REDACTED"
"""What the profiles write for a name or a secret."""

ANSWERED: Final = 200
"""The HTTP status of a document the device sent."""
FORBIDDEN: Final = 403
"""The HTTP status of a document the account may not read: with no body, the library reads it so."""
BUSY: Final = 503
"""The HTTP status of a device that stays busy (``Unavailable``)."""
OUTCOMES: Final = frozenset({"answered", "unsupported", "forbidden", "failed"})
"""The outcomes a report gives a document (``aiohikvision.report.Outcome``), in every version."""
STATUS_CODES: Final = {
    "Device Busy": 2,
    "Device Error": 3,
    "Invalid Operation": 4,
    "Invalid XML Format": 5,
    "Invalid XML Content": 6,
}
"""The ``statusCode`` of each ``statusString`` of a failure, as devices number them."""
DEVICE_ERROR: Final = 3
"""The ``statusCode`` of a failure whose ``statusString`` is not known: "Device Error"."""


def name_of(report: dict[str, Any]) -> str:
    """Return the name of a report and of its profile: ``<model>_<firmware>``.

    Each is written as ``python -m aiohikvision report`` writes the model in its file's name
    (``aiohikvision.__main__.file_safe``: what is not a letter, a digit, a dot or a dash becomes
    ``-``), so ``_`` parts them: ``DS-2CD2347G3-LIS2UY-SL_V5.11.1-build-260826``.
    """
    device = report["device"]
    return f"{file_safe(device.get('model'), 'device')}_{file_safe(device.get('firmware'), 'firmware')}"


@dataclass
class Unmasker:
    """Gives the anonymizer's masks the values of the profiles: the same ones in every document."""

    macs: int = 0
    """The MAC addresses handed out so far."""

    def text(self, body: str) -> str:
        """Return a document with its masked elements and keys valued, any other mask ``REDACTED``."""
        body = _MASKED_ELEMENT.sub(self._element, body)
        body = _MASKED_KEY.sub(self._key, body)
        return body.replace(MASK, REDACTED)

    def value(self, name: str) -> str:
        """Return the value of a masked element or key of this name."""
        lowered = name.lower()
        if lowered == "macaddress":
            self.macs += 1
            return f"{MAC_PREFIX}:{self.macs:02x}"
        return PLACEHOLDERS.get(lowered, REDACTED)

    def _element(self, match: re.Match[str]) -> str:
        tag = match["tag"]
        return f"<{tag}{match['attrs']}>{self.value(tag)}</{tag}>"

    def _key(self, match: re.Match[str]) -> str:
        key = match["key"]
        return f'"{key}"{match["colon"]}"{self.value(key)}"'


def file_of(path: str, body: str) -> str:
    """Return the file of a document in a profile: its path with ``_`` for ``/``, ``?``, ``=`` and ``&``."""
    stem = re.sub(r"[/?=&]+", "_", path.lstrip("/"))
    return f"{stem}.json" if body.lstrip().startswith("{") else f"{stem}.xml"


def response_status(path: str, status_string: str | None, sub_status: str | None) -> str:
    """Return the ``ResponseStatus`` of a failure, with what the device said of it."""
    lines = [
        f"<requestURL>{escape(path)}</requestURL>",
        f"<statusCode>{STATUS_CODES.get(status_string or '', DEVICE_ERROR)}</statusCode>",
    ]
    if status_string:
        lines.append(f"<statusString>{escape(status_string)}</statusString>")
    if sub_status:
        lines.append(f"<subStatusCode>{escape(sub_status)}</subStatusCode>")
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<ResponseStatus version="2.0" xmlns="http://www.hikvision.com/ver20/XMLSchema">\n'
        + "\n".join(lines)
        + "\n</ResponseStatus>\n"
    )


def failure(path: str, error: str) -> tuple[int, str] | None:
    """Return the HTTP status and body of a document that failed; None for one without an answer.

    The library details a refusal as ``HTTP <status>: <statusString> <subStatusCode>``: a sub status
    is one word that begins in lower case (``deviceError``, ``deviceBusy``).
    """
    found = _HTTP_STATUS.search(error)
    if found is None:
        if error.startswith("Unavailable"):
            return BUSY, response_status(path, "Device Busy", "serviceUnavailable")
        return None
    status, words = int(found["status"]), (found["said"] or "").split()
    sub_status = words.pop() if words and words[-1][:1].islower() else None
    if 200 <= status < 300 and sub_status is None:  # noqa: PLR2004  # the successes of HTTP
        # A 200 the library refused names the sub status that made it a failure: without it, the
        # fake would serve a success
        msg = f"{path}: failed with HTTP {status} but names no sub status: {error}"
        raise SystemExit(msg)
    return status, response_status(path, " ".join(words) or None, sub_status)


def served(document: dict[str, Any]) -> tuple[int, str] | None:
    """Return the HTTP status and body a document is served with; None for one the fake leaves out.

    An unsupported one is left out: the fake says notSupport of a path it does not have.
    """
    path, outcome = document["path"], document.get("outcome")
    if outcome not in OUTCOMES:
        msg = f"{path}: an outcome this script does not know: {outcome!r}"
        raise SystemExit(msg)
    if outcome == "answered":
        body = document.get("body")
        if not isinstance(body, str):
            msg = f"{path}: answered, but its body is {body!r}"
            raise SystemExit(msg)
        return ANSWERED, body
    if outcome == "forbidden":
        return FORBIDDEN, ""
    if outcome == "unsupported":
        return None
    return failure(path, document.get("error") or "")


@dataclass
class Profile:
    """The documents of a profile, by path: each with its file, its status and its body."""

    name: str
    """The name of the folder: the report's (:func:`name_of`)."""
    documents: dict[str, tuple[str, int, str]] = field(default_factory=dict)
    """Each document served, by path: its file, its HTTP status and its body."""
    left_out: list[str] = field(default_factory=list)
    """The documents that failed without an HTTP status, which the fake cannot serve."""

    def write(self, into: Path) -> Path:
        """Write the profile into a folder of its own, replacing one made before; return the folder."""
        folder = into / self.name
        if folder.exists():
            shutil.rmtree(folder)
        folder.mkdir(parents=True)
        index = {path: {"file": file, "status": status} for path, (file, status, _) in self.documents.items()}
        for file, _, body in self.documents.values():
            (folder / file).write_bytes(body.encode("utf-8"))
        (folder / "_index.json").write_text(json.dumps(index, indent=1, sort_keys=True) + "\n")
        return folder


def profile_of(report: dict[str, Any]) -> Profile:
    """Return the profile of a report: what the fake serves of each document."""
    profile = Profile(name_of(report))
    unmasker = Unmasker()
    for document in report["documents"]:
        path, found = document["path"], served(document)
        if found is None:
            if document["outcome"] == "failed":
                profile.left_out.append(f"{path}: {document.get('error')}")
            continue
        status, body = found
        if status == ANSWERED and document["outcome"] == "answered":
            body = unmasker.text(body)
        profile.documents[path] = (file_of(path, body), status, body)
    return profile


def reports(paths: list[Path]) -> Iterator[tuple[Path, dict[str, Any]]]:
    """Yield each report file with what it holds."""
    for path in paths:
        yield path, json.loads(path.read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    """Write the profile of each report given; say what each left out."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("reports", nargs="+", type=Path, help="report files, in data/reports")
    parser.add_argument("--into", type=Path, default=PROFILES, help="the folder of the profiles")
    args = parser.parse_args(argv)
    for path, report in reports(args.reports):
        profile = profile_of(report)
        folder = profile.write(args.into)
        print(f"{path.name}: {len(profile.documents)} documents in {folder}")  # noqa: T201
        for left_out in profile.left_out:
            print(f"  left out, failed without an HTTP status: {left_out}")  # noqa: T201
    return 0


if __name__ == "__main__":
    sys.exit(main())
