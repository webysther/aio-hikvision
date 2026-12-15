"""Tests of docs/images/apis.py, the figure of the README."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import TYPE_CHECKING
from xml.etree.ElementTree import fromstring

import pytest

if TYPE_CHECKING:
    from types import ModuleType

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "docs/images/apis.py"
READMES = sorted(ROOT.glob("README*.md"))


def figures() -> ModuleType:
    """Load the script, which is not in a package."""
    spec = importlib.util.spec_from_file_location("apis", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("readme", READMES, ids=lambda path: path.name)
def test_each_readme_shows_the_figure_of_its_language(readme: Path) -> None:
    """The SVG is the one the script draws, and the README of that language shows it."""
    apis = figures()
    language = readme.name.removeprefix("README").removesuffix("md").strip(".") or "en"
    path: Path = apis.file_of(language)
    drawn: str = apis.figure(language)
    assert fromstring(drawn).get("aria-label")  # noqa: S314 - our own document
    assert path.read_text(encoding="utf-8") == drawn, "run python3 docs/images/apis.py"
    assert f"/main/docs/images/{path.name})" in readme.read_text(encoding="utf-8")


def test_every_language_has_the_same_texts() -> None:
    """A text added to a language is in the others."""
    texts = figures().TEXTS
    assert len(texts) == len(READMES)
    assert all(words.keys() == texts["en"].keys() for words in texts.values())
