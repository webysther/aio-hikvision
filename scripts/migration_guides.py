#!/usr/bin/env python3
"""Write the reference part of each migration guide (docs/migration) from the parity tests.

Run from anywhere, with nothing installed but Python::

    python scripts/migration_guides.py           # writes the guides that changed
    python scripts/migration_guides.py --check   # fails when a guide is out of date

A parity test (``tests/parity/test_*.py``) names the project and the feature it compares
(``@row(PROJECT, feature)``, a row of ``docs/coverage.md``), and its docstring says, in this
order, each label up to the next one or the end of the paragraph::

    Before: how the project does it. After: how the library does it. Differs: what changes.

A test needs "Before" and "After", "Differs", or the three. The reason of an expected failure
(``xfail``) is a difference too. The tests are read, never run nor imported, so no other project
is needed. A guide keeps what is written outside the two marker comments.
"""

from __future__ import annotations

import argparse
import ast
import re
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from itertools import zip_longest
from pathlib import Path
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Mapping, Sequence

ROOT: Final = Path(__file__).resolve().parents[1]
GUIDES: Final = {
    "pyHik": "from-pyhik.md",
    "next": "from-hikvision-next.md",
    "AX PRO": "from-hikaxpro.md",
    "hikvision": "from-hikvision.md",
    "corvis": "from-homeassistant-hikvision.md",
    "Addons": "from-hikvision-addons.md",
    "hikconnect": "from-hikconnect.md",
}
"""The guide of each project, by its column of the feature table, in the table's order."""
START: Final = "<!-- reference: start. Written by scripts/migration_guides.py: edit the parity tests -->"
END: Final = "<!-- reference: end -->"
BY_DESIGN: Final = "by design: "
"""How an expected failure says that the library differs on purpose."""
MARKS: Final = frozenset({"●", "🟡"})
"""The marks of a project that has a feature, whole or in part."""

_LABEL: Final = re.compile(r"(?:^|(?<=\s))(Before|After|Differs): ")
_ROLE: Final = re.compile(r":\w+:`")
_CODE: Final = re.compile(r"``(.+?)``")


class GuideError(Exception):
    """A parity test, the feature table or a guide that the reference cannot be written from."""


@dataclass(frozen=True, slots=True)
class Feature:
    """A row of the feature table."""

    group: str
    name: str
    projects: frozenset[str]
    library: str
    """What the library offers for it: the last column."""


@dataclass(frozen=True, slots=True)
class Comparison:
    """What one parity test says of a feature of a project."""

    project: str
    feature: str
    before: str = ""
    after: str = ""
    differs: tuple[str, ...] = ()
    """What changes: the docstring's, then the reasons of the expected failures."""
    missing: tuple[str, ...] = ()
    """Why the library has no equivalent (``pytest.xfail()`` in the test)."""
    unmeasured: tuple[str, ...] = ()
    """Why the test always skips the comparison (``pytest.skip()`` as a step of its own)."""


@dataclass(slots=True)
class _Test:
    """What the code of a test says, besides its docstring."""

    rows: list[tuple[str, str]] = field(default_factory=list)
    differs: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    unmeasured: list[str] = field(default_factory=list)


# ------------------------------------------------------------------------------------ the sources


def read_features(table: str) -> list[Feature]:
    """Return the rows of the feature table of docs/coverage.md, in order, with their group."""
    features = []
    columns: list[str] = []
    group = ""
    for line in table.splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if not line.startswith("|") or len(cells) != len(GUIDES) + 2:
            continue
        if cells[0] == "Feature":
            columns = cells[1:-1]
        elif cells[0].startswith("**"):
            group = cells[0].strip("*")
        elif set(cells[0]) - set("-:"):
            own = frozenset(
                project for project, mark in zip(columns, cells[1:-1], strict=True) if mark in MARKS
            )
            features.append(Feature(group, cells[0], own, cells[-1]))
    if unknown := set(columns) ^ set(GUIDES):
        msg = f"the feature table and the guides do not name the same projects: {sorted(unknown)}"
        raise GuideError(msg)
    return features


def _text(node: ast.AST, constants: Mapping[str, str]) -> str | None:
    """Return the text of a string, or of a constant of the module that holds one."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return constants.get(node.id) if isinstance(node, ast.Name) else None


def _constants(module: ast.Module) -> dict[str, str]:
    """Return the module's constants that are texts (``PROJECT``, a feature several tests share)."""
    constants: dict[str, str] = {}
    for statement in module.body:
        if isinstance(statement, ast.AnnAssign) and isinstance(statement.target, ast.Name):
            text = _text(statement.value, constants) if statement.value else None
            if text is not None:
                constants[statement.target.id] = text
    return constants


def _called(node: ast.Call) -> str:
    """Return the dotted name a call calls (``pytest.mark.xfail``)."""
    return ast.unparse(node.func)


