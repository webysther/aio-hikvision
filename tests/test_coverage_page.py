"""Tests of docs/coverage.md: its percentages, the READMEs' and the figures are those of its marks."""

from __future__ import annotations

import importlib.util
import math
import re
from pathlib import Path
from typing import TYPE_CHECKING, Final
from xml.etree.ElementTree import fromstring

import pytest

if TYPE_CHECKING:
    from types import ModuleType

ROOT: Final = Path(__file__).resolve().parent.parent
PAGE: Final = ROOT / "docs/coverage.md"
IMAGES: Final = ROOT / "docs/images"
READMES: Final = sorted(ROOT.glob("README*.md"))

MARKS: Final = {"✅": 1.0, "🟡": 0.5, "❌": 0.0}
"""What a feature counts, as the page says: in part is a half."""

COLUMNS: Final = {
    "pyHik": "pyHik",
    "next": "hikvision_next",
    "AX PRO": "hikaxpro",
    "hikvision": "hikvision",
    "corvis": "homeassistant_hikvision",
    "Addons": "Hikvision-Addons",
    "hikconnect": "hikconnect",
    "SIS": "sip-indoor-station",
    "server": "hikvision-doorbell-server",
    "ISAPI": "hikvision-intercom-hass-integration",
    "2-wire": "hikvision-intercom",
    "HomeKit": "intercom-homekit",
    "bridge": "hikvision-isapi-bridge",
}
"""The project of each column of the two tables of features."""

ROW: Final = re.compile(r"^\| \[([^\]]+)\]\(https://github\.com/.*\| (\d+) ?% \|$", re.MULTILINE)
ALONE: Final = re.compile(r"<title>(\S+) \((\d+)\)</title>")
CIRCLE: Final = re.compile(r"<title>(\S+) \((\d+)\): (\d+)%</title>")


def script(name: str) -> ModuleType:
    """Load a script that draws a figure, which is not in a package."""
    spec = importlib.util.spec_from_file_location(f"{name}_figure", IMAGES / f"{name}.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def language_of(readme: Path) -> str:
    """Return the language of a README, as the scripts name it."""
    return readme.name.removeprefix("README").removesuffix("md").strip(".") or "en"


def cells(line: str) -> list[str]:
    """Split a row of a table."""
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def counted() -> dict[str, tuple[int, int]]:
    """Count the features of each project in the page, and the percentage they give."""
    counts: dict[str, list[float]] = {}
    columns: list[str] = []
    for line in PAGE.read_text(encoding="utf-8").splitlines():
        if line.startswith("| Feature |"):
            columns = [COLUMNS[column] for column in cells(line)[1:-1]]
        elif not line.startswith("|"):
            columns = []
        elif columns:
            *marks, ours = cells(line)[1:]
            for name, mark in zip(columns, marks, strict=True):
                if mark and ours[:1] in MARKS:
                    counts.setdefault(name, []).append(MARKS[ours[0]])
    return {
        name: (len(count), math.floor(100 * sum(count) / len(count) + 0.5)) for name, count in counts.items()
    }


@pytest.mark.parametrize("path", [PAGE, *READMES], ids=lambda path: path.name)
def test_the_percentages_are_those_of_the_marks(path: Path) -> None:
    """Each project has in the tables the percentage its features give."""
    written = {name: int(percentage) for name, percentage in ROW.findall(path.read_text(encoding="utf-8"))}
    assert written == {name: percentage for name, (_, percentage) in counted().items()}


@pytest.mark.parametrize("path", READMES, ids=lambda path: path.name)
def test_the_figure_is_that_of_the_marks(path: Path) -> None:
    """Each README shows the figure of its language, drawn from the marks."""
    figure = path.name.replace("README", "coverage").replace(".md", ".svg")
    assert f"/main/docs/images/{figure})" in path.read_text(encoding="utf-8")
    circles = CIRCLE.findall((IMAGES / figure).read_text(encoding="utf-8"))
    drawn = {name: (int(features), int(percentage)) for name, features, percentage in circles}
    assert drawn == counted(), f"a mark changed: {figure} has to be drawn again"


@pytest.mark.parametrize("path", READMES, ids=lambda path: path.name)
def test_the_figure_of_the_other_projects_is_that_of_the_marks(path: Path) -> None:
    """Each README shows how the other projects overlap, with the features each one has."""
    figure = path.name.replace("README", "projects").replace(".md", ".svg")
    assert f"/main/docs/images/{figure})" in path.read_text(encoding="utf-8")
    circles = ALONE.findall((IMAGES / figure).read_text(encoding="utf-8"))
    drawn = {name: int(features) for name, features in circles}
    assert drawn == {name: features for name, (features, _) in counted().items()}, f"draw {figure} again"


@pytest.mark.parametrize("readme", READMES, ids=lambda path: path.name)
def test_the_figure_is_the_one_its_script_draws(readme: Path) -> None:
    """The SVG of each language is what docs/images/coverage.py draws now."""
    coverage = script("coverage")
    language = language_of(readme)
    path: Path = coverage.file_of(language)
    drawn: str = coverage.figure(PAGE.read_text(encoding="utf-8"), language)
    assert path.read_text(encoding="utf-8") == drawn, "run python3 docs/images/coverage.py"


@pytest.mark.parametrize("readme", READMES, ids=lambda path: path.name)
def test_the_figure_of_the_other_projects_says_what_its_script_says(readme: Path) -> None:
    """The SVG of each language tells the numbers docs/images/projects.py counts now.

    Not its circles: the search for their places takes a minute.
    """
    projects = script("projects")
    language = language_of(readme)
    features = projects.coverage.features_of(PAGE.read_text(encoding="utf-8"))
    del features["aiohikvision"]
    path: Path = projects.file_of(language)
    drawn: str = projects.figure([], features, projects.fewest(features), language)
    label = fromstring(drawn).get("aria-label")  # noqa: S314 - our own document
    assert label
    shown = fromstring(path.read_text(encoding="utf-8"))  # noqa: S314 - our own document
    assert shown.get("aria-label") == label, "run python3 docs/images/projects.py"
