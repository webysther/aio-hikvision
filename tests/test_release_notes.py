"""Tests of scripts/release_notes.py: the short notes of a GitHub release, from CHANGELOG.md.

The notes keep the first sentence of each change, under the section's own headings, and link the
changelog at the release's tag for the rest. Every change of the real changelog must give a sentence,
and those of ``## [Unreleased]`` one that stands alone.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from tests.scripts import load_script

if TYPE_CHECKING:
    from pathlib import Path
    from types import ModuleType

DATE: Final = "2026-12-20"
"""The day a release is made, in the tests."""
CHANGELOG: Final = """\
# Changelog

Intro of the file.

## [Unreleased]

### Added

- `connect(sdk=True)`: ISAPI through port 8000. Details
  on the next line.
  - a sub-bullet. Left out.

  A paragraph of the change, left out.
- One sentence, on
  two lines

### Fixed

- A fix (in V3.7.3. Really). More.

## [0.2.11] - 2026-12-11

Thanks to someone. A second sentence of the intro stays.

### Fixed

- The old fix. Its details.

## [0.2.10] - 2026-12-11

## [0.2.9] - Unreleased

### Changed

- Pending. More.

[Unreleased]: https://example.com/compare/v0.2.11...HEAD
[0.2.11]: https://example.com/compare/v0.2.10...v0.2.11
"""


@pytest.fixture(scope="module")
def script() -> ModuleType:
    """Return the script, imported by path."""
    module: ModuleType = load_script("release_notes")
    return module


@pytest.fixture
def changelog(tmp_path: Path) -> Path:
    """Return a small changelog of every shape the script reads."""
    path = tmp_path / "CHANGELOG.md"
    path.write_text(CHANGELOG, encoding="utf-8")
    return path


def notes(script: ModuleType, changelog: Path, version: str) -> str:
    """Return the notes of a version of the small changelog."""
    heading, body = script.find_section(changelog.read_text(encoding="utf-8").splitlines(), version)
    rendered: str = script.render(script.parse_section(heading, body), version, DATE)
    return rendered


@pytest.mark.parametrize(
    ("text", "sentence"),
    [
        ("One sentence.", "One sentence."),
        ("No period at the end", "No period at the end"),
        ("First. Second.", "First."),
        ("Ends here.\tTab is not a space.", "Ends here.\tTab is not a space."),
        ("Is it? Yes.", "Is it?"),
        ("Wow! Yes.", "Wow!"),
        ("A device on V3.7.3 works. More.", "A device on V3.7.3 works."),
        ("`connect(..., sdk=True)`. More.", "`connect(..., sdk=True)`."),
        ("Code `a. b` stays whole. More.", "Code `a. b` stays whole."),
        ("Double ``a ` b. c`` too. More.", "Double ``a ` b. c`` too."),
        ("An open `tick. More.", "An open `tick."),
        ("A note (one. two) stays. More.", "A note (one. two) stays."),
        ("A [link. text](https://e.com/a. b) stays. More.", "A [link. text](https://e.com/a. b) stays."),
        ("An unclosed (paren. More.", "An unclosed (paren. More."),
        ("A stray ) closer. More.", "A stray ) closer."),
        ("**Bold, then cut.** More.", "**Bold, then cut.**"),
        ("**Bold. Twice.** More.", "**Bold. Twice.**"),
        ("Ends in _emphasis._ More.", "Ends in _emphasis._"),
        ("Ellipsis… stays. More.", "Ellipsis… stays."),
    ],
)
def test_first_sentence(script: ModuleType, text: str, sentence: str) -> None:
    """A sentence ends at a period followed by a space or the end, outside code, notes and links."""
    assert script.first_sentence(text) == sentence


def test_the_notes_of_a_version(script: ModuleType, changelog: Path) -> None:
    """Its intro whole, its headings in order, a sentence per change, the link to its section."""
    assert notes(script, changelog, "0.2.11") == (
        "Thanks to someone. A second sentence of the intro stays.\n"
        "\n"
        "### Fixed\n"
        "\n"
        "- The old fix.\n"
        "\n"
        "Details of each change: [CHANGELOG.md]"
        "(https://github.com/webysther/aio-hikvision/blob/v0.2.11/CHANGELOG.md#0211---2026-12-11)\n"
    )


def test_the_notes_of_the_unreleased_section(script: ModuleType, changelog: Path) -> None:
    """A change's lines join; its sub-bullets and later paragraphs stay in the changelog."""
    assert notes(script, changelog, "0.3.0") == (
        "### Added\n"
        "\n"
        "- `connect(sdk=True)`: ISAPI through port 8000.\n"
        "- One sentence, on two lines\n"
        "\n"
        "### Fixed\n"
        "\n"
        "- A fix (in V3.7.3. Really).\n"
        "\n"
        "Details of each change: [CHANGELOG.md]"
        "(https://github.com/webysther/aio-hikvision/blob/v0.3.0/CHANGELOG.md#030---2026-12-20)\n"
    )


@pytest.mark.parametrize(
    ("version", "heading"),
    [
        ("0.3.0", "## [Unreleased]"),  # no section of its own
        ("0.3.0b10", "## [Unreleased]"),
        ("0.2.11", "## [0.2.11] - 2026-12-11"),
        ("0.2.11b1", "## [0.2.11] - 2026-12-11"),  # a beta of a version takes its section
        ("0.2.10", "## [Unreleased]"),  # an empty section counts as none
        ("0.2.9", "## [0.2.9] - Unreleased"),
    ],
)
def test_the_section_of_a_version(script: ModuleType, changelog: Path, version: str, heading: str) -> None:
    """The version's section, else the unreleased one, as publish.sh dates it."""
    lines = changelog.read_text(encoding="utf-8").splitlines()
    assert script.find_section(lines, version)[0] == heading


