"""hikvision_next's device dumps, read from a clone of it and served by the fake device.

hikvision_next publishes its fixtures without a license: they are never copied into this
repository, and nothing of them is written here. They are read where a clone of it is
(``$PARITY_SOURCES/hikvision_next``, ``/code`` by default).

A device dump holds, for each path hikvision_next asked, the answer (as a dictionary of
xmltodict), the HTTP status it got, or the error it raised; it is written back as XML here and
served by the fake device.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Final
from xml.sax.saxutils import escape, quoteattr

from aiohikvision.isapi.wire.xmlview import XmlNode, parse

SOURCES: Final = Path(os.environ.get("PARITY_SOURCES", "/code")) / "hikvision_next" / "tests" / "fixtures"
"""The fixtures of hikvision_next, in its clone."""
DUMPS: Final = sorted((SOURCES / "devices").glob("*.json"))
"""Its device dumps; none without a clone."""
REFUSAL: Final = (
    "<ResponseStatus><statusCode>4</statusCode><subStatusCode>notSupport</subStatusCode></ResponseStatus>"
)
"""What the fake device answers for a path the dump has no answer for."""
FORBIDDEN: Final = 403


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
        """Write the dump as a profile of the fake device; return the profile's folder.

        Its list of streams is made of the streams themselves (:meth:`_stream_list`).
        """
        index = {}
        for number, (path, answer) in enumerate(self.answers.items()):
            name = f"{number}.xml"
            if "response" in answer:
                ((root, body),) = answer["response"].items()
                (folder / name).write_text(_xml(root, body))
                status = 200
            else:
                (folder / name).write_text(REFUSAL)
                status = answer.get("status_code", FORBIDDEN)
            index[f"/ISAPI/{path}"] = {"file": name, "status": status}
        if (streams := self._stream_list()) is not None:
            (folder / "streams.xml").write_text(streams)
            index["/ISAPI/Streaming/channels"] = {"file": "streams.xml", "status": 200}
        (folder / "_index.json").write_text(json.dumps(index))
        return str(folder)
