"""The distributions PyPI gets: the wheel holds the package, the sdist what the wheel is built from.

Both are built as the release builds them (``python -m build``): the sdist from the repository,
then the wheel from the sdist, here in-process with hatchling's builders, without the network. The
tests stay out of the sdist: they need the repository (its docs, the READMEs of each language, the
scripts), and pip and Home Assistant install the wheel.
"""

from __future__ import annotations

import tarfile
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Final

import pytest
from hatchling.builders.sdist import SdistBuilder
from hatchling.builders.wheel import WheelBuilder

from aiohikvision import __version__

ROOT: Final = Path(__file__).resolve().parent.parent

PROJECT: Final = f"aiohikvision-{__version__}"
"""The folder of the sdist, and the name of the wheel's dist-info."""

SDIST_FILES: Final = frozenset(
    {"README.md", "CHANGELOG.md", "LICENSE", "pyproject.toml", "PKG-INFO", ".gitignore"}
)
"""The files of the sdist besides the package: those pyproject.toml includes, then those hatchling
always adds: pyproject.toml, PKG-INFO (the metadata) and .gitignore, by which a build from the sdist
leaves out what one from the repository does."""

DIST_INFO: Final = frozenset({"METADATA", "WHEEL", "RECORD", "licenses/LICENSE"})
"""The files of the wheel's dist-info: the license under licenses/, and no entry point."""

TYPED: Final = "aiohikvision/py.typed"
"""The package's only file that is not Python: the marker of its type hints (PEP 561)."""


@dataclass(frozen=True)
class Wheel:
    """The files of a wheel, by their path in it, and its RECORD."""

    members: frozenset[str]
    record: bytes
    """The sha256 and size of every other file: equal RECORDs are equal contents."""


@dataclass(frozen=True)
class Members:
    """The files of each distribution, by their path in it."""

    sdist: frozenset[str]
    """The sdist's, built from the repository, without their folder."""
    wheel: Wheel
    """The wheel built from the sdist, as the release builds it."""
    wheel_of_the_repository: Wheel
    """The wheel built from the repository, as ``pip install .`` builds it."""


def build_sdist(root: Path, folder: Path) -> Path:
    """Build the sdist of a project into a folder, as hatchling's ``build_sdist`` hook does."""
    return Path(next(SdistBuilder(str(root)).build(directory=str(folder), versions=["standard"])))


def build_wheel(root: Path, folder: Path) -> Path:
    """Build the wheel of a project into a folder, as hatchling's ``build_wheel`` hook does."""
    return Path(next(WheelBuilder(str(root)).build(directory=str(folder), versions=["standard"])))


def read_wheel(wheel: Path) -> Wheel:
    """Return the paths of a wheel's files, and its RECORD."""
    with zipfile.ZipFile(wheel) as archive:
        return Wheel(
            members=frozenset(archive.namelist()),
            record=archive.read(f"{PROJECT}.dist-info/RECORD"),
        )


def is_package_file(name: str) -> bool:
    """Whether a path of the package is Python or its py.typed: no document nor image ships."""
    return name.endswith(".py") or name == TYPED


@pytest.fixture(scope="module")
def members(tmp_path_factory: pytest.TempPathFactory) -> Members:
    """Build the sdist, the wheel from it, and the wheel of the repository."""
    folder: Path = tmp_path_factory.mktemp("distributions")
    with tarfile.open(build_sdist(ROOT, folder / "sdist")) as sdist:
        sdist_members = sdist.getnames()
        sdist.extractall(folder / "unpacked", filter="data")
    return Members(
        sdist=frozenset(name.removeprefix(f"{PROJECT}/") for name in sdist_members),
        wheel=read_wheel(build_wheel(folder / "unpacked" / PROJECT, folder / "wheel")),
        wheel_of_the_repository=read_wheel(build_wheel(ROOT, folder / "repository")),
    )


def test_the_sdist_holds_the_package_and_what_says_what_it_is(members: Members) -> None:
    """Neither the tests nor the README.md of another folder: src/aiohikvision and the files named."""
    package = {name for name in members.sdist if name.startswith("src/aiohikvision/")}
    assert f"src/{TYPED}" in package
    assert {name for name in package if not is_package_file(name.removeprefix("src/"))} == set()
    assert members.sdist - package == SDIST_FILES


def test_the_wheel_holds_the_package_and_its_metadata(members: Members) -> None:
    """The package, Python and its py.typed, and a dist-info with the license under licenses/."""
    package = {name for name in members.wheel.members if name.startswith("aiohikvision/")}
    assert TYPED in package
    assert {name for name in package if not is_package_file(name)} == set()
    assert members.wheel.members - package == {f"{PROJECT}.dist-info/{name}" for name in DIST_INFO}


def test_the_sdist_keeps_all_that_the_wheel_needs(members: Members) -> None:
    """The wheel built from the sdist is the repository's, file by file, and holds the sdist's package."""
    assert members.wheel.members == members.wheel_of_the_repository.members
    assert members.wheel.record == members.wheel_of_the_repository.record
    package = {name.removeprefix("src/") for name in members.sdist if name.startswith("src/aiohikvision/")}
    assert package == {name for name in members.wheel.members if name.startswith("aiohikvision/")}
