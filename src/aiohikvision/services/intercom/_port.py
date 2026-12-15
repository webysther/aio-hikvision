"""The call of an intercom through port 8000, when the device has no ISAPI request for it.

The commands themselves are in :mod:`aiohikvision.sdk`, imported where they are sent: that package needs
its extra, and a device over HTTP must work without it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from aiohikvision.isapi.wire.faults import DeviceRejected, Forbidden, Unsupported
from aiohikvision.services._port import through_port
from aiohikvision.services.intercom import call_signal, capabilities
from aiohikvision.services.intercom.call_status import CallStatus

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.services.intercom.call_signal import CallCommand


async def read_call_status(link: IsapiLink) -> CallStatus | None:
    """Read where the device's call stands, with the port's command when ISAPI does not say."""
    status = CallStatus.of(await capabilities.read_call_status(link))
    port = through_port(link)
    if status is not None or port is None:
        return status
    from aiohikvision.sdk import calls  # noqa: PLC0415  # needs [sdk]

    try:
        return await calls.read_call_status(port)
    except (Unsupported, Forbidden, DeviceRejected):
        return None


async def send_call_signal(link: IsapiLink, command: CallCommand) -> None:
    """Send the call a command, with the port's own when the device has no ISAPI request for it."""
    try:
        await call_signal.send_call_signal(link, command)
    except Unsupported:
        port = through_port(link)
        if port is None:
            raise
        from aiohikvision.sdk import calls  # noqa: PLC0415  # needs [sdk]

        await calls.send_call_signal(port, command)
