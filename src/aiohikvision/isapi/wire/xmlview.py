# Copyright (c) 2026 yannik2480, MIT License
"""Namespace-agnostic XML reading and in-place editing of raw device documents.

Devices mix namespaces between firmwares and even within one event stream, so all lookups
work on local element names. Writes never rebuild a document: the original text is kept
and only the targeted element texts are replaced, so unknown elements, ordering and
namespace declarations survive a read-modify-write cycle.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from xml.etree import ElementTree as ET

_defused_fromstring: Callable[[str], ET.Element] | None
try:  # a dependency of aiohikvision; the guarded parser stays as a fallback
    from defusedxml.ElementTree import fromstring as _defused_fromstring
except ImportError:  # pragma: no cover - depends on installation
    _defused_fromstring = None

MAX_DOCUMENT_BYTES = 4 * 1024 * 1024
"""The largest document :func:`parse` accepts, counted in characters: far above any device document."""
_TRUE = {"true", "1", "yes", "on", "enable", "enabled"}
_ROOT_TAG = re.compile(r"<[A-Za-z_][^<>]*>")
"""The start tag a document opens with, its declaration taken off."""
_ATTRIBUTE = re.compile(r"""(?P<name>\s[\w:.-]+)=(?P<value>"[^"]*"|'[^']*'|[^\s"'<>]+?(?=\s|/?>))""")
"""An attribute of a start tag: its value in double quotes, in single ones, or in none (up to a
space or the end of the tag)."""


class XmlError(ValueError):
    """Raised when a document cannot be parsed."""


def _local(tag: str) -> str:
    """The local name of a tag, without its ``{namespace}`` or its ``prefix:``."""
    return tag.rsplit("}", 1)[-1].split(":")[-1]


def _safe_fromstring(text: str) -> ET.Element:
    """Parse with defusedxml, or refuse document types when it is missing: no entity expansion attacks."""
    if len(text) > MAX_DOCUMENT_BYTES:
        raise XmlError("document too large")
    if _defused_fromstring is not None:
        return _defused_fromstring(text)
    if "<!DOCTYPE" in text or "<!ENTITY" in text:
        raise XmlError("document type declarations are not accepted")
    return ET.fromstring(text)  # noqa: S314 - DTDs rejected above


@dataclass(slots=True)
class XmlNode:
    """Read-only view on an element, addressed by local names."""

    element: ET.Element
    """The element of :mod:`xml.etree.ElementTree` it reads."""

    @property
    def name(self) -> str:
        """The local name of the element, without its namespace."""
        return _local(self.element.tag)

    @property
    def attrs(self) -> dict[str, str]:
        """The attributes of the element by local name (``opt``, ``min``, ``max``…)."""
        return {_local(k): v for k, v in self.element.attrib.items()}

    @property
    def value(self) -> str | None:
        """The text of the element, stripped; None when it has none."""
        text = self.element.text
        return text.strip() if text is not None else None

    def children(self, name: str | None = None) -> Iterator[XmlNode]:
        """Yield the child elements, only those of local ``name`` (case-insensitive) when given."""
        for child in self.element:
            if not isinstance(child.tag, str):
                continue
            if name is None or _local(child.tag).lower() == name.lower():
                yield XmlNode(child)

    def first(self, path: str) -> XmlNode | None:
        """Follow a slash separated path of local names (case-insensitive)."""
        current: XmlNode | None = self
        for part in path.split("/"):
            if current is None:
                return None
            current = next(current.children(part), None)
        return current

    def all(self, path: str) -> list[XmlNode]:
        """Return every node matching the path; the last segment may repeat."""
        *head, last = path.split("/")
        parents = [self]
        for part in head:
            parents = [c for p in parents for c in p.children(part)]
        return [c for p in parents for c in p.children(last)]

    def walk(self, name: str) -> Iterator[XmlNode]:
        """Yield all descendants with the given local name (any depth)."""
        wanted = name.lower()
        for element in self.element.iter():
            if (
                element is not self.element
                and isinstance(element.tag, str)
                and _local(element.tag).lower() == wanted
            ):
                yield XmlNode(element)

    def text(self, path: str, default: str | None = None) -> str | None:
        """Return the stripped text at a path (as :meth:`first`); ``default`` when missing or empty."""
        node = self.first(path)
        if node is None or node.value in (None, ""):
            return default
        return node.value

    def flag(self, path: str, default: bool | None = None) -> bool | None:
        """Return the text at a path as a boolean; ``default`` when missing.

        ``true``, ``1``, ``yes``, ``on``, ``enable`` and ``enabled`` are True, in any case: firmwares
        spell it differently. Any other text is False.
        """
        raw = self.text(path)
        if raw is None:
            return default
        return raw.lower() in _TRUE

    def numeric(self, path: str, default: int | None = None) -> int | None:
        """Return the text at a path as an integer (a decimal is truncated); ``default`` when missing or not a number."""
        raw = self.text(path)
        if raw is None:
            return default
        try:
            return int(float(raw))
        except ValueError:
            return default

    def options(self, path: str) -> list[str]:
        """Return the comma separated ``opt`` attribute of a capability element."""
        node = self.first(path) if path else self
        if node is None:
            return []
        raw = node.attrs.get("opt", "")
        return [part.strip() for part in raw.split(",") if part.strip()]


