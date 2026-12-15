"""The commands of a video intercom's call: ``/ISAPI/VideoIntercom/callSignal``.

``PUT /ISAPI/VideoIntercom/callSignal?format=json`` with ``{"CallSignal": {"cmdType": ...}}``
answers, rejects or hangs up the call the device is in; its capabilities
(``callSignal/capabilities?format=json``) list the commands it takes in ``cmdType``'s ``@opt``.

It is the indoor station's call that these commands move: an indoor station lists ``answer``,
``reject``, ``bellTimeout``, ``hangUp`` and ``deviceOnCall`` (the Hikvision Doorbell add-on,
which sends them to indoor stations). A door station lists them too (a DS-KD8003, V3.7.3, all
seven) but is reported to accept them and do nothing: its calls are answered over SIP
(``aiohikvision.sip``), or by its indoor station.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Final

from aiohikvision.models._coded import CodedEnum, coded
from aiohikvision.services.intercom._json import block

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink

CALL_SIGNAL_PATH: Final = "/ISAPI/VideoIntercom/callSignal?format=json"
CALL_SIGNAL_CAPABILITIES_PATH: Final = "/ISAPI/VideoIntercom/callSignal/capabilities?format=json"


@coded(REQUEST=1, CANCEL=2, ANSWER=3, REJECT=4, BELL_TIMEOUT=5, HANG_UP=6, DEVICE_ON_CALL=7)
class CallCommand(CodedEnum):
    """A command of a call (``cmdType``)."""

    REQUEST = "request"
    """Ask for a call."""
    CANCEL = "cancel"
    """Cancel a call asked for, before it is answered."""
    ANSWER = "answer"
    """Answer the call that rings."""
    REJECT = "reject"
    """Refuse the call that rings."""
    BELL_TIMEOUT = "bell_timeout"
    """The callee rang too long without answering."""
    HANG_UP = "hang_up"
    """End the call in progress."""
    DEVICE_ON_CALL = "device_on_call"
    """The device is busy in another call."""

    @property
    def written(self) -> str:
        """Return the command as the device spells it in ``cmdType`` (``hangUp``)."""
        return _WRITTEN[self]

    @classmethod
    def of(cls, written: object) -> CallCommand | None:
        """Return the command a device wrote; None for one this library does not know."""
        return next((command for command, spelling in _WRITTEN.items() if spelling == written), None)


_WRITTEN: Final[dict[CallCommand, str]] = {
    CallCommand.REQUEST: "request",
    CallCommand.CANCEL: "cancel",
    CallCommand.ANSWER: "answer",
    CallCommand.REJECT: "reject",
    CallCommand.BELL_TIMEOUT: "bellTimeout",
    CallCommand.HANG_UP: "hangUp",
    CallCommand.DEVICE_ON_CALL: "deviceOnCall",
}


def parse_call_commands(document: object) -> tuple[CallCommand, ...]:
    """Return the commands the capabilities offer, in their order; unknown ones are left out."""
    offered = block(block(document, "CallSignal"), "cmdType").get("@opt")
    if isinstance(offered, str):
        offered = offered.split(",")
    if not isinstance(offered, list):
        return ()
    commands = (CallCommand.of(item.strip() if isinstance(item, str) else item) for item in offered)
    return tuple(dict.fromkeys(command for command in commands if command is not None))


async def read_call_commands(link: IsapiLink) -> tuple[CallCommand, ...]:
    """Read the commands the device takes; empty when it does not say."""
    return parse_call_commands(await link.read_json(CALL_SIGNAL_CAPABILITIES_PATH, optional=True))


async def send_call_signal(link: IsapiLink, command: CallCommand) -> None:
    """Send the call a command (a write); the device's refusal is raised as its fault."""
    body = {"CallSignal": {"cmdType": command.written}}
    await link.call("PUT", CALL_SIGNAL_PATH, body=json.dumps(body), content_type="application/json")


__all__ = [
    "CALL_SIGNAL_CAPABILITIES_PATH",
    "CALL_SIGNAL_PATH",
    "CallCommand",
    "parse_call_commands",
    "read_call_commands",
    "send_call_signal",
]
