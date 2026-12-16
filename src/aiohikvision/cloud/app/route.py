# Copyright (c) Tomas Bedrich and the hikconnect contributors, MIT License
"""The way of the Hik-Connect app: its login, its requests, and the ISAPI it relays."""

from __future__ import annotations

import asyncio
import dataclasses
import json
import re
import time
from base64 import b64encode
from http import HTTPStatus
from typing import TYPE_CHECKING, Any, Final

from yarl import URL

from aiohikvision.cloud._requests import safe_address, send
from aiohikvision.cloud.app.device import AppDevice
from aiohikvision.cloud.app.login import (
    CLIENT_HEADERS,
    CLIENT_TYPE,
    KNOWN_CODES,
    LANGUAGE,
    OK,
    OTHER_REGION,
    PUSH_REGISTRATION,
    Session,
    code_of,
    hashed,
    lifetime_of,
    refusal_of,
    seal_password,
    session_of,
)
from aiohikvision.cloud.app.push import follow
from aiohikvision.cloud.routes import CloudRoute
from aiohikvision.cloud.statuses import RelayRefused
from aiohikvision.isapi.wire.faults import AuthHiccup, NotIsapi, Unreachable
from aiohikvision.isapi.wire.scrub import LOG_SCRUBBER, scrubbed_logger
from aiohikvision.parsers._json import integer, text
from aiohikvision.parsers.cloud import block, parse_app_devices

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, Callable, Mapping

    import aiohttp

    from aiohikvision.models.cloud import CloudDevice, CloudMessage, HikConnectDevice

_LOGGER = scrubbed_logger(__name__)

ADDRESS: Final = "https://api.hik-connect.com"
"""The server every account may ask: it names the one of its region."""
DEVICES_A_PAGE: Final = 50
DEVICE_PARTS: Final = "TIME_PLAN,CONNECTION,SWITCH,STATUS,STATUS_EXT,WIFI,NODISTURB,P2P,KMS,HIDDNS"
"""What a page of the list says of each device, as the app asks for it."""
HOLD_LOGINS: Final = 900.0
"""Seconds without a login after the cloud said there were too many."""

_OFFLINE: Final = frozenset({2003, 2009, 70002})
"""The codes of a device the cloud does not reach."""
_HOST: Final = re.compile(r"[A-Za-z0-9.-]+(?::\d+)?")

_KEYED_PATH: Final = "/v3/userdevices/v1/isapi"
_PLAIN_PATH: Final = "/api/device/isapi"
_PLAIN_COMMAND: Final = "19713"
"""The number of the command that carries ISAPI."""
_PLAIN_OK: Final = 0
_KEYS: Final = (
    ("PUT", re.compile(r"/ISAPI/AccessControl/RemoteControl/door/\d+"), "100044"),
    ("POST", re.compile(r"/ISAPI/SecurityCP/status/outputStatus"), "100067"),
    ("PUT", re.compile(r"/ISAPI/SecurityCP/control/outputs/\d+"), "100014"),
    ("GET", re.compile(r"/ISAPI/VideoIntercom/callerInfo"), "100112"),
    ("PUT", re.compile(r"/ISAPI/VideoIntercom/callSignal"), "100113"),
)
"""The requests the app sends with a key of their own; it sends the others without one."""
_KEYS_WITH_CHANNEL: Final = frozenset({"100044", "100112", "100113"})
"""Those of doors and calls: the app says which channel of the device they are about."""
_CHANNEL: Final = re.compile(r"<channelNo>(\d+)</channelNo>")


