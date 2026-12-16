"""The way an account takes through the cloud: the strategy :class:`CloudAccount` is given."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, NoReturn

from aiohikvision.cloud._requests import PACE_WINDOW, REQUESTS_A_SECOND, Pace
from aiohikvision.isapi.wire.faults import Unsupported

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, Callable, Mapping

    import aiohttp
    from yarl import URL

    from aiohikvision.cloud.account import CloudAccount
    from aiohikvision.cloud.app.device import AppDevice
    from aiohikvision.models.cloud import CloudDevice, CloudMessage


class CloudRoute(ABC):
    """How an account gets in, which devices it has, and how a request reaches one.

    Write one for another way to the devices: the five methods without a body are all the rest of
    the library needs. What a way does not do raises ``Unsupported``. It holds what it learnt of its
    account (a token, a server), so it serves one account only.
    """

    title: str
    """What it is called in the messages."""
    untried: bool = False
    """Whether nobody is known to have used it with a real account: the log says so, once."""

    def __init__(self) -> None:
        """Belong to no account yet."""
        self._account: CloudAccount | None = None
        self.pace = Pace(REQUESTS_A_SECOND, PACE_WINDOW)
        """The pace of its requests, which every device of the account shares."""

    def attach(self, account: CloudAccount) -> None:
        """Serve an account, the only one it will."""
        if self._account is not None:
            msg = "this route serves another account: make one for each"
            raise ValueError(msg)
        self._account = account

    @property
    def account(self) -> CloudAccount:
        """The account it serves."""
        if self._account is None:
            msg = "this route serves no account yet: give it to a CloudAccount"
            raise RuntimeError(msg)
        return self._account

    @property
    @abstractmethod
    def address(self) -> URL:
        """The server it asks."""

    @abstractmethod
    def forget(self) -> None:
        """Forget what the account got in with: its credentials were replaced."""

    @abstractmethod
    async def log_in(self) -> None:
        """Let the account in, unless it is. It reads the credentials from ``account.secrets``.

        Refused ones go to ``account.refuse()``, which stops every request until they are replaced.
        """

    @abstractmethod
    async def devices(self) -> tuple[CloudDevice, ...]:
        """Return the devices of the account, online or not."""

    @abstractmethod
    async def relay(
        self,
        device: CloudDevice,
        method: str,
        path: str,
        *,
        content_type: str,
        body: str = "",
        limits: aiohttp.ClientTimeout | None = None,
        channel: int = 1,
    ) -> str:
        """Send an ISAPI request to a device; return its answer, whatever it says.

        ``channel`` is the one of the device the request is about, for a cloud that asks for it.
        """

    # ------------------------------------------------- what not every way does

    def _lacks(self, what: str) -> NoReturn:
        """Say what this way does not do."""
        msg = f"{self.title} has no {what}"
        raise Unsupported(msg)

    async def picture(
        self,
        device: CloudDevice,  # noqa: ARG002  # for the ways that have pictures
        channel: int,  # noqa: ARG002
        *,
        verification_code: str | None = None,  # noqa: ARG002
    ) -> bytes:
        """Take a picture of a channel (JPEG)."""
        self._lacks("pictures: it relays XML and JSON only")

    def at(
        self,
        device: CloudDevice,  # noqa: ARG002
        *,
        verification_code: str | None = None,  # noqa: ARG002
    ) -> AppDevice:
        """Return what the cloud itself does with a device, besides relaying ISAPI."""
        self._lacks("functions of its own: use connect_cloud()")

    def messages(
        self,
        state: Mapping[str, str] | None = None,  # noqa: ARG002
        *,
        on_state: Callable[[dict[str, str]], None] | None = None,  # noqa: ARG002
    ) -> AsyncGenerator[CloudMessage]:
        """Tell what happens on the devices of the account."""
        self._lacks("messages")

    async def captcha(self) -> bytes:
        """Return the picture of the code a login asks for."""
        self._lacks("captcha")

    async def answer_captcha(self, code: str) -> None:  # noqa: ARG002
        """Log in with the code read from that picture."""
        self._lacks("captcha")
