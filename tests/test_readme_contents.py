"""Tests of the READMEs' contents: each lists its own headings, in order, and its links to itself resolve.

The contents are the first section of every README, a list of links to each section and its sub-sections.
A heading added, renamed or moved changes them in the same step; a link to a heading of a README (the
contents, a badge, a line that points further down) must lead to one that is there.
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Final

import pytest

ROOT: Final = Path(__file__).resolve().parent.parent
READMES: Final = sorted(ROOT.glob("README*.md"))
REPOSITORY: Final = "https://github.com/webysther/aio-hikvision"
"""The repository on GitHub: the README is also the PyPI page, so its links to itself are absolute."""
HEADING: Final = re.compile(r"^(#{1,6}) (.+?)\s*#*\s*$")
CODE: Final = re.compile(r"`([^`]*)`")
LINK: Final = re.compile(r"\[((?:[^\[\]]|\[[^\[\]]*\])*)\]\(([^()\s]+)\)")
"""A Markdown link: its text (brackets in it balanced, as a code span's ``[sip]``) and its target."""
ITEM: Final = re.compile(r"^( *)- \[((?:[^\[\]]|\[[^\[\]]*\])*)\]\(([^()\s]+)\)$")
"""An entry of the contents: its indentation, its text and its link."""
SUB_INDENT: Final = "  "
"""How far a sub-section's entry is indented under its section's."""
SECTION: Final = 2
SUB_SECTION: Final = 3


def url_of(readme: Path) -> str:
    """Return where GitHub shows a README: the repository's page for README.md."""
    return REPOSITORY if readme.name == "README.md" else f"{REPOSITORY}/blob/main/{readme.name}"


def text_of(heading: str) -> str:
    """Return the text GitHub shows of a heading: code spans and links as their text."""
    return CODE.sub(r"\1", LINK.sub(r"\1", heading))


def slug(heading: str) -> str:
    """Return the anchor GitHub makes of a heading.

    Lower case; only letters, marks (the vowels of Arabic), digits, ``_``, ``-`` and spaces kept;
    spaces to ``-``.
    """
    kept = (
        char
        for char in text_of(heading).lower()
        if char in "- " or unicodedata.category(char)[0] in "LM" or unicodedata.category(char) in {"Nd", "Pc"}
    )
    return "".join(kept).replace(" ", "-")


def headings(readme: Path) -> list[tuple[int, str, str]]:
    """Return the level, text and anchor of each heading outside the code, a repeated anchor numbered."""
    found: list[tuple[int, str, str]] = []
    seen: dict[str, int] = {}
    fenced = False
    for line in readme.read_text(encoding="utf-8").splitlines():
        if line.startswith("```"):
            fenced = not fenced
        elif not fenced and (match := HEADING.match(line)):
            anchor = slug(match[2])
            count = seen.get(anchor, 0)
            seen[anchor] = count + 1
            found.append((len(match[1]), match[2], f"{anchor}-{count}" if count else anchor))
    return found


def contents(readme: Path) -> list[str]:
    """Return the lines of the contents: those under the first section's heading, up to the next one."""
    lines = readme.read_text(encoding="utf-8").splitlines()
    start = next(number for number, line in enumerate(lines) if line.startswith("## "))
    end = next(number for number in range(start + 1, len(lines)) if lines[number].startswith("## "))
    return [line for line in lines[start + 1 : end] if line.strip()]


@pytest.mark.parametrize("readme", READMES, ids=lambda path: path.name)
def test_the_contents_list_every_heading_in_order(readme: Path) -> None:
    """Every section after the contents and each of its sub-sections, as written, in order, nested."""
    found = [(level, text) for level, text, _ in headings(readme) if level in {SECTION, SUB_SECTION}][1:]
    listed: list[tuple[int, str]] = []
    for line in contents(readme):
        item = ITEM.match(line)
        assert item, f"not an entry of the contents: {line}"
        assert item[1] in {"", SUB_INDENT}, f"indented as neither a section nor a sub-section: {line}"
        listed.append((SUB_SECTION if item[1] else SECTION, item[2]))
    assert listed == found


@pytest.mark.parametrize("readme", READMES, ids=lambda path: path.name)
def test_each_entry_leads_to_its_heading(readme: Path) -> None:
    """Each entry links the README itself at the anchor of the heading it names."""
    anchors = [
        (text, f"{url_of(readme)}#{anchor}")
        for level, text, anchor in headings(readme)
        if level in {SECTION, SUB_SECTION}
    ][1:]
    entries = [(item[2], item[3]) for item in map(ITEM.match, contents(readme)) if item]
    assert entries == anchors


@pytest.mark.parametrize("readme", READMES, ids=lambda path: path.name)
def test_every_link_to_a_heading_of_a_readme_resolves(readme: Path) -> None:
    """A link to a heading of this README or of another one leads to a heading there."""
    readmes = {url_of(path): path for path in READMES}
    readmes |= {f"{REPOSITORY}/blob/main/{path.name}": path for path in READMES}
    links = [target for _, target in LINK.findall(readme.read_text(encoding="utf-8")) if "#" in target]
    broken: list[str] = []
    checked = 0
    for target in links:
        page, anchor = target.split("#", 1)
        path = readme if not page else readmes.get(page)
        if path is None:
            continue
        checked += 1
        if anchor not in {found for _, _, found in headings(path)}:
            broken.append(target)
    assert checked
    assert broken == []


@pytest.mark.parametrize(
    ("heading", "anchor"),
    [
        ("Its calls, over SIP", "its-calls-over-sip"),
        ("A door station: `hik.door_station`", "a-door-station-hikdoor_station"),
        ("Calls over SIP: `[sip]`", "calls-over-sip-sip"),
        ("Pourquoi un autre projet ?", "pourquoi-un-autre-projet-"),
        ("ما الذي تبدّله", "ما-الذي-تبدّله"),
        ("为什么又一个项目？", "为什么又一个项目"),  # noqa: RUF001  # Chinese punctuation
        ("Qualität", "qualität"),
    ],
)
def test_an_anchor_is_the_one_github_makes(heading: str, anchor: str) -> None:
    """Punctuation goes, code spans keep their text, accents and Arabic vowels stay."""
    assert slug(heading) == anchor
