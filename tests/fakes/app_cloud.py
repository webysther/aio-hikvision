"""The cloud of the Hik-Connect app: its HTTP side, relaying to a fake ISAPI device.

It speaks what the app and hikconnect speak: the login (with its RSA key, the older one and the
captcha), the sessions, the list of devices by pages, the two ways of relaying ISAPI, and the
requests of its own (doors, calls, pictures, alarm areas, the servers of the video, the talk and the
messages). Those servers are in :mod:`tests.fakes.app_servers`.
"""

from __future__ import annotations

import base64
import hashlib
import json
from dataclasses import dataclass, field
from functools import cache
from typing import TYPE_CHECKING, Any, Self

from aiohttp import ClientSession, web
from aiohttp.test_utils import TestServer
from cryptography.hazmat.primitives import padding, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.asymmetric.padding import PKCS1v15
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from tests.fakes.isapi import FakeIsapiDevice

if TYPE_CHECKING:
    from types import TracebackType

SERIAL = "K00000001"
CAPTCHA = "wxyz"
PICTURE = b"\xff\xd8 a picture of the tests \xff\xd9"
NO_CALL = (
    '{"statusCode": 4, "statusString": "Invalid Operation", "subStatusCode": "invalidOperation", '
    '"errorMsg": "invalidOperation"}'
)
MODES = (0, 1, 2)


@cache
def login_key() -> rsa.RSAPrivateKey:
    """Return the key the passwords are encrypted for."""
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


def md5(value: str) -> str:
    """Return the MD5 of a text."""
    return hashlib.md5(value.encode(), usedforsecurity=False).hexdigest()


def token(number: int, *, lasts: int = 86400) -> str:
    """Make a session: a JWT whose times are ``lasts`` seconds apart."""
    claims = json.dumps({"iat": 1_000_000, "exp": 1_000_000 + lasts, "n": number}).encode()
    return f"head.{base64.urlsafe_b64encode(claims).decode().rstrip('=')}.sign-{number}"


def encrypted_picture(code: str, picture: bytes = PICTURE) -> bytes:
    """Encrypt a picture as a device does."""
    padder = padding.PKCS7(128).padder()
    cipher = Cipher(algorithms.AES(code.encode().ljust(16, b"\0")), modes.CBC(b"01234567" + bytes(8)))
    encryptor = cipher.encryptor()
    plain = padder.update(picture) + padder.finalize()
    return b"hikencode".ljust(48, b"\0") + encryptor.update(plain) + encryptor.finalize()


def device_entry(serial: str = SERIAL, *, isapi: bool = True) -> dict[str, Any]:
    """Make a device as the list has it."""
    return {
        "deviceSerial": serial,
        "fullSerial": f"DS-KD8003-IME1(B)0120260101WR{serial}",
        "name": "Entrance",
        "deviceCategory": "COMMON",
        "deviceSubCategory": "VIS",
        "deviceType": "DS-KD8003-IME1(B)",
        "version": "V3.7.3 build 260915",
        "supportExt": json.dumps({"2": "1", "145": "1" if isapi else "0", "501": "2"}),
    }


def camera_entry() -> dict[str, Any]:
    """Make a camera as the cloud lists it."""
    return {
        "cameraId": "camera-1",
        "channelNo": 1,
        "cameraName": "Street",
        "deviceChannelInfo": {"signalStatus": 1},
        "isShow": 1,
        "streamBizUrl": "biz=1",
    }