def test_the_link_definitions_end_the_last_section(script: ModuleType, changelog: Path) -> None:
    """The links at the end of the file are not notes of the last version."""
    lines = changelog.read_text(encoding="utf-8").splitlines()
    assert script.find_section(lines, "0.2.9")[1] == ["", "### Changed", "", "- Pending. More.", ""]


def test_no_notes(script: ModuleType) -> None:
    """Neither the version nor ``## [Unreleased]`` has notes: publish.sh stops."""
    with pytest.raises(LookupError, match=r"no notes for 0\.3\.0: write them under '## \[Unreleased\]'"):
        script.find_section(["# Changelog", "", "## [Unreleased]", "", "## [0.2.0] - 2026-12-06"], "0.3.0")


@pytest.mark.parametrize("version", ["v0.3.0", "0.3", "0.3.0rc1", "0.3.0b"])
def test_an_invalid_version(script: ModuleType, version: str) -> None:
    """Only the versions publish.sh releases."""
    with pytest.raises(ValueError, match="invalid version"):
        script.release_of(version)


@pytest.mark.parametrize(
    ("heading", "version", "at_tag"),
    [
        ("## [Unreleased]", "0.3.0", f"## [0.3.0] - {DATE}"),
        ("## [0.3.0] - Unreleased", "0.3.0", f"## [0.3.0] - {DATE}"),
        ("## [Unreleased]", "0.3.0b10", "## [Unreleased]"),  # a beta leaves the changelog as it is
        ("## [0.3.0] - Unreleased", "0.3.0b10", "## [0.3.0] - Unreleased"),
        ("## [0.2.11] - 2026-12-11", "0.2.11", "## [0.2.11] - 2026-12-11"),
    ],
)
def test_the_heading_at_the_tag(script: ModuleType, heading: str, version: str, at_tag: str) -> None:
    """A stable release's commit names and dates an unreleased section; a beta's does not."""
    assert script.heading_at_tag(heading, version, DATE) == at_tag


@pytest.mark.parametrize(
    ("heading", "anchor"),
    [
        ("## [0.3.0] - 2026-12-20", "030---2026-12-20"),
        ("## [0.2.11] - 2026-12-11", "0211---2026-12-11"),
        ("## [Unreleased]", "unreleased"),
        ("## [0.3.0] - Unreleased", "030---unreleased"),
    ],
)
def test_the_anchor_of_a_heading(script: ModuleType, heading: str, anchor: str) -> None:
    """GitHub's anchor: lower case, punctuation dropped, each space a hyphen."""
    assert script.anchor(heading) == anchor


def test_main_prints_the_notes(
    script: ModuleType, changelog: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The command prints the notes publish.sh publishes, linked at the date given."""
    assert script.main(["0.3.0", "--date", DATE, "--changelog", str(changelog)]) == 0
    assert capsys.readouterr().out == notes(script, changelog, "0.3.0")


def test_main_prints_the_section(
    script: ModuleType, changelog: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """``--section`` prints the heading the notes come from, which publish.sh dates."""
    assert script.main(["0.3.0b10", "--section", "--changelog", str(changelog)]) == 0
    assert capsys.readouterr().out == "## [Unreleased]\n"


@pytest.mark.parametrize(("version", "error"), [("0.3", "invalid version"), ("0.3.0", "no notes")])
def test_main_fails_without_notes(
    script: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str], version: str, error: str
) -> None:
    """An invalid version, or a changelog without notes for it, exits 1 and says why."""
    empty = tmp_path / "CHANGELOG.md"
    empty.write_text("# Changelog\n\n## [Unreleased]\n", encoding="utf-8")
    assert script.main([version, "--changelog", str(empty)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("error: ")
    assert error in captured.err


def released_sections(script: ModuleType) -> list[str]:
    """Return the headings of every section of the real changelog."""
    lines = script.CHANGELOG.read_text(encoding="utf-8").splitlines()
    return [line for line in lines if line.startswith("## [")]


def test_every_change_of_the_changelog_has_a_first_sentence(script: ModuleType) -> None:
    """Each change of each section of the real changelog gives a sentence, and its notes the link."""
    lines = script.CHANGELOG.read_text(encoding="utf-8").splitlines()
    for heading in released_sections(script):
        version = "0.0.0" if heading == script.UNRELEASED else heading.split("]")[0].removeprefix("## [")
        found, body = script.find_section(lines, version)
        section = script.parse_section(found, body)
        changes = [line for line in body if line.startswith("- ")]
        sentences = [sentence for group in section.groups for sentence in group.sentences]
        assert len(sentences) == len(changes), heading
        assert all(sentence.strip() for sentence in sentences), heading
        assert script.render(section, version, DATE).endswith(")\n")


def test_the_unreleased_changes_open_with_a_sentence(script: ModuleType) -> None:
    """The notes keep only the first sentence of a change: it says what changed, and ends as one."""
    lines = script.CHANGELOG.read_text(encoding="utf-8").splitlines()
    if script.UNRELEASED not in lines:
        pytest.skip("no unreleased section")
    section = script.parse_section(*script.find_section(lines, "0.0.0"))
    unfinished = [
        sentence
        for group in section.groups
        for sentence in group.sentences
        if not sentence.rstrip("*_").endswith(tuple(script.SENTENCE_ENDS))
    ]
    assert unfinished == []
