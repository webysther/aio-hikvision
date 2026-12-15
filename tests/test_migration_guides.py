"""Tests of scripts/migration_guides.py, the reference part of the migration guides."""

from __future__ import annotations

import ast
import builtins
import importlib
import keyword
import re
from importlib.util import find_spec
from typing import TYPE_CHECKING

import pytest
from scripts import migration_guides
from scripts.migration_guides import END, GUIDES, ROOT, START, GuideError

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

HEADER = f"| Feature | {' | '.join(GUIDES)} | aiohikvision |\n|---|{'---|' * len(GUIDES)}---|\n"
NOTHING = " |" * (len(GUIDES) - 1)
TABLE = (
    f"# Coverage\n\n| not | it |\n{HEADER}"
    f"| **Connection** | |{NOTHING} |\n"
    f"| Digest | ●{NOTHING} | ✅ `connect()` |\n"
    f"| Reboot | 🟡{NOTHING} | ✅ `reboot()` |\n"
    f"| **Doors** | |{NOTHING} |\n"
    f"| Ring | ●{NOTHING} | ❌ |\n"
    f"| Download | ●{NOTHING} | ✅ `download()` |\n"
    f"| Faces | {NOTHING} | ✅ `faces()` |\n"
)
PARITY = '''
"""Tests of pyHik."""
PROJECT: Final = "pyHik"
DIGEST: Final = "Digest"
PORT: Final = "by design: the port differs"
NUMBER: Final = 1
LATER: str

def helper(): """Compare nothing."""

@row(PROJECT, DIGEST)
@pytest.mark.parametrize("on", [pytest.param(1, marks=pytest.mark.xfail(reason=PORT))])
async def test_digest():
    """Both log in.

    Before: ``Camera(a | b)``. After: ``await
    connect()``. Differs: the library asks once.
    """

@row(PROJECT, DIGEST)
def test_digest_again():
    """Before: ``Camera(port)``. After: ``connect(port=80)``."""

@row(PROJECT, "Reboot")
@row("next", "Nothing of pyHik")
@pytest.mark.xfail(reason="it waits.")
def test_reboot():
    """Before: ``reboot()``. After: ``await hik.reboot()``."""
    if NUMBER:
        pytest.skip("not this device")
    check()
    pytest.skip("no device reboots here")

@row(PROJECT, "Ring")
def test_ring():
    """Before: ``ring()``. After: nothing."""
    pytest.xfail("no such command")
'''
OTHERS = '''
@row("next", "Nothing of pyHik")
def test_other():
    """Differs: all."""
'''


@pytest.fixture
def root(tmp_path: Path) -> Path:
    """Return a repository with a feature table, one parity module and an empty guide per project."""
    for folder in ("docs/migration", "tests/parity"):
        (tmp_path / folder).mkdir(parents=True)
    (tmp_path / "docs/coverage.md").write_text(TABLE, encoding="utf-8")
    own = PARITY.replace('@row("next", "Nothing of pyHik")\n', "")
    (tmp_path / "tests/parity/test_pyhik.py").write_text(own, encoding="utf-8")
    for name in GUIDES.values():
        (tmp_path / "docs/migration" / name).write_text(
            f"# By hand\n\n{START}\nold\n{END}\n\nAfter\n", encoding="utf-8"
        )
    return tmp_path


def test_the_guides_of_this_repository_are_current(capsys: pytest.CaptureFixture[str]) -> None:
    """A parity test or a row of the feature table changed: run scripts/migration_guides.py."""
    assert migration_guides.main(["--check"]) == 0, capsys.readouterr()


