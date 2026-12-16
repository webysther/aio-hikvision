"""The UDP ports of a call's sound and picture: any free one, or one of a fixed range.

A container without the host's network, or a firewall, lets through only the ports somebody named:
``CallServer(rtp_ports=range(40000, 40100))`` keeps every call inside them.
"""

from __future__ import annotations

import asyncio
import errno
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Callable

LAST_PORT: Final = 0xFFFF
"""The last UDP port there is: 16 bits."""


class NoFreePort(OSError):  # noqa: N818  # named as the other faults of the library
    """Every port of the range is taken: by other calls, or by another program."""


class UdpPorts:
    """Opens the UDP sockets of the calls, on any free port or in a range.

    The ports of a range are taken in turn, each after the last one given: what a peer still sends to
    the port of a call just ended does not reach the next one.
    """

    def __init__(self, ports: range | None = None) -> None:
        """Open sockets on the ports of ``ports``; on any free one when None."""
        if ports is not None and (not ports or min(ports) < 1 or max(ports) > LAST_PORT):
            msg = f"ports from 1 to {LAST_PORT} expected, not {ports}"
            raise ValueError(msg)
        self.ports = ports
        self._next = 0

    async def open[Protocol: asyncio.DatagramProtocol](
        self, protocol: Callable[[], Protocol], host: str
    ) -> tuple[asyncio.DatagramTransport, Protocol]:
        """Open a socket on an address of ours; raise :class:`NoFreePort` when the range is full."""
        loop = asyncio.get_running_loop()
        if self.ports is None:
            return await loop.create_datagram_endpoint(protocol, local_addr=(host, 0))
        for _ in self.ports:
            port = self.ports[self._next]
            self._next = (self._next + 1) % len(self.ports)
            try:
                return await loop.create_datagram_endpoint(protocol, local_addr=(host, port))
            except OSError as err:
                if err.errno != errno.EADDRINUSE:
                    raise
        msg = f"every RTP port from {min(self.ports)} to {max(self.ports)} is taken"
        raise NoFreePort(errno.EADDRINUSE, msg)
