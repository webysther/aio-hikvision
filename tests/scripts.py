"""The scripts of scripts/, imported by path for their tests: they are not part of the package."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any, Final

SCRIPTS: Final = Path(__file__).parents[1] / "scripts"


def load_script(name: str) -> Any:  # noqa: ANN401 (a script loaded by path)
    """Import ``scripts/<name>.py`` as the module ``name``."""
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # where its dataclasses find their module
    spec.loader.exec_module(module)
    return module
