"""What other Hikvision projects publish in their tests and what their clients read, against this library.

The answers of the MIT projects are copied in ``tests/fixtures/upstream`` (each folder with its
license); hikvision_next's, which has no license, are read at test time from its clone at the
commit of ``tests/clones.py`` (``scripts/clone_projects.py``). What the other projects' clients
read from the library's fake devices is recorded here too, as ordinary tests: their code is not
run, the parity tests are kept for the libraries the extra ``shim`` stands in for.
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

from aiohikvision.isapi.wire.xmlview import XmlNode, parse

FIXTURES: Final = Path(__file__).parents[1] / "fixtures" / "upstream"
"""The answers copied from the MIT projects, a folder each."""


def fixture(project: str, name: str) -> bytes:
    """Return a copied answer, byte for byte."""
    return (FIXTURES / project / name).read_bytes()


def document(project: str, name: str) -> XmlNode:
    """Return a copied XML answer, parsed."""
    return parse(fixture(project, name))