class HikConnectApp(CloudRoute):
    """Through the cloud of the Hik-Connect app, by the user and password of a person: the default.

    ``CloudAccount("me@example.com", "password")``. An account made for this, which the owner shares the
    devices with in the app, keeps the owner's password out of it.

    ``terminal_name`` is what the app's list of terminals shows for this client, and ``terminal`` what
    the cloud tells it apart by, 32 hexadecimal digits: made from the user name unless given, so that it
    is the same at every start.
    """

    title = "Hik-Connect"

    def __init__(
        self, *, address: str = ADDRESS, terminal_name: str = "aiohikvision", terminal: str | None = None
    ) -> None:
        """Start from the server of every account; ``address`` is for another one."""
        super().__init__()
        start = safe_address(address)
        if start is None:
            msg = "the address of the cloud is an https:// one"
            raise ValueError(msg)
        self._start = URL(start)
        self._base = self._start
        self._terminal_name = b64encode(terminal_name.encode()).decode()
        self._terminal = terminal
        self._session: Session | None = None
        self._session_lock = asyncio.Lock()
        self._no_login_before = 0.0

    @property
    def address(self) -> URL:
        """The server of its region, once it is known."""
        return self._base

    @property
    def terminal(self) -> str:
        """What the cloud tells this client apart by."""
        return self._terminal or hashed(f"aiohikvision {self.account.secrets[0]}")

    def forget(self) -> None:
        """Forget the session, and the region."""
        self._session = None
        self._base = self._start

    # ----------------------------------------------------------------- login

    async def log_in(self) -> None:
        """Log in, unless a session holds."""
        await self.session()

    async def captcha(self) -> bytes:
        """Return the picture of the code a login asks for."""
        asked = {"account": self.account.secrets[0], "featureCode": self.terminal}
        status, picture = await self._send("GET", "/v3/captcha", params=asked)
        if status != HTTPStatus.OK or not picture or picture.startswith(b"{"):
            msg = "the cloud gave no captcha"
            raise NotIsapi(msg)
        return picture

    async def answer_captcha(self, code: str) -> None:
        """Log in with the code read from that picture."""
        async with self._session_lock:
            self._session = await self._log_in(code)

    async def session(self, refused: Session | None = None) -> Session:
        """Return the session, renewed when it is about to end or is the one ``refused``."""
        async with self._session_lock:
            self.account.raise_if_refused()
            held = self._session
            if held is None:
                held = await self._log_in()
            elif held is refused or time.monotonic() >= held.renew_at:
                held = await self._renew(held)
            self._session = held
            return held

    async def renew_session(self) -> Session:
        """Renew the session now: that registers it for the messages again."""
        async with self._session_lock:
            self.account.raise_if_refused()
            held = self._session
            self._session = await (self._log_in() if held is None else self._renew(held))
            return self._session

    async def _renew(self, held: Session) -> Session:
        """Renew a session; log in again when the cloud does not take it any more."""
        asked = {
            "refreshSessionId": held.renewal,
            "featureCode": self.terminal,
            "checkRedirect": "true",
            "cuName": self._terminal_name,
            **PUSH_REGISTRATION,
        }
        try:
            given = block(await self._ask_openly("PUT", "/v3/apigateway/login", data=asked), "sessionInfo")
        except NotIsapi:
            given = {}
        value, renewal = text(given.get("sessionId")), text(given.get("refreshSessionId"))
        if value is None or renewal is None:
            _LOGGER.debug("%s did not renew the session: logging in again", self.address.host)
            return await self._log_in()
        LOG_SCRUBBER.forget(held.value, held.renewal)
        LOG_SCRUBBER.remember(value, renewal)
        return dataclasses.replace(
            held,
            value=value,
            renewal=renewal,
            renew_at=time.monotonic() + lifetime_of(value),
            gets_messages=True,
        )

    async def _log_in(self, captcha: str = "") -> Session:
        """Log in, on the server of the account's region. Refused credentials stop the account."""
        secrets = self.account.secrets
        if time.monotonic() < self._no_login_before:
            msg = "the cloud had too many logins: it is not asked for another one yet"
            raise Unreachable(msg)
        redirect = ""
        for _ in range(2):
            answer, gets_messages = await self._ask_login(secrets, redirect, captcha)
            code = code_of(answer)
            if (refusal := refusal_of(code, with_captcha=bool(captcha))) is not None:
                self.account.refuse(secrets, refusal)
                raise refusal
            self._move(block(answer, "loginArea").get("apiDomain"))
            session = session_of(answer, secrets[0], gets_messages=gets_messages)
            if session is not None:
                LOG_SCRUBBER.remember(session.value, session.renewal, session.user_id)
                _LOGGER.debug("Logged in to %s", self.address.host)
                return session
            if code != OTHER_REGION:
                break
            redirect = "1"
        said = text(block(answer, "meta").get("message"))
        raise RelayRefused(str(code), f"the cloud did not log in: {code} {said or ''}".rstrip())

    async def _ask_login(
        self, secrets: tuple[str, str], redirect: str, captcha: str
    ) -> tuple[dict[str, Any], bool]:
        """Send the login of the app, or the older one when the cloud does not take it.

        Return the answer, and whether it registered the account for the messages.
        """
        username, password = secrets
        code = {"imageCode": captcha} if captcha else {}
        try:
            key = await self._ask_openly("GET", "/v3/users/publickey")
            asked = {
                "account": username,
                "password": seal_password(key.get("publicKey"), password),
                "featureCode": self.terminal,
                "cuName": self._terminal_name,
                "longitude": "",
                "latitude": "",
                "smsToken": "",
                "redirect": redirect,
                **PUSH_REGISTRATION,
                "msgType": "0",
                "supportSelectRegion": "false",
                "checkSign": "true",
                **code,
            }
            answer = await self._ask_openly("POST", "/v3/users/login/v6", data=asked)
        except NotIsapi as err:
            _LOGGER.debug("The login of the app failed, trying the older one: %s", err)
        else:
            if "loginSession" in answer or code_of(answer) in KNOWN_CODES:
                return answer, True
            _LOGGER.debug("The login of the app gave %s, trying the older one", code_of(answer))
        asked = {"account": username, "password": hashed(password), **code}
        return await self._ask_openly("POST", "/v3/users/login/v2", data=asked), False

    def _move(self, domain: object) -> None:
        """Ask the server of the account's region from now on, when the cloud names one."""
        host = text(domain)
        if host is None:
            return
        if _HOST.fullmatch(host) is None:
            msg = "the cloud names a server that is no host"
            raise NotIsapi(msg)
        self._base = URL(f"{self._start.scheme}://{host}")

    # -------------------------------------------------------------- requests

    async def _send(self, method: str, path: str, **request: Any) -> tuple[int, bytes]:  # noqa: ANN401
        """Send a request in its turn, as the app does."""
        headers = CLIENT_HEADERS | {"featureCode": self.terminal} | (request.pop("headers", None) or {})
        await self.pace.wait()
        return await send(self.account.session, method, self._base / path[1:], headers=headers, **request)

    async def _ask_openly(self, method: str, path: str, **request: Any) -> dict[str, Any]:  # noqa: ANN401
        """Send a request of the login, which has no session yet; hold the next ones after too many."""
        status, payload = await self._send(method, path, **request)
        if status == HTTPStatus.TOO_MANY_REQUESTS:
            self._no_login_before = time.monotonic() + HOLD_LOGINS
        return _document_of(status, payload)

    async def ask(
        self,
        method: str,
        path: str,
        *,
        limits: aiohttp.ClientTimeout | None = None,
        in_query: bool = False,
        **request: Any,  # noqa: ANN401  # params, data or json, as aiohttp takes them
    ) -> dict[str, Any]:
        """Send a request of the account; return its answer, whatever its code says.

        A session the cloud does not take is renewed, and the request sent once more: the cloud did
        nothing with it. ``in_query`` sends the session as a parameter, which one request wants.
        """
        session = await self.session()
        for again in (True, False):  # pragma: no branch  # the second always leaves
            known = {"sessionId": session.value}
            if in_query:
                known |= {"clientType": CLIENT_TYPE, "lang": LANGUAGE, "featureCode": self.terminal}
                status, payload = await self._send(method, path, limits=limits, params=known)
            else:
                known["userId"] = session.user_id
                status, payload = await self._send(method, path, limits=limits, headers=known, **request)
            if status != HTTPStatus.UNAUTHORIZED:
                return _document_of(status, payload)
            if again:
                session = await self.session(refused=session)
        msg = "the cloud refuses the session it has just given"
        raise AuthHiccup(msg)

    async def do(self, method: str, path: str, **request: Any) -> dict[str, Any]:  # noqa: ANN401
        """Send a request of the account, and raise what it was refused with."""
        answer = await self.ask(method, path, **request)
        raise_refusal(answer)
        return answer

    async def pages(self, parts: str) -> AsyncGenerator[dict[str, Any]]:
        """Read the list of devices, a page at a time, with some parts of what the cloud knows."""
        offset = 0
        while True:
            asked = {"groupId": -1, "limit": DEVICES_A_PAGE, "offset": offset, "filter": parts}
            page = await self.do("GET", "/v3/userdevices/v1/devices/pagelist", params=asked)
            yield page
            if block(page, "page").get("hasNext") is not True:
                return
            offset += DEVICES_A_PAGE

    async def devices(self) -> tuple[HikConnectDevice, ...]:
        """Return the devices of the account, online or not."""
        return tuple(
            [device async for page in self.pages(DEVICE_PARTS) for device in parse_app_devices(page)]
        )

    async def relay(
        self,
        device: CloudDevice,
        method: str,
        path: str,
        *,
        content_type: str,  # noqa: ARG002  # the cloud of the app does not ask for it
        body: str = "",
        limits: aiohttp.ClientTimeout | None = None,
        channel: int = 1,
    ) -> str:
        """Send an ISAPI request to a device of the account; return its answer, whatever it says."""
        # The app writes a space before an XML document, and none before JSON
        request = f"{method} {path}\r\n{' ' if body.startswith('<') else ''}{body}"
        serial = serial_of(device)
        key = _key_of(method, path)
        if key is None:
            form = {"subSerial": serial, "cmdId": _PLAIN_COMMAND, "transmissionData": request}
            answer = await self.ask("POST", _PLAIN_PATH, data=form, limits=limits)
            code = integer(answer.get("resultCode"))
            if code != _PLAIN_OK:
                said = text(answer.get("resultDes"))
                raise RelayRefused(str(code), f"the cloud answered {code}" + (f": {said}" if said else ""))
        else:
            form = {"deviceSerial": serial, "apiKey": key, "apiData": request}
            if key in _KEYS_WITH_CHANNEL:
                found = _CHANNEL.search(body)
                form["channelNo"] = found[1] if found else str(channel)
            answer = await self.do("POST", _KEYED_PATH, data=form, limits=limits)
        data = answer.get("data")
        if data is None:
            return ""
        return data if isinstance(data, str) else json.dumps(data)

    # --------------------------------------------------- what it does besides

    async def picture(
        self, device: CloudDevice, channel: int, *, verification_code: str | None = None
    ) -> bytes:
        """Have a channel take a picture, and return it (JPEG)."""
        return await self.at(device, verification_code=verification_code).snapshot(channel)

    def at(self, device: CloudDevice, *, verification_code: str | None = None) -> AppDevice:
        """Return what the cloud does with a device of the account."""
        return AppDevice(self, device, verification_code)

    def messages(
        self,
        state: Mapping[str, str] | None = None,
        *,
        on_state: Callable[[dict[str, str]], None] | None = None,
    ) -> AsyncGenerator[CloudMessage]:
        """Tell what happens on the devices of the account."""
        return follow(self, state, on_state)


