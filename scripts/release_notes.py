"""Write the notes of a GitHub release from CHANGELOG.md: the first sentence of each change.

Run from anywhere (publish.sh runs it)::

    python scripts/release_notes.py 0.3.0 --date 2026-12-20   # the notes of a release
    python scripts/release_notes.py 0.3.0b10 --section        # the heading the notes come from

The changelog explains each change for its users, often at length; a release's notes only list what
changed, so that they read at a glance. They hold the version's intro paragraph, if it has one (a
summary or thanks, kept whole), then the section's own headings (``### Added``, ``### Fixed``…) in
their order, each change reduced to its first sentence, and end with a link to the changelog at the
release's tag, anchored to the version's heading, for the rest. Every change of the changelog opens
with a sentence that stands alone for that reason.

The notes come from the ``## [VERSION]`` section, or from ``## [Unreleased]`` when it has none (a beta
leaves the changelog as it is). The link is pinned to the tag, whose changelog has the heading as
publish.sh's release commit leaves it: a stable release names and dates ``## [Unreleased]`` or
``## [X.Y.Z] - Unreleased`` as ``## [X.Y.Z] - DATE``, so the anchor is the one of that heading.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Sequence

CHANGELOG: Final = Path(__file__).parents[1] / "CHANGELOG.md"
# Where the changelog is read at a release's tag (the repository of pyproject.toml's urls)
REPOSITORY: Final = "https://github.com/webysther/aio-hikvision"
UNRELEASED: Final = "## [Unreleased]"
# A version publish.sh releases: X.Y.Z, or X.Y.ZbN for a beta of X.Y.Z
VERSION: Final = re.compile(r"(?P<release>\d+\.\d+\.\d+)(?:b\d+)?")
# Where a section ends: the next version's heading, or the link definitions at the end of the file
SECTION_END: Final = re.compile(r"## \[|\[[^\]]+\]: ")
GROUP_PREFIX: Final = "### "
BULLET_PREFIX: Final = "- "
# The indentation of a bullet's continuation lines and of its sub-bullets
BULLET_INDENT: Final = "  "
SENTENCE_ENDS: Final = ".!?"
# What opens and closes a part whose sentence ends do not count: a parenthesis, a link's text
OPENERS: Final = "(["
CLOSERS: Final = ")]"
STRONG: Final = "**"
# Emphasis that may close right after a sentence's end (``**It was never tried.**``)
EMPHASIS: Final = "*_"
# What GitHub drops of a heading's text to make its anchor: all but letters, digits, _, - and spaces
NOT_IN_ANCHOR: Final = re.compile(r"[^\w\- ]")


@dataclass
class Group:
    """A ``### `` heading of a section, its lines and the first sentences of its changes."""

    heading: str
    lines: list[str] = field(default_factory=list)
    sentences: list[str] = field(default_factory=list)


@dataclass
class Section:
    """A version's section of the changelog, as its release notes keep it."""

    heading: str
    intro: list[str] = field(default_factory=list)
    groups: list[Group] = field(default_factory=list)


def find_section(lines: Sequence[str], version: str) -> tuple[str, list[str]]:
    """Find the heading and lines of the section the notes of ``version`` come from, as publish.sh does.

    The version's own section (``## [X.Y.Z]``, dated or not, also for a beta of X.Y.Z), else
    ``## [Unreleased]``; a section without any text counts as none. Raises ``LookupError`` when
    neither has notes.
    """
    release = release_of(version)
    for prefix in (f"## [{release}]", UNRELEASED):
        start = next((index for index, line in enumerate(lines) if line.startswith(prefix)), None)
        if start is None:
            continue
        body: list[str] = []
        for line in lines[start + 1 :]:
            if SECTION_END.match(line):
                break
            body.append(line)
        if any(line.strip() for line in body):
            return lines[start], body
    message = f"{CHANGELOG.name} has no notes for {version}: write them under '{UNRELEASED}'"
    raise LookupError(message)


def release_of(version: str) -> str:
    """Return the X.Y.Z a version releases (that of its betas too); ``ValueError`` for another."""
    match = VERSION.fullmatch(version)
    if match is None:
        message = f"invalid version '{version}', expected X.Y.Z or X.Y.ZbN (e.g. 0.2.0 or 0.2.0b1)"
        raise ValueError(message)
    return match["release"]


def parse_section(heading: str, body: Sequence[str]) -> Section:
    """Read a section: its intro paragraphs, kept whole, then each group's changes, a sentence each."""
    section = Section(heading)
    for line in body:
        if line.startswith(GROUP_PREFIX):
            section.groups.append(Group(line))
        elif section.groups:
            section.groups[-1].lines.append(line)
        else:
            section.intro.append(line)
    section.intro = "\n".join(section.intro).strip("\n").splitlines()
    for group in section.groups:
        group.sentences = [first_sentence(lead) for lead in leads(group.lines)]
    return section


