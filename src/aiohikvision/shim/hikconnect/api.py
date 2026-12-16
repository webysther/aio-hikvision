"""A stand-in for ``hikconnect.api``: ``HikConnect``, on :class:`aiohikvision.CloudAccount`.

It logs in, lists the devices and their cameras, opens doors, follows and commands calls and takes
pictures. Live video, talk, push messages, relays, scenes and alarm areas are in aiohikvision, not here.
Differs: the session is renewed by itself, the requests keep to the pace the cloud takes, and a cloud out
of reach raises ``aiohikvision.Unreachable`` where hikconnect lets the error of aiohttp through.
"""

from __future__ import annotations

import time
from contextlib import contextmanager
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any, Final, NoReturn, Self

from aiohikvision.cloud.account import CloudAccount
from aiohikvision.cloud.app.device import AppDevice
from aiohikvision.cloud.app.login import RENEW_BEFORE
from aiohikvision.cloud.app.route import HikConnectApp
from aiohikvision.cloud.statuses import CaptchaNeeded
from aiohikvision.errors import HikvisionError
from aiohikvision.isapi.wire.faults import BadCredentials, DeviceRejected, NotIsapi, Unreachable
from aiohikvision.models.calls import CallStatus
from aiohikvision.models.cloud import HikConnectDevice
from aiohikvision.shim._missing import refuse
from aiohikvision.shim.hikconnect.exceptions import (
    CallError,
    CaptchaRequired,
    DeviceOffline,
    HikConnectError,
    IsapiError,
    LoginError,
    SnapshotError,
    UnlockError,
)

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, Iterator
    from types import TracebackType

    from aiohikvision.cloud.app.login import Session

_CALL_STATES: Final = {
    CallStatus.IDLE: "idle",
    CallStatus.RINGING: "ringing",
    CallStatus.ON_CALL: "call in progress",
}
_TERMINAL: Final = "4f41243847da693a4f356c0486114bc6"
"""What hikconnect tells the cloud it is: an account with terminal binding on already knows it."""
_TERMINAL_NAME: Final = "Home Assistant"
_NO_TALK: Final = 0
"""What the cloud writes of a device that does not talk through it."""

_INDOOR: Final = "hik.indoor_station, after connect_cloud(account, serial)"
_INSTEAD: Final = {
    "live_stream": "account.at(device).live(channel)",
    "talk": "await account.at(device).talk(channel)",
    "push": "account.messages()",
    "get_areas": "await account.at(device).areas.read()",
    "get_relays": _INDOOR,
    "set_relay": _INDOOR,
    "get_scene": _INDOOR,
    "set_scene": _INDOOR,
    "is_alarm_armed": _INDOOR,
    "set_alarm_armed": _INDOOR,
}


@contextmanager
def _raising(error: type[HikConnectError]) -> Iterator[None]:
    """Raise what went wrong as an error of hikconnect's."""
    try:
        yield
    except HikvisionError as err:
        raise error(str(err)) from err


class HikConnect:
    """An account of the Hik-Connect app. Use it in ``async with``, or :meth:`close` it."""

    BASE_URL = "https://api.hik-connect.com"
    """The server; the one of the account's region once it logged in."""

    def __init__(self) -> None:
        """Hold nothing yet: :meth:`login` comes first."""
        self.login_valid_until: datetime | None = None
        self._account: CloudAccount | None = None

    if not TYPE_CHECKING:  # pragma: no branch

        def __getattr__(self, name: str) -> NoReturn:
            """Say what does, in aiohikvision, what this stand-in leaves out."""
            refuse("HikConnect", name, _INSTEAD)

    # ----------------------------------------------------------------- login

    async def login(self, username: str, password: str, redirect: str = "", image_code: str = "") -> None:
        """Log in. After ``CaptchaRequired``, again with the code read from :meth:`get_captcha`.

        ``redirect`` is of no use: the server of the region is found by itself.
        """
        _ = redirect
        try:
            if image_code and self._account is not None and self._account.secrets == (username, password):
                await self._account.answer_captcha(image_code)
            else:
                await self._hold(username, password)
            self._keep(await self._route.session())
        except CaptchaNeeded as err:
            raise CaptchaRequired(str(err)) from err
        except (BadCredentials, DeviceRejected, NotIsapi) as err:
            raise LoginError(str(err)) from err

    async def _hold(self, username: str, password: str) -> CloudAccount:
        """Hold an account, in place of the one before."""
        await self.close()
        route = HikConnectApp(address=self.BASE_URL, terminal=_TERMINAL, terminal_name=_TERMINAL_NAME)
        self._account = CloudAccount(username, password, route)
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
        self.BASE_URL = str(self._route.address).rstrip("/")

    async def get_captcha(self, username: str) -> bytes:
        """Return the picture of the code a login asks for."""
        account = self._account or await self._hold(username, "")
        with _raising(LoginError):
            return await account.captcha()

    async def refresh_login(self) -> None:
        """Renew the session now."""
        with _raising(LoginError):
            self._keep(await self._route.renew_session())

    def is_refresh_login_needed(self) -> bool:
        """Return whether the session ends within an hour, or there is none."""
        if self.login_valid_until is None:
            return True
        return self.login_valid_until - datetime.now() < timedelta(seconds=RENEW_BEFORE)  # noqa: DTZ005

    # --------------------------------------------------------------- devices

    async def get_devices(self) -> AsyncGenerator[dict[str, Any]]:
        """Give each device of the account."""
        for device in await self._route.devices():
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
        for camera in await self._at(device_serial).cameras():
            yield {
                "id": camera.id,
                "name": camera.name,
                "channel_number": camera.channel,
                "signal_status": camera.online,
                "is_shown": camera.shown,
            }

    def _at(
        self, serial: str, *, isapi: bool = False, encrypted: bool = False, code: str | None = None
    ) -> AppDevice:
        """Return a device of the account, as the caller says it is: nothing is asked for it."""
        known = HikConnectDevice(
            id=serial, serial=serial, name=serial, answers_isapi=isapi, encrypted=encrypted
        )
        return AppDevice(self._route, known, code)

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
        _ = channel_number  # the cloud needs none
        try:
            state, caller = await self._at(device_serial, isapi=isapi).read_call()
        except Unreachable as err:
            raise DeviceOffline from err
        except HikvisionError as err:
            raise (IsapiError(str(err)) if isapi else DeviceOffline()) from err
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
            "status": _CALL_STATES[state] if state is not None else "unknown",
            "info": {name: value for name, value in info.items() if value is not None},
        }

    async def answer_call(self, device_serial: str, *, isapi: bool = False, channel_number: int = 1) -> None:
        """Answer the call that rings."""
        _ = channel_number
        with _raising(CallError):
            await self._at(device_serial, isapi=isapi).answer_call()

    async def cancel_call(self, device_serial: str, *, isapi: bool = False, channel_number: int = 1) -> None:
        """Refuse the call that rings."""
        _ = channel_number
        with _raising(CallError):
            await self._at(device_serial, isapi=isapi).reject_call()

    async def hangup_call(self, device_serial: str, *, isapi: bool = False, channel_number: int = 1) -> None:
        """End the call in progress."""
        _ = channel_number
        with _raising(CallError):
            await self._at(device_serial, isapi=isapi).hang_up()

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
