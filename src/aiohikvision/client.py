"""The entry point of aiohikvision for ISAPI: connect to a device.

::

    import asyncio

    from aiohikvision import HikvisionClient


    async def main() -> None:
        async with HikvisionClient() as client:
            device = await client.connect("192.0.2.10", "admin", "password")
            print(device.identity.model, device.capabilities.domains)


    asyncio.run(main())
"""

from __future__ import annotations

import asyncio
import contextlib
from typing import TYPE_CHECKING, Final, Self

from aiohikvision._extras import require

require("isapi")

import aiohttp  # noqa: E402

from aiohikvision.device import Device  # noqa: E402
from aiohikvision.isapi.wire.faults import SdkPortOnly, Unreachable  # noqa: E402
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink  # noqa: E402

if TYPE_CHECKING:
    import ssl
    from collections.abc import Iterable
    from types import TracebackType

    from aiohikvision.behaviours import BehaviourPatch
    from aiohikvision.behaviours.rules import Rule
    from aiohikvision.cloud.account import CloudAccount
    from aiohikvision.models.cloud import CloudDevice
    from aiohikvision.sdk.link import SdkLink

HTTP_PORT = 80
HTTPS_PORT = 443
SDK_PORT: Final = 8000
"""The port of Hikvision's SDK, unless the device was set otherwise."""
SDK_PORT_WITHIN: Final = 3.0
"""Seconds to wait for that port, asked only once HTTP did not answer."""


class HikvisionClient:
    """Connects to Hikvision devices over ISAPI, with an aiohttp session.

    Give it the session of your application (Home Assistant's, for one); without one, the
    client opens its own and closes it with :meth:`close` (or ``async with``). ``rules`` and
    ``overrides`` change the behaviours of the devices it connects to
    (:mod:`aiohikvision.behaviours.rules`).
    """

    def __init__(
        self,
        session: aiohttp.ClientSession | None = None,
        *,
        rules: Iterable[Rule] = (),
        overrides: BehaviourPatch | None = None,
    ) -> None:
        """Use a session, or open one when needed."""
        self._session = session
        self._own_session = session is None
        # The links whose session on the device ends with the client
        self._sdk_links: list[SdkLink] = []
        self.rules = tuple(rules)
        self.overrides = overrides

    @property
    def session(self) -> aiohttp.ClientSession:
        """Return the session of the client, opening one when it has none."""
        if self._session is None:
            self._session = aiohttp.ClientSession()
        return self._session

    async def connect(
        self,
        host: str,
        username: str,
        password: str,
        *,
        port: int | None = None,
        https: bool = False,
        ssl_context: ssl.SSLContext | None = None,
        trusted: bool = False,
        session_login: bool = False,
        allow_basic_over_http: bool = False,
        rtsp_port: int | None = None,
        sdk: bool = False,
    ) -> Device:
        """Connect to a device and read who it is, what it can do and how it behaves.

        ``trusted``: the credentials are stored ones that already worked, not a new login (the
        link then tells a passing refusal from a wrong password). ``ssl_context`` replaces the
        session's TLS settings for an HTTPS device. ``session_login``: log in as the device's
        web page does even when it offers digest (an alarm panel that refuses digest); without
        it, only a device that offers no HTTP authentication usable safely is logged in so.
        ``allow_basic_over_http``: send basic authentication over plain HTTP to a device that
        offers nothing better, password readable on the network (a warning says so), instead
        of refusing it. ``rtsp_port``: the RTSP port to use instead of the one the device
        reports, for a device reached through port forwarding or a proxy. ``sdk``: send the
        requests through port 8000, the one of Hikvision's SDK, instead of the web server
        (``aiohikvision[sdk]``); ``port`` is then that one, the options of HTTP say nothing,
        and :meth:`close` ends the session it opens on the device.

        A device that does not answer over HTTP and does on port 8000 raises ``SdkPortOnly``, an
        ``Unreachable``; with ``trusted``, only ``Unreachable``, as it may be restarting.
        """
        if sdk:
            return await self._connect_through_sdk_port(
                host, username, password, port=port, trusted=trusted, rtsp_port=rtsp_port
            )
        link = IsapiLink(
            self.session,
            Endpoint(host, port or (HTTPS_PORT if https else HTTP_PORT), "https" if https else "http"),
            username,
            password,
            trusted=trusted,
            ssl_context=ssl_context,
            session_login=session_login,
            allow_basic_over_http=allow_basic_over_http,
        )
        try:
            return await Device.from_link(
                link, rules=self.rules, overrides=self.overrides, rtsp_port=rtsp_port
            )
        except Unreachable as err:
            # Only the fault itself: a name not resolved or an untrusted certificate says what is wrong
            if type(err) is not Unreachable or trusted or not await _takes_connections(host, SDK_PORT):
                raise
            msg = f"nothing answers over HTTP, but port {SDK_PORT} does: connect with sdk=True"
            raise SdkPortOnly(msg) from err

    async def _connect_through_sdk_port(
        self,
        host: str,
        username: str,
        password: str,
        *,
        port: int | None,
        trusted: bool,
        rtsp_port: int | None,
    ) -> Device:
        """Connect through port 8000, ending the session on the device if that fails."""
        from aiohikvision.sdk.link import SdkLink  # noqa: PLC0415  # needs [sdk]

        link = SdkLink(self.session, Endpoint(host, port or SDK_PORT), username, password, trusted=trusted)
        try:
            device = await Device.from_link(
                link, rules=self.rules, overrides=self.overrides, rtsp_port=rtsp_port
            )
        except BaseException:
            await link.close()
            raise
        self._sdk_links.append(link)
        return device

    async def connect_cloud(
        self, account: CloudAccount, device: CloudDevice | str, *, verification_code: str | None = None
    ) -> Device:
        """Connect to a device through Hikvision's cloud, with an account that has it.

        ``device`` is one of ``account.devices()``, or the serial number or the id of one. Documents
        only go through (:mod:`aiohikvision.cloud`), with the session of the account and at its pace:
        it takes several seconds. ``verification_code`` (on the label of the device) reads the pictures
        of one that encrypts them. Needs ``aiohikvision[cloud]``, and was never tried with a real account.
        """
        from aiohikvision.cloud.link import CloudLink  # noqa: PLC0415  # needs [cloud]

        found = await account.find(device) if isinstance(device, str) else device
        link = CloudLink(account, found, verification_code=verification_code)
        return await Device.from_link(link, rules=self.rules, overrides=self.overrides)

    async def close(self) -> None:
        """Close the session the client opened; a session it was given stays open.

        Those it opened on devices through port 8000 end too.
        """
        links, self._sdk_links = self._sdk_links, []
        for link in links:
            await link.close()
        if self._own_session and self._session is not None:
            await self._session.close()
            self._session = None

    async def __aenter__(self) -> Self:
        """Use the client in ``async with``."""
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Close the session the client opened."""
        await self.close()


async def _takes_connections(host: str, port: int) -> bool:
    """Tell whether a device takes connections on a port; nothing is sent."""
    try:
        async with asyncio.timeout(SDK_PORT_WITHIN):
            _, writer = await asyncio.open_connection(host, port)
    except (OSError, TimeoutError):
        return False
    writer.close()
    with contextlib.suppress(OSError):
        await writer.wait_closed()
    return True