def leads(lines: Sequence[str]) -> list[str]:
    """Return the first paragraph of each change of a group, its lines joined with spaces.

    A change is a top-level bullet; its first paragraph ends at a blank line or a sub-bullet. A
    paragraph of a group outside its bullets is left out, as the details of a change are.
    """
    paragraphs: list[list[str]] = []
    reading = False  # whether the line belongs to the first paragraph of the last change
    for line in lines:
        text = line.strip()
        if line.startswith(BULLET_PREFIX):
            paragraphs.append([line.removeprefix(BULLET_PREFIX).strip()])
            reading = True
        elif reading and line.startswith(BULLET_INDENT) and text and not text.startswith(BULLET_PREFIX):
            paragraphs[-1].append(text)
        else:
            reading = False
    return [" ".join(paragraph) for paragraph in paragraphs]


def first_sentence(text: str) -> str:
    """Return the text up to the end of its first sentence, or all of it when it has only one.

    A sentence ends at a period (or ``!``, ``?``) followed by a space or by the end, outside code,
    parentheses and links, so that ``V3.7.3``, ``connect(...)`` or a link's address never cut it, and
    what it keeps is valid markdown: emphasis that closes right after the period is kept with it.
    """
    depth = 0
    strong = False
    index = 0
    while index < len(text):
        character = text[index]
        if character == "`":
            index = skip_code(text, index)
            continue
        if text.startswith(STRONG, index):
            strong = not strong
            index += len(STRONG)
            continue
        if character in OPENERS:
            depth += 1
        elif character in CLOSERS:
            depth = max(depth - 1, 0)
        elif character in SENTENCE_ENDS and depth == 0:
            end = index + 1
            closing = strong
            while end < len(text) and text[end] in EMPHASIS:
                end += 1
            if text.count(STRONG, index + 1, end) % 2:
                closing = not closing
            if not closing and (end == len(text) or text[end] == " "):
                return text[:end]
        index += 1
    return text


def skip_code(text: str, start: int) -> int:
    """Return where the code span opened at ``start`` ends, or where its backticks end when none closes it.

    A span opened by N backticks closes at the next run of exactly N, as in CommonMark.
    """
    ticks = len(text[start:]) - len(text[start:].lstrip("`"))
    opening = start + ticks
    closing = re.compile(rf"(?<!`)`{{{ticks}}}(?!`)").search(text, opening)
    return opening if closing is None else closing.end()


def heading_at_tag(heading: str, version: str, date: str) -> str:
    """Return the section's heading in the changelog of the release's tag.

    publish.sh's release commit names and dates an unreleased section for a stable release, and
    leaves the changelog as it is for a beta.
    """
    release = release_of(version)
    if release == version and heading in {UNRELEASED, f"## [{release}] - Unreleased"}:
        return f"## [{release}] - {date}"
    return heading


def anchor(heading: str) -> str:
    """Return the anchor GitHub gives a heading: its text in lower case, no punctuation, spaces as -.

    ``## [0.3.0] - 2026-12-20`` is ``030---2026-12-20``; the brackets go whether GitHub makes the
    version a link (a definition at the end of the file) or not.
    """
    text = heading.lstrip("#").strip().lower()
    return NOT_IN_ANCHOR.sub("", text).replace(" ", "-")


def details_link(version: str, heading: str) -> str:
    """Link the changelog at the release's tag, at the version's section."""
    return f"{REPOSITORY}/blob/v{version}/{CHANGELOG.name}#{anchor(heading)}"


def render(section: Section, version: str, date: str) -> str:
    """Write the release notes, in markdown."""
    blocks: list[str] = []
    if section.intro:
        blocks.append("\n".join(section.intro))
    blocks.extend(
        group.heading + "\n\n" + "\n".join(BULLET_PREFIX + sentence for sentence in group.sentences)
        for group in section.groups
        if group.sentences
    )
    link = details_link(version, heading_at_tag(section.heading, version, date))
    blocks.append(f"Details of each change: [{CHANGELOG.name}]({link})")
    return "\n\n".join(blocks) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    """Print the notes of a release, or the heading of the section they come from."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("version", help="X.Y.Z, or X.Y.ZbN for a beta")
    parser.add_argument(
        "--date",
        default=datetime.now().astimezone().date().isoformat(),
        help="the date publish.sh gives an unreleased section of a stable release (today)",
    )
    parser.add_argument("--section", action="store_true", help="print the heading of the section")
    parser.add_argument("--changelog", type=Path, default=CHANGELOG, help=argparse.SUPPRESS)
    arguments = parser.parse_args(argv)
    lines = arguments.changelog.read_text(encoding="utf-8").splitlines()
    try:
        heading, body = find_section(lines, arguments.version)
    except (LookupError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    if arguments.section:
        print(heading)
    else:
        section = parse_section(heading, body)
        print(render(section, arguments.version, arguments.date), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