def _reason(call: ast.Call, constants: Mapping[str, str], where: str) -> str:
    """Return the reason given to ``xfail`` or ``skip``."""
    given = [keyword.value for keyword in call.keywords if keyword.arg == "reason"] or call.args[:1]
    reason = _text(given[0], constants) if given else None
    if reason is None:
        msg = f"{where}: {_called(call)} gives no reason as plain text"
        raise GuideError(msg)
    return reason


def _row(call: ast.Call, constants: Mapping[str, str], where: str) -> tuple[str, str]:
    """Return the project and the feature given to ``row``."""
    project, feature = (_text(argument, constants) for argument in call.args)
    if project is None or feature is None:
        msg = f"{where}: its row is not plain text"
        raise GuideError(msg)
    return project, feature


def _read_code(test: ast.FunctionDef | ast.AsyncFunctionDef, constants: Mapping[str, str]) -> _Test:
    """Return the rows of a test, and why it is expected to differ, or not to run."""
    found = _Test()
    calls = [node for mark in test.decorator_list for node in ast.walk(mark) if isinstance(node, ast.Call)]
    for call in calls:
        if _called(call) == "row":
            found.rows.append(_row(call, constants, test.name))
        elif _called(call) == "pytest.mark.xfail":
            found.differs.append(_reason(call, constants, test.name))
    # Only a step of the test itself: a skip under an "if" is one device's, not the comparison's
    for step in test.body:
        if isinstance(step, ast.Expr) and isinstance(step.value, ast.Call):
            if _called(step.value) == "pytest.xfail":
                found.missing.append(_reason(step.value, constants, test.name))
            elif _called(step.value) == "pytest.skip":
                found.unmeasured.append(_reason(step.value, constants, test.name))
    return found


def labels(docstring: str) -> dict[str, str]:
    """Return what a docstring says under Before, After and Differs, on one line each."""
    said: dict[str, str] = {}
    for paragraph in docstring.split("\n\n"):
        line = " ".join(paragraph.split())
        found = list(_LABEL.finditer(line))
        for label, following in zip_longest(found, found[1:]):
            if label[1] in said:
                msg = f"it says {label[1]} twice"
                raise GuideError(msg)
            said[label[1]] = line[label.end() : following.start() if following else None].strip()
    if roles := [text for text in said.values() if _ROLE.search(text)]:
        msg = f"a guide cannot link a Python name: {roles[0]}"
        raise GuideError(msg)
    if not said:
        msg = "its docstring says neither Before and After nor Differs"
        raise GuideError(msg)
    if ("Before" in said) != ("After" in said):
        msg = "Before and After go together"
        raise GuideError(msg)
    return said


def read_comparisons(source: str, name: str) -> Iterator[Comparison]:
    """Return what each test of a parity module compares, read from its source."""
    module = ast.parse(source)
    constants = _constants(module)
    for test in module.body:
        if not isinstance(test, ast.FunctionDef | ast.AsyncFunctionDef):
            continue
        code = _read_code(test, constants)
        if not code.rows:
            continue
        try:
            said = labels(ast.get_docstring(test) or "")
        except GuideError as error:
            msg = f"{name}::{test.name}: {error}"
            raise GuideError(msg) from error
        for project, feature in code.rows:
            yield Comparison(
                project,
                feature,
                before=said.get("Before", ""),
                after=said.get("After", ""),
                differs=(*([said["Differs"]] if "Differs" in said else []), *code.differs),
                missing=tuple(code.missing),
                unmeasured=tuple(code.unmeasured),
            )


# -------------------------------------------------------------------------------------- the guides


def _markdown(text: str) -> str:
    """Return a docstring's text as Markdown: its code spans, in single backticks."""
    return _CODE.sub(lambda code: f"`{code[1]}`", text)


def _sentence(text: str) -> str:
    """Return a text with its full stop: it follows a colon, so its first letter stays as it is."""
    marked = _markdown(text)
    return marked if marked.endswith(".") else f"{marked}."


def _cell(text: str) -> str:
    """Return a text as a table cell."""
    return _markdown(text).removesuffix(".").replace("|", r"\|")


def _points(pairs: Iterable[tuple[str, str]]) -> list[str]:
    """Return a list of features with a sentence each, every sentence once."""
    return list(dict.fromkeys(f"- **{feature}**: {sentence}" for feature, sentence in pairs))


def _section(title: str, introduction: str, points: list[str]) -> list[str]:
    """Return a titled list, nothing when it has no point."""
    return [f"### {title}", "", introduction, "", *points, ""] if points else []


