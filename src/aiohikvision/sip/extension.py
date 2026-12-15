"""Being an extension of another SIP server: an indoor station, Asterisk, FreePBX, VoIP Stack.

A :class:`~aiohikvision.sip.calls.CallServer` takes the calls of the door stations that register with
it. This is the other way round: the call server registers as a phone with the server of somebody
else, which then sends it the calls of that number::

    server = CallServer(transport, advertise="192.0.2.20", on_change=...)
    await server.start()
    extension = server.register(ExtensionAccount("192.0.2.30", "200", "its password"))

Those calls ring, and are answered, as a door station's: ``call.door`` is the address of the server
that sent it, ``call.callee`` the extension it rang and ``call.caller`` who called.

With a Hikvision indoor station (:func:`indoor_extension`) the door station is left as it is: the indoor
station rings first, and the extension with it, its screen and Hik-Connect keep working, and nothing
changes when the extension is away. Some indoor stations only take one they were told of beforehand, by
its serial number, which goes in the REGISTER (:class:`RegisteredDevice`). Follows what the Asterisk
guide of the Hikvision Doorbell add-on says of a DS-KH9310 and a DS-KH9510: never tried on one here.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import socket
from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING, Final
from xml.sax.saxutils import escape

from aiosipua import Registration as SipRegistration
from aiosipua import SipDigestAuth

from aiohikvision.sip.messages import SERVER

if TYPE_CHECKING:
    from collections.abc import Callable

    from aiosipua import SipRequest, SipResponse, SipUAC

    from aiohikvision.sip.transport import Transport

_LOGGER = logging.getLogger(__name__)

SIP_PORT: Final = 5060
INDOOR_STATION_PORT: Final = 5065
"""The port an indoor station takes the registration of its extensions on."""
INDOOR_NUMBERS: Final = 10_000_000_000
"""Added to the number an indoor station gives an extension (5), the number it registers as
(10000000005)."""
INDOOR_SERIAL: Final = "Q12345678"
"""A serial number indoor stations take for an extension that is no device of Hikvision's."""

ANSWER_TIMEOUT: Final = 4.0
"""Seconds to wait for the answer to a REGISTER before sending another: UDP loses some."""
TRIES: Final = 3
"""REGISTERs without an answer after which the server is out of reach."""
RETRY_UNREACHABLE: Final = 30.0
"""Seconds before trying a server out of reach again."""
RETRY_REFUSED: Final = 120.0
"""Seconds before trying again a server that refused the account: one that blocks an address after some
bad logins (ten in a minute, for VoIP Stack) must not."""
REFRESH_AT: Final = 0.5
"""The part of the time granted after which it registers again, so that a lost REGISTER has time left."""
SHORTEST_PAUSE: Final = 1.0
"""Seconds between two attempts, at least."""
GOODBYE_TIMEOUT: Final = 2.0
"""Seconds the server has to acknowledge that the extension leaves."""


class ExtensionState(StrEnum):
    """Where the registration of an extension is."""

    REGISTERING = "registering"
    """Asked, and not answered yet."""
    REGISTERED = "registered"
    """The server has it: its calls come."""
    REFUSED = "refused"
    """The server does not take the account: ``Extension.reason`` says what it answered."""
    UNREACHABLE = "unreachable"
    """The server does not answer, or its name is not known."""
    STOPPED = "stopped"
    """It left."""


@dataclass(frozen=True, slots=True)
class RegisteredDevice:
    """The device an extension says it is to an indoor station, which looks for its serial number."""

    serial: str = INDOOR_SERIAL
    """The serial number the indoor station was told of."""
    name: str = "aiohikvision"
    """The name it shows for the device."""
    mac: str = "00:00:5e:00:53:01"
    """Its MAC address: the default is no device's (those kept for documentation)."""

    @property
    def document(self) -> str:
        """What goes in the REGISTER."""
        return (
            "<regXML>\r\n<version>V2.0.0</version>\r\n"
            f"<regDevName>{escape(self.name)}</regDevName>\r\n"
            f"<regDevSerial>{escape(self.serial)}</regDevSerial>\r\n"
            f"<regDevMacAddr>{escape(self.mac)}</regDevMacAddr>\r\n</regXML>"
        )


