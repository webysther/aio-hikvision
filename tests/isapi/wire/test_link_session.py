# Copyright (c) 2026 yannik2480, MIT License
"""The web session login: a hashed answer to a challenge, a cookie, and a new login when it expires."""

from __future__ import annotations

import hashlib

import aiohttp
import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

from aiohikvision.auth.session import (
    SessionChallenge,
    SessionSigner,
    login_document,
    session_cookie,
    session_password,
)
from aiohikvision.isapi.wire import faults
from aiohikvision.isapi.wire import link as link_module
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink, _session_challenge
from aiohikvision.isapi.wire.scrub import LOG_SCRUBBER

INFO = b'<?xml version="1.0"?><DeviceInfo><deviceName>x</deviceName></DeviceInfo>'
USER = "admin"
PASSWORD = "pw-123"
SESSION_ID = "1d2c3b4a"
CHALLENGE = "c0ffee"
SALT = "5a17"
COOKIE_VALUE = "f00dcafe"


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def capabilities(*, iterations: int = 100, irreversible: bool = True, version: str | None = "3") -> str:
    version_line = f"<sessionIDVersion>{version}</sessionIDVersion>" if version else ""
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<SessionLoginCap version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">'
        f"<sessionID>{SESSION_ID}</sessionID><challenge>{CHALLENGE}</challenge>"
        f"<iterations>{iterations}</iterations>"
        f"<isIrreversible>{'true' if irreversible else 'false'}</isIrreversible>"
        f"<salt>{SALT}</salt>{version_line}</SessionLoginCap>"
    )


class WebSessionDevice:
    """A device that logs in as its web page does, and offers whatever HTTP challenge it is told."""

    def __init__(self, challenge: str | None = None, password: str = PASSWORD) -> None:
        self.challenge = challenge
        self.password = password
        self.has_session_login = True
        self.set_cookie = True
        self.give_session_id = True
        self.refusal = ""
        self.login_status = 200
        self.keep_sessions = True
        self.sessions: set[str] = set()
        self.logins = 0
        self.seen: list[tuple[str, str, str, str]] = []

    def expire(self) -> None:
        self.sessions.clear()

    def _expected(self) -> str:
        return session_password(USER, self.password, _session_challenge(capabilities().encode()))

    async def handle(self, request: web.Request) -> web.Response:  # noqa: PLR0911 - one fake device
        body = await request.text()
        self.seen.append(
            (
                request.method,
                request.path,
                request.headers.get("Authorization", ""),
                request.headers.get("Cookie", ""),
            )
        )
        if request.path == "/ISAPI/Security/sessionLogin/capabilities":
            if not self.has_session_login:
                return web.Response(status=404, text="not found")
            assert request.query["username"] == USER
            return web.Response(text=capabilities(), content_type="application/xml")
        if request.path == "/ISAPI/Security/sessionLogin":
            self.logins += 1
            if self.login_status != 200:
                return web.Response(
                    status=self.login_status, text=self.refusal, content_type="application/xml"
                )
            if f"<password>{self._expected()}</password>" not in body or PASSWORD in body:
                return web.Response(status=401, text=self.refusal, content_type="application/xml")
            value = f"{COOKIE_VALUE}{self.logins}"
            if self.keep_sessions:
                self.sessions.add(value)
            headers = {"Set-Cookie": f"WebSession_1={value}; path=/; HttpOnly"} if self.set_cookie else {}
            answer = (
                f"<SessionLogin><sessionID>{value}</sessionID></SessionLogin>" if self.give_session_id else ""
            )
            return web.Response(text=answer, headers=headers, content_type="application/xml")
        cookie = request.cookies.get("WebSession_1") or request.cookies.get("WebSession")
        if cookie in self.sessions:
            return web.Response(body=INFO, content_type="application/xml")
        if request.headers.get("Authorization", "").startswith("Digest"):
            return web.Response(body=INFO, content_type="application/xml")
        headers = {"WWW-Authenticate": self.challenge} if self.challenge else {}
        return web.Response(status=401, headers=headers)


