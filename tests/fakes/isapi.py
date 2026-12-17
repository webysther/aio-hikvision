# Copyright (c) 2026 yannik2480, MIT License
"""A small simulated ISAPI device for tests, serving the fixtures.

It enforces digest authentication (MD5, qop=auth), can expire nonces, counts failed
logins and locks like a real device, records writes, and streams alert parts. It can also
take Basic authentication (``basic``), alone (``digest=False``) as old firmware does, answer
a path under another one (``aliases``), as devices that serve the paths without ``/ISAPI``
do, find a path whatever its case (``ignore_case``), as other projects spell some paths, and
log in as its web page does (``session_login``: a hashed answer to a challenge, then a cookie).
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import inspect
import json
import re
import secrets
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path

from aiohttp import web

from aiohikvision.auth.session import SessionChallenge, session_password

FIXTURES = Path(__file__).parent / "fixtures"
REPORT_PROFILES = FIXTURES / "reports"
"""The profiles made once from the device reports attached to issues, which are stored outside the
repository: a folder each, named by model and firmware as its report, its ``_source.json`` naming its
issues."""
SESSION_LOGIN = "/ISAPI/Security/sessionLogin"
SESSION_ID = "1d2c3b4a"
SESSION_CHALLENGE = "c0ffee"
SESSION_SALT = "5a17"
SESSION_ITERATIONS = 100
ALERT_STREAMS = frozenset({"/ISAPI/Event/notification/alertStream", "/Event/notification/alertStream"})
"""The alert stream, by its ISAPI path and by the one of Hikvision's CGI."""
INFO = "/ISAPI/System/deviceInfo"
MOTION = "/ISAPI/System/Video/inputs/channels/1/motionDetection"
# Made up, in the documented form: numbered in the order of the list, the channel nowhere
CGI_TRIGGERS = """<EventTriggerList version="1.0" xmlns="http://www.hikvision.com/ver10/XMLSchema">
<EventTrigger><id>1</id><eventType>IO</eventType><inputIOPortID>1</inputIOPortID>
<EventTriggerNotificationList><EventTriggerNotification><id>1</id><notificationMethod>HTTP</notificationMethod>
</EventTriggerNotification></EventTriggerNotificationList></EventTrigger>
<EventTrigger><id>2</id><eventType>VMD</eventType>
<EventTriggerNotificationList><EventTriggerNotification><id>1</id><notificationMethod>HTTP</notificationMethod>
</EventTriggerNotification></EventTriggerNotificationList></EventTrigger>
<EventTrigger><id>3</id><eventType>shelteralarm</eventType>
<EventTriggerNotificationList><EventTriggerNotification><id>1</id><notificationMethod>IO</notificationMethod>
</EventTriggerNotification></EventTriggerNotificationList></EventTrigger>
</EventTriggerList>"""
_PARAM = re.compile(r'(\w+)=(?:"([^"]*)"|([^\s,]+))')


BUSY = (
    "<ResponseStatus><statusCode>2</statusCode><statusString>Device Busy</statusString>"
    "<subStatusCode>serviceUnavailable</subStatusCode></ResponseStatus>"
)
"""What a busy device answers, with HTTP 503; the recorder of ``nvr`` says so for good of a path."""


def _md5(text: str) -> str:
    return hashlib.md5(text.encode(), usedforsecurity=False).hexdigest()


