"""Clone the projects some tests read (tests/clones.py) at their pinned commits, or move them there.

Run from the repository root::

    python scripts/clone_projects.py           # into PARITY_SOURCES, else a folder of the user's cache
    python scripts/clone_projects.py FOLDER    # into FOLDER

Each clone is left detached at its commit, fetched again only when it lacks it: run the script
again after a pin moves. A folder that is not a clone it made (a link to a working copy, a
clone of another repository) is refused, never changed.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tests.clones import CLONES, FOLDER, Clone  # noqa: E402  # the repository root first

if TYPE_CHECKING:
    from collections.abc import Sequence


class RefusedError(Exception):
    """A folder in the way that is not a clone of the project: the script never changes it."""


def git(*arguments: str | Path) -> str:
    """Run git with ``arguments`` and return what it printed; raise on failure."""
    # git from PATH, with only the folders and commits of tests/clones.py
    done = subprocess.run(["git", *map(str, arguments)], check=True, capture_output=True, text=True)  # noqa: S603, S607
    return done.stdout.strip()


def origin(path: Path) -> str | None:
    """Return where the clone at ``path`` was cloned from, None when it has no origin."""
    try:
        return git("-C", path, "remote", "get-url", "origin")
    except subprocess.CalledProcessError:
        return None


def has_commit(path: Path, commit: str) -> bool:
    """Tell whether the clone at ``path`` holds ``commit`` already."""
    try:
        git("-C", path, "cat-file", "-e", f"{commit}^{{commit}}")
    except subprocess.CalledProcessError:
        return False
    return True


def place(clone: Clone, folder: Path) -> Path:
    """Put ``clone`` in ``folder``, checked out at its commit, and return where it is."""
    path = folder / clone.folder
    if path.is_symlink():
        msg = f"{path} is a link (to a working copy?): remove it, the script makes its own clone"
        raise RefusedError(msg)
    if not path.exists():
        git("clone", "--quiet", "--filter=blob:none", "--no-checkout", clone.url, path)
    elif not (path / ".git").is_dir():
        msg = f"{path} is not a clone: remove it"
        raise RefusedError(msg)
    elif origin(path) != clone.url:
        msg = f"{path} is not a clone of {clone.url}: remove it"
        raise RefusedError(msg)
    elif not has_commit(path, clone.commit):
        git("-C", path, "fetch", "--quiet", "--tags", "origin")
    git("-C", path, "checkout", "--quiet", "--detach", clone.commit)
    return path


def main(argv: Sequence[str] | None = None) -> int:
    """Clone every project of tests/clones.py at its commit."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "folder", nargs="?", type=Path, default=FOLDER, help=f"where the clones go (default: {FOLDER})"
    )
    arguments = parser.parse_args(argv)
    arguments.folder.mkdir(parents=True, exist_ok=True)
    for clone in CLONES.values():
        try:
            path = place(clone, arguments.folder)
        except RefusedError as error:
            print(f"error: {error}", file=sys.stderr)  # noqa: T201
            return 1
        except subprocess.CalledProcessError as error:
            print(f"error: {clone.repository}: {error.stderr.strip()}", file=sys.stderr)  # noqa: T201
            return 1
        print(f"{clone.repository} at {clone.commit[:7]}: {path}")  # noqa: T201
    return 0


if __name__ == "__main__":
    sys.exit(main())
