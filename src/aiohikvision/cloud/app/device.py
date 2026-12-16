# Copyright (c) Tomas Bedrich and the hikconnect contributors, MIT License
"""What the cloud of the app does with a device itself, besides relaying ISAPI to it."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Final

from yarl import URL

from aiohikvision.cloud._requests import send
from aiohikvision.cloud.app.areas import Areas
from aiohikvision.cloud.app.live import play
from aiohikvision.cloud.app.pictures import JPEG_START, read_picture
from aiohikvision.cloud.app.talk import CloudTalk, open_talk, read_talk_server
from aiohikvision.cloud.link import CloudLink
from aiohikvision.isapi.wire.faults import DeviceRejected, NotIsapi, Unsupported
from aiohikvision.isapi.wire.scrub import LOG_SCRUBBER
from aiohikvision.models.calls import CallStatus
from aiohikvision.models.cloud import HikConnectDevice
from aiohikvision.parsers._json import integer, text
from aiohikvision.parsers.cloud import CALL_STATES, block, parse_call, parse_caller, parse_cameras, unpacked
from aiohikvision.services.intercom.call_signal import CALL_SIGNAL_PATH, CallCommand

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator
    from typing import Any

    from aiohikvision.cloud.app.route import HikConnectApp
    from aiohikvision.media.webcodecs import DecoderConfig, VideoChunk
    from aiohikvision.models.cloud import CloudCaller, CloudCamera, CloudDevice

CAMERAS_PATH: Final = "/v3/userdevices/v1/cameras/info"
CAPTURE_PATH: Final = "/v3/devices/security/capture"
CALLER_PATH: Final = "/ISAPI/VideoIntercom/callerInfo?format=json"
_DOOR_PATH: Final = "/ISAPI/AccessControl/RemoteControl/door/{door}"
_NO_CALL: Final = "invalidoperation"
"""What a device refuses to say who calls with, while nobody does."""
_DONE: Final = 1
"""The ``rc`` of a command the device carried out. Others were seen with a device the cloud had lost,
in answers that say 200 all the same."""
_COMMANDS: Final[dict[CallCommand, int]] = {
    CallCommand.ANSWER: 2,
    CallCommand.REJECT: 3,
    CallCommand.HANG_UP: 5,
}
"""The numbers of the commands of a call, for a device the app does not ask by ISAPI."""


class AppDevice:
    """A device of the account, as the Hik-Connect app has it: ``account.at(device)``.

    Doors and calls go by ISAPI or by requests of the cloud's, whichever the app uses for the
    device (:attr:`~aiohikvision.models.cloud.HikConnectDevice.answers_isapi`).
    """

    def __init__(
        self, route: HikConnectApp, device: CloudDevice, verification_code: str | None, *, channel: int = 1
    ) -> None:
        """Reach a device; ``verification_code`` reads what it encrypts, ``channel`` has its calls."""
        if verification_code:
            LOG_SCRUBBER.remember(verification_code)
        self._route = route
        self._code = verification_code
        self.device = device
        """The device, as the account lists it."""
        self.link = CloudLink(route.account, device, verification_code=verification_code, channel=channel)
        """The link its ISAPI goes through."""
        self.serial = device.serial or device.id
        self.areas = Areas(route, self.serial)
        """Its alarm areas, for a recorder."""

    @property
    def _by_isapi(self) -> bool:
        return isinstance(self.device, HikConnectDevice) and self.device.answers_isapi

    async def cameras(self) -> tuple[CloudCamera, ...]:
        """Return its cameras."""
        return parse_cameras(await self._route.do("GET", CAMERAS_PATH, params={"deviceSerial": self.serial}))

    # ----------------------------------------------------------------- doors

    async def open_door(self, door: int = 1, *, channel: int = 1) -> None:
        """Open a door, from 1. It raises unless the device says it did.

        ``channel`` is the one of the door station, for an indoor station with several: the ``locks``
        of the device say which channels have any.
        """
        if self._by_isapi:
            body = (
                f"<RemoteControlDoor><channelNo>{channel}</channelNo><cmd>open</cmd>"
                "<controlType>monitor</controlType></RemoteControlDoor>"
            )
            await self.link.call("PUT", _DOOR_PATH.format(door=door), body=body)
            return
        answer = await self._route.do(
            "PUT",
            f"/v3/devconfig/v1/call/{self.serial}/{channel}/remote/unlock",
            params={"srcId": 1, "lockId": door - 1, "userType": 0},
        )
        _check_done(answer, "open the door")

    # ----------------------------------------------------------------- calls

    async def read_call(self) -> tuple[CallStatus | None, CloudCaller]:
        """Read where the call of an intercom stands, and who rings; None for a state unknown."""
        if self._by_isapi:
            try:
                answer = await self.link.read_json(CALLER_PATH)
            except Unsupported as err:
                if str(err).lower() != _NO_CALL:
                    raise
                return CallStatus.IDLE, parse_caller({})
            caller = block(answer, "CallerInfo")
            return CALL_STATES.get(text(caller.get("status")) or ""), parse_caller(caller)
        answer = await self._route.do("GET", f"/v3/devconfig/v1/call/{self.serial}/status", in_query=True)
        if not answer.get("data"):
            return CallStatus.IDLE, parse_caller({})  # the cloud says nothing while nobody calls
        return parse_call(unpacked(answer["data"]))

    async def answer_call(self) -> None:
        """Answer the call that rings."""
        await self._command(CallCommand.ANSWER)

    async def reject_call(self) -> None:
        """Refuse the call that rings."""
        await self._command(CallCommand.REJECT)

    async def hang_up(self) -> None:
        """End the call in progress."""
        await self._command(CallCommand.HANG_UP)

    async def _command(self, command: CallCommand) -> None:
        """Send the call a command, in the name of the account."""
        handler = (await self._route.session()).handler
        if self._by_isapi:
            signal = {"channelID": 0, "cmdType": command.written, "sessionId": handler}
            body = json.dumps({"CallSignal": signal}, separators=(",", ":"))
            await self.link.call("PUT", CALL_SIGNAL_PATH, body=body, content_type="application/json")
            return
        answer = await self._route.do(
            "PUT",
            f"/v3/devconfig/v1/call/{self.serial}/operation",
            params={"cmdId": _COMMANDS[command], "handler": handler},
        )
        _check_done(answer, f"{command.value} the call")

    # -------------------------------------------------------------- pictures

    async def snapshot(self, channel: int = 1) -> bytes:
        """Have a channel take a picture, and return it (JPEG).

        The device sends it to the cloud first: it takes a few seconds. The app asks for one every ten
        minutes at most.
        """
        encrypted = isinstance(self.device, HikConnectDevice) and bool(self.device.encrypted)
        asked = {"deviceSerial": self.serial, "channelNo": channel, "isEncrypted": int(encrypted)}
        answer = await self._route.do("PUT", CAPTURE_PATH, params=asked)
        address = text(block(answer, "captureInfo").get("picUrl"))
        if address is None:
            msg = "the cloud did not say where the picture is"
            raise NotIsapi(msg)
        # Another server keeps it: nothing of the account goes there
        status, picture = await send(self._route.account.session, "GET", URL(address, encoded=True))
        picture = read_picture(picture, self._code)
        if not picture.startswith(JPEG_START):
            msg = f"HTTP {status} and no picture where the cloud said it is"
            raise NotIsapi(msg)
        return picture

    def live(self, channel: int = 1, *, main: bool = True) -> AsyncGenerator[DecoderConfig | VideoChunk]:
        """Play a channel live: what a browser's WebCodecs decodes, as ``hik.camera.live()`` gives it.

        ``main=False`` plays the sub stream. It goes on until you stop reading, and connects again when
        the cloud cuts it (after about half an hour); ``Unreachable`` after three tries without a picture.
        Close it (``contextlib.aclosing``), so that the cloud stops sending.
        """
        return play(self._route, self.serial, channel, main=main, code=self._code)

    async def talk(self, channel: int = 1) -> CloudTalk:
        """Open the two-way audio with a channel; 0 is a recorder itself. Use it in ``async with``."""
        return await open_talk(await read_talk_server(self._route, self.serial, channel))


def _check_done(answer: dict[str, Any], what: str) -> None:
    """Raise unless the device says it did what it was asked."""
    said = integer(unpacked(answer.get("data")).get("rc"))
    if said != _DONE:
        msg = f"the device did not {what}" + ("" if said is None else f" (rc {said})")
        raise DeviceRejected(msg, 200)
