"""A stand-in for ``hikconnect.api``: ``HikConnect``, on :class:`aiohikvision.CloudAccount`.

Everything hikconnect does with an account: the login, the devices and their cameras, the doors, the calls,
the pictures, the live video, the talk, the messages, the alarm areas, and the relays, the alarm and the
scenes of indoor stations.

Differs: the session is renewed by itself, the requests keep to the pace the cloud takes, and a cloud out
of reach raises ``CloudUnreachable``, an error of hikconnect's and of aiohttp, where hikconnect lets any
error of aiohttp through; the server is asked over HTTPS only. Its inner parts (``client``, its tables of
codes) are not here.
"""

from __future__ import annotations

import json
import time
import uuid
from contextlib import aclosing, asynccontextmanager, contextmanager
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any, Final, Self

from aiohikvision.cloud.account import CloudAccount
from aiohikvision.cloud.app import push as messages
from aiohikvision.cloud.app.areas import PATH as AREAS
from aiohikvision.cloud.app.device import AppDevice
from aiohikvision.cloud.app.login import RENEW_BEFORE
from aiohikvision.cloud.app.pictures import read_picture
from aiohikvision.cloud.app.route import HikConnectApp
from aiohikvision.cloud.statuses import CaptchaNeeded
from aiohikvision.errors import HikvisionError
from aiohikvision.isapi.wire.faults import BadCredentials, DeviceRejected, Unreachable
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.media.webcodecs import DecoderConfig
from aiohikvision.models.cloud import AreaMode, HikConnectDevice
from aiohikvision.parsers.cloud import entries
from aiohikvision.services.intercom.indoor import (
    ALARM_PATH,
    INTERCOM_CAPABILITIES_PATH,
    RELAY_PATH,
    RELAY_STATUS_PATH,
    SCENE_PATH,
    Scene,
)
from aiohikvision.shim.hikconnect._route import LoggedApp
from aiohikvision.shim.hikconnect.exceptions import (
    CallError,
    CaptchaRequired,
    CloudUnreachable,
    DeviceOffline,
    HikConnectError,
    IsapiError,
    LoginError,
    PushError,
    SnapshotError,
    StreamError,
    UnlockError,
)
from aiohikvision.shim.hikconnect.push import CALL_WORDS, Push
from aiohikvision.shim.hikconnect.stream import Frame, codec_name, ticks
from aiohikvision.shim.hikconnect.talk import Talk

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, Callable, Iterator, Mapping
    from types import TracebackType

    from aiohikvision.cloud.app.login import Session

_TERMINAL: Final = "4f41243847da693a4f356c0486114bc6"
"""What hikconnect tells the cloud it is: an account with terminal binding on already knows it."""
_TERMINAL_NAME: Final = "Home Assistant"
_NO_TALK: Final = 0
"""What the cloud writes of a device that does not talk through it."""
_SCENE: Final = f"{SCENE_PATH}?format=json"
_ALARM_COMMANDS: Final = {"setupAlarm": True, "closeAlarm": False}

_HINTS: Final = {
    "noSetAlarmPassword": "set the arm/disarm password on the indoor station first",
    "1073770505": "set the arm/disarm password on the indoor station first",
    "1073784445": "enable the alarm function on the indoor station first",
    "noRequest": "no call in progress",
}
"""What to do about what an indoor station refuses, by its message or its code."""

type Fact = dict[str, Any]
"""Something the cloud or a device said, under hikconnect's names."""


def _said(err: HikvisionError) -> str:
    """Return the text of an error, with what to do about it when that is known."""
    if isinstance(err, DeviceRejected):
        return _HINTS.get(str(err)) or _HINTS.get(str(err.error_code)) or str(err)
    return str(err)


@contextmanager
def _raising(error: type[Exception]) -> Iterator[None]:
    """Raise what went wrong as another error."""
    try:
        yield
    except HikvisionError as err:
        raise error(_said(err)) from err