def parse(text: str | bytes) -> XmlNode:
    """Parse a device document. Accepts bytes in UTF-8 or with a declared encoding."""
    if isinstance(text, bytes):
        text = decode(text)
    text = text.strip().lstrip("﻿")
    if not text.startswith("<"):
        raise XmlError("not an XML document")
    text = _strip_declaration(text)
    try:
        return XmlNode(_safe_fromstring(text))
    except ET.ParseError as err:
        repaired = _quote_root_attributes(text)
        if repaired is None:
            raise XmlError(str(err)) from err
        try:
            return XmlNode(_safe_fromstring(repaired))
        except ET.ParseError:
            raise XmlError(str(err)) from err


def _quote_root_attributes(text: str) -> str | None:
    """Return the document with the root's unquoted attribute values quoted; None when it has none.

    An access terminal writes ``<DeviceInfo version="2.0" xmlns=http://www.isapi.org/ver20/XMLSchema>``
    (DS-K1T342MFWX V3.16.1, Hikvision-Addons #148), which no XML parser takes. Only the root's
    start tag is repaired, and the result is parsed as safely as any document.
    """
    root = _ROOT_TAG.match(text)
    if root is None:
        return None
    tag = _ATTRIBUTE.sub(_quoted, root.group())
    return None if tag == root.group() else tag + text[root.end() :]


def _quoted(attribute: re.Match[str]) -> str:
    """Return an attribute with its value in quotes, as it is when it already has them."""
    value = attribute.group("value")
    if value[0] in "\"'":
        return attribute.group()
    return f'{attribute.group("name")}="{value}"'


def decode(raw: bytes) -> str:
    """Decode a device body tolerantly (UTF-8 first, then GB18030 for odd error texts)."""
    for codec in ("utf-8", "gb18030"):
        try:
            return raw.decode(codec)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _strip_declaration(text: str) -> str:
    """The document without its ``<?xml ...?>`` declaration."""
    # ElementTree rejects str input that carries an encoding declaration.
    if text.startswith("<?xml"):
        end = text.find("?>")
        if end != -1:
            return text[end + 2 :].lstrip()
    return text


def escape(value: str) -> str:
    """Escape text for an element or an attribute value: ``&``, ``<``, ``>`` and ``"``."""
    return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


_TOKEN = re.compile(
    r"<!--.*?-->|<!\[CDATA\[.*?\]\]>|<\?.*?\?>|<!.*?>"
    r"|<(?P<close>/)?(?P<name>[A-Za-z_][\w.:-]*)(?P<rest>(?:[^>\"']|\"[^\"]*\"|'[^']*')*?)(?P<self>/)?>",
    re.DOTALL,
)


