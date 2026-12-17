"""The READMEs, for the tests that read them: README.md, and the other languages' in assets/readme/."""

from __future__ import annotations

from pathlib import Path
from typing import Final

ROOT: Final = Path(__file__).resolve().parent.parent
TRANSLATIONS: Final = ROOT / "assets/readme"
"""Where the README of each other language is: ``README.<language>.md``."""
READMES: Final = (ROOT / "README.md", *sorted(TRANSLATIONS.glob("README.*.md")))
"""The English README first, then the others by file name."""