@dataclass
class FakeIsapiDevice:
    profile: str = "nvr"
    username: str = "operator"
    password: str = "s3cret-pass"
    realm: str = "IP Camera(TEST1)"
    lock_after: int = 5
    require_auth: bool = True
    # Take Basic authentication too; with digest False, offer and take only Basic.
    basic: bool = False
    digest: bool = True
    # A path answered as another one: "/System/deviceInfo" served as "/ISAPI/System/deviceInfo".
    aliases: dict[str, str] = field(default_factory=dict)
    # Find a path the device has in another case: /ISAPI/Smart/RegionEntrance/1 as regionEntrance.
    ignore_case: bool = False
    # Log in as the web page does (sessionLogin), an irreversible account of sessionIDVersion 2; a
    # request with the cookie it hands out needs no other authentication.
    session_login: bool = False
    sessions: set[str] = field(default_factory=set)
    overrides: dict[str, tuple[int, str]] = field(default_factory=dict)
    # How many times a path answers BUSY before its own answer (a device busy for a moment).
    busy: dict[str, int] = field(default_factory=dict)
    # Parts of the alert stream; callables are made when the stream is opened (events stamped
    # then: ones from before the connection are dropped as backlog).
    stream_parts: list[bytes | Callable[[], bytes]] = field(default_factory=list)
    stream_hold: float = 0.0
    # Pause between parts, so each arrives in its own read (as from a device encoding pictures).
    stream_gap: float = 0.0
    failed_logins: int = 0
    challenges_sent: int = 0
    writes: list[tuple[str, str, str]] = field(default_factory=list)
    # The raw body of each PUT or POST, with its path and content type (a file sent as it is).
    uploads: list[tuple[str, str, bytes]] = field(default_factory=list)
    requests: list[tuple[str, str]] = field(default_factory=list)
    documents: dict[str, str] = field(default_factory=dict)
    nonces: set[str] = field(default_factory=set)
    expired: set[str] = field(default_factory=set)
    # Refuse this many correctly signed requests (a device that briefly rejects logins).
    refuse_next: int = 0
    # Refuse this many more with a 401 that offers no authentication, as a door station does of a
    # nonce it no longer takes: no failed login, and no next nonce to sign with.
    refuse_unchallenged: int = 0
    # Say how many failed logins remain before the lock, as the login check does.
    report_retries: bool = False
    # Refuse a request whose nonce count is not above the last one seen for its nonce.
    strict_count: bool = True
    counts: dict[str, int] = field(default_factory=dict)
    # Answers computed from the request body, by path (search, download).
    responders: dict[str, Callable[[str, str], web.StreamResponse | Awaitable[web.StreamResponse]]] = field(
        default_factory=dict
    )

    def __post_init__(self) -> None:
        folder = FIXTURES / self.profile
        index = json.loads((folder / "_index.json").read_text())
        self._index = {
            path: (meta["status"], (folder / meta["file"]).read_text()) for path, meta in index.items()
        }

    def only_cgi(self) -> FakeIsapiDevice:
        """Make it a camera of before ISAPI: its documents by their CGI paths, and no ISAPI path."""
        self.documents = {
            "/System/deviceInfo": self._index[INFO][1],
            "/MotionDetection/1": self._index[MOTION][1],
            "/Event/triggers": CGI_TRIGGERS,
        }
        # 0.4 of hikvision asks for the motion detection with a trailing slash
        self.aliases = {"/MotionDetection/1/": "/MotionDetection/1"}
        self.overrides = {
            path: (404, "") for path in (*self._index, *ALERT_STREAMS) if path.startswith("/ISAPI/")
        }
        return self

    # --------------------------------------------------------------- auth

    def _challenge(self, stale: bool = False) -> str:
        nonce = secrets.token_hex(12)
        self.nonces.add(nonce)
        self.challenges_sent += 1
        return f'Digest qop="auth", realm="{self.realm}", nonce="{nonce}", stale="{"TRUE" if stale else "FALSE"}"'

    def expire_nonces(self) -> None:
        self.expired |= self.nonces

    def _check(self, request: web.Request) -> web.Response | None:
        if not self.require_auth:
            return None
        if self.failed_logins >= self.lock_after:
            body = "<userCheck><statusValue>401</statusValue><lockStatus>lock</lockStatus><unlockTime>1800</unlockTime><retryLoginTime>0</retryLoginTime></userCheck>"
            return web.Response(status=401, text=body, content_type="application/xml")
        header = request.headers.get("Authorization", "")
        if self.basic and header.startswith("Basic "):
            return self._check_basic(header)
        if not self.digest:
            return web.Response(status=401, headers={"WWW-Authenticate": f'Basic realm="{self.realm}"'})
        if not header.startswith("Digest "):
            return web.Response(status=401, headers={"WWW-Authenticate": self._challenge()})
        params = {m[0]: m[1] if m[1] else m[2] for m in _PARAM.findall(header[7:])}
        nonce = params.get("nonce", "")
        if nonce in self.expired or nonce not in self.nonces:
            return web.Response(status=401, headers={"WWW-Authenticate": self._challenge(stale=False)})
        ha1 = _md5(f"{params.get('username')}:{self.realm}:{self.password}")
        ha2 = _md5(f"{request.method}:{params.get('uri')}")
        expected = _md5(f"{ha1}:{nonce}:{params.get('nc')}:{params.get('cnonce')}:auth:{ha2}")
        count = int(params.get("nc", "0"), 16)
        out_of_order = self.strict_count and count <= self.counts.get(nonce, 0)
        refused = self.refuse_next > 0
        if (
            params.get("username") != self.username
            or params.get("response") != expected
            or out_of_order
            or refused
        ):
            self.refuse_next = max(0, self.refuse_next - 1)
            self.failed_logins += 1
            body = (
                f"<userCheck><statusValue>401</statusValue><lockStatus>unlock</lockStatus>"
                f"<retryLoginTime>{self.lock_after - self.failed_logins}</retryLoginTime></userCheck>"
                if self.report_retries
                else ""
            )
            return web.Response(
                status=401,
                headers={"WWW-Authenticate": self._challenge()},
                text=body or None,
                content_type="application/xml" if body else None,
            )
        self.counts[nonce] = count
        if self.refuse_unchallenged > 0:
            self.refuse_unchallenged -= 1
            return web.Response(status=401)
        if params.get("uri") != request.path_qs:
            return web.Response(status=400, text="uri mismatch")
        return None

    def _check_basic(self, header: str) -> web.Response | None:
        try:
            username, _, password = base64.b64decode(header[6:]).decode().partition(":")
        except ValueError:
            username = password = ""
        if (username, password) == (self.username, self.password):
            return None
        self.failed_logins += 1
        challenge = self._challenge() if self.digest else f'Basic realm="{self.realm}"'
        return web.Response(status=401, headers={"WWW-Authenticate": challenge})

    # ------------------------------------------------------------ handlers

    async def handle(self, request: web.Request) -> web.StreamResponse:
        self.requests.append((request.method, request.path_qs))
        if self.session_login and request.path.startswith(SESSION_LOGIN):
            return await self._log_in(request)
        signed_in = self.session_login and request.cookies.get("WebSession") in self.sessions
        denied = None if signed_in else self._check(request)
        if denied is not None:
            return denied
        if self.busy.get(request.path, 0) > 0:
            self.busy[request.path] -= 1
            return web.Response(status=503, text=BUSY, content_type="application/xml")
        path = self._resolve(self.aliases.get(request.path_qs, request.path_qs))
        if request.path in ALERT_STREAMS and path not in self.overrides:
            return await self._stream(request)
        if request.path in self.responders:
            body = (await request.read()).decode("utf-8", "replace")  # a picture's file is not text
            self.writes.append((request.method, path, body))
            reply = self.responders[request.path](request.method, body)
            # A responder may take its time: a device that processes what it was sent
            return await reply if inspect.isawaitable(reply) else reply
        if request.method in ("PUT", "POST"):
            raw = await request.read()
            self.uploads.append((path, request.content_type, raw))
            body = raw.decode("utf-8", "replace")  # a file sent raw is not text
            self.writes.append((request.method, path, body))
            self.documents[path] = body
            if request.query.get("format") == "json":  # answered as asked, as devices do
                return web.json_response({"statusCode": 1, "statusString": "OK", "subStatusCode": "ok"})
            return web.Response(
                text="<ResponseStatus><statusCode>1</statusCode><statusString>OK</statusString><subStatusCode>ok</subStatusCode></ResponseStatus>",
                content_type="application/xml",
            )
        if path in self.overrides:
            status, text = self.overrides[path]
            return web.Response(status=status, text=text, content_type="application/xml")
        if path in self.documents:
            return web.Response(text=self.documents[path], content_type="application/xml")
        if path in self._index:
            status, text = self._index[path]
            ctype = "application/json" if text.lstrip().startswith("{") else "application/xml"
            return web.Response(status=status, text=text, content_type=ctype)
        trigger = self._single_trigger(path)
        if trigger is not None:
            return web.Response(text=trigger, content_type="application/xml")
        if request.path.endswith("/picture"):
            return web.Response(body=b"\xff\xd8\xff\xe0fakejpeg\xff\xd9", content_type="image/jpeg")
        return web.Response(
            status=403,
            text="<ResponseStatus><statusCode>4</statusCode><subStatusCode>notSupport</subStatusCode></ResponseStatus>",
            content_type="application/xml",
        )

    async def _log_in(self, request: web.Request) -> web.Response:
        """Hand out the session challenge, or check its answer and hand out a cookie."""
        challenge = SessionChallenge(
            SESSION_ID,
            SESSION_CHALLENGE,
            SESSION_ITERATIONS,
            irreversible=True,
            salt=SESSION_SALT,
            version="2",
        )
        if request.path == f"{SESSION_LOGIN}/capabilities":
            return web.Response(
                text=(
                    f'<SessionLoginCap version="2.0" xmlns="http://www.hikvision.com/ver20/XMLSchema">'
                    f"<sessionID>{SESSION_ID}</sessionID><challenge>{SESSION_CHALLENGE}</challenge>"
                    f"<iterations>{SESSION_ITERATIONS}</iterations><isIrreversible>true</isIrreversible>"
                    f"<salt>{SESSION_SALT}</salt><sessionIDVersion>2</sessionIDVersion></SessionLoginCap>"
                ),
                content_type="application/xml",
            )
        body = await request.text()
        answer = dict(re.findall(r"<(userName|password)>([^<]*)</\1>", body))
        if answer != {
            "userName": self.username,
            "password": session_password(self.username, self.password, challenge),
        }:
            self.failed_logins += 1
            return web.Response(status=401)
        cookie = secrets.token_hex(8)
        self.sessions.add(cookie)
        response = web.Response(text="<SessionUserCheck><statusValue>200</statusValue></SessionUserCheck>")
        response.set_cookie("WebSession", cookie)
        return response

    async def _stream(self, request: web.Request) -> web.StreamResponse:
        response = web.StreamResponse(headers={"Content-Type": "multipart/mixed; boundary=boundary"})
        await response.prepare(request)
        for part in self.stream_parts:
            await response.write(part() if callable(part) else part)
            await asyncio.sleep(self.stream_gap)
        if self.stream_hold:
            await asyncio.sleep(self.stream_hold)
        return response

    def _resolve(self, path: str) -> str:
        """Return the path the device has, in its case when ``ignore_case``."""
        known = (self.overrides, self.documents, self._index)
        if not self.ignore_case or any(path in paths for paths in known):
            return path
        wanted = path.lower()
        return next((key for paths in known for key in paths if key.lower() == wanted), path)

    def _single_trigger(self, path: str) -> str | None:
        """Serve /ISAPI/Event/triggers/<id> from the trigger list, as real devices do."""
        prefix = "/ISAPI/Event/triggers/"
        listing = str(self.documents.get(prefix[:-1]) or self._index.get(prefix[:-1], (0, ""))[1])
        if not path.startswith(prefix) or not listing:
            return None
        wanted = path[len(prefix) :]
        for block in re.findall(r"<EventTrigger>.*?</EventTrigger>", listing, flags=re.DOTALL):
            if f"<id>{wanted}</id>" in block:
                namespace = re.search(r'xmlns="([^"]+)"', listing)
                xmlns = f' xmlns="{namespace[1]}"' if namespace else ""
                return str(block).replace("<EventTrigger>", f'<EventTrigger version="2.0"{xmlns}>', 1)
        return None

    def app(self) -> web.Application:
        application = web.Application()
        application.router.add_route("*", "/{tail:.*}", self.handle)
        return application


