"""Ports nobody has, for the tests that have to name one before they open it."""

from __future__ import annotations

import os
import socket
from typing import Final

HOST: Final = "127.0.0.1"
FIRST: Final = 20000
"""Below the ports Linux and macOS give to who asks for any (32768 and 49152 on)."""
PER_WORKER: Final = 100
"""How many ports each process of pytest-xdist has: none is another's."""


def free_ports(count: int, kind: socket.SocketKind = socket.SOCK_DGRAM) -> range:
    """Return ports in a row that nobody has now, and no other test running will take."""
    worker = int(os.environ.get("PYTEST_XDIST_WORKER", "gw0").removeprefix("gw"))
    start = FIRST + worker * PER_WORKER
    for first in range(start, start + PER_WORKER - count + 1, count):
        if all(_is_free(port, kind) for port in range(first, first + count)):
            return range(first, first + count)
    msg = f"no {count} free ports in a row from {start}"
    raise OSError(msg)


def _is_free(port: int, kind: socket.SocketKind) -> bool:
    """Say whether a port can be opened now."""
    with socket.socket(socket.AF_INET, kind) as probe:
        try:
            probe.bind((HOST, port))
        except OSError:
            return False
    return True