def test_the_reference_is_written_between_the_markers(root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Each guide is written once, what is around the markers kept."""
    assert migration_guides.main([], root=root) == 0
    assert capsys.readouterr().out.splitlines() == [
        f"written: docs/migration/{name}" for name in GUIDES.values()
    ]
    guide = (root / "docs/migration/from-pyhik.md").read_text(encoding="utf-8")
    assert guide.startswith(f"# By hand\n\n{START}\n")
    assert guide.endswith(f"{END}\n\nAfter\n")
    assert "old" not in guide
    assert migration_guides.main([], root=root) == 0
    assert not capsys.readouterr().out


def test_the_check_writes_nothing(root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The check names the guides that are out of date, and leaves them."""
    migration_guides.main([], root=root)
    guide = root / "docs/migration/from-pyhik.md"
    stale = guide.read_text(encoding="utf-8").replace("asks once", "asks twice")
    guide.write_text(stale, encoding="utf-8")
    capsys.readouterr()
    assert migration_guides.main(["--check"], root=root) == 1
    told = capsys.readouterr()
    assert told.out == "out of date: docs/migration/from-pyhik.md\n"
    assert "scripts/migration_guides.py" in told.err
    assert guide.read_text(encoding="utf-8") == stale


def test_what_the_reference_says(root: Path) -> None:
    """The features go by group, with what differs, what is missing and what no test compares."""
    migration_guides.write_guides(root)
    guide = (root / "docs/migration/from-pyhik.md").read_text(encoding="utf-8")
    assert "[listed at the end](#not-compared-by-a-test)" in guide
    _, _, tables = guide.partition("### Connection\n")
    assert tables.partition(END)[0] == (
        "\n| Feature | Before | After |\n|---|---|---|\n"
        "| Digest | `Camera(a \\| b)` | `await connect()` |\n"
        "|  | `Camera(port)` | `connect(port=80)` |\n"
        "| Reboot | `reboot()` | `await hik.reboot()` |\n"
        "\n### Doors\n\n| Feature | Before | After |\n|---|---|---|\n"
        "| Ring | `ring()` | nothing |\n"
        "\n### What changes when you move\n\nWhere the same call does not give the same thing:\n\n"
        "- **Digest**: the library asks once.\n"
        "- **Digest**: the port differs. This is by design.\n"
        "- **Reboot**: it waits.\n"
        "\n### Without an equivalent\n\nWhat aiohikvision does not do:\n\n"
        "- **Ring**: no such command.\n"
        "\n### Not compared by a test\n\n"
        "These were matched by reading both sides, without running them together:\n\n"
        "- **Reboot**: no device reboots here.\n"
        "- **Download**: no test yet. aiohikvision: ✅ `download()`\n\n"
    )


def test_a_test_of_two_projects_counts_for_both() -> None:
    """A test with two rows compares a feature of each."""
    found = migration_guides.read_comparisons(PARITY, "test_pyhik.py")
    assert [(each.project, each.feature) for each in found] == [
        ("pyHik", "Digest"),
        ("pyHik", "Digest"),
        ("pyHik", "Reboot"),
        ("next", "Nothing of pyHik"),
        ("pyHik", "Ring"),
    ]


@pytest.mark.parametrize(
    ("docstring", "problem"),
    [
        ("Both reboot.", "neither Before and After nor Differs"),
        ("Before: ``a``.", "go together"),
        ("Before: a. After: b. After: c.", "says After twice"),
        ("Before: a. After: :meth:`b`.", "cannot link"),
    ],
)
def test_a_docstring_that_makes_no_entry(docstring: str, problem: str) -> None:
    """The error names the test to correct."""
    source = f'@row("pyHik", "Digest")\ndef test_it():\n    """{docstring}"""\n'
    with pytest.raises(GuideError, match=rf"test_pyhik\.py::test_it: .*{problem}"):
        list(migration_guides.read_comparisons(source, "test_pyhik.py"))


@pytest.mark.parametrize(
    ("decorators", "problem"),
    [
        ("@row(PROJECT, name)", "its row is not plain text"),
        ('@row("pyHik", "Digest")\n@pytest.mark.xfail(reason=name)', "xfail gives no reason"),
        ('@row("pyHik", "Digest")\n@pytest.mark.xfail()', "xfail gives no reason"),
    ],
)
def test_a_decorator_that_cannot_be_read(decorators: str, problem: str) -> None:
    """Only plain text can be read without running the tests."""
    source = f'{decorators}\ndef test_it():\n    """Before: a. After: b."""\n'
    with pytest.raises(GuideError, match=problem):
        list(migration_guides.read_comparisons(source, "test_pyhik.py"))


def test_a_table_of_other_projects() -> None:
    """A project added to the feature table needs a guide."""
    with pytest.raises(GuideError, match=r"\['another', 'pyHik'\]"):
        migration_guides.read_features(TABLE.replace("pyHik", "another"))


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        (OTHERS, "next marks no such row"),
        (OTHERS.replace("next", "pyHik").replace("Nothing of pyHik", "Download"), "'Download' says Before"),
    ],
)
def test_a_comparison_out_of_the_table(
    root: Path, capsys: pytest.CaptureFixture[str], change: str, problem: str
) -> None:
    """A row the project does not mark, or a feature with nothing to put in the table, is an error."""
    (root / "tests/parity/test_other.py").write_text(change, encoding="utf-8")
    assert migration_guides.main([], root=root) == 1
    assert problem in capsys.readouterr().err


@pytest.mark.parametrize("guide", ["# By hand\n", START, f"{START}{END}{START}", f"{START}{END}{END}"])
def test_a_guide_without_its_markers(root: Path, guide: str) -> None:
    """A guide whose markers were lost is not written over."""
    path = root / "docs/migration/from-pyhik.md"
    path.write_text(guide, encoding="utf-8")
    with pytest.raises(GuideError, match=r"from-pyhik\.md: it needs the two markers"):
        migration_guides.write_guides(root)
    assert path.read_text(encoding="utf-8") == guide


# ------------------------------------------------------------------- the examples of the guides