def report_profiles() -> list[str]:
    """Return the profiles made from device reports, as ``FakeIsapiDevice`` takes them: ``reports/<name>``."""
    return sorted(
        f"{REPORT_PROFILES.name}/{folder.name}" for folder in REPORT_PROFILES.iterdir() if folder.is_dir()
    )


def xml_part(xml: str, content_type: str = 'application/xml; charset="UTF-8"') -> bytes:
    body = xml.encode()
    return (
        b"--boundary\r\n"
        + f"Content-Type: {content_type}\r\nContent-Length: {len(body)}\r\n\r\n".encode()
        + body
        + b"\r\n"
    )


def event_xml(
    event_type: str,
    state: str = "active",
    channel: str | None = "1",
    when: str = "2026-10-21T11:18:01+02:00",
    namespace: str = "http://www.hikvision.com/ver20/XMLSchema",
    extra: str = "",
) -> str:
    channel_xml = f"<channelID>{channel}</channelID>" if channel is not None else "<channelID/>"
    return (
        f'<?xml version="1.0" encoding="UTF-8"?>\n<EventNotificationAlert version="2.0" xmlns="{namespace}">\n'
        f"<ipAddress>198.51.100.92</ipAddress>\n<macAddress>00:00:5e:00:53:11</macAddress>\n{channel_xml}\n"
        f"<dateTime>{when}</dateTime>\n<activePostCount>1</activePostCount>\n"
        f"<eventType>{event_type}</eventType>\n<eventState>{state}</eventState>\n"
        f"<eventDescription>test</eventDescription>\n{extra}</EventNotificationAlert>\n"
    )