@dataclass(frozen=True, slots=True)
class ExtensionAccount:
    """The account of an extension on a SIP server, reached over UDP."""

    server: str
    """The address of the server: an IPv4 address, or a name."""
    number: str
    """The number (extension) to be."""
    password: str = field(default="", repr=False)
    """Its password; empty for a server that asks for none."""
    port: int = SIP_PORT
    """The UDP port of the server."""
    user_name: str | None = None
    """The user name to log in with, where the server tells it from the number; None for the number."""
    expires: int = 600
    """How long a registration lasts, in seconds; a server that wants longer says so, and gets it."""
    device: RegisteredDevice | None = None
    """What to say of the device, for an indoor station that asks; None for another server."""


def indoor_extension(
    address: str,
    password: str,
    *,
    number: int = 5,
    device: RegisteredDevice | None = None,
) -> ExtensionAccount:
    """Return the account of an extension of a Hikvision indoor station.

    ``number`` is the one the indoor station has for it (its **No.** in iVMS-4200), ``password`` the
    registration password of the indoor station, and ``device`` what it was told of the extension.
    An old indoor station sends its calls to port 5060 whatever the extension says: bind that one.
    """
    if number < 1:
        msg = "the number of an extension is 1 or more"
        raise ValueError(msg)
    return ExtensionAccount(
        address,
        str(INDOOR_NUMBERS + number),
        password,
        port=INDOOR_STATION_PORT,
        device=device or RegisteredDevice(),
    )


class Outgoing:
    """The transport of our own requests, which gives a REGISTER what it says of the device.

    aiosipua sends a REGISTER without a body, and has no way to give it one.
    """

    def __init__(self, transport: Transport) -> None:
        """Send through the transport of the call server."""
        self._transport = transport
        self.documents: dict[str, str] = {}
        """What goes in the REGISTERs of an extension, by their Call-ID."""

    def send(self, message: SipRequest | SipResponse, addr: tuple[str, int]) -> None:
        """Send a message, a REGISTER with its document."""
        document = self.documents.get(message.call_id or "")
        if document is not None:
            message.headers.set_single("Content-Type", "text/xml")
            message.body = document.encode()
        self._transport.send(message, addr)


