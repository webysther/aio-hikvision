"""Entities of any ISAPI resource, read from its document and its capabilities: no code of its own.

Most configuration resources come in a pair: ``R`` holds the values, ``R/capabilities`` the same tree
with what each element takes (``<enable opt="true,false">``, ``<sectionID min="0" max="15">``; in
JSON ``{"@opt": [...]}``, ``{"@min": 0, "@max": 15}``). Each source of
:mod:`aiohikvision.services.settings` reads such a pair by hand; this module reads any, and says what
each element of the document would be:

- ``opt`` with true and false: a switch (a device may write ``ture``);
- ``opt`` with other values: a choice, or a fixed value when it offers one only;
- ``min`` and ``max``: a number, or a text whose length they bound when its value is no number (an empty
  value is taken for a number);
- nothing: what the value reads as, shown only (on or off, a number, a text).

A status document (``.../status``, ``WorkStatus``) has no capabilities: each of its elements is
shown only. An element repeated is told apart by its ``id`` (``IOInputPort[id=3]/IOUseType``), else
by its place. What a setting of the library already covers is left out (:func:`covered`): this
reader looks for what the library does not show yet, and the curated setting always wins.

:func:`write` changes one element, an experiment for what the library does not cover yet: the
document is read, only that element changed in its text, the whole document sent back (as the
library's own settings do), and read again to check it held. It refuses what could cut the access
to the device or its calls (:func:`writable`), and what no PUT is documented for.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field, replace
from enum import StrEnum
from typing import TYPE_CHECKING, Any, Final

from aiohikvision.isapi.wire.xmlview import RawDocument, XmlError, XmlNode, parse
from aiohikvision.probe import is_capabilities, known_by
from aiohikvision.services.settings import DOOR_STATION_SOURCES, PICTURE_SOURCES, SOURCES
from aiohikvision.services.write import VerifyMismatch, reads_back_as
from aiohikvision.uncovered import find

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Mapping

    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.services.settings import Source

TRUE_WORDS: Final = frozenset({"true", "ture"})
"""What a device writes for true among the options of a switch: ``ture`` is a DS-KD8003's BLC."""
FALSE_WORDS: Final = frozenset({"false"})
LEFT_OUT: Final = frozenset({"id", "maxsize", "size"})
"""Elements that are no entity: an element's own id (it names the element), and a list's size."""
_INDEX: Final = re.compile(r"\[[^\]]*\]")
_ID: Final = re.compile(r"^(?P<name>[^\[]+)\[(?:id=(?P<id>[^\]]*)|(?P<place>\d+))\]$")
WRITE_REFUSED: Final = (
    "adminaccess",
    "/network/",
    "/security/",
    "user",
    "password",
    "certificate",
    "upgrade",
    "firmware",
    "ezviz",
    "/sip",
    "devicecommunication",
    "relateddeviceaddress",
    "intercomprotocoltype",
    "workmode",
)
"""Words (in lower case) of the resources never written here: their ports, accounts, network and
certificates can cut the access to the device; its SIP, its registration and its protocol, its
calls (``StandardSIP`` in place of ``Private`` ends a door station's calls to its indoor
stations); its work mode, what it is."""
LIBRARY_WRITERS: Final = "aiohikvision.services.settings."
"""The modules whose resources the library itself writes: a PUT of them is known to work."""
CONSECUTIVE_FEWEST: Final = 3
"""The fewest whole-number options read as a level: two (``0,1``) are as much a choice."""


class Kind(StrEnum):
    """What an element of a document would be, as Home Assistant and ESPHome name their entities."""

    SWITCH = "switch"
    SELECT = "select"
    NUMBER = "number"
    TEXT = "text"
    BINARY_SENSOR = "binary_sensor"
    SENSOR = "sensor"
    TEXT_SENSOR = "text_sensor"

    @property
    def changes(self) -> bool:
        """Whether it is one a person changes (a switch, a choice, a number, a text)."""
        return self in {Kind.SWITCH, Kind.SELECT, Kind.NUMBER, Kind.TEXT}


