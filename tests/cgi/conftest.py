"""What the CGI tests share: the fake device of the ISAPI tests, served on localhost."""

from __future__ import annotations

from tests.isapi.conftest import serve

__all__ = ["serve"]
