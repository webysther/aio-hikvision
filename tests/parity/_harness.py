"""What the parity tests share: the projects' clones, the rows of the feature table, XML compared.

Each project is imported from its clone, in the folder ``PARITY_SOURCES`` names (``/code`` by
default), and its tests are skipped when the clone or one of its dependencies is missing. A
project is imported apart from the others (:func:`load`): two releases of one package
(hikvision 2.0.4 and 0.4) live side by side, and a module whose package needs Home Assistant
(corvis's client) is imported without its package's ``__init__``.
"""

from __future__ import annotations

import asyncio
import importlib
import os
import re
import sys
import types
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

import pytest
from defusedxml import ElementTree

import aiohikvision

if TYPE_CHECKING:
    import ssl
    from xml.etree.ElementTree import Element

    from aiohttp.test_utils import TestServer

    from aiohikvision import Hikvision
    from aiohikvision.models.events import EventSource, EventState
    from tests.fakes import FakeIsapiDevice

SOURCES: Final = Path(os.environ.get("PARITY_SOURCES", "/code"))
"""The folder holding the projects' clones, one folder each, named as their repositories."""
COVERAGE: Final = Path(__file__).parents[2] / "docs" / "coverage.md"
"""The feature table each parity test names a row of."""
PROJECTS: Final = ("pyHik", "next", "AX PRO", "hikvision", "corvis", "Addons", "hikconnect")
"""The project columns of the feature table, in its order."""
STREAM_WAIT: Final = 5.0
"""Seconds an alert stream of the fake device takes at most to bring its first event, with room."""
_ROW: Final = re.compile(rf"^\|\s*([^|*\s][^|]*?)\s*\|((?:[^|]*\|){{{len(PROJECTS)}}})[^|]*\|\s*$")
"""A row of that table, by its columns: the intercom projects have another, of fewer."""


@cache
def feature_rows() -> dict[str, frozenset[str]]:
    """Return each feature of the table, with the projects that do it (● or 🟡)."""
    rows: dict[str, frozenset[str]] = {}
    for line in COVERAGE.read_text(encoding="utf-8").splitlines():
        match = _ROW.match(line)
        if match is None or match[1] in {"Feature", "Project"} or set(match[1]) <= {"-", ":"}:
            continue
        marks = [cell.strip() for cell in match[2].split("|")[: len(PROJECTS)]]
        rows[match[1]] = frozenset(
            project for project, mark in zip(PROJECTS, marks, strict=True) if mark in {"●", "🟡"}
        )
    return rows


def row(project: str, feature: str) -> pytest.MarkDecorator:
    """Mark a test as the parity of one row of the feature table, for a project that does it.

    A row the table lacks, or one the project does not mark, fails at collection.
    """
    if project not in feature_rows().get(feature, ()):
        msg = f"{project} marks no such row in docs/coverage.md: {feature!r}"
        raise ValueError(msg)
    return pytest.mark.row(feature, project=project)


def clone(name: str) -> Path:
    """Return a project's clone, or skip the test when it is not there."""
    folder = SOURCES / name
    if not folder.is_dir():
        pytest.skip(f"no clone of {name} in {SOURCES} (PARITY_SOURCES)")
    return folder


@cache
def _load(root: str, module: str, bare: tuple[str, ...], isolate: tuple[str, ...]) -> types.ModuleType:
    """Import ``module`` from ``root``, leaving ``sys.modules`` and ``sys.path`` as they were.

    The modules it imports stay bound to each other, so the module works once taken out;
    ``bare`` packages are made empty, so that their ``__init__`` is not run, and the top-level
    modules of ``isolate`` (a project's own ``models``, ``errors``…) are taken out with it.
    """
    packages = {module.split(".", maxsplit=1)[0], *isolate}
    saved = {name: sys.modules.pop(name) for name in list(sys.modules) if name.split(".")[0] in packages}
    sys.path.insert(0, root)
    try:
        for name in bare:
            stub = types.ModuleType(name)
            stub.__path__ = [str(Path(root, *name.split(".")))]
            sys.modules[name] = stub
        return importlib.import_module(module)
    finally:
        sys.path.remove(root)
        for name in [name for name in sys.modules if name.split(".")[0] in packages]:
            del sys.modules[name]
        sys.modules.update(saved)