@dataclass(frozen=True, slots=True)
class Element:
    """One element of a resource, as an entity: its value now, and what it takes."""

    resource: str
    """The path of the resource it is read from (``/ISAPI/AccessControl/M1CardEncryptCfg``)."""
    path: str
    """Its path in the document, from the root (``M1CardEncryptCfg/sectionID``), a repeated element
    told apart by its id (``IOInputPort[id=3]``) or its place (``[2]``)."""
    value: str
    """Its value now, as the device writes it."""
    kind: Kind
    """What it would be."""
    options: tuple[str, ...] = ()
    """The values of a choice, as the device writes them."""
    minimum: int | None = None
    """The lowest number, or the shortest text."""
    maximum: int | None = None
    """The highest number, or the longest text."""
    default: str | None = None
    """The value the device says is its default (``def``), if it says one."""
    said: dict[str, str] = field(default_factory=dict)
    """What its capabilities say of it, as written: for a reader that wants more than the above."""

    @property
    def key(self) -> str:
        """Its stable key: the resource, then the element (``AccessControl/M1CardEncryptCfg#sectionID``)."""
        return f"{self.resource.removeprefix('/ISAPI/')}#{self.path.partition('/')[2] or self.path}"

    def describe(self) -> str:
        """Say what it takes, in a few words: ``number 0-15``, ``select: a, b``, ``switch``."""
        if self.options and self.kind is Kind.SELECT:
            return f"select: {', '.join(self.options)}"
        if self.kind in {Kind.NUMBER, Kind.TEXT} and (self.minimum is not None or self.maximum is not None):
            low, high = self.minimum, self.maximum
            span = (
                f"{low}-{high}"
                if low is not None and high is not None
                else f"from {low}"
                if high is None
                else f"up to {high}"
            )
            return f"number {span}" if self.kind is Kind.NUMBER else f"text, {span} characters"
        return self.kind.value


def resource_of(capabilities: str) -> str | None:
    """Return the resource a capabilities path describes (its query kept); None for another path."""
    path, mark, query = capabilities.partition("?")
    if not is_capabilities(path):
        return None
    resource = path.rstrip("/").rpartition("/")[0]
    return f"{resource}{mark}{query}"


def is_status(path: str) -> bool:
    """Return whether a path is a status document: its last segment says so (``status``, ``WorkStatus``)."""
    last = path.partition("?")[0].rstrip("/").rpartition("/")[2].lower()
    return "status" in last and not is_capabilities(path)


def elements(resource: str, document: str, capabilities: str | None = None) -> tuple[Element, ...]:
    """Return each element of a document that holds a value, as the entity it would be.

    ``capabilities`` is the document of ``resource/capabilities``; without it every element is shown
    only. A document neither XML nor JSON has no element.
    """
    values = _flat(document)
    said = _flat(capabilities) if capabilities else {}
    lookups = [_named(said, naming) for naming in NAMINGS]
    found: list[Element] = []
    for path, (value, _) in values.items():
        if value is None or path.rpartition("/")[2].lower().partition("[")[0] in LEFT_OUT:
            continue
        example, attributes = next(
            (
                written
                for naming, lookup in zip(NAMINGS, lookups, strict=True)
                if (written := lookup.get(naming(path)))
            ),
            (None, {}),
        )
        element = _element(resource, path, value, attributes, example)
        if element.kind.changes and is_status(resource):  # a state the device reports, never set
            element = replace(element, kind=_shown(value))
        found.append(element)
    return tuple(found)


def _element(
    resource: str, path: str, value: str, attributes: Mapping[str, str], example: str | None
) -> Element:
    """Return what an element would be, from its value and what its capabilities say of it."""
    options = _options(attributes, example)
    minimum, maximum = _integer(attributes.get("min")), _integer(attributes.get("max"))
    default = attributes.get("def")
    if options:
        lowered = {option.lower() for option in options}
        if lowered & TRUE_WORDS and lowered & FALSE_WORDS and lowered <= TRUE_WORDS | FALSE_WORDS:
            return Element(
                resource, path, value, Kind.SWITCH, options, default=default, said=dict(attributes)
            )
        if (span := _consecutive(options)) is not None:  # 0, 1, ... 7: a level, as a number
            return Element(resource, path, value, Kind.NUMBER, (), *span, default, dict(attributes))
        if len(options) > 1:
            return Element(
                resource, path, value, Kind.SELECT, options, default=default, said=dict(attributes)
            )
    elif minimum is not None or maximum is not None:
        # An empty value says nothing: a number, as the library reads a call button's empty number
        kind = Kind.NUMBER if _integer(value) is not None or not value else Kind.TEXT
        return Element(resource, path, value, kind, (), minimum, maximum, default, dict(attributes))
    return Element(resource, path, value, _shown(value), options, default=default, said=dict(attributes))


