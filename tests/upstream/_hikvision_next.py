"""hikvision_next's device dumps, read from a clone of it and served by the fake device.

hikvision_next publishes its fixtures without a license: they are never copied into this
repository, and nothing of them is written here. They are read from its clone at the commit of
``tests/clones.py``, which ``scripts/clone_projects.py`` puts in ``PARITY_SOURCES`` (by default a
folder of the user's cache): a module that reads them calls :func:`require_clone` first, and each
of its tests :func:`require_commit`.

A device dump holds, for each path hikvision_next asked, the answer (as a dictionary of
xmltodict), the HTTP status it got, or the error it raised; it is written back as XML here and
served by the fake device.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any, Final
from xml.sax.saxutils import escape, quoteattr

from aiohikvision.isapi.wire.xmlview import XmlNode, parse
from tests.clones import CLONES, cloned, pinned
from tests.fakes.profiles import Document, Profile, uid_of

if TYPE_CHECKING:
    from pathlib import Path

CLONE: Final = CLONES["hikvision_next"]
"""hikvision_next's clone, at the commit FEATURES.md read."""
SOURCES: Final = CLONE.path / "tests" / "fixtures"
"""The fixtures of hikvision_next, in its clone."""
DUMPS: Final = sorted((SOURCES / "devices").glob("*.json"))
"""Its device dumps; none without a clone."""
REFUSAL: Final = (
    "<ResponseStatus><statusCode>4</statusCode><subStatusCode>notSupport</subStatusCode></ResponseStatus>"
)
"""What the fake device answers for a path the dump has no answer for."""
FORBIDDEN: Final = 403
OK: Final = 200


def require_clone() -> None:
    """Skip the module that calls it, as it is imported, without the clone."""
    cloned(CLONE.folder)


def require_commit() -> None:
    """Fail the test that calls it with a clone at another commit.

    In a test, not at import: a failure there would stop the whole run, not this module alone.
    """
    pinned(CLONE.folder)


def _xml(tag: str, value: Any) -> str:  # noqa: ANN401  # a node of xmltodict: text, dictionary or list
    """Write a node of xmltodict back as XML: ``@`` keys are attributes, ``#text`` the text."""
    if isinstance(value, list):
        return "".join(_xml(tag, item) for item in value)
    if value is None:
        return f"<{tag}/>"
    if isinstance(value, dict):
        attributes = "".join(
            f" {key[1:]}={quoteattr(str(item))}" for key, item in value.items() if key[0] == "@"
        )
        children = "".join(_xml(key, item) for key, item in value.items() if key[0] not in "@#")
        return f"<{tag}{attributes}>{escape(str(value.get('#text') or ''))}{children}</{tag}>"
    return f"<{tag}>{escape(str(value))}</{tag}>"


def listed(value: Any) -> list[Any]:  # noqa: ANN401  # xmltodict gives one entry alone, not in a list
    """Return the entries of a node that xmltodict writes alone when there is one, none when absent."""
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def text(value: Any) -> str | None:  # noqa: ANN401  # a node of xmltodict: text, or a dictionary
    """Return the text of a node of xmltodict, which writes one with attributes as a dictionary."""
    return value.get("#text") if isinstance(value, dict) else value


class Dump:
    """A device dump of hikvision_next: each path's answer, as data and as XML."""

    def __init__(self, path: Path) -> None:
        """Read the dump."""
        self.name = path.stem
        self.answers: dict[str, dict[str, Any]] = json.loads(path.read_text())["data"]["ISAPI"]

    def data(self, path: str) -> dict[str, Any] | None:
        """Return the root element of a path's answer, as data; None when it has no answer."""
        response = self.answers.get(path, {}).get("response")
        return None if response is None else next(iter(response.values()))

    def xml(self, path: str) -> XmlNode | None:
        """Return a path's answer as the device wrote it, parsed; None when it has no answer."""
        response = self.answers.get(path, {}).get("response")
        if response is None:
            return None
        ((root, body),) = response.items()
        return parse(_xml(root, body))

    def document(self, path: str, **changes: str) -> str | None:
        """Return a path's answer as XML, as the fake device serves it; None when it has no answer.

        ``changes`` give children of its root another text (``enabled="false"``), their attributes
        kept: the document a client writes back to change only them.
        """
        response = self.answers.get(path, {}).get("response")
        if response is None:
            return None
        ((root, body),) = response.items()
        changed = dict(body)
        for name, value in changes.items():
            node = changed[name]
            changed[name] = {**node, "#text": value} if isinstance(node, dict) else value
        return _xml(root, changed)

    def _stream_list(self) -> str | None:
        """Return the list of the streams the dump holds one by one; None when it holds none.

        Recorders' dumps have no list (hikvision_next never asks them for it), and those of the
        older cameras one that differs from their streams, the same for all of them.
        """
        each = [
            _xml("StreamingChannel", next(iter(answer["response"].values())))
            for path, answer in self.answers.items()
            if path.startswith("Streaming/channels/") and "response" in answer
        ]
        return f"<StreamingChannelList>{''.join(each)}</StreamingChannelList>" if each else None

    def profile(self, folder: Path) -> str:
        """Write the dump as a profile of the fake device into a folder; return the profile's file.

        Its list of streams is made of the streams themselves (:meth:`_stream_list`).
        """
        documents = {}
        for path, answer in self.answers.items():
            if "response" in answer:
                ((root, body),) = answer["response"].items()
                documents[f"/ISAPI/{path}"] = Document.of(OK, _xml(root, body))
            else:
                documents[f"/ISAPI/{path}"] = Document.of(answer.get("status_code", FORBIDDEN), REFUSAL)
        if (streams := self._stream_list()) is not None:
            documents["/ISAPI/Streaming/channels"] = Document.of(OK, streams)
        info = self.data("System/deviceInfo") or {}
        firmware = f"{info.get('firmwareVersion', '')} {info.get('firmwareReleasedDate', '')}".strip()
        profile = Profile(uid_of(documents), str(info.get("model", self.name)), firmware, documents)
        return str(profile.write(folder / f"{self.name}.json"))