class Extension:
    """An extension registered with a SIP server, and kept so until it stops.

    Made by :meth:`CallServer.register <aiohikvision.sip.calls.CallServer.register>`.
    """

    def __init__(
        self,
        account: ExtensionAccount,
        transport: Transport,
        uac: SipUAC,
        *,
        on_change: Callable[[Extension], None] | None = None,
    ) -> None:
        """Prepare to register through ``uac``, which gets the answers of the server."""
        self.account = account
        self.state = ExtensionState.STOPPED
        self.reason = ""
        """What the server answered when it refused; empty otherwise."""
        self._transport = transport
        self._uac = uac
        self._on_change = on_change
        self._answered = asyncio.Event()
        self._until = 0.0
        self._task: asyncio.Task[None] | None = None
        # The usual port is left out, as every server expects
        address = account.server if account.port == SIP_PORT else f"{account.server}:{account.port}"
        self._registration = SipRegistration(
            uac,
            f"sip:{account.number}@{address}",
            (account.server, account.port),
            expires=account.expires,
            auth=SipDigestAuth(account.user_name or account.number, account.password),
            registrar_uri=f"sip:{address}",
            user_agent=SERVER,
        )
        self._registration.on_registered = self._on_registered
        self._registration.on_failed = self._on_failed

    @property
    def call_id(self) -> str:
        """The Call-ID of its REGISTERs: the answers that have it are its own."""
        return self._registration.call_id

    @property
    def host(self) -> str:
        """The IP address of the server; empty until it is known."""
        return self._transport.servers.get(self.call_id, "")

    @property
    def registered(self) -> bool:
        """Whether the server has it now."""
        return self.state is ExtensionState.REGISTERED

    def start(self) -> None:
        """Register, and keep registered; :attr:`state` and ``on_change`` say how it goes."""
        if self._task is None:
            self._set(ExtensionState.REGISTERING)
            self._task = asyncio.get_running_loop().create_task(self._keep())

    async def stop(self) -> None:
        """Leave the server, which no longer sends its calls."""
        if self._task is None:
            return
        self._task.cancel()
        await asyncio.wait([self._task])
        self._task = None
        if self.registered:
            await self._leave()
        # aiosipua keeps a registration for ever: an answer that comes late must not bring it back
        self._uac._registrations.pop(self.call_id, None)  # noqa: SLF001
        self._transport.servers.pop(self.call_id, None)
        self._set(ExtensionState.STOPPED)

    async def _leave(self) -> None:
        """Tell the server, and wait for it a little: it may ask for the password again."""
        leaving = self._registration
        before = leaving.state
        leaving.on_failed = None  # refused or not, we leave
        leaving.unregister()
        with contextlib.suppress(TimeoutError):
            async with asyncio.timeout(GOODBYE_TIMEOUT):
                while leaving.state is before:  # noqa: ASYNC110  # aiosipua tells nobody once it is done
                    await asyncio.sleep(0.01)

    async def _keep(self) -> None:
        """Register again and again: before the time granted runs out, or after a while when it failed."""
        loop = asyncio.get_running_loop()
        while True:
            answered = await self._try()
            if answered and not self.reason:
                await asyncio.sleep(max((self._until - loop.time()) * REFRESH_AT, SHORTEST_PAUSE))
                continue
            if not answered and (not self.registered or loop.time() >= self._until):
                self._set(ExtensionState.UNREACHABLE)
            await asyncio.sleep(RETRY_REFUSED if answered else self._pause(loop.time()))

    def _pause(self, now: float) -> float:
        """How long to wait after no answer: less while the server still has us, before it does not."""
        left = self._until - now if self.registered else RETRY_UNREACHABLE
        return min(RETRY_UNREACHABLE, max(left * REFRESH_AT, SHORTEST_PAUSE))

    async def _try(self) -> bool:
        """Send REGISTERs until one is answered; False when none is."""
        try:
            self._know(await _address_of(self.account.server))
        except OSError as err:
            _LOGGER.debug("The name of SIP server %s is not known: %s", self.account.server, err)
            return False
        self.reason = ""
        self._answered.clear()
        for _ in range(TRIES):
            self._registration.register()
            with contextlib.suppress(TimeoutError):
                async with asyncio.timeout(ANSWER_TIMEOUT):
                    await self._answered.wait()
                return True
        return False

    def _know(self, host: str) -> None:
        """Take the address of the server, which its name may change: only it is heard."""
        self._transport.servers[self.call_id] = host
        self._registration.registrar = (host, self.account.port)

    def _on_registered(self, registration: SipRegistration) -> None:
        self._until = asyncio.get_running_loop().time() + registration.granted_expires
        self._answered.set()
        self._set(ExtensionState.REGISTERED)

    def _on_failed(self, _registration: SipRegistration, status: int, reason: str) -> None:
        self.reason = f"{status} {reason}".strip()
        self._answered.set()
        self._set(ExtensionState.REFUSED)

    def _set(self, state: ExtensionState) -> None:
        """Change the state, and say so."""
        if state is self.state:
            return
        self.state = state
        _LOGGER.info(
            "Extension %s of %s: %s %s", self.account.number, self.account.server, state, self.reason
        )
        if self._on_change is not None:
            self._on_change(self)


async def _address_of(server: str) -> str:
    """Return the IPv4 address of a server; ``OSError`` when its name has none."""
    found = await asyncio.get_running_loop().getaddrinfo(
        server, None, family=socket.AF_INET, type=socket.SOCK_DGRAM
    )
    return str(found[0][4][0])


__all__ = [
    "Extension",
    "ExtensionAccount",
    "ExtensionState",
    "Outgoing",
    "RegisteredDevice",
    "indoor_extension",
]
