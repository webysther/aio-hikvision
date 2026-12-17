"""The commands of a video intercom's call: ``/ISAPI/VideoIntercom/callSignal``.

``PUT /ISAPI/VideoIntercom/callSignal?format=json`` with ``{"CallSignal": {"cmdType": ...}}``
answers, rejects or hangs up the call the device is in; its capabilities
(``callSignal/capabilities?format=json``) list the commands it takes in ``cmdType``'s ``@opt``.

It is the indoor station's call that these commands move: an indoor station lists ``answer``,
``reject``, ``bellTimeout``, ``hangUp`` and ``deviceOnCall`` (the Hikvision Doorbell add-on,
which sends them to indoor stations). A door station lists them too (a DS-KD8003, V3.7.3, all
seven) but is reported to accept them and do nothing: its calls are answered over SIP
(``aiohikvision.sip``), or by its indoor station.

A device that says it has no call to act on refuses the command: :class:`NoCall`.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Final

from aiohikvision.isapi.wire.faults import DeviceRejected
from aiohikvision.models._coded import CodedEnum, coded
from aiohikvision.services.intercom._json import block

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink

CALL_SIGNAL_PATH: Final = "/ISAPI/VideoIntercom/callSignal?format=json"
CALL_SIGNAL_CAPABILITIES_PATH: Final = "/ISAPI/VideoIntercom/callSignal/capabilities?format=json"
NO_REQUEST: Final = 0x4000700A
"""The ``errorCode`` of a call command the device refuses as having no call (``errorMsg``
``noRequest``, ``statusCode`` 4 and ``subStatusCode`` ``Unknow``): a DS-KH6320-WTE1 told to hang up
with none (Hikvision-Addons #172). A DS-KH8520 not registered with Hik-Connect answers the same to
``answer`` while a call rings, and takes ``reject`` (Hikvision-Addons #149)."""
_NO_REQUEST_MESSAGE: Final = "norequest"
"""The ``errorMsg`` of the same refusal, in lower case: for a device that writes no ``errorCode``."""


class NoCall(DeviceRejected):
    """The device says it has no call to act on (``noRequest``).

    Most often nothing rings and nobody talks; but a DS-KH8520 not registered with Hik-Connect says so
    to ``answer`` while a call rings (:data:`NO_REQUEST`). A :class:`DeviceRejected`, so that whoever
    catches that catches it too; the command may work at the next call.
    """

    translation_key = "no_call"

    @classmethod
    def of(cls, refused: DeviceRejected) -> NoCall:
        """Return the refusal of a device as what it means, keeping what the device said."""
        return cls(
            str(refused),
            refused.status,
            refused.sub_status,
            status_code=refused.status_code,
            error_code=refused.error_code,
        )


def says_no_call(refused: DeviceRejected) -> bool:
    """Whether a device refused a call command for having no call (:data:`NO_REQUEST`)."""
    return refused.error_code == NO_REQUEST or str(refused).strip().lower() == _NO_REQUEST_MESSAGE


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


async def put_call_signal(link: IsapiLink, signal: dict[str, object]) -> None:
    """Send the call a ``CallSignal`` (a write): :class:`NoCall` when the device says there is none."""
    body = json.dumps({"CallSignal": signal}, separators=(",", ":"))
    try:
        await link.call("PUT", CALL_SIGNAL_PATH, body=body, content_type="application/json")
    except DeviceRejected as refused:
        if says_no_call(refused):
            raise NoCall.of(refused) from refused
        raise


async def send_call_signal(link: IsapiLink, command: CallCommand) -> None:
    """Send the call a command (a write): :class:`NoCall` when the device says there is none."""
    await put_call_signal(link, {"cmdType": command.written})


__all__ = [
    "CALL_SIGNAL_CAPABILITIES_PATH",
    "CALL_SIGNAL_PATH",
    "NO_REQUEST",
    "CallCommand",
    "NoCall",
    "parse_call_commands",
    "put_call_signal",
    "read_call_commands",
    "says_no_call",
    "send_call_signal",
]
