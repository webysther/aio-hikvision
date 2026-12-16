"""Tests of "How devices differ" in the READMEs: its figure and its table are those of the known rules."""

from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final
from xml.etree.ElementTree import fromstring

import pytest

from aiohikvision.behaviours.rules import KNOWN_RULES

if TYPE_CHECKING:
    from types import ModuleType

ROOT: Final = Path(__file__).resolve().parent.parent
SCRIPT: Final = ROOT / "docs/images/firmware.py"
READMES: Final = sorted(ROOT.glob("README*.md"))
EXAMPLE: Final = re.compile(
    r"```python\n(from aiohikvision import KNOWN_RULES\n.*?)```\n\n```text\n(.*?)```", re.DOTALL
)
"""The code that prints where each rule was seen, and what it prints."""


def script() -> ModuleType:
    """Load the script, which is not in a package."""
    spec = importlib.util.spec_from_file_location("firmware_figure", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("readme", READMES, ids=lambda path: path.name)
def test_each_readme_shows_the_figure_of_its_language(readme: Path) -> None:
    """The SVG is the one the script draws from the rules, and the README of that language shows it."""
    firmware = script()
    language = readme.name.removeprefix("README").removesuffix("md").strip(".") or "en"
    path: Path = firmware.file_of(language)
    drawn: str = firmware.figure(language)
    label = fromstring(drawn).get("aria-label")  # noqa: S314 - our own document
    assert label is not None
    assert all(rule.measured.model in label for rule in KNOWN_RULES if rule.measured)
    assert path.read_text(encoding="utf-8") == drawn, "run python3 docs/images/firmware.py"
    assert f"/main/docs/images/{path.name})" in readme.read_text(encoding="utf-8")


def test_every_language_has_the_same_texts() -> None:
    """A text added to a language is in the others."""
    texts = script().TEXTS
    assert len(texts) == len(READMES)
    assert all(words.keys() == texts["en"].keys() for words in texts.values())


def test_what_a_newer_firmware_renames_is_read_by_both_names() -> None:
    """The library knows the older and the newer name of each thing the figure says was renamed."""
    source = "\n".join(path.read_text(encoding="utf-8") for path in (ROOT / "src").rglob("*.py")).lower()
    names = [name for pair in script().RENAMED.values() for name in pair]
    assert [name for name in names if name.lower() not in source] == []


@pytest.mark.parametrize("readme", READMES, ids=lambda path: path.name)
def test_the_table_of_the_rules_is_what_its_code_prints(readme: Path) -> None:
    """A rule added, or a source changed, changes the output each README shows."""
    ((code, shown),) = EXAMPLE.findall(readme.read_text(encoding="utf-8"))
    ran = subprocess.run([sys.executable, "-c", code], capture_output=True, check=True, encoding="utf-8")  # noqa: S603 - our own example
    assert ran.stdout == shown