def _consecutive(options: tuple[str, ...]) -> tuple[int, int] | None:
    """Return the lowest and highest of options that are every whole number between them; else None.

    Three at least: ``0,1`` is as much a choice as a level.
    """
    numbers = [number for option in options if (number := _integer(option)) is not None]
    if len(numbers) < len(options) or len(numbers) < CONSECUTIVE_FEWEST:
        return None
    return (
        (min(numbers), max(numbers))
        if sorted(numbers) == list(range(min(numbers), max(numbers) + 1))
        else None
    )


def _named(
    said: dict[str, tuple[str | None, dict[str, str]]], naming: Callable[[str], str]
) -> dict[str, tuple[str | None, dict[str, str]]]:
    """Return the elements of capabilities by a naming of their paths, the first of a name kept."""
    named: dict[str, tuple[str | None, dict[str, str]]] = {}
    for path, written in said.items():
        if written[0] is not None or written[1]:  # an element, not a section
            named.setdefault(naming(path), written)
    return named


def _options(attributes: Mapping[str, str], example: str | None) -> tuple[str, ...]:
    """Return the options an element offers: its ``opt``, or a JSON capability's ``"true,false"``."""
    written = attributes.get("opt")
    if written is None and example is not None and "," in example and not attributes:
        written = example  # a JSON capability writes its options as its value
    return tuple(part.strip() for part in (written or "").split(",") if part.strip())


def _shown(value: str) -> Kind:
    """Return what an element only shown is, by its value: on or off, a number, or a text."""
    if value.lower() in TRUE_WORDS | FALSE_WORDS:
        return Kind.BINARY_SENSOR
    try:
        float(value)
    except ValueError:
        return Kind.TEXT_SENSOR
    return Kind.SENSOR


def _integer(written: str | None) -> int | None:
    """Return a whole number written so; None for anything else."""
    try:
        return int(str(written).strip())
    except ValueError:
        return None


def _without_root(path: str) -> str:
    """Return a template without its root: capabilities may name the root otherwise (``AudioInCap``)."""
    return _template(path).partition("/")[2]


def _tail(path: str) -> str:
    """Return the last two elements of a template: a list's capabilities may describe an element apart."""
    return "/".join(_template(path).split("/")[-2:])


def _template(path: str) -> str:
    """Return a path without the ids and places of its repeated elements: how its capabilities name it."""
    return _INDEX.sub("", path)


def _flat(document: str) -> dict[str, tuple[str | None, dict[str, str]]]:
    """Return each element of a document by its path: its value (None for a section) and attributes.

    In JSON, an object whose keys all start with ``@`` is an element and they are its attributes; a
    list's items are told apart as XML's repeated elements are.
    """
    text = document.strip()
    try:
        if text.startswith(("{", "[")):
            return dict(_json_items(json.loads(text), ""))
        root = parse(text)
    except (XmlError, ValueError):
        return {}
    return dict(_xml_items(root, root.name))


def _xml_items(node: XmlNode, path: str) -> Iterator[tuple[str, tuple[str | None, dict[str, str]]]]:
    """Yield an element and those under it; a section has no value."""
    children = list(node.children())
    attributes = {name: value for name, value in node.attrs.items() if name not in {"version", "xmlns"}}
    yield path, (None if children else (node.value or ""), attributes)
    for child, name in _told_apart([(child, child.name, child.text("id")) for child in children]):
        yield from _xml_items(child, f"{path}/{name}")


def _json_items(value: Any, path: str) -> Iterator[tuple[str, tuple[str | None, dict[str, str]]]]:  # noqa: ANN401 - any JSON
    """Yield a JSON value and those under it."""
    if isinstance(value, dict):
        if value and all(key.startswith("@") for key in value):
            yield path, (None, {key[1:]: _json_text(item) for key, item in value.items()})
            return
        if path:
            yield path, (None, {})
        for key, item in value.items():
            yield from _json_items(item, f"{path}/{key}" if path else key)
    elif isinstance(value, list) and value and all(isinstance(item, dict) for item in value):
        named = [
            (item, path.rpartition("/")[2], _json_text(item.get("id")) if "id" in item else None)
            for item in value
        ]
        for item, name in _told_apart(named, listed=True):
            yield from _json_items(item, f"{path.rpartition('/')[0]}/{name}".lstrip("/"))
    else:
        yield path, (_json_text(value), {})


