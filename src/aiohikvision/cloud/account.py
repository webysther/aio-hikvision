"""An account of Hikvision's cloud: who it is, and the devices it has."""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING, Self

import aiohttp

from aiohikvision.isapi.wire.faults import BadCredentials, DeviceRejected
from aiohikvision.isapi.wire.scrub import LOG_SCRUBBER, scrubbed_logger

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, Callable, Mapping
    from types import TracebackType

    from yarl import URL

    from aiohikvision.cloud.app.device import AppDevice
    from aiohikvision.cloud.routes import CloudRoute
    from aiohikvision.models.cloud import CloudDevice, CloudMessage

_LOGGER = scrubbed_logger(__name__)


class CloudAccount:
    """An account of Hikvision's cloud, and the way it takes there.

    By default the one of the Hik-Connect app: its e-mail, phone number or user name, and its
    password. ``route`` takes another way: ``CloudAccount(app_key, secret_key,
    HikConnectTeams(CloudRegion.EUROPE))`` is an account of Hik-Connect for Teams, by the keys of its API.

    Keep one for each account: the devices reached through it share its login and the pace of its
    requests. Give it the session of your application; without one it opens its own, closed with
    :meth:`close` (or ``async with``).
    """

    def __init__(
        self,
        username: str,
        password: str,
        route: CloudRoute | None = None,
        *,
        session: aiohttp.ClientSession | None = None,
    ) -> None:
        """Hold the credentials; nothing is sent yet."""
        if route is None:
            from aiohikvision.cloud.app.route import HikConnectApp  # noqa: PLC0415  # it needs this module

            route = HikConnectApp()
        self.route = route
        """The way it takes."""
        self._session = session
        self._own_session = session is None
        self._refused: BadCredentials | None = None
        self._set(username, password)
        route.attach(self)

    @property
    def session(self) -> aiohttp.ClientSession:
        """Return the session of the account, opening one when it has none."""
        if self._session is None:
            self._session = aiohttp.ClientSession()
        return self._session

    @property
    def address(self) -> URL:
        """Return the server it asks."""
        return self.route.address

    @property
    def refused(self) -> BadCredentials | None:
        """The refusal of its credentials, which stopped every request; None while there is none.

        :class:`~aiohikvision.cloud.statuses.CaptchaNeeded` when the login waits for a person.
        """
        return self._refused

    @property
    def secrets(self) -> tuple[str, str]:
        """Its credentials, to keep out of what is shown."""
        return self._username, self._password

    def _set(self, username: str, password: str) -> None:
        LOG_SCRUBBER.remember(username, password)
        self._username = username
        self._password = password

    def replace_credentials(self, username: str, password: str) -> None:
        """Install other credentials, and start again."""
        self._set(username, password)
        self._refused = None
        self.route.forget()

    def refuse(self, secrets: tuple[str, str], refusal: BadCredentials) -> None:
        """Stop every request until the credentials are replaced: the cloud refused them.

        ``secrets`` are the refused ones: the refusal says nothing of others installed meanwhile.
        """
        if secrets != self.secrets:
            return
        self._refused = refusal
        _LOGGER.warning(
            "%s refused the credentials of the account (%s); its requests stop until they are replaced",
            self.address.host,
            refusal,
        )

    def raise_if_refused(self) -> None:
        """Raise the standing refusal, if there is one."""
        if self._refused is not None:
            raise self._refused

    async def log_in(self) -> None:
        """Get in, unless the account is."""
        await self.route.log_in()

    async def captcha(self) -> bytes:
        """Return the picture a person reads the code of, after ``CaptchaNeeded``."""
        return await self.route.captcha()

    async def answer_captcha(self, code: str) -> None:
        """Log in with the code read from :meth:`captcha`."""
        self._refused = None
        await self.route.answer_captcha(code)

    async def devices(self) -> tuple[CloudDevice, ...]:
        """Return the devices of the account, online or not."""
        return await self.route.devices()

    async def find(self, wanted: str) -> CloudDevice:
        """Return the device of a serial number (the short one or the one ISAPI gives) or an id.

        ``DeviceRejected`` when the account has none.
        """
        devices = await self.devices()
        for device in devices:
            if device.is_called(wanted):
                return device
        msg = f"none of the {len(devices)} devices of the account has this serial number or id"
        raise DeviceRejected(msg, HTTPStatus.NOT_FOUND)

    def at(self, device: CloudDevice, *, verification_code: str | None = None) -> AppDevice:
        """Return what the cloud itself does with a device: doors, calls, pictures, live video, talk, areas.

        ``verification_code`` (on the label of the device) reads what a device with "Image and Video
        Encryption" sends. ``Unsupported`` for a way that only relays ISAPI.
        """
        return self.route.at(device, verification_code=verification_code)

    def messages(
        self,
        state: Mapping[str, str] | None = None,
        *,
        on_state: Callable[[dict[str, str]], None] | None = None,
    ) -> AsyncGenerator[CloudMessage]:
        """Tell what happens on the devices of the account as it does: rings, alarms, devices gone.

        Read it with ``async for``; it connects again by itself. Keep what ``on_state`` is given and
        hand it back as ``state`` at the next start: the cloud otherwise makes a new client each time.
        It is a secret.
        """
        return self.route.messages(state, on_state=on_state)

    async def close(self) -> None:
        """Close the session the account opened; one it was given stays open."""
        if self._own_session and self._session is not None:
            await self._session.close()
            self._session = None

    async def __aenter__(self) -> Self:
        """Use the account in ``async with``."""
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Close the session the account opened."""
        await self.close()

    def __repr__(self) -> str:
        """Show the way it takes, never its credentials."""
        return f"<CloudAccount {self.route.title} at {self.address.host}>"