@pytest.fixture
async def rig():
    opened = []

    async def make(device: WebSessionDevice, **options: bool) -> IsapiLink:
        app = web.Application()
        app.router.add_route("*", "/{tail:.*}", device.handle)
        server = TestServer(app)
        await server.start_server()
        # A jar that keeps nothing: the link signs with the cookie itself.
        session = aiohttp.ClientSession(cookie_jar=aiohttp.DummyCookieJar())
        opened.append((server, session))
        return IsapiLink(session, Endpoint(server.host, server.port, "http"), USER, PASSWORD, **options)

    yield make
    for server, session in opened:
        await session.close()
        await server.close()


def _signed(device: WebSessionDevice) -> list[tuple[str, str, str, str]]:
    return [seen for seen in device.seen if seen[1] == "/ISAPI/System/deviceInfo" and (seen[2] or seen[3])]


# ------------------------------------------------------------------ the answer


def test_an_irreversible_answer_starts_from_the_salted_hash() -> None:
    challenge = SessionChallenge(SESSION_ID, CHALLENGE, iterations=4, irreversible=True, salt=SALT)
    expected = sha(sha(f"{USER}{SALT}{PASSWORD}") + CHALLENGE)
    expected = sha(sha(expected))
    assert session_password(USER, PASSWORD, challenge) == expected


def test_a_second_salt_adds_a_hash() -> None:
    challenge = SessionChallenge(
        SESSION_ID, CHALLENGE, iterations=3, irreversible=True, salt=SALT, salt2="b0b", version="1"
    )
    salted = sha(f"{USER}b0b{sha(f'{USER}{SALT}{PASSWORD}')}")
    assert session_password(USER, PASSWORD, challenge) == sha(sha(salted + CHALLENGE))


def test_version_2_ignores_a_second_salt() -> None:
    with_salt2 = SessionChallenge(
        SESSION_ID, CHALLENGE, iterations=2, irreversible=True, salt=SALT, salt2="b0b", version="2"
    )
    without = SessionChallenge(SESSION_ID, CHALLENGE, iterations=2, irreversible=True, salt=SALT, version="2")
    assert session_password(USER, PASSWORD, with_salt2) == session_password(USER, PASSWORD, without)


def test_a_reversible_answer_starts_from_the_password_hash() -> None:
    challenge = SessionChallenge(SESSION_ID, CHALLENGE, iterations=3)
    assert session_password(USER, PASSWORD, challenge) == sha(sha(sha(PASSWORD) + CHALLENGE))
    once = SessionChallenge(SESSION_ID, CHALLENGE, iterations=1)
    assert session_password(USER, PASSWORD, once) == sha(PASSWORD) + CHALLENGE


def test_the_login_document_never_carries_the_password() -> None:
    challenge = SessionChallenge("<id>", CHALLENGE, iterations=2, irreversible=True, salt=SALT, version="3")
    document = login_document("a&b", PASSWORD, challenge)
    assert PASSWORD not in document
    assert "<sessionID>&lt;id&gt;</sessionID>" in document
    assert "<userName>a&amp;b</userName>" in document
    assert document.endswith("<sessionIDVersion>3</sessionIDVersion></SessionLogin>")
    assert "sessionIDVersion" not in login_document(USER, PASSWORD, SessionChallenge("s", "c", 1))


def test_the_cookie_is_the_web_session_without_its_attributes() -> None:
    assert session_cookie(["lang=en; path=/", "WebSession_9=abc; HttpOnly"], None) == "WebSession_9=abc"
    assert session_cookie(["other=1; path=/", "broken"], "x") == "other=1"
    assert session_cookie([], "x") == "WebSession=x"
    assert session_cookie(["broken"], None) is None


def test_a_session_signer_signs_with_its_cookie() -> None:
    signer = SessionSigner("WebSession=abc")
    assert (signer.header, signer.scheme) == ("Cookie", "session")
    assert signer.authorization("GET", "/") == "WebSession=abc"
    assert not signer.proven
    signer.mark_success()
    assert signer.proven


