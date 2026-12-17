"""The other projects some tests read from a clone, each at a pinned commit, and where the clones are.

The parity tests run the clients of hikvision and hikconnect, the libraries the extra ``shim``
stands in for, and tests/upstream reads hikvision_next's device dumps, which have no license and
are never copied here. ``python scripts/clone_projects.py`` clones each project at its commit
into the folder of ``PARITY_SOURCES``, by default one of the user's cache that nothing else
touches: a working copy moved to another branch would fail the tests for no fault of the
library. Without its clone a test is skipped; with a clone at another commit it fails, saying
to run the script. A module that reads a clone as it is imported skips without it there
(:func:`cloned`), and checks the commit in each test (:func:`pinned`): a failure at import is an
error of the collection, which stops the whole run, the other modules' tests included.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Final

import pytest

FOLDER: Final = Path(
    os.environ.get("PARITY_SOURCES")
    or Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "aiohikvision" / "parity-sources"
)
"""The folder of the clones, one folder each: ``PARITY_SOURCES``, else one in the user's cache."""
GITHUB: Final = "https://github.com"
"""Where the projects' repositories are."""
SCRIPT: Final = "scripts/clone_projects.py"
"""What puts the clones in place, as the messages of a missing or moved one name it."""


@dataclass(frozen=True)
class Clone:
    """A project cloned for the tests: its folder, its repository and the commit it is read at."""

    folder: str
    """The folder in :data:`FOLDER`, named as the repository (hikvision 0.4: ``hikvision-0.4``)."""
    repository: str
    """Its owner and name on GitHub."""
    commit: str
    """The commit it is read at, in full."""

    @property
    def path(self) -> Path:
        """Return where the clone is."""
        return FOLDER / self.folder

    @property
    def url(self) -> str:
        """Return the repository's address, to clone it from."""
        return f"{GITHUB}/{self.repository}.git"


CLONES: Final = {
    clone.folder: clone
    for clone in (
        # 2.0.4, the last release, with the fixes after its tag (v2.0.4-5, 2024-06-12): among them
        # the Content-Type header as a string, which the requests of today needs
        Clone("hikvision", "fbradyirl/hikvision", "be8f72badcac93b98498df3688da4f50cd3e957b"),
        # 0.4, the release Home Assistant core's hikvisioncam pins: the tag 0.4 of the same repository
        Clone("hikvision-0.4", "fbradyirl/hikvision", "d909d7b8e728d14f2bd41e685e73e7fe16f914bc"),
        # Its last commit under the MIT license: the next one is under the AGPL
        Clone("hikconnect", "tomasbedrich/hikconnect", "460a71968d206e609de581f45e43337593aadd2c"),
        # The commit docs/coverage.md read; its device dumps are read where they are
        Clone("hikvision_next", "maciej-or/hikvision_next", "d908d709890d3d4409bea606ebc3309b21070b60"),
    )
}
"""Each clone, by its folder."""


def head(path: Path) -> str | None:
    """Return the commit a clone has checked out; None for no clone, or for one on a branch."""
    try:
        text = (path / ".git" / "HEAD").read_text(encoding="ascii").strip()
    except OSError:
        return None
    return None if text.startswith("ref:") else text


def cloned(folder: str) -> Path:
    """Return the clone of ``folder``, whatever its commit: skip without it, the whole module at import."""
    clone = CLONES[folder]
    if not clone.path.is_dir():
        pytest.skip(f"no clone of {clone.repository} in {FOLDER}: run {SCRIPT}", allow_module_level=True)
    return clone.path


def pinned(folder: str) -> Path:
    """Return the clone of ``folder`` at its commit: skip the test without it, fail it at another one.

    Called in a test, never at import: there the failure would stop the whole run.
    """
    clone = CLONES[folder]
    cloned(folder)
    if head(clone.path) != clone.commit:
        pytest.fail(f"{clone.path} is not {clone.repository} at {clone.commit[:7]}: run {SCRIPT}")
    return clone.path
