"""What the parity tests share: the projects' clones and the rows of the feature table.

The parity tests are kept for the libraries the extra ``shim`` stands in for, hikvision and
hikconnect. Each is imported from its clone of ``tests/clones.py``, at its pinned commit: its
tests are skipped without the clone or one of its dependencies, and fail with a clone at another
commit. A project is imported apart from the others (:func:`load`): two releases of one package
(hikvision 2.0.4 and 0.4) live side by side, and hikconnect's package is imported without its
``__init__``.
"""

from __future__ import annotations

import importlib
import re
import sys
import types
from functools import cache
from pathlib import Path
from typing import Any, Final

import pytest

from tests.clones import pinned

COVERAGE: Final = Path(__file__).parents[2] / "docs" / "coverage.md"
"""The feature table each parity test names a row of."""
COLUMNS: Final = ("pyHik", "next", "AX PRO", "hikvision", "corvis", "Addons", "hikconnect")
"""The project columns of the feature table, in its order."""
PROJECTS: Final = ("hikvision", "hikconnect")
"""The columns the parity tests measure: the libraries the extra ``shim`` stands in for."""
_ROW: Final = re.compile(rf"^\|\s*([^|*\s][^|]*?)\s*\|((?:[^|]*\|){{{len(COLUMNS)}}})[^|]*\|\s*$")
"""A row of that table, by its columns: the intercom projects have another, of fewer."""


@cache
def feature_rows() -> dict[str, frozenset[str]]:
    """Return each feature of the table, with the measured projects that do it (● or 🟡)."""
    rows: dict[str, frozenset[str]] = {}
    for line in COVERAGE.read_text(encoding="utf-8").splitlines():
        match = _ROW.match(line)
        if match is None or match[1] in {"Feature", "Project"} or set(match[1]) <= {"-", ":"}:
            continue
        marks = [cell.strip() for cell in match[2].split("|")[: len(COLUMNS)]]
        rows[match[1]] = frozenset(
            project
            for project, mark in zip(COLUMNS, marks, strict=True)
            if project in PROJECTS and mark in {"●", "🟡"}
        )
    return rows


def row(project: str, feature: str) -> pytest.MarkDecorator:
    """Mark a test as the parity of one row of the feature table, for a project that does it.

    A project the parity tests do not measure, a row the table lacks, or one the project does not
    mark, fails at collection.
    """
    if project not in feature_rows().get(feature, ()):
        msg = f"{project} is not measured, or marks no such row in docs/coverage.md: {feature!r}"
        raise ValueError(msg)
    return pytest.mark.row(feature, project=project)


@cache
def _load(root: str, module: str, bare: tuple[str, ...]) -> types.ModuleType:
    """Import ``module`` from ``root``, leaving ``sys.modules`` and ``sys.path`` as they were.

    The modules it imports stay bound to each other, so the module works once taken out;
    ``bare`` packages are made empty, so that their ``__init__`` is not run.
    """
    package = module.split(".", maxsplit=1)[0]
    saved = {name: sys.modules.pop(name) for name in list(sys.modules) if name.split(".")[0] == package}
    sys.path.insert(0, root)
    try:
        for name in bare:
            stub = types.ModuleType(name)
            stub.__path__ = [str(Path(root, *name.split(".")))]
            sys.modules[name] = stub
        return importlib.import_module(module)
    finally:
        sys.path.remove(root)
        for name in [name for name in sys.modules if name.split(".")[0] == package]:
            del sys.modules[name]
        sys.modules.update(saved)


def load(folder: str, module: str, *, requires: tuple[str, ...] = (), bare: tuple[str, ...] = ()) -> Any:
    """Import a module of a clone (its folder in ``tests/clones.py``), skipping without a dependency."""
    root = pinned(folder)
    for dependency in requires:
        pytest.importorskip(dependency, reason=f"{folder} needs {dependency} (the parity group)")
    return _load(str(root), module, bare)