def _tables(features: Iterable[Feature], compared: Mapping[str, Sequence[Comparison]]) -> Iterator[str]:
    """Return a table per group of the feature table: each feature, before and after."""
    groups: defaultdict[str, list[str]] = defaultdict(list)
    for feature in features:
        pairs = dict.fromkeys((each.before, each.after) for each in compared[feature.name] if each.before)
        for number, (before, after) in enumerate(pairs):
            name = "" if number else feature.name  # its other rows go under the first
            groups[feature.group].append(f"| {name} | {_cell(before)} | {_cell(after)} |")
    for group, rows in groups.items():
        yield from (f"### {group}", "", "| Feature | Before | After |", "|---|---|---|", *rows, "")


def _difference(text: str) -> str:
    """Return a difference as a sentence, saying when it is on purpose."""
    if text.startswith(BY_DESIGN):
        return f"{_sentence(text.removeprefix(BY_DESIGN))} This is by design."
    return _sentence(text)


def reference(project: str, features: Sequence[Feature], comparisons: Sequence[Comparison]) -> str:
    """Return the reference part of a project's guide, its markers included."""
    own = [feature for feature in features if project in feature.projects]
    compared: defaultdict[str, list[Comparison]] = defaultdict(list)
    for comparison in comparisons:
        if comparison.project == project:
            compared[comparison.feature].append(comparison)
    if unknown := sorted(set(compared) - {feature.name for feature in own}):
        msg = f"{project} marks no such row in docs/coverage.md: {unknown}"
        raise GuideError(msg)
    told = [(feature.name, each) for feature in own for each in compared[feature.name]]
    for feature in own:
        if compared[feature.name] and not any(each.before for each in compared[feature.name]):
            msg = f"{project}: no test of {feature.name!r} says Before and After"
            raise GuideError(msg)
    unmeasured = _points(
        [
            *((name, _sentence(text)) for name, each in told for text in each.unmeasured),
            *(
                (feature.name, f"no test yet. aiohikvision: {feature.library}")
                for feature in own
                if not compared[feature.name]
            ),
        ]
    )
    lines = [
        START,
        "",
        "## Reference: every feature, before and after",
        "",
        "The rows come from tests that run the project's own client and aiohikvision against the same fake",
        "device, and compare what they read and write."
        + (
            " Those without such a test are [listed at the end](#not-compared-by-a-test)."
            if unmeasured
            else ""
        ),
        "They describe the library in the same commit as this page: what the",
        "[changelog](../../CHANGELOG.md) lists as unreleased is not on PyPI yet.",
        "",
        *_tables(own, compared),
        *_section(
            "What changes when you move",
            "Where the same call does not give the same thing:",
            _points((name, _difference(text)) for name, each in told for text in each.differs),
        ),
        *_section(
            "Without an equivalent",
            "What aiohikvision does not do:",
            _points((name, _sentence(text)) for name, each in told for text in each.missing),
        ),
        *_section(
            "Not compared by a test",
            "These were matched by reading both sides, without running them together:",
            unmeasured,
        ),
        END,
    ]
    return "\n".join(lines)


def updated(guide: str, part: str) -> str:
    """Return a guide with its reference part replaced, the rest as it was."""
    before, start, rest = guide.partition(START)
    _, end, after = rest.partition(END)
    if not start or not end or START in after or END in after:
        msg = f"it needs the two markers, once each: {START} and {END}"
        raise GuideError(msg)
    return f"{before}{part}{after}"


def write_guides(root: Path, *, check: bool = False) -> list[Path]:
    """Write each guide whose reference part changed, or with ``check`` only find them; return them."""
    features = read_features((root / "docs" / "coverage.md").read_text(encoding="utf-8"))
    comparisons = [
        comparison
        for module in sorted((root / "tests" / "parity").glob("test_*.py"))
        for comparison in read_comparisons(module.read_text(encoding="utf-8"), module.name)
    ]
    changed = []
    for project, name in GUIDES.items():
        path = root / "docs" / "migration" / name
        guide = path.read_text(encoding="utf-8")
        try:
            new = updated(guide, reference(project, features, comparisons))
        except GuideError as error:
            msg = f"{path.name}: {error}"
            raise GuideError(msg) from error
        if new != guide:
            changed.append(path)
            if not check:
                path.write_text(new, encoding="utf-8")
    return changed


def main(argv: Sequence[str] | None = None, *, root: Path = ROOT) -> int:
    """Write the guides, or check them; return what the shell gets."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument(
        "--check", action="store_true", help="write nothing, fail when a guide is out of date"
    )
    check = parser.parse_args(argv).check
    try:
        changed = write_guides(root, check=check)
    except GuideError as error:
        sys.stderr.write(f"{error}\n")
        return 1
    for path in changed:
        sys.stdout.write(f"{'out of date' if check else 'written'}: {path.relative_to(root)}\n")
    if check and changed:
        sys.stderr.write("Run python scripts/migration_guides.py\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