LIBRARY = "aiohikvision"
OBJECTS = frozenset({"hik", "camera", "door", "panel", "calls", LIBRARY})
"""The names the guides give the library's objects: what follows them is the library's."""
NOT_PYTHON = re.compile(r"[</]|^python ")
"""A code span that is no Python: a path, a command of the terminal."""
OTHER_WORDS = frozenset({"AlertType", "timedelta", "disk", "output_volume", "button_backlight"})
"""Words of the "After" column that name no Python of the library: another's, or a setting's key."""


def _blocks() -> Iterator[tuple[str, str, bool]]:
    """Return each Python example of the guides: where it is, its code, whether another project's."""
    for guide in sorted((ROOT / "docs/migration").glob("*.md")):
        text = guide.read_text(encoding="utf-8")
        examples = re.finditer(r"^```python\n(.*?)^```$", text, re.MULTILINE | re.DOTALL)
        for number, example in enumerate(examples, 1):
            above = text[: example.start()]
            others = above.rfind("**Before") > above.rfind("**After")
            yield f"{guide.name}, example {number}", example[1], others


def _offered() -> frozenset[str]:
    """Return every name the library defines: classes, functions, parameters, attributes, modules."""
    names = set()
    for path in (ROOT / "src" / LIBRARY).rglob("*.py"):
        names |= {path.stem, path.parent.name}
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            match node:
                case ast.ClassDef(name=name) | ast.FunctionDef(name=name) | ast.AsyncFunctionDef(name=name):
                    names.add(name)
                case ast.arg(arg=name) | ast.Name(id=name, ctx=ast.Store()):
                    names.add(name)
                case ast.Attribute(attr=name, ctx=ast.Store()):
                    names.add(name)
    return frozenset(names)


def _root(node: ast.expr) -> str:
    """Return the name a chain of attributes and calls starts with."""
    while not isinstance(node, ast.Name):
        match node:
            case ast.Attribute(value=inner) | ast.Await(value=inner) | ast.Subscript(value=inner):
                node = inner
            case ast.Call(func=inner):
                node = inner
            case _:
                return ""
    return node.id


def _used(code: ast.AST) -> set[str]:
    """Return the names an example takes from the library's objects, the keywords of its calls too."""
    used = set()
    for node in ast.walk(code):
        if isinstance(node, ast.Attribute) and _root(node) in OBJECTS:
            used.add(node.attr)
        elif isinstance(node, ast.Call) and _root(node) in OBJECTS:
            used |= {keyword.arg for keyword in node.keywords if keyword.arg}
    return used


def _exists(module: str, name: str) -> bool:
    """Tell whether a module of the library has a name, or a module under it."""
    return hasattr(importlib.import_module(module), name) or find_spec(f"{module}.{name}") is not None


def _unknown_imports(code: ast.AST) -> list[str]:
    """Return what an example imports from the library that it does not have."""
    return [
        f"{node.module}.{alias.name}"
        for node in ast.walk(code)
        if isinstance(node, ast.ImportFrom) and node.module and node.module.partition(".")[0] == LIBRARY
        for alias in node.names
        if not _exists(node.module, alias.name)
    ]


def test_every_example_compiles_and_names_what_exists() -> None:
    """The Python of the guides is code of today's library; another project's is only compiled."""
    offered = _offered()
    problems = []
    for where, block, others in _blocks():
        code = ast.parse(block, where)
        compile(code, where, "exec")
        if not others:
            names = (*_unknown_imports(code), *sorted(_used(code) - offered))
            problems += [f"{where}: {name}" for name in names]
    assert problems == []


def test_every_after_names_what_exists() -> None:
    """Each name of the "After" column is one the library defines."""
    offered = _offered() | OTHER_WORDS | set(dir(builtins)) | set(keyword.kwlist)
    problems = []
    for module in sorted((ROOT / "tests/parity").glob("test_*.py")):
        for each in migration_guides.read_comparisons(module.read_text(encoding="utf-8"), module.name):
            for span in re.findall(r"``(.+?)``", each.after):
                if NOT_PYTHON.search(span):
                    continue
                words = set(re.findall(r"[A-Za-z_]\w*", re.sub(r'"[^"]*"', "", span)))
                problems += [f"{module.name}, {each.feature}: {word}" for word in sorted(words - offered)]
    assert problems == []


def test_a_name_that_does_not_exist_is_found() -> None:
    """The checks above see a wrong method, a wrong keyword and a wrong import."""
    code = ast.parse(
        "from aiohikvision import Hikvision, Nobody\n"
        "async def example(hik, other):\n"
        "    (await hik.cameras[0].no_such_call(no_such_keyword=1)).value\n"
        "    other.unknown(), 'text'.unknown()\n"
    )
    assert _unknown_imports(code) == ["aiohikvision.Nobody"]
    assert _used(code) - _offered() == {"no_such_call", "no_such_keyword"}