def test_only_a_session_challenge_is_read_as_one() -> None:
    assert _session_challenge(b"not xml") is None
    assert _session_challenge(b"<Other><sessionID>a</sessionID><challenge>b</challenge></Other>") is None
    assert _session_challenge(b"<SessionLoginCap><sessionID>a</sessionID></SessionLoginCap>") is None
    read = _session_challenge(
        b"<SessionLoginCap><sessionID>a</sessionID><challenge>b</challenge></SessionLoginCap>"
    )
    assert read == SessionChallenge("a", "b", iterations=1)
    assert _session_challenge(capabilities().encode()) == SessionChallenge(
        SESSION_ID, CHALLENGE, iterations=100, irreversible=True, salt=SALT, version="3"
    )


# ------------------------------------------------------------- when it is used


async def test_a_device_without_a_challenge_is_logged_in_to_a_web_session(rig) -> None:
    device = WebSessionDevice()
    link = await rig(device)
    assert (await link.read_xml("/ISAPI/System/deviceInfo")).text("deviceName") == "x"
    assert link.auth_scheme == "session"
    assert device.logins == 1
    assert _signed(device) == [("GET", "/ISAPI/System/deviceInfo", "", f"WebSession_1={COOKIE_VALUE}1")]
    assert f"{COOKIE_VALUE}1" in LOG_SCRUBBER._secrets


async def test_basic_over_http_gives_way_to_a_web_session(rig) -> None:
    device = WebSessionDevice('Basic realm="r"')
    link = await rig(device)
    await link.read_xml("/ISAPI/System/deviceInfo")
    assert link.auth_scheme == "session"
    assert not any(auth.startswith("Basic") for _, _, auth, _ in device.seen)


async def test_a_web_session_comes_before_allowed_basic_over_http(rig) -> None:
    device = WebSessionDevice('Basic realm="r"')
    link = await rig(device, allow_basic_over_http=True)
    await link.read_xml("/ISAPI/System/deviceInfo")
    assert link.auth_scheme == "session"
    assert not any(auth.startswith("Basic") for _, _, auth, _ in device.seen)


async def test_basic_over_http_is_still_refused_without_a_web_session(rig) -> None:
    device = WebSessionDevice('Basic realm="r"')
    device.has_session_login = False
    link = await rig(device)
    with pytest.raises(faults.InsecureAuth):
        await link.read_xml("/ISAPI/System/deviceInfo")


async def test_no_challenge_and_no_web_session_is_not_isapi(rig) -> None:
    device = WebSessionDevice()
    device.has_session_login = False
    link = await rig(device)
    with pytest.raises(faults.NotIsapi, match="no usable authentication challenge"):
        await link.read_xml("/ISAPI/System/deviceInfo")


async def test_digest_is_preferred_to_a_web_session(rig) -> None:
    device = WebSessionDevice('Digest qop="auth", realm="r", nonce="n1"')
    link = await rig(device)
    await link.read_xml("/ISAPI/System/deviceInfo")
    assert link.auth_scheme == "digest"
    assert device.logins == 0


async def test_a_web_session_can_be_asked_for_over_digest(rig) -> None:
    device = WebSessionDevice('Digest qop="auth", realm="r", nonce="n1"')
    link = await rig(device, session_login=True)
    await link.read_xml("/ISAPI/System/deviceInfo")
    assert link.auth_scheme == "session"
    assert ("GET", "/ISAPI/System/deviceInfo", "", "") not in device.seen


async def test_asking_for_a_web_session_the_device_lacks_is_not_isapi(rig) -> None:
    device = WebSessionDevice()
    device.has_session_login = False
    link = await rig(device, session_login=True)
    with pytest.raises(faults.NotIsapi, match="no web session login"):
        await link.read_xml("/ISAPI/System/deviceInfo")


