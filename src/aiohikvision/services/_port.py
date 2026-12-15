"""What goes through port 8000 only: the link that reaches it, or why there is none.

The commands themselves are in :mod:`aiohikvision.sdk`, imported where they are sent: that package needs
its extra, and a device over HTTP must work without it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

from aiohikvision.isapi.wire.faults import Unsupported

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.sdk.link import SdkLink


def through_port(link: IsapiLink) -> SdkLink | None:
    """Return the link as the one of port 8000; None when it goes over HTTP."""
    return cast("SdkLink", link) if link.speaks_sdk else None


def port_of(link: IsapiLink, what: str) -> SdkLink:
    """Return the link of port 8000, for what no ISAPI request is known to do."""
    port = through_port(link)
    if port is None:
        msg = f"{what} goes through port 8000 only: connect with sdk=True (aiohikvision[sdk])"
        raise Unsupported(msg)
    return port
