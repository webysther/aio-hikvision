"""What other Hikvision projects publish in their tests, fed to this library's parsers and services.

The answers of the MIT projects are copied in ``tests/fixtures/upstream`` (each folder with its
license); hikvision_next's, which has no license, are read from a clone of it at test time.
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
