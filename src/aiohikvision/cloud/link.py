"""An ISAPI link whose requests the cloud relays to the device (:mod:`aiohikvision.cloud`)."""

from __future__ import annotations

import json
from http import HTTPStatus
from typing import TYPE_CHECKING, Final

from aiohikvision.cloud.account import REQUEST_TIMEOUT
from aiohikvision.cloud.statuses import RelayRefused, device_status_of
from aiohikvision.isapi.wire.carried import METHODS, CarriedLink, document_type, headers_of
from aiohikvision.isapi.wire.faults import Unsupported, read_status, says_failure
from aiohikvision.isapi.wire.link import Endpoint
from aiohikvision.services._untried import say_untried

if TYPE_CHECKING:
    import aiohttp
    from multidict import CIMultiDictProxy

    from aiohikvision.cloud.account import CloudAccount
    from aiohikvision.errors import HikvisionError
    from aiohikvision.models.cloud import CloudDevice

_XML: Final = "application/xml"
_JSON: Final = "application/json"
_CARRIED: Final = (_XML, _JSON, "application/x-www-form-urlencoded")
"""The documents the cloud relays."""


class CloudLink(CarriedLink):
    """Sends the ISAPI requests of a device through the cloud, with the account that has it.

    The keys belong to the account, not to the device: the link has no address nor password of
    the device to give (:attr:`credentials` raises ``Unsupported``), and refused keys stop every
    link of the account (:attr:`blocked`) until :meth:`replace_credentials`.
    """

    carrier = "the cloud"

    def __init__(
        self,
        account: CloudAccount,
        device: CloudDevice,
        *,
        request_timeout: float = REQUEST_TIMEOUT,
        write_timeout: float = REQUEST_TIMEOUT,
    ) -> None:
        """Reach a device of the account."""
        address = account.address
        super().__init__(
            account.session,
            Endpoint(address.host or "", address.port or 0, address.scheme),
            "",
            "",
            request_timeout=request_timeout,
            write_timeout=write_timeout,
        )
        self.account = account
        self.cloud_device = device

    @property
    def blocked(self) -> HikvisionError | None:
        """The fault that stopped all traffic: the keys of the account refused, or the device locked."""
        return self.account.refused or super().blocked

    def raise_if_blocked(self) -> None:
        """Raise the standing block, the account's first."""
        if self.account.refused is not None:
            raise self.account.refused
        super().raise_if_blocked()

    @property
    def credentials(self) -> tuple[str, str]:
        """Refuse: the keys are the cloud's, and must reach neither the device nor its address."""
        self._refuse_to_carry("what needs the address or the password of the device")

    @property
    def secrets(self) -> tuple[str, ...]:
        """What a report of the device must not show: the keys, and what the cloud calls the device."""
        device = self.cloud_device
        return (self.endpoint.host, *self.account.secrets, device.id, device.serial or "", device.name or "")

    @property
    def auth_scheme(self) -> str | None:
        """``cloud`` once the account got in, else None."""
        return "cloud" if self._auth_checked else None

    def replace_credentials(self, username: str, password: str) -> None:
        """Replace the keys of the account, ``appKey`` and ``secretKey``, for every device of it."""
        self.account.replace_keys(username, password)
        super().replace_credentials("", "")

    async def _establish(self) -> None:
        """Let the account in, if it is not yet."""
        await self.account.log_in()
        self._auth_checked = True

    async def _raw(
        self,
        method: str,
        path: str,
        headers: dict[str, str],
        body: bytes | None,
        limits: aiohttp.ClientTimeout,
    ) -> tuple[int, CIMultiDictProxy[str], bytes]:
        """Have one request relayed, and give its answer the HTTP status it stands for."""
        if method not in METHODS:
            self._refuse_to_carry(method)
        kind = headers.get("Content-Type", "").partition(";")[0]
        if body is None:
            # The cloud wants one for a request without a body too: what the answer should be
            kind = _JSON if "format=json" in path else _XML
        elif kind not in _CARRIED:
            self._refuse_to_carry(kind)
        say_untried("ISAPI through the cloud (Hik-Connect for Teams)")
        try:
            answer = await self.account.relay(
                self.cloud_device,
                method,
                path,
                content_type=kind,
                body=(body or b"").decode(),
                limits=limits,
            )
        except RelayRefused as err:
            said = device_status_of(err.code)
            if said is None:
                raise
            return HTTPStatus.BAD_REQUEST, headers_of(_JSON), json.dumps(said).encode()
        document = answer.encode()
        answered = document_type(document)
        if answered not in ("", _XML, _JSON):
            msg = f"the cloud gave no document for {path.partition('?')[0]}: it relays XML and JSON only"
            raise Unsupported(msg)
        # The cloud leaves the HTTP status of the device out: its status block says as much
        failed = says_failure(read_status(answer))
        return HTTPStatus.BAD_REQUEST if failed else HTTPStatus.OK, headers_of(answered), document
