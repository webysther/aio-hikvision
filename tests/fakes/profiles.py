r"""The profiles the fake ISAPI device serves: the answers of a real device, one JSON file each.

A profile is ``fixtures/<name>.json`` (those made from device reports in ``fixtures/reports/``),
written so that a review reads it and a diff shows what changed::

    {
     "uid": "<sha256>",
     "model": "DS-2CD2347G3-LIS2UY/SL",
     "firmware": "V5.11.1 build 260826",
     "library": "0.2.11",
     "documents": {
      "/ISAPI/System/deviceInfo": {
       "status": 200,
       "content_type": "application/xml",
       "eol": "\r\n",
       "body": ["<?xml version=\"1.0\" encoding=\"UTF-8\"?>", "<DeviceInfo ...>", "..."]
      }
     }
    }

- ``uid``: the profile's own identifier, a sha256 in hex. A profile made from a device report has the
  sha256 of that report as it is stored, outside the repository, with the issue it came in; the
  others, captured here, the sha256 of their documents when they became a profile
  (:func:`uid_of`). It never changes once given.
- ``model`` and ``firmware``: who the device is, as the library writes its identity.
- ``library``: the version of the library that made the report, for a profile made from one.
- ``documents``: each answer by the path asked, query included, in the order of the paths: its HTTP
  status, its content type, and its body, as the device wrote it, line by line. The lines are parted
  by ``eol`` (``\n`` unless said); a body that ends with one has an empty last line. A key that starts
  with a method (``POST /ISAPI/...``) is the answer to that request, which the fake device leaves to
  the tests' responders; the others answer a GET.

The bodies are kept byte for byte: they guard the formats, so a profile is never edited by hand.
"""

from __future__ import annotations

import functools
import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

if TYPE_CHECKING:
    from collections.abc import Mapping

FIXTURES: Final = Path(__file__).parent / "fixtures"
"""The profiles: those captured here at the top, those made from the device reports in ``reports/``."""
REPORT_PROFILES: Final = FIXTURES / "reports"
"""The profiles made once from device reports, which are stored outside the repository with the issues
they came in: a file each, named by its model and the first 8 hex digits of its uid
(``DS-7608NI-I2-8P_57774f11``). The name never changes once given: a more complete report of the same
model and firmware, which may come later, takes no name from another, and the name itself leads to the
report, whose sha256 the uid is."""
SUFFIX: Final = ".json"
"""The suffix of a profile's file."""
LINE_FEED: Final = "\n"
"""How a body's lines end, unless its profile says otherwise (``eol``)."""
XML: Final = "application/xml"
JSON: Final = "application/json"


def content_type_of(body: str) -> str:
    """Return the content type of an answer: JSON when it is an object, else XML, as devices answer."""
    return JSON if body.lstrip().startswith("{") else XML


@dataclass(frozen=True)
class Document:
    """An answer of a profile: its HTTP status, its content type and its body."""

    status: int
    content_type: str
    text: str

    @classmethod
    def of(cls, status: int, text: str) -> Document:
        """Return the answer of a body, its content type read from it."""
        return cls(status, content_type_of(text), text)

    @classmethod
    def from_json(cls, data: Mapping[str, Any]) -> Document:
        """Return an answer as a profile writes it: its body's lines joined by its line ending."""
        return cls(data["status"], data["content_type"], data.get("eol", LINE_FEED).join(data["body"]))

    def as_json(self) -> dict[str, Any]:
        """Return the answer as a profile writes it: its body cut into lines, the line ending named."""
        eol = "\r\n" if "\r\n" in self.text else LINE_FEED
        written: dict[str, Any] = {"status": self.status, "content_type": self.content_type}
        if eol != LINE_FEED:
            written["eol"] = eol
        written["body"] = self.text.split(eol) if self.text else []
        return written


@dataclass(frozen=True)
class Profile:
    """A device's answers, and who it is."""

    uid: str
    model: str
    firmware: str
    documents: dict[str, Document] = field(default_factory=dict)
    library: str | None = None

    @functools.cached_property
    def served(self) -> dict[str, tuple[int, str]]:
        """Return the status and body of each GET the device answers, by path."""
        return {path: (doc.status, doc.text) for path, doc in self.documents.items() if path.startswith("/")}

    @functools.cached_property
    def content_types(self) -> dict[str, str]:
        """Return the content type of each answer, by path."""
        return {path: doc.content_type for path, doc in self.documents.items()}

    def dumps(self) -> str:
        """Return the profile as its file holds it."""
        written: dict[str, Any] = {"uid": self.uid, "model": self.model, "firmware": self.firmware}
        if self.library is not None:
            written["library"] = self.library
        written["documents"] = {path: self.documents[path].as_json() for path in sorted(self.documents)}
        return json.dumps(written, indent=1, ensure_ascii=False) + "\n"

    def write(self, file: Path) -> Path:
        """Write the profile into its file; return the file."""
        file.write_text(self.dumps(), encoding="utf-8")
        return file


def uid_of(documents: Mapping[str, Document]) -> str:
    """Return the uid of a profile captured here: the sha256 of its documents, in the order of their paths."""
    canonical = json.dumps(
        {path: documents[path].as_json() for path in sorted(documents)}, ensure_ascii=False, sort_keys=True
    )
    return hashlib.sha256(canonical.encode()).hexdigest()


def file_of(profile: str | Path) -> Path:
    """Return the file of a profile: by its name under fixtures (``nvr``, ``reports/<name>``), or a path."""
    file = FIXTURES / profile
    return file if file.name.endswith(SUFFIX) else file.with_name(file.name + SUFFIX)


def read(file: Path) -> Profile:
    """Return the profile a file holds."""
    data = json.loads(file.read_text(encoding="utf-8"))
    return Profile(
        data["uid"],
        data["model"],
        data["firmware"],
        {path: Document.from_json(document) for path, document in data["documents"].items()},
        data.get("library"),
    )


@functools.cache
def _stored(file: Path) -> Profile:
    return read(file)


def load(profile: str | Path) -> Profile:
    """Return a profile, read once when it is one of ``fixtures`` (a test may write its own, elsewhere)."""
    file = file_of(profile)
    return _stored(file) if file.is_relative_to(FIXTURES) else read(file)


def profile_document(profile: str, path: str) -> str:
    """Return the body of a profile's answer to a path (or to a request: ``POST <path>``)."""
    return load(profile).documents[path].text


def report_profiles() -> list[str]:
    """Return the profiles made from device reports, as ``FakeIsapiDevice`` takes them: ``reports/<name>``."""
    return sorted(f"{REPORT_PROFILES.name}/{file.stem}" for file in REPORT_PROFILES.glob(f"*{SUFFIX}"))


def captured_profiles() -> list[str]:
    """Return the profiles captured here, apart from those of the reports: ``nvr``, ``door_station``..."""
    return sorted(file.stem for file in FIXTURES.glob(f"*{SUFFIX}"))
