"""The clones some tests read (tests/clones.py) and scripts/clone_projects.py, on local repositories."""

from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest

from tests import clones
from tests.clones import Clone, cloned, head, pinned

if TYPE_CHECKING:
    from collections.abc import Callable

SCRIPT = Path(__file__).parent.parent / "scripts" / "clone_projects.py"


def load_script() -> Any:  # noqa: ANN401  # a module loaded from its file
    """Import scripts/clone_projects.py, which is no package."""
    spec = importlib.util.spec_from_file_location("clone_projects", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def git(*arguments: str | Path) -> str:
    """Run git as a test author, who needs a name and an address to commit."""
    command = ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", *map(str, arguments)]
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout.strip()  # noqa: S603


@pytest.fixture
def remote(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[str, str]:
    """Serve ``owner/project`` from a local folder, with two commits; return them, the first first."""
    origin = tmp_path / "remotes" / "owner" / "project.git"
    git("init", "--quiet", origin)
    commits = []
    for text in ("first", "second"):
        (origin / "file.txt").write_text(text, encoding="utf-8")
        git("-C", origin, "add", "file.txt")
        git("-C", origin, "commit", "--quiet", "-m", text)
        commits.append(git("-C", origin, "rev-parse", "HEAD"))
    monkeypatch.setattr(clones, "GITHUB", (tmp_path / "remotes").as_uri())
    return commits[0], commits[1]


def test_a_project_is_cloned_at_its_commit_and_moved_when_its_pin_moves(
    remote: tuple[str, str], tmp_path: Path
) -> None:
    """The clone is detached at the pinned commit, and follows the pin when it moves."""
    script = load_script()
    first, second = remote
    folder = tmp_path / "clones"
    folder.mkdir()
    path = script.place(Clone("project", "owner/project", first), folder)
    assert head(path) == first
    assert (path / "file.txt").read_text(encoding="utf-8") == "first"
    script.place(Clone("project", "owner/project", second), folder)
    assert head(path) == second


@pytest.mark.parametrize(
    "make",
    [
        pytest.param(lambda path, target: path.symlink_to(target, target_is_directory=True), id="a link"),
        pytest.param(lambda path, _target: path.mkdir(), id="a folder"),
        pytest.param(lambda path, _target: git("init", "--quiet", path), id="another repository"),
    ],
)
def test_a_folder_that_is_not_its_clone_is_never_changed(
    remote: tuple[str, str], tmp_path: Path, make: Callable[[Path, Path], object]
) -> None:
    """A link to a working copy, a plain folder or a clone of another repository is refused as is."""
    script = load_script()
    folder = tmp_path / "clones"
    folder.mkdir()
    working_copy = tmp_path / "working-copy"
    working_copy.mkdir()
    make(folder / "project", working_copy)
    with pytest.raises(script.RefusedError):
        script.place(Clone("project", "owner/project", remote[0]), folder)
    assert not list(working_copy.iterdir())


def test_the_script_clones_every_project_or_says_what_is_in_the_way(
    remote: tuple[str, str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """It exits 0 once every clone is in place, and 1 with the reason when one is refused."""
    script = load_script()
    monkeypatch.setattr(script, "CLONES", {"project": Clone("project", "owner/project", remote[1])})
    folder = tmp_path / "clones"
    assert script.main([str(folder)]) == 0
    assert head(folder / "project") == remote[1]
    assert "owner/project at" in capsys.readouterr().out
    monkeypatch.setattr(script, "CLONES", {"project": Clone("project", "owner/other", remote[1])})
    assert script.main([str(folder)]) == 1
    assert "is not a clone of" in capsys.readouterr().err
    monkeypatch.setattr(script, "CLONES", {"missing": Clone("missing", "owner/missing", remote[1])})
    assert script.main([str(folder)]) == 1
    assert "owner/missing" in capsys.readouterr().err


def test_a_test_is_skipped_without_its_clone_and_fails_with_one_at_another_commit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Only a clone at its commit is read: a moved one would make a difference of the library's.

    At import, only the clone is looked for: the commit is checked in each test.
    """
    monkeypatch.setattr(clones, "FOLDER", tmp_path)
    commit = clones.CLONES["hikconnect"].commit
    with pytest.raises(pytest.skip.Exception, match="clone_projects"):
        cloned("hikconnect")
    with pytest.raises(pytest.skip.Exception, match="clone_projects"):
        pinned("hikconnect")
    (tmp_path / "hikconnect" / ".git").mkdir(parents=True)
    (tmp_path / "hikconnect" / ".git" / "HEAD").write_text("ref: refs/heads/master\n", encoding="ascii")
    assert cloned("hikconnect") == tmp_path / "hikconnect"
    with pytest.raises(pytest.fail.Exception, match="clone_projects"):
        pinned("hikconnect")
    (tmp_path / "hikconnect" / ".git" / "HEAD").write_text(f"{commit}\n", encoding="ascii")
    assert pinned("hikconnect") == tmp_path / "hikconnect"
