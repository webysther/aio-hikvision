"""A stand-in for hikaxpro 2.3 (https://github.com/petrleocompel/hikaxpro): ``HikAxPro``, on aiohikvision.

It answers with the panel's own JSON, as hikaxpro does, and has its ``consts`` and ``errors``. Differs: a
panel out of reach raises :class:`PanelUnreachable`, a ``ConnectionError``, where hikaxpro lets the one
of requests through; a refused account stops the requests before the panel locks it.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from http import HTTPStatus
from typing import TYPE_CHECKING, Any, Final
from urllib.parse import urlsplit

from aiohikvision.errors import HikvisionError
from aiohikvision.isapi.wire.faults import (
    BadCredentials,
    DeviceRejected,
    Forbidden,
    LockedOut,
    Unreachable,
    Unsupported,
)
from aiohikvision.isapi.wire.xmlview import XmlError, parse
from aiohikvision.shim._background import Connection, address_of, run
from aiohikvision.shim.hikaxpro import consts, errors
from aiohikvision.shim.hikaxpro.errors import IncorrectResponseContentError, UnexpectedResponseCodeError

if TYPE_CHECKING:
    from aiohikvision.patterns.hikvision import Hikvision

__all__ = [
    "USER_LEVEL_ADMIN_OPERATOR",
    "USER_LEVEL_INSTALLER",
    "HikAxPro",
    "IncorrectResponseContentError",
    "PanelUnreachable",
    "Response",
    "UnexpectedResponseCodeError",
    "consts",
    "errors",
]

_LOGGER = logging.getLogger(__name__)

USER_LEVEL_INSTALLER: Final = 0
USER_LEVEL_ADMIN_OPERATOR: Final = 1

_WHOLE_PANEL: Final = "0xffffffff"
"""What the panel calls all its areas."""
_LEVEL_HEADER: Final = "X-Userlevel"
"""The header that says whether the account is the installer's or an administrator's."""
_STATUS: Final = "/ISAPI/SecurityCP/status/"
_CONTROL: Final = "/ISAPI/SecurityCP/control/"
_LOGOUT: Final = "/ISAPI/Security/sessionLogout"
_INTERFACES: Final = "/ISAPI/System/Network/interfaces"
_STATUS_OF: Final[dict[type[HikvisionError], HTTPStatus]] = {
    BadCredentials: HTTPStatus.UNAUTHORIZED,
    LockedOut: HTTPStatus.UNAUTHORIZED,
    Forbidden: HTTPStatus.FORBIDDEN,
    Unsupported: HTTPStatus.NOT_FOUND,
}
"""The HTTP status each fault of the library stands for."""


class PanelUnreachable(Unreachable, ConnectionError):  # noqa: N818  # named as the library's
    """The panel did not answer: a ``ConnectionError`` too, which is what the users of hikaxpro catch."""


@dataclass(frozen=True, slots=True)
class Response:
    """An answer of the panel, read as one of requests."""

    status_code: int
    content: bytes

    @property
    def text(self) -> str:
        """The answer as text."""
        return self.content.decode("utf-8", "replace")

    def json(self) -> Any:  # noqa: ANN401  # whatever the panel answers
        """Read the answer as JSON."""
        return json.loads(self.text)


class HikAxPro:
    """An AX PRO alarm panel. ``host`` may carry a port; nothing is sent until it is asked something."""

    def __init__(self, host: str, username: str, password: str, user_level: int | None = None) -> None:
        """Hold the address of a panel and an account of it; ``user_level`` is a ``USER_LEVEL_``."""
        self.host = host
        self.username = username
        self.password = password
        self.user_level = user_level
        self._connection: Connection | None = None

    @staticmethod
    def set_logging_level(level: int | str) -> None:
        """Set how much is logged."""
        _LOGGER.setLevel(level)

    # ----------------------------------------------------------------- login

    def connect(self) -> bool:
        """Log in to the panel, as its web page does; False when it does not let the account in.

        A panel out of reach raises :class:`PanelUnreachable`: that says nothing of the account.
        """
        try:
            self._reach()
        except Unreachable as err:
            raise PanelUnreachable(str(err)) from err
        except HikvisionError as err:
            _LOGGER.error("Unable to log in to %s: %s", self.host, err)  # noqa: TRY400  # said, not a bug
            return False
        return True

    def _reach(self) -> Hikvision:
        """Return the panel anew."""
        self._connection = None
        host, port, https = address_of(self.host, None)
        self._connection = Connection(
            host,
            self.username,
            self.password,
            port=port,
            https=https,
            session_login=True,
            headers=None if self.user_level is None else {_LEVEL_HEADER: str(self.user_level)},
        )
        return self._connection.hik

    def is_logged_in(self) -> bool:
        """Return whether the panel let the account in."""
        return self._connection is not None

    def logout(self) -> bool:
        """End the session of the panel; the next request logs in again."""
        self._ask_json(_LOGOUT, "PUT")
        self._connection = None
        return True

    # -------------------------------------------------------------- requests

    @staticmethod
    def build_url(endpoint: str, is_json: bool = False) -> str:  # noqa: FBT001, FBT002  # as hikaxpro's
        """Return a path, asking for JSON when wanted."""
        return f"{endpoint}{'&' if '?' in endpoint else '?'}format=json" if is_json else endpoint

    def make_request(
        self,
        endpoint: str,
        method: str,
        data: Any = None,  # noqa: ANN401  # whatever hikaxpro's callers send
        is_json: bool = False,  # noqa: FBT001, FBT002
    ) -> Response:
        """Send a request to a path or an address of the panel, logging in first when it is not yet."""
        parts = urlsplit(endpoint)
        path = f"{parts.path}?{parts.query}" if parts.query else parts.path
        given = data is None or isinstance(data, str | bytes)
        body = data if given and not (is_json and data is not None) else json.dumps(data)
        content_type = "application/json" if is_json else "application/xml; charset=UTF-8"
        try:
            hik = self._connection.hik if self._connection is not None else self._reach()
            reply = run(hik.device.link.call(method, path, body=body, content_type=content_type))
        except Unreachable as err:
            raise PanelUnreachable(str(err)) from err
        except HikvisionError as err:
            return Response(_status_of(err), str(err).encode())
        return Response(reply.status, reply.body)

    def _ask_json(self, path: str, method: str = "GET", data: Any = None) -> Any:  # noqa: ANN401
        response = self.make_request(self.build_url(path, is_json=True), method, data=data, is_json=True)
        if response.status_code != HTTPStatus.OK:
            raise UnexpectedResponseCodeError(response.status_code, response.text)
        return response.json()

    # --------------------------------------------------------------- arming

    def arm_home(self, sub_id: int | None = None, code: str | None = None) -> Any:  # noqa: ANN401
        """Arm an area with people at home, the whole panel without one; ``code`` is the keypad's."""
        return self._operate("arm/{}?ways=stay", sub_id, code)

    def arm_away(self, sub_id: int | None = None, code: str | None = None) -> Any:  # noqa: ANN401
        """Arm an area with nobody at home, the whole panel without one."""
        return self._operate("arm/{}?ways=away", sub_id, code)

    def disarm(self, sub_id: int | None = None, code: str | None = None) -> Any:  # noqa: ANN401
        """Disarm an area, the whole panel without one."""
        return self._operate("disarm/{}", sub_id, code)

    def _operate(self, command: str, area: int | None, code: str | None) -> Any:  # noqa: ANN401
        path = _CONTROL + command.format(_WHOLE_PANEL if area is None else area)
        data = {"Operate": {"moduleOperateCode": code}} if code is not None else None
        return self._ask_json(path, "PUT", data)

    def bypass_zone(self, zone_id: int) -> bool:
        """Leave a zone out."""
        self._ask_json(f"{_CONTROL}bypass/{zone_id}", "PUT")
        return True

    def recover_bypass_zone(self, zone_id: int) -> bool:
        """Take a zone back; False when the panel refuses."""
        path = self.build_url(f"{_CONTROL}Recoverbypass/{zone_id}", is_json=True)
        return self.make_request(path, "PUT").status_code == HTTPStatus.OK

    # --------------------------------------------------------------- status

    def subsystem_status(self) -> Any:  # noqa: ANN401
        """Return how each area stands."""
        return self._ask_json(f"{_STATUS}subSystems")

    def peripherals_status(self) -> Any:  # noqa: ANN401
        """Return how the sirens, the keypads, the repeaters and the others stand."""
        return self._ask_json(f"{_STATUS}exDevStatus")

    def zone_status(self) -> Any:  # noqa: ANN401
        """Return how each zone stands."""
        return self._ask_json(f"{_STATUS}zones")

    def host_status(self) -> Any:  # noqa: ANN401
        """Return how the panel itself stands."""
        return self._ask_json(f"{_STATUS}host")

    def siren_status(self) -> Any:  # noqa: ANN401
        """Return how the sirens stand."""
        return self._ask_json(f"{_STATUS}sirenStatus")

    def keypad_status(self) -> Any:  # noqa: ANN401
        """Return how the keypads stand."""
        return self._ask_json(f"{_STATUS}keypadStatus")

    def repeater_status(self) -> Any:  # noqa: ANN401
        """Return how the repeaters stand."""
        return self._ask_json(f"{_STATUS}repeaterStatus")

    def get_area_arm_status(self, area_id: int) -> str:
        """Return whether an area is armed, in the panel's word; empty when it does not say."""
        data = {"SubSysList": [{"SubSys": {"id": area_id}}]}
        path = self.build_url(f"{_STATUS}armStatus", is_json=True)
        try:
            return str(
                self.make_request(path, "POST", data, is_json=True).json()["ArmStatusList"][0]["ArmStatus"][
                    "status"
                ]
            )
        except (IndexError, KeyError, TypeError, ValueError):
            return ""

    def get_interface_mac_address(self, interface_id: int) -> str:
        """Return the MAC address of a network interface; empty without it."""
        try:
            interfaces = parse(self.make_request(_INTERFACES, "GET").content).walk("NetworkInterface")
        except XmlError:
            return ""
        wanted = (each for each in interfaces if each.text("id") == str(interface_id))
        return next((each.text("Link/MACAddress") or "" for each in wanted), "")


def _status_of(err: HikvisionError) -> int:
    """Return the HTTP status a fault stands for."""
    if isinstance(err, DeviceRejected):
        return err.status
    return next(
        (status for kind, status in _STATUS_OF.items() if isinstance(err, kind)), HTTPStatus.BAD_GATEWAY
    )