@dataclass
class FakeAppCloud:
    """The cloud of the app, with a door station behind it; use it in ``async with``."""

    isapi: FakeIsapiDevice
    username: str = "person@example.com"
    password: str = "password-of-the-tests"  # noqa: S105
    devices: list[dict[str, Any]] = field(default_factory=lambda: [device_entry()])
    cameras: list[dict[str, Any]] = field(default_factory=lambda: [camera_entry()])
    status: dict[str, Any] = field(
        default_factory=lambda: {
            "globalStatus": 1,
            "upgradeAvailable": 0,
            "isEncrypt": 0,
            "optionals": {"lockNum": '{"1": 2, "x": 1}'},
        }
    )
    """What it says of each device."""
    servers: dict[str, Any] = field(default_factory=dict)
    """The parts of the list with the servers of the video (``VTM``) and of the talk (``TTS``)."""
    stream_server: dict[str, Any] | None = None
    """The server of the video another request gives."""
    push_server: tuple[str, int] | None = None
    raw: dict[str, tuple[int, object]] = field(default_factory=dict)
    """The HTTP status and the document some paths are answered with."""
    login_codes: list[int] = field(default_factory=list)
    """The codes the next logins are refused with."""
    wants_captcha: bool = False
    has_new_login: bool = True
    """Whether it has the login of the app; else only the older one."""
    region: str | None = None
    """The server it sends the account to."""
    lasts: int = 86400
    """Seconds its sessions last."""
    renews: bool = True
    takes_push: bool = True
    tokens_given: int = 0
    picture: bytes = PICTURE
    call: object = None
    """The ``data`` of the status of the call."""
    areas: dict[int, dict[str, Any]] = field(default_factory=dict)
    members: dict[int, list[str]] = field(default_factory=dict)
    requests: list[tuple[str, str, dict[str, str]]] = field(default_factory=list)
    """Every request: its method, its path, and its form, parameters or document."""
    relayed: list[tuple[str, str, str]] = field(default_factory=list)
    """The ISAPI requests: the key each came with (empty for none), the first line and the body."""
    headers: list[dict[str, str]] = field(default_factory=list)
    sessions: int = 0
    """How many it gave."""

    async def __aenter__(self) -> Self:
        """Listen on loopback, the device too."""
        self._valid: str | None = None
        self._renewal: str | None = None
        self._device = TestServer(self.isapi.app())
        await self._device.start_server()
        application = web.Application()
        application.router.add_route("*", "/{path:.*}", self._serve)
        self._server = TestServer(application)
        await self._server.start_server()
        self._session = ClientSession()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Stop listening."""
        await self._session.close()
        await self._server.close()
        await self._device.close()

    @property
    def address(self) -> str:
        """The address it is reached at."""
        return f"http://127.0.0.1:{self._server.port}"

    def expire(self) -> None:
        """Take the session no more."""
        self._valid = None

    def asked(self, path: str) -> list[dict[str, str]]:
        """Return what each request of a path came with."""
        return [content for _, known, content in self.requests if known == path]

    # -------------------------------------------------------------- requests

    async def _serve(self, request: web.Request) -> web.Response:
        """Answer a request."""
        path = request.path
        content = dict(request.query)
        if request.content_type == "application/json" and request.can_read_body:
            content |= await request.json()
        else:
            content |= {key: str(value) for key, value in (await request.post()).items()}
        self.requests.append((request.method, path, content))
        self.headers.append(dict(request.headers))
        if path in self.raw:
            status, document = self.raw[path]
            return web.Response(
                status=status, text=document if isinstance(document, str) else json.dumps(document)
            )
        if path.startswith("/pictures/"):
            assert "sessionId" not in request.headers  # another server: the session is not for it
            return web.Response(body=self.picture)
        if (answer := self._serve_login(path, content)) is not None:
            return answer
        if not {self._valid} & {request.headers.get("sessionId", ""), request.query.get("sessionId", "")}:
            return web.Response(status=401)
        return await self._serve_account(request.method, path, content)

    def _serve_login(self, path: str, content: dict[str, str]) -> web.Response | None:
        """Answer what needs no session; None for anything else."""
        if path == "/v3/users/publickey":
            der = (
                login_key()
                .public_key()
                .public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
            )
            return done(publicKey=base64.b64encode(der).decode())
        if path == "/v3/captcha":
            return web.Response(body=b"GIF89a of the code")
        if path == "/v3/users/login/v6":
            if not self.has_new_login:
                return web.Response(status=404)
            sealed = login_key().decrypt(base64.b64decode(content["password"]), PKCS1v15()).decode()
            return self._log_in(content, sealed.partition(",")[0])
        if path == "/v3/users/login/v2":
            return self._log_in(content, content["password"])
        if path == "/v3/apigateway/login":
            if not self.renews or content["refreshSessionId"] != self._renewal:
                return refused(10002)
            return done(sessionInfo=self._new_session("refreshSessionId"))
        return None

    def _new_session(self, renewal_name: str) -> dict[str, str]:
        self.sessions += 1
        self._valid, self._renewal = token(self.sessions, lasts=self.lasts), f"renewal-{self.sessions}"
        return {"sessionId": self._valid, renewal_name: self._renewal}

    def _log_in(self, content: dict[str, str], password: str) -> web.Response:
        """Let a person in."""
        if self.login_codes:
            return refused(
                self.login_codes.pop(0), loginArea={"apiDomain": self.region} if self.region else {}
            )
        if self.wants_captcha and content.get("imageCode") != CAPTCHA:
            return refused(1011 if "imageCode" in content else 1015)
        if (content["account"], password) != (self.username, md5(self.password)):
            return refused(1014)
        return done(
            loginSession=self._new_session("rfSessionId"),
            loginUser={"userId": "user-1", "username": "person"},
            loginArea={"apiDomain": self.region} if self.region else {},
        )

    async def _serve_account(self, method: str, path: str, content: dict[str, Any]) -> web.Response:
        """Answer a request of the account."""
        match path.strip("/").split("/"):
            case ["v3", "userdevices", "v1", "devices", "pagelist"]:
                return self._list(int(content["offset"]), int(content["limit"]))
            case ["v3", "userdevices", "v1", "cameras", "info"]:
                return done(cameraInfos=self.cameras)
            case ["v3", "userdevices", "v1", "isapi"]:
                return done(data=await self._relay(content["apiData"], content["apiKey"]))
            case ["api", "device", "isapi"]:
                assert content["cmdId"] == "19713"
                data = await self._relay(content["transmissionData"], "")
                return web.json_response({"resultCode": "0", "data": data})
            case ["v3", "devices", "security", "capture"]:
                return done(captureInfo={"picUrl": f"{self.address}/pictures/1?sign=a%2Fb"})
            case ["v3", "devconfig", "v1", "call", _, "status"]:
                return done(data=self.call)
            case ["v3", "devconfig", "v1", "call", *_]:
                return done(data='{"rc": 1}')
            case ["v3", "devices", "group", _, *rest]:
                return self._area(method, rest, content)
            case ["api", "user", "token", "get"]:
                assert content["sessionId"] == self._valid
                first = self.tokens_given
                self.tokens_given += int(content["count"])
                return web.json_response(
                    {"tokenArray": [f"stream-token-{n}" for n in range(first, self.tokens_given)]}
                )
            case ["v3", "streaming", "vtm", _, _]:
                return done(streamServerConfig=self.stream_server)
            case ["v3", "push", "token"]:
                return done() if self.takes_push else refused(500)
            case ["v3", "configurations", "system", "info"]:
                host, port = self.push_server or (None, None)
                return done(systemConfigInfo={"pushDasDomain": host, "pushDasPort": port})
        return refused(404)

    def _list(self, offset: int, limit: int) -> web.Response:
        """Give a page of the devices."""
        page = self.devices[offset : offset + limit]
        serials = [device["deviceSerial"] for device in page if "deviceSerial" in device]
        connection = {"localIp": "192.0.2.10", "netIp": "198.51.100.1"}
        return done(
            deviceInfos=page,
            page={"hasNext": offset + limit < len(self.devices)},
            statusInfos=dict.fromkeys(serials, self.status),
            connectionInfos=dict.fromkeys(serials, connection),
            wifiInfos={serial: {"address": "0.0.0.0", "signal": 80} for serial in serials},  # noqa: S104
            **self.servers,
        )

    async def _relay(self, written: str, key: str) -> str:
        """Ask the device, and give its text back without its status."""
        line, _, body = written.partition("\r\n")
        self.relayed.append((key, line, body))
        method, _, path = line.partition(" ")
        self.isapi.require_auth = False  # the cloud is let in by the device in a way of its own
        async with self._session.request(
            method,
            f"http://127.0.0.1:{self._device.port}{path}",
            data=body.strip().encode() or None,
            headers={"Content-Type": "application/json" if "format=json" in path else "application/xml"},
        ) as response:
            return (await response.read()).decode("utf-8", "replace")

    def _area(self, method: str, rest: list[str], content: dict[str, Any]) -> web.Response:
        """Answer a request of the alarm areas."""
        match method, rest:
            case "GET", ["list"]:
                return done(list=list(self.areas.values()))
            case "GET", [area]:
                known = {"groupId": int(area), "groupDevSerial": SERIAL}
                return done(list=[known | {"memberId": camera} for camera in self.members[int(area)]])
            case "POST", ["switchDefenceMode"]:
                assert content["mode"] in MODES
                self.areas[content["groupId"]]["mode"] = content["mode"]
                return done()
            case "POST", []:
                number = max(self.areas, default=0) + 1
                self.areas[number] = {
                    "groupId": number,
                    "groupName": content["groupName"],
                    "groupDevSerial": SERIAL,
                    "groupType": 1,
                    "createTime": 1_700_000_000_000,
                    "modifyTime": 1_700_000_000_000,
                }
                self.members[number] = content["resourceIds"]
                made = web.json_response(
                    {"meta": {"code": 200}, "groupInfo": self.areas[number] | {"mode": None}}
                )
                self.areas[number]["mode"] = 0  # its answer says null, the list this
                return made
            case _:
                assert method == "DELETE"
                del self.areas[int(rest[0])]
                return done()


def done(**content: object) -> web.Response:
    """Answer a request that was done."""
    return web.json_response({"meta": {"code": 200, "message": "ok"}, **content})


def refused(code: int, **content: object) -> web.Response:
    """Answer a request that was not."""
    return web.json_response({"meta": {"code": code, "message": f"refused {code}"}, **content})