def load(
    project: str,
    module: str,
    *,
    under: str = "",
    requires: tuple[str, ...] = (),
    bare: tuple[str, ...] = (),
    isolate: tuple[str, ...] = (),
) -> Any:
    """Import a module of a project's clone (in its folder ``under``), skipping without its dependencies."""
    for dependency in requires:
        pytest.importorskip(dependency, reason=f"{project} needs {dependency} (the parity group)")
    return _load(str(clone(project) / under), module, bare, isolate)


def _local(tag: str) -> str:
    return tag.rpartition("}")[2]


def _same(left: Element, right: Element, *, namespaces: bool, where: str) -> list[str]:
    """Return how two elements differ, by path; whitespace around the text does not count."""
    left_tag, right_tag = (left.tag, right.tag) if namespaces else (_local(left.tag), _local(right.tag))
    here = f"{where}/{_local(left.tag)}"
    if left_tag != right_tag:
        return [f"{here}: tag {left.tag} != {right.tag}"]
    differences = []
    if left.attrib != right.attrib:
        differences.append(f"{here}: attributes {left.attrib} != {right.attrib}")
    if (left.text or "").strip() != (right.text or "").strip():
        differences.append(f"{here}: text {left.text!r} != {right.text!r}")
    if len(left) != len(right):
        differences.append(f"{here}: {len(left)} children != {len(right)}")
    for first, second in zip(left, right, strict=False):
        differences += _same(first, second, namespaces=namespaces, where=here)
    return differences


def xml_differences(left: str | bytes, right: str | bytes, *, namespaces: bool = True) -> list[str]:
    """Return how two documents differ as XML: elements, attributes and text, not their spelling.

    The declaration, the prefixes and the whitespace between elements do not count; with
    ``namespaces`` False, an element is known by its local name only.
    """
    return _same(
        ElementTree.fromstring(left),
        ElementTree.fromstring(right),
        namespaces=namespaces,
        where="",
    )


def connect(
    fake: FakeIsapiDevice,
    server: TestServer,
    *,
    ssl_context: ssl.SSLContext | None = None,
    session_login: bool = False,
    allow_basic_over_http: bool = False,
    rtsp_port: int | None = None,
) -> aiohikvision.Connecting:
    """Connect the library to the fake device, as an integration does; over HTTPS with ``ssl_context``.

    ``allow_basic_over_http`` and ``rtsp_port`` are the options of :func:`aiohikvision.connect`.
    """
    return aiohikvision.connect(
        "127.0.0.1",
        fake.username,
        fake.password,
        port=server.port,
        https=ssl_context is not None,
        ssl_context=ssl_context,
        session_login=session_login,
        allow_basic_over_http=allow_basic_over_http,
        rtsp_port=rtsp_port,
    )


async def first_change(hik: Hikvision, within: float = STREAM_WAIT) -> tuple[EventSource, EventState]:
    """Return the first event the library sees turn on or off on the alert stream."""
    assert hik.events is not None
    events = hik.events

    async def watch() -> tuple[EventSource, EventState]:
        async for change in events.watch():
            return change
        msg = "the stream ended without a change"
        raise AssertionError(msg)

    return await asyncio.wait_for(watch(), within)


def writes(fake: FakeIsapiDevice, method: str = "PUT") -> list[tuple[str, str]]:
    """Return the path and the body of each write of ``method`` the fake device took, and forget them."""
    taken = [(path, body) for verb, path, body in fake.writes if verb == method]
    fake.writes.clear()
    fake.documents.clear()
    return taken
