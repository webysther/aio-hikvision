"""Tests of docs/coverage.md: its percentages, the READMEs' and the figures are those of its marks."""

from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Final

import pytest

ROOT: Final = Path(__file__).resolve().parent.parent
PAGE: Final = ROOT / "docs/coverage.md"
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


@pytest.mark.parametrize("path", [PAGE, *READMES], ids=lambda path: path.name)
def test_the_figure_is_that_of_the_marks(path: Path) -> None:
    """The page and each README show the figure of their language, drawn from the marks."""
    language = path.name.removeprefix("README").removesuffix("md").strip(".") if path != PAGE else ""
    figure = f"coverage.{language}.svg" if language else "coverage.svg"
    assert f"/main/docs/images/{figure})" in path.read_text(encoding="utf-8")
    circles = CIRCLE.findall((ROOT / "docs/images" / figure).read_text(encoding="utf-8"))
    drawn = {name: (int(features), int(percentage)) for name, features, percentage in circles}
    assert drawn == counted(), f"a mark changed: {figure} has to be drawn again"


@pytest.mark.parametrize("path", READMES, ids=lambda path: path.name)
def test_the_figure_of_the_other_projects_is_that_of_the_marks(path: Path) -> None:
    """Each README shows how the other projects overlap, with the features each one has."""
    figure = path.name.replace("README", "projects").replace(".md", ".svg")
    assert f"/main/docs/images/{figure})" in path.read_text(encoding="utf-8")
    circles = ALONE.findall((ROOT / "docs/images" / figure).read_text(encoding="utf-8"))
    drawn = {name: int(features) for name, features in circles}
    assert drawn == {name: features for name, (features, _) in counted().items()}, f"draw {figure} again"