def _json_text(value: Any) -> str:  # noqa: ANN401 - any JSON value
    """Return a JSON value as a device would write it in XML: ``true``, ``3``, ``a,b``."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, list):
        return ",".join(_json_text(item) for item in value)
    return "" if value is None else str(value)


def _told_apart(
    children: list[tuple[Any, str, str | None]], *, listed: bool = False
) -> list[tuple[Any, str]]:
    """Return each child with its name, a repeated one told apart by its id, else by its place.

    The items of a JSON list (``listed``) are told apart even alone: a second may come, and the key of
    the first must not change.
    """
    count: dict[str, int] = {}
    for _, name, _ in children:
        count[name] = count.get(name, 0) + 1
    place: dict[str, int] = {}
    named: list[tuple[Any, str]] = []
    for child, name, ident in children:
        place[name] = place.get(name, 0) + 1
        if count[name] == 1 and not listed:
            named.append((child, name))
        else:
            named.append((child, f"{name}[id={ident}]" if ident else f"{name}[{place[name]}]"))
    return named


NAMINGS: Final[tuple[Callable[[str], str], ...]] = (
    lambda path: path,
    lambda path: _template(path),
    _without_root,
    _tail,
)
"""How an element of a document is looked for among its capabilities, the closest first: the same
path, without its ids, without its root, by its last two elements."""


def covered(element: Element) -> str | None:
    """Return the key of the library's setting that already shows an element; None when none does.

    A setting covers an element when its source is a module that reads the element's resource and
    one of its fields ends the element's path (``IrcutFilter/IrcutFilterType``).
    """
    modules = set(known_by(element.resource))
    path = _template(element.path).lower()
    for source in _sources():
        if source.read_capabilities.__module__ not in modules:
            continue
        for spec in source.settings:
            for written in spec.fields:
                tail = f"{spec.section}/{written}" if spec.section else written
                if path.endswith(f"/{tail.lower()}"):
                    return spec.key
    return None


def place(element: Element) -> str:
    """Return the ids that tell an element apart from its likes: its resource's, then its lists' (``1 2``)."""
    ids = [segment for segment in element.resource.partition("?")[0].split("/") if segment.isdigit()]
    matches = (_ID.match(part) for part in element.path.split("/"))
    ids.extend(match["id"] or match["place"] for match in matches if match is not None)
    return " ".join(ids)


def _sources() -> tuple[Source, ...]:
    """Return every source of settings of the library, once."""
    every = {
        id(source): source
        for group in (SOURCES, DOOR_STATION_SOURCES, PICTURE_SOURCES)
        for source in group.values()
    }
    return tuple(every.values())


def writable(element: Element) -> str | None:
    """Return why an element may not be changed here; None when it may.

    It must be one a person changes. One a setting of the library shows may; another must be of no
    resource of :data:`WRITE_REFUSED`, nor of one the guides say a write of can lose the device or
    its data, and a PUT of its resource must be documented, or written by the library's own settings.
    """
    lowered = element.resource.lower()
    if not element.kind.changes:
        return "it is shown only"
    if covered(element) is not None:
        return None  # the library's settings write this very element
    if any(word in lowered for word in WRITE_REFUSED):
        return "a change of it can cut the access to the device, or its calls"
    documented = find("PUT", element.resource)
    if documented is not None and documented.risky:
        return "a change of it can lose the device or its data"
    if documented is None and not any(
        module.startswith(LIBRARY_WRITERS) for module in known_by(element.resource)
    ):
        return "no PUT of its resource is documented"
    return None


def written(element: Element, value: str) -> str:
    """Return a value as the device writes it for an element; ``ValueError`` for one it does not take.

    A switch takes ``on`` or ``off`` (``true``, ``false``) and is written with the device's own word.
    """
    lowered = value.strip().lower()
    if element.kind is Kind.SWITCH:
        words = (
            TRUE_WORDS
            if lowered in {"on", *TRUE_WORDS}
            else FALSE_WORDS
            if lowered in {"off", *FALSE_WORDS}
            else None
        )
        spelled = next((option for option in element.options if words and option.lower() in words), None)
        if spelled is None:
            message = f"{element.path} is on or off, not {value!r}"
            raise ValueError(message)
        return spelled
    if element.kind is Kind.SELECT:
        if value not in element.options:
            message = f"{element.path} takes {', '.join(element.options)}, not {value!r}"
            raise ValueError(message)
        return value
    if element.kind is Kind.NUMBER:
        number = _integer(value)
        if number is None or not _within(number, element):
            message = f"{element.path} takes a whole number, {element.describe()}, not {value!r}"
            raise ValueError(message)
        return str(number)
    if element.kind is Kind.TEXT and _within(len(value), element):
        return value
    message = f"{element.path} does not take {value!r}: {element.describe()}"
    raise ValueError(message)


def _within(number: int, element: Element) -> bool:
    """Return whether a number is in an element's range, a bound it does not say left open."""
    return (element.minimum is None or number >= element.minimum) and (
        element.maximum is None or number <= element.maximum
    )


