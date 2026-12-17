"""What the tests of the other projects' answers share: a fake device served on localhost."""

from __future__ import annotations

from tests.fakes.served import Serve, device_certificate, serve

__all__ = ["Serve", "device_certificate", "serve"]