@contextmanager
def _asking(error: type[Exception] = HikConnectError) -> Iterator[None]:
    """Raise what went wrong as another error, but a cloud out of reach and a refused account as they are."""
    try:
        yield
    except Unreachable as err:
        raise CloudUnreachable(str(err)) from err
    except CaptchaNeeded as err:
        raise CaptchaRequired(str(err)) from err
    except BadCredentials as err:
        raise LoginError(str(err)) from err
    except HikvisionError as err:
        raise error(_said(err)) from err


class HikConnect:
    """An account of the Hik-Connect app. Use it in ``async with``, or :meth:`close` it."""

    BASE_URL = "https://api.hik-connect.com"
    """The server; the one of the account's region once it logged in."""

    def __init__(self) -> None:
        """Hold nothing yet: :meth:`login` comes first."""
        self.login_valid_until: datetime | None = None
        self._account: CloudAccount | None = None
        self._asked = ""
        """The server the account was last known to be on: another ``BASE_URL`` starts again."""

    # ----------------------------------------------------------------- login

    async def login(self, username: str, password: str, redirect: str = "", image_code: str = "") -> None:
        """Log in. After ``CaptchaRequired``, again with the code read from :meth:`get_captcha`.

        ``redirect`` is of no use: the server of the region is found by itself.
        """
        _ = redirect
        account = await self._hold(username, password)
        with _asking(LoginError):
            if image_code:
                await account.answer_captcha(image_code)
            self._keep(await self._route.session())

    async def _hold(self, username: str, password: str) -> CloudAccount:
        """Hold an account, logged out. What follows one goes on after another login to the same server."""
        if self._account is not None and self._asked == self.BASE_URL:
            self._account.replace_credentials(username, password)
            return self._account
        await self.close()
        route = LoggedApp(address=self.BASE_URL, terminal=_TERMINAL, terminal_name=_TERMINAL_NAME)
        self._account = CloudAccount(username, password, route)
        self._asked = self.BASE_URL
        return self._account

    @property
    def _route(self) -> HikConnectApp:
        """The cloud, once there is an account."""
        if self._account is None or not isinstance(self._account.route, HikConnectApp):
            msg = "log in first"
            raise LoginError(msg)
        return self._account.route

    def _keep(self, session: Session) -> None:
        """Keep until when the session lasts, and the server that gave it."""
        left = session.renew_at - time.monotonic() + RENEW_BEFORE
        self.login_valid_until = datetime.now() + timedelta(seconds=left)  # noqa: DTZ005  # as hikconnect's
        self.BASE_URL = self._asked = str(self._route.address).rstrip("/")

    async def get_captcha(self, username: str) -> bytes:
        """Return the picture of the code a login asks for."""
        account = self._account or await self._hold(username, "")
        with _asking(LoginError):
            return await account.captcha()

    async def refresh_login(self) -> None:
        """Renew the session now."""
        with _asking(LoginError):
            self._keep(await self._route.renew_session())

    def is_refresh_login_needed(self) -> bool:
        """Return whether the session ends within an hour, or there is none."""
        if self.login_valid_until is None:
            return True
        return self.login_valid_until - datetime.now() < timedelta(seconds=RENEW_BEFORE)  # noqa: DTZ005

    # --------------------------------------------------------------- devices

    async def get_devices(self) -> AsyncGenerator[dict[str, Any]]:
        """Give each device of the account."""
        with _asking():
            devices = await self._route.devices()
        for device in devices:
            yield {
                "id": device.id,
                "name": device.name,
                "serial": device.serial,
                "type": device.model,
                "version": device.version,
                "locks": dict(device.locks),
                "local_ip": device.local_address,
                "wan_ip": device.public_address,
                "is_online": device.online,
                "wifi_signal": device.wifi_signal,
                "update_available": device.update_available,
                "is_encrypted": device.encrypted,
                "talk": device.talk.code if device.talk is not None else _NO_TALK,
                "relays": device.relays,
                "isapi": device.answers_isapi,
                "is_intercom": device.intercom,
            }

    async def get_cameras(self, device_serial: str) -> AsyncGenerator[dict[str, Any]]:
        """Give each camera of a device."""
        with _asking():
            cameras = await self._at(device_serial).cameras()
        for camera in cameras:
            yield {
                "id": camera.id,
                "name": camera.name,
                "channel_number": camera.channel,
                "signal_status": camera.online,
                "is_shown": camera.shown,
            }

    def _at(
        self,
        serial: str,
        *,
        isapi: bool = False,
        encrypted: bool = False,
        code: str | None = None,
        channel: int = 1,
    ) -> AppDevice:
        """Return a device of the account, as the caller says it is: nothing is asked for it."""
        known = HikConnectDevice(
            id=serial, serial=serial, name=serial, answers_isapi=isapi, encrypted=encrypted
        )
        return AppDevice(self._route, known, code, channel=channel)

    # ------------------------------------------------------- doors and calls

    async def unlock(
        self, device_serial: str, channel_number: int, lock_index: int = 0, *, isapi: bool = False
    ) -> None:
        """Open a door, the locks from 0. ``UnlockError`` unless the device says it did."""
        with _raising(UnlockError):
            await self._at(device_serial, isapi=isapi).open_door(lock_index + 1, channel=channel_number)

    async def get_call_status(
        self, device_serial: str, *, isapi: bool = False, channel_number: int = 1
    ) -> dict[str, Any]:
        """Return where the call of an intercom stands, and who rings."""
        device = self._at(device_serial, isapi=isapi, channel=channel_number)
        try:
            state, caller = await device.read_call()
        except Unreachable as err:
            raise DeviceOffline from err
        except HikvisionError as err:
            raise (IsapiError(_said(err)) if isapi else DeviceOffline()) from err
        info = {
            "building_number": caller.building,
            "floor_number": caller.floor,
            "zone_number": caller.zone,
            "unit_number": caller.unit,
            "device_number": caller.number,
            "device_type": caller.kind,
            "lock_number": caller.locks,
        }
        return {
            "status": CALL_WORDS[state] if state is not None else "unknown",
            "info": {name: value for name, value in info.items() if value is not None},
        }

    async def answer_call(self, device_serial: str, *, isapi: bool = False, channel_number: int = 1) -> None:
        """Answer the call that rings."""
        with _raising(CallError):
            await self._at(device_serial, isapi=isapi, channel=channel_number).answer_call()

    async def cancel_call(self, device_serial: str, *, isapi: bool = False, channel_number: int = 1) -> None:
        """Refuse the call that rings."""
        with _raising(CallError):
            await self._at(device_serial, isapi=isapi, channel=channel_number).reject_call()

    async def hangup_call(self, device_serial: str, *, isapi: bool = False, channel_number: int = 1) -> None:
        """End the call in progress."""
        with _raising(CallError):
            await self._at(device_serial, isapi=isapi, channel=channel_number).hang_up()

    # -------------------------------------------------------------- pictures

    async def get_snapshot(
        self,
        device_serial: str,
        channel_number: int,
        is_encrypted: bool = False,  # noqa: FBT001, FBT002  # as hikconnect takes it
        verification_code: str | None = None,
    ) -> bytes:
        """Have a device take a picture (JPEG); its verification code reads an encrypted one."""
        device = self._at(device_serial, encrypted=is_encrypted, code=verification_code)
        with _raising(SnapshotError):
            return await device.snapshot(channel_number)

    @staticmethod
    def decrypt_image(image: bytes, verification_code: str) -> bytes:
        """Decrypt a picture of a device with "Image and Video Encryption"."""
        with _raising(SnapshotError):
            return read_picture(image, verification_code)

    # ------------------------------------------------------- video and sound

    async def live_stream(
        self,
        device_serial: str,
        channel: int,
        *,
        main_stream: bool = True,
        verification_code: str | None = None,
    ) -> AsyncGenerator[Frame]:
        """Play a channel live until the reader stops, connecting again when the cloud cuts it.

        ``StreamError`` after three tries without a picture.
        """
        device = self._at(device_serial, code=verification_code)
        codec = ""
        with _raising(StreamError):
            async with aclosing(device.live(channel, main=main_stream)) as parts:
                async for part in parts:
                    if isinstance(part, DecoderConfig):
                        codec = codec_name(part.codec)
                    else:
                        yield Frame(codec, ticks(part.timestamp_us), part.data, part.keyframe)

    @asynccontextmanager
    async def talk(self, device_serial: str, channel: int) -> AsyncGenerator[Talk]:
        """Open the two-way audio with a channel, in ``async with``; 0 is a recorder itself."""
        with _raising(StreamError):
            opened = await self._at(device_serial).talk(channel)
        async with Talk(opened) as talk:
            yield talk

    # -------------------------------------------------------------- messages

    def push(
        self,
        on_message: Callable[[Fact], object],
        state: Mapping[str, Any] | None = None,
        on_state: Callable[[Fact], object] | None = None,
    ) -> Push:
        """Follow the messages of the account, once its ``run()`` is awaited.

        Keep what ``on_state`` is given, and hand it back as ``state`` after a restart.
        """
        return Push(lambda: self._route, on_message, state, on_state)

    async def register_push(self) -> bool:
        """Have the cloud send the account its messages; return whether it takes that."""
        with _asking(PushError):
            return await messages.register(self._route)

    async def get_push_server(self) -> tuple[str, int]:
        """Return the server the messages start at."""
        with _raising(PushError):
            return await messages.read_server(self._route)

    # ----------------------------------------------------------- alarm areas

    async def get_areas(self, device_serial: str) -> AsyncGenerator[Fact]:
        """Give each alarm area of a recorder; its ``mode`` is 0 disarmed, 1 armed, 2 armed silently."""
        with _asking():
            answer = await self._route.do("GET", f"{AREAS}/{device_serial}/list")
        for area in entries(answer.get("list")):
            yield _area(area)

    async def get_area(self, device_serial: str, group_id: int) -> list[Fact]:
        """Return the cameras of an area, by the ``id`` :meth:`get_cameras` gives them."""
        with _asking():
            answer = await self._route.do("GET", f"{AREAS}/{device_serial}/{group_id}")
        return [
            {
                "group_id": member.get("groupId"),
                "device_serial": member.get("groupDevSerial"),
                "member_id": member.get("memberId"),
            }
            for member in entries(answer.get("list"))
        ]

    async def create_area(self, device_serial: str, group_name: str, resource_ids: list[str]) -> Fact:
        """Make an area with some cameras, at least one. ``ValueError`` when the cloud refuses."""
        asked = {"groupName": group_name, "resourceIds": resource_ids}
        with _asking(ValueError):
            answer = await self._route.do("POST", f"{AREAS}/{device_serial}", json=asked)
        made = answer.get("groupInfo")
        if not isinstance(made, dict):
            msg = "the cloud did not say which area it made"
            raise ValueError(msg)  # noqa: TRY004  # as hikconnect's
        return _area(made)

    async def update_area(
        self, device_serial: str, group_id: int, group_name: str, resource_ids: list[str]
    ) -> Fact:
        """Change the name and the cameras of an area: it is removed and made again, with another id."""
        await self.delete_area(device_serial, group_id)
        return await self.create_area(device_serial, group_name, resource_ids)

    async def edit_area_members(
        self,
        device_serial: str,
        group_id: int,
        *,
        add_ids: list[str] | None = None,
        remove_ids: list[str] | None = None,
        group_name: str | None = None,
    ) -> Fact:
        """Add cameras to an area and take others out; without any left, the area is removed.

        ``LookupError`` for an area the device does not have, unless its name is given.
        """
        if not add_ids and not remove_ids:
            msg = "At least one of 'add_ids' or 'remove_ids' must be provided."
            raise ValueError(msg)
        before = [member["member_id"] for member in await self.get_area(device_serial, group_id)]
        if group_name is None:
            names = {area["group_id"]: area["group_name"] async for area in self.get_areas(device_serial)}
            group_name = names.get(group_id)
            if group_name is None:
                msg = f"the device has no area {group_id}"
                raise LookupError(msg)
        leaving = set(remove_ids or ())
        after = [camera for camera in dict.fromkeys([*before, *(add_ids or ())]) if camera not in leaving]
        if not after:
            await self.delete_area(device_serial, group_id)
            return {"action": "deleted", "group_id": group_id}
        made = await self.update_area(device_serial, group_id, group_name, after)
        return {"action": "updated", "group_id": made["group_id"], "member_ids": after}

    async def delete_area(self, device_serial: str, group_id: int) -> None:
        """Remove an area. ``ValueError`` when the cloud refuses."""
        with _asking(ValueError):
            await self._at(device_serial).areas.remove(group_id)

    async def set_area_defence_mode(self, device_serial: str, group_id: int, mode: int) -> None:
        """Arm or disarm an area, by the number of :meth:`get_areas`."""
        asked = {"groupId": group_id, "mode": mode}
        try:
            await self._route.do("POST", f"{AREAS}/{device_serial}/switchDefenceMode", json=asked)
        except Unreachable as err:
            raise DeviceOffline(str(err)) from err
        except HikvisionError as err:
            raise ValueError(str(err)) from err

    async def arm_area(self, device_serial: str, group_id: int, mode: int = AreaMode.ARMED.code) -> None:
        """Arm an area."""
        await self.set_area_defence_mode(device_serial, group_id, mode)

    async def arm_area_silent(
        self, device_serial: str, group_id: int, mode: int = AreaMode.ARMED_SILENTLY.code
    ) -> None:
        """Arm an area without a sound."""
        await self.set_area_defence_mode(device_serial, group_id, mode)

    async def disarm_area(self, device_serial: str, group_id: int) -> None:
        """Disarm an area."""
        await self.set_area_defence_mode(device_serial, group_id, AreaMode.DISARMED.code)

    # ------------------------------------------------------- indoor stations

    async def get_relays(self, device_serial: str, count: int) -> list[Fact]:
        """Return the relays of an indoor station; ``count`` is the ``relays`` of :meth:`get_devices`.

        ``duration`` is the seconds after which a relay goes off by itself, 0 when it stays on.
        """
        wanted = {
            "searchID": uuid.uuid4().hex,
            "maxResults": count,
            "searchResultPosition": 0,
            "outputModuleNo": 0,
        }
        said = await self._isapi(device_serial, "POST", RELAY_STATUS_PATH, {"OutputCond": wanted})
        try:
            return [
                _relay(place, entry["Output"])
                for place, entry in enumerate(said["OutputSearch"]["OutputList"])
            ]
        except (AttributeError, KeyError, TypeError, ValueError) as err:
            msg = f"the relays cannot be read: {type(err).__name__}"
            raise IsapiError(msg) from err

    async def set_relay(self, device_serial: str, relay_id: int, is_on: bool) -> None:  # noqa: FBT001  # as hikconnect's
        """Turn a relay of an indoor station on or off."""
        asked = {"OutputsCtrl": {"switch": "open" if is_on else "close"}}
        await self._isapi(device_serial, "PUT", RELAY_PATH.format(relay=int(relay_id)), asked)

    async def get_intercom_capabilities(self, device_serial: str) -> dict[str, bool]:
        """Return whether an intercom has an ``alarm``, and ``scenes``."""
        said = await self._isapi(device_serial, "GET", INTERCOM_CAPABILITIES_PATH)
        return {
            "alarm": said.get("isSupportAlarmControlByPhone") == "true",
            "scenes": said.get("isSupportSceneManage") == "true",
        }

    async def is_alarm_armed(self, device_serial: str) -> bool:
        """Return whether the alarm of an indoor station is armed."""
        said = (await self._isapi(device_serial, "GET", ALARM_PATH)).get("commandType")
        if said not in _ALARM_COMMANDS:
            msg = f"the alarm is in no known state: {said!r}"
            raise IsapiError(msg)
        return _ALARM_COMMANDS[said]

    async def set_alarm_armed(self, device_serial: str, is_armed: bool) -> None:  # noqa: FBT001  # as hikconnect's
        """Arm or disarm the alarm of an indoor station; :meth:`set_scene` says which zones it guards."""
        command = next(command for command, armed in _ALARM_COMMANDS.items() if armed is bool(is_armed))
        asked = f"<AlarmControlByPhoneCfg><commandType>{command}</commandType></AlarmControlByPhoneCfg>"
        await self._isapi(device_serial, "PUT", ALARM_PATH, asked)

    async def get_scene(self, device_serial: str) -> int:
        """Return the scene of an indoor station: 1 at home, 2 away, 3 asleep, 4 its own."""
        said = await self._isapi(device_serial, "GET", _SCENE)
        try:
            if "nowMode" in said:  # some firmwares say its name
                return next(scene.code for scene in Scene if scene.written == said["nowMode"])
            return int(said["SceneNowMode"]["sceneId"])
        except (KeyError, StopIteration, TypeError, ValueError) as err:
            msg = f"the scene cannot be read: {type(err).__name__}"
            raise IsapiError(msg) from err

    async def set_scene(self, device_serial: str, scene_id: int) -> None:
        """Change the scene of an indoor station."""
        await self._isapi(device_serial, "PUT", _SCENE, {"SceneNowMode": {"sceneId": scene_id}})

    async def _isapi(self, serial: str, method: str, path: str, asked: Fact | str | None = None) -> Fact:
        """Send a request to a device; return its JSON, or the elements of its XML."""
        body = json.dumps(asked) if isinstance(asked, dict) else asked
        content_type = "application/json" if isinstance(asked, dict) else "application/xml"
        with _asking(IsapiError):
            reply = await self._at(serial).link.call(method, path, body=body, content_type=content_type)
        try:
            if reply.text.lstrip().startswith("<"):
                return {element.name: element.value or "" for element in parse(reply.body).children()}
            said = reply.json()
        except ValueError as err:
            msg = "the device answered with no document"
            raise IsapiError(msg) from err
        if not isinstance(said, dict):
            msg = "the device answered with a document of another kind"
            raise IsapiError(msg)
        return said

    # ----------------------------------------------------------------- close

    async def close(self) -> None:
        """Leave the cloud."""
        if self._account is not None:
            await self._account.close()
            self._account = None

    async def __aenter__(self) -> Self:
        """Use it in ``async with``."""
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Leave the cloud."""
        await self.close()


def _area(said: Mapping[str, object]) -> Fact:
    """Return an alarm area under hikconnect's names."""
    return {
        "group_id": said.get("groupId"),
        "device_serial": said.get("groupDevSerial"),
        "group_name": said.get("groupName"),
        "group_type": said.get("groupType"),
        "mode": said.get("mode"),
        "create_time": said.get("createTime"),
        "modify_time": said.get("modifyTime"),
    }


def _relay(place: int, said: Mapping[str, Any]) -> Fact:
    """Return a relay under hikconnect's names; the app calls it by its place in the list."""
    stays_on = said.get("durationConstOutputEnable")
    return {
        "id": place,
        "name": said.get("name") or "",
        "is_on": {"on": True, "off": False}.get(str(said.get("status"))),
        "duration": 0 if stays_on else int(said.get("duration") or 0),
    }