@dataclass(slots=True)
class _Span:
    """Where an element sits in the text of a :class:`RawDocument`, as character offsets."""

    path: tuple[str, ...]
    """The local names in lower case down to the element, the root's left out (as the paths of
    :class:`RawDocument`)."""
    open_start: int
    """Where its opening tag starts."""
    open_end: int
    """Where its opening tag ends: the start of its text."""
    close_start: int
    """Where its closing tag starts: the end of its text. ``open_end`` when it closes itself."""
    close_end: int
    """Where its closing tag ends."""
    self_closing: bool
    """It is written ``<name/>``, without a text or a closing tag."""


class RawDocument:
    """Edits element texts inside the original document text.

    Paths are slash separated local names relative to the root element, e.g.
    ``enabled`` or ``LineItemList/LineItem/enabled``.
    """

    def __init__(self, text: str) -> None:
        """Edit ``text``, which :attr:`text` holds with the edits applied."""
        self.text = text
        """The document as it stands, with the edits made so far."""

    def _spans(self) -> list[_Span]:
        """Every element, in document order, found by a tokenizer that keeps offsets.

        Unbalanced closing tags are tolerated: open elements left without one are dropped.
        """
        spans: list[_Span] = []
        stack: list[tuple[str, int, int]] = []
        for match in _TOKEN.finditer(self.text):
            name = match.group("name")
            if name is None:
                continue
            local = _local(name).lower()
            if match.group("close"):
                while stack:
                    top_name, open_start, open_end = stack.pop()
                    if top_name == local:
                        path = (*(n for n, _, _ in stack[1:]), local)
                        spans.append(_Span(path, open_start, open_end, match.start(), match.end(), False))
                        break
            elif match.group("self"):
                path = (*(n for n, _, _ in stack[1:]), local)
                if stack:
                    spans.append(_Span(path, match.start(), match.end(), match.end(), match.end(), True))
            else:
                stack.append((local, match.start(), match.end()))
        spans.sort(key=lambda s: s.open_start)
        return spans

    def _find(self, path: str, occurrence: int) -> _Span | None:
        """The ``occurrence``-th element (from 0) at a path; None when there are fewer."""
        wanted = tuple(part.lower() for part in path.split("/"))
        matches = [s for s in self._spans() if s.path == wanted]
        if occurrence >= len(matches):
            return None
        return matches[occurrence]

    def count(self, path: str) -> int:
        """Return how many elements the path matches (the elements of a list)."""
        wanted = tuple(part.lower() for part in path.split("/"))
        return sum(1 for s in self._spans() if s.path == wanted)

    def get(self, path: str, occurrence: int = 0) -> str | None:
        """Return the text of the ``occurrence``-th element at a path, stripped; None when missing.

        The text is as written in the document: entities are not decoded. An element that closes
        itself has the empty text.
        """
        span = self._find(path, occurrence)
        if span is None:
            return None
        if span.self_closing:
            return ""
        return self.text[span.open_end : span.close_start].strip()

    def set(self, path: str, value: str, occurrence: int = 0) -> bool:
        """Replace the text of one element. Returns False when the element is missing."""
        span = self._find(path, occurrence)
        if span is None:
            return False
        safe = escape(value)
        if span.self_closing:
            tag = self.text[span.open_start + 1 : span.open_end - 2].rstrip()
            name = tag.split()[0]
            replacement = f"<{tag}>{safe}</{name}>"
            self.text = self.text[: span.open_start] + replacement + self.text[span.open_end :]
        else:
            self.text = self.text[: span.open_end] + safe + self.text[span.close_start :]
        return True

    def has(self, path: str) -> bool:
        """Tell whether the document has an element at the path."""
        return self._find(path, 0) is not None

    def insert_after(self, path: str, name: str, value: str) -> bool:
        """Add ``<name>value</name>`` right after the element at ``path``, in its parent.

        For an element a device leaves out while another is off (a mode beside its ``enabled``).
        Returns False when the element at ``path`` is missing.
        """
        span = self._find(path, 0)
        if span is None:
            return False
        element = f"<{name}>{escape(value)}</{name}>"
        self.text = self.text[: span.close_end] + element + self.text[span.close_end :]
        return True