def serial_of(device: CloudDevice) -> str:
    """Return what this cloud calls a device: its short serial number."""
    return device.serial or device.id


def _key_of(method: str, path: str) -> str | None:
    """Return the key the app sends an ISAPI request with; None when it sends it without one."""
    bare = path.partition("?")[0]
    return next((key for verb, known, key in _KEYS if verb == method and known.fullmatch(bare)), None)


def raise_refusal(answer: Mapping[str, Any]) -> None:
    """Raise what an answer was refused with, if it was."""
    code = code_of(answer)
    if code in (None, OK):
        return
    if code in _OFFLINE:
        msg = f"the cloud does not reach the device ({code})"
        raise Unreachable(msg)
    said = text(block(answer, "meta").get("message"))
    raise RelayRefused(str(code), f"the cloud answered {code}" + (f": {said}" if said else ""))


def _document_of(status: int, payload: bytes) -> dict[str, Any]:
    """Return the document of an answer, or raise the fault it is."""
    if status == HTTPStatus.TOO_MANY_REQUESTS or status >= HTTPStatus.INTERNAL_SERVER_ERROR:
        msg = f"HTTP {status} from the cloud"
        raise Unreachable(msg)
    try:
        answer = json.loads(payload) if status == HTTPStatus.OK else None
    except ValueError:
        answer = None
    if not isinstance(answer, dict):
        msg = f"HTTP {status} from the cloud, and no document of its own"
        raise NotIsapi(msg)
    return answer
