"""The address of another server in a document of a device (a time server, a log server).

Those documents name it the same way: ``addressingFormatType`` says which of ``hostName``,
``ipAddress`` and ``ipv6Address`` counts.
"""

from __future__ import annotations

import ipaddress
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.xmlview import XmlNode

FORMAT: Final = "addressingFormatType"
PORT: Final = "portNo"
_NAME: Final = "hostName"
_ADDRESSES: Final = ("ipAddress", "ipv6Address")
_UNSET: Final = frozenset({"0.0.0.0", "::", "0:0:0:0:0:0:0:0"})  # noqa: S104 - read, never bound to
"""What a device writes in the address it does not use."""


def parse_host(node: XmlNode) -> str | None:
    """Return the host name or the IP address a document points at; None when it has neither."""
    addresses = [address for name in _ADDRESSES if (address := node.text(name)) and address not in _UNSET]
    found = [node.text(_NAME), *addresses]
    if (node.text(FORMAT) or "").lower() != "hostname":
        found = [*addresses, node.text(_NAME)]
    return next((host for host in found if host), None)


def host_elements(host: str) -> dict[str, str]:
    """Return the elements that point a document at a host name or an IP address."""
    try:
        version = ipaddress.ip_address(host).version
    except ValueError:
        return {FORMAT: "hostname", _NAME: host}
    return {FORMAT: "ipaddress", _ADDRESSES[0] if version == 4 else _ADDRESSES[1]: host}  # noqa: PLR2004 - IPv4
