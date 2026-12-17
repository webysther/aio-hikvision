"""What the parity tests share: the fake device served on localhost, over a real socket."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.fakes.served import Serve, device_certificate, serve

__all__ = ["Serve", "device_certificate", "serve"]


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Let the projects leave their own sockets to the garbage collector, as they do outside tests."""
    for item in items:
        if item.path.is_relative_to(Path(__file__).parent):
            item.add_marker(pytest.mark.filterwarnings("ignore::ResourceWarning"))
            item.add_marker(pytest.mark.filterwarnings("ignore::pytest.PytestUnraisableExceptionWarning"))