def edited(document: str, element: Element, value: str) -> str:
    """Return a document with one element changed, all else as written; ``ValueError`` without it.

    XML keeps its text (``RawDocument``): only the element's text changes. JSON keeps the type the
    device holds the value in (a flag, a number, a text).
    """
    if document.lstrip().startswith(("{", "[")):
        data = json.loads(document)
        holder, name = _json_holder(data, element.path)
        holder[name] = _as_held(holder[name], value)
        return json.dumps(data)
    raw = RawDocument(document)
    template = _template(element.path)
    occurrence = [path for path in _flat(document) if _template(path) == template].index(element.path)
    if not raw.set(template.partition("/")[2], value, occurrence):
        message = f"the document has no {element.path}"
        raise ValueError(message)
    return raw.text


def _json_holder(data: Any, path: str) -> tuple[dict[str, Any], str]:  # noqa: ANN401 - any JSON
    """Return the object that holds a JSON element and its name, following ids and places."""
    *parents, last = path.split("/")
    holder: Any = data
    for part in parents:
        holder = _json_step(holder, part)
    if not isinstance(holder, dict) or last not in holder:
        message = f"the document has no {path}"
        raise ValueError(message)
    return holder, last


def _json_step(holder: Any, part: str) -> Any:  # noqa: ANN401 - any JSON
    """Return the member a part of a path names: a key, or an item of a list by its id or place."""
    match = _ID.match(part)
    if match is None:
        return holder.get(part) if isinstance(holder, dict) else None
    items = holder.get(match["name"]) if isinstance(holder, dict) else None
    if not isinstance(items, list):
        return None
    if match["place"] is not None:
        index = int(match["place"]) - 1
        return items[index] if 0 <= index < len(items) else None
    return next(
        (item for item in items if isinstance(item, dict) and _json_text(item.get("id")) == match["id"]), None
    )


def _as_held(held: object, value: str) -> object:
    """Return a value in the type the device holds the element in."""
    if isinstance(held, bool):
        return value.lower() in TRUE_WORDS
    if isinstance(held, int) and _integer(value) is not None:
        return _integer(value)
    return value


async def write(link: IsapiLink, element: Element, value: str) -> Element:
    """Change one element of a resource, and return it as the device reads it back.

    ``ValueError`` for an element not changed here (:func:`writable`) or a value it does not take;
    :class:`~aiohikvision.services.write.VerifyMismatch` when the device does not keep it.
    """
    why = writable(element)
    if why is not None:
        message = f"{element.path} is not changed here: {why}"
        raise ValueError(message)
    text = written(element, value)
    document = edited(await link.read_text(element.resource) or "", element, text)
    if document.lstrip().startswith("{"):
        await link.call("PUT", element.resource, body=document, content_type="application/json")
    else:
        await link.write_xml(element.resource, document)
    now = _flat(await link.read_text(element.resource) or "").get(element.path, (None, {}))[0]
    if now is None or not reads_back_as(now, text):
        message = f"{element.path} did not stick"
        raise VerifyMismatch(message, 200, "verify", element=element.path)
    return replace(element, value=now)