async def test_after_digest_worked_a_web_session_is_never_tried(rig, monkeypatch) -> None:
    monkeypatch.setattr(link_module, "HICCUP_PAUSE", 0.0)
    device = WebSessionDevice('Digest qop="auth", realm="r", nonce="n1"')
    link = await rig(device)
    await link.read_xml("/ISAPI/System/deviceInfo")
    device.challenge = None
    link._signer = None
    link._auth_checked = False
    with pytest.raises(faults.NotIsapi):
        await link.read_xml("/ISAPI/System/deviceInfo")
    assert device.logins == 0


# -------------------------------------------------------------- the session


async def test_an_expired_session_logs_in_again_once(rig) -> None:
    device = WebSessionDevice()
    link = await rig(device)
    await link.read_xml("/ISAPI/System/deviceInfo")
    device.expire()
    await link.read_xml("/ISAPI/System/deviceInfo")
    assert device.logins == 2
    assert _signed(device)[-1][3] == f"WebSession_1={COOKIE_VALUE}2"


async def test_a_session_refused_before_it_worked_blocks_the_link(rig, caplog) -> None:
    device = WebSessionDevice()
    device.keep_sessions = False
    link = await rig(device)
    with pytest.raises(faults.BadCredentials):
        await link.read_xml("/ISAPI/System/deviceInfo")
    assert "sent a web session" in caplog.text


async def test_the_session_id_of_the_answer_is_the_cookie_without_one(rig) -> None:
    device = WebSessionDevice()
    device.set_cookie = False
    link = await rig(device)
    await link.read_xml("/ISAPI/System/deviceInfo")
    assert _signed(device)[0][3] == f"WebSession={COOKIE_VALUE}1"


async def test_a_login_that_hands_out_no_session_is_not_isapi(rig) -> None:
    device = WebSessionDevice()
    device.set_cookie = False
    device.give_session_id = False
    link = await rig(device)
    with pytest.raises(faults.NotIsapi, match="handed out no session"):
        await link.read_xml("/ISAPI/System/deviceInfo")


# ------------------------------------------------------------ refused logins


async def test_a_wrong_password_blocks_the_link_after_one_login(rig, caplog) -> None:
    device = WebSessionDevice(password="other")
    link = await rig(device)
    with pytest.raises(faults.BadCredentials):
        await link.read_xml("/ISAPI/System/deviceInfo")
    with pytest.raises(faults.BadCredentials):
        await link.read_xml("/ISAPI/System/deviceInfo")
    assert device.logins == 1
    assert "sent a web session login" in caplog.text
    assert PASSWORD not in caplog.text


async def test_a_login_close_to_the_lock_blocks_even_trusted_credentials(rig) -> None:
    device = WebSessionDevice(password="other")
    device.refusal = "<userCheck><statusValue>401</statusValue><retryLoginTime>2</retryLoginTime></userCheck>"
    link = await rig(device, trusted=True)
    with pytest.raises(faults.BadCredentials):
        await link.read_xml("/ISAPI/System/deviceInfo")
    assert link.blocked is not None


async def test_trusted_credentials_refused_once_pause(rig) -> None:
    device = WebSessionDevice(password="other")
    link = await rig(device, trusted=True)
    with pytest.raises(faults.AuthHiccup):
        await link.read_xml("/ISAPI/System/deviceInfo")
    assert link.blocked is None


async def test_a_locked_account_locks_the_link(rig) -> None:
    device = WebSessionDevice(password="other")
    device.refusal = "<userCheck><lockStatus>locked</lockStatus><unlockTime>60</unlockTime></userCheck>"
    link = await rig(device)
    with pytest.raises(faults.LockedOut):
        await link.read_xml("/ISAPI/System/deviceInfo")
    assert isinstance(link.blocked, faults.LockedOut)


async def test_a_login_the_device_rejects_otherwise_raises_its_fault(rig) -> None:
    device = WebSessionDevice()
    device.login_status = 403
    link = await rig(device)
    with pytest.raises(faults.Forbidden):
        await link.read_xml("/ISAPI/System/deviceInfo")