def picture_part(data: bytes, name: str | None = None) -> bytes:
    disposition = f'Content-Disposition: form-data; name="{name}"; filename="{name}"\r\n' if name else ""
    return (
        b"--boundary\r\n"
        + f"Content-Type: image/jpeg\r\n{disposition}Content-Length: {len(data)}\r\n\r\n".encode()
        + data
        + b"\r\n"
    )


def anpr_xml(
    plate: str = "B AB 1234",
    channel: str = "1",
    when: str = "2026-10-21T11:18:01+02:00",
    pictures: tuple[str, ...] = ("licensePlatePicture.jpg", "detectionPicture.jpg"),
) -> str:
    """Plate notification as ANPR cameras send it (pictures follow as separate parts)."""
    infos = "".join(
        f"<pictureInfo><fileName>{name}</fileName><type>{name.split('.')[0]}</type></pictureInfo>"
        for name in pictures
    )
    return event_xml(
        "ANPR",
        channel=channel,
        when=when,
        extra=(
            "<ANPR>\n<country>DE</country>\n"
            f"<licensePlate>{plate}</licensePlate>\n<line>1</line>\n<direction>forward</direction>\n"
            "<confidenceLevel>97</confidenceLevel>\n<plateType>unknown</plateType>\n"
            "<plateColor>white</plateColor>\n<vehicleType>vehicle</vehicleType>\n"
            "<vehicleInfo><index>1</index><vehicleType>0</vehicleType><color>blue</color>"
            "</vehicleInfo>\n<vehicleListName>whiteList</vehicleListName>\n"
            f"<pictureInfoList>{infos}</pictureInfoList>\n</ANPR>\n"
        ),
    )
