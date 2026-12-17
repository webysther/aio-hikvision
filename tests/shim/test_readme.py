"""The imports the README gives for the stand-ins."""

from __future__ import annotations

import re
from importlib import import_module
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
IMPORT = re.compile(r"`from (aiohikvision\.shim\.[\w.]+) import (\w+)`")


@pytest.mark.parametrize("readme", sorted(ROOT.glob("README*.md")), ids=lambda path: path.name)
def test_every_import_exists(readme: Path) -> None:
    """One for each library, in every language."""
    imports = IMPORT.findall(readme.read_text(encoding="utf-8"))
    assert len(imports) == 2
    for module, name in imports:
        assert hasattr(import_module(module), name)
