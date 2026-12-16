"""The stand-in for hikaxpro."""

from __future__ import annotations

import json
import logging
from typing import TYPE_CHECKING

import pytest
from aiohttp import web

from aiohikvision import HikvisionError, Unreachable
from aiohikvision.shim import hikaxpro
from aiohikvision.shim.hikaxpro import HikAxPro, IncorrectResponseContentError, UnexpectedResponseCodeError
from tests.fakes import FakeIsapiDevice
from tests.isapi.test_alarm_panel import CAPABILITIES
from tests.shim.conftest import call

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from aiohttp.test_utils import TestServer

    type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]

CONTROL = "/ISAPI/SecurityCP/control/"
STATUS = "/ISAPI/SecurityCP/status/"
READS = {
    "subsystem_status": "subSystems",
    "peripherals_status": "exDevStatus",
    "zone_status": "zones",
    "host_status": "host",
    "siren_status": "sirenStatus",
    "keypad_status": "keypadStatus",
    "repeater_status": "repeaterStatus",
}


def panel(**overrides: tuple[int, str]) -> FakeIsapiDevice:
    """Return a fake panel that logs in as its web page does."""
    return FakeIsapiDevice(
        "camera_noio",
        session_login=True,
        overrides={"/ISAPI/System/capabilities": (200, CAPABILITIES), **overrides},
    )


async def logged_in(serve: Serve, fake: FakeIsapiDevice) -> HikAxPro:
    """Return the stand-in, with the account of the panel."""
    server = await serve(fake)
    return HikAxPro(f"127.0.0.1:{server.port}", fake.username, fake.password, user_level=0)


async def test_the_status(serve: Serve) -> None:
    """The panel's JSON, as it came; the first request logs in."""
    fake = panel(**{f"{STATUS}{path}?format=json": (200, json.dumps({path: 1})) for path in READS.values()})
    ours = await logged_in(serve, fake)
    assert not ours.is_logged_in()
    for name, path in READS.items():
        assert await call(getattr(ours, name)) == {path: 1}
    assert ours.is_logged_in()


async def test_the_commands(serve: Serve) -> None:
    """Arm, disarm and bypass, with the code of the keypad when given one."""
    commands = {
        "arm/0xffffffff?ways=away&format=json": None,
        "arm/2?ways=stay&format=json": "1234",
        "disarm/2?format=json": None,
        "bypass/3?format=json": None,
        "Recoverbypass/3?format=json": None,
    }
    fake = panel()
    fake.responders[f"{CONTROL}Recoverbypass/4"] = lambda *_: web.Response(status=404)
    ours = await logged_in(serve, fake)
    assert await call(ours.connect)
    fake.writes.clear()
    for command, told in ((ours.arm_away, ()), (ours.arm_home, (2, "1234")), (ours.disarm, (2,))):
        assert (await call(command, *told))["statusCode"] == 1
    assert await call(ours.bypass_zone, 3) is True
    assert await call(ours.recover_bypass_zone, 3) is True
    assert await call(ours.recover_bypass_zone, 4) is False
    asked = {path.removeprefix(CONTROL): body for _, path, body in fake.writes[: len(commands)]}
    assert asked == {
        path: json.dumps({"Operate": {"moduleOperateCode": code}}) if code else ""
        for path, code in commands.items()
    }


async def test_an_area_and_an_interface(serve: Serve) -> None:
    """Each, and what stands for one that is not there."""
    armed = [{"ArmStatusList": [{"ArmStatus": {"status": "away"}}]}, {}]
    fake = panel()
    fake.responders[f"{STATUS}armStatus"] = lambda *_: web.json_response(armed.pop(0))
    ours = await logged_in(serve, fake)
    assert await call(ours.get_area_arm_status, 1) == "away"
    assert await call(ours.get_area_arm_status, 1) == ""
    interfaces = "/ISAPI/System/Network/interfaces"
    fake.overrides[interfaces] = (
        200,
        "<L><NetworkInterface><id>1</id><Link><MACAddress>00:00:5e:00:53:ab</MACAddress></Link>"
        "</NetworkInterface><NetworkInterface><id>2</id></NetworkInterface></L>",
    )
    assert await call(ours.get_interface_mac_address, 1) == "00:00:5e:00:53:ab"
    assert [await call(ours.get_interface_mac_address, number) for number in (2, 3)] == ["", ""]
    fake.overrides[interfaces] = (200, "nothing of it")
    assert await call(ours.get_interface_mac_address, 1) == ""


@pytest.mark.parametrize(
    ("answer", "code"),
    [
        ((404, ""), 404),
        ((403, "<ResponseStatus><subStatusCode>lowPrivilege</subStatusCode></ResponseStatus>"), 403),
        ((400, '{"statusCode": 6, "subStatusCode": "badParameters"}'), 400),
        ((200, "<html/>"), 200),
    ],
)
async def test_what_the_panel_refuses(serve: Serve, answer: tuple[int, str], code: int) -> None:
    """The HTTP status is in the error, as an answer that is no JSON is what it is."""
    ours = await logged_in(serve, panel(**{f"{STATUS}zones?format=json": answer}))
    response = await call(ours.make_request, f"http://{ours.host}{STATUS}zones?format=json", "GET")
    assert response.status_code == code
    with pytest.raises(ValueError if code == 200 else UnexpectedResponseCodeError):
        await call(ours.zone_status)


async def test_the_end_of_the_session(serve: Serve) -> None:
    """Logging out, then a request that logs in again, and a body sent as it is."""
    fake = panel(**{f"{STATUS}host?format=json": (200, "{}")})
    ours = await logged_in(serve, fake)
    assert await call(ours.connect)
    assert await call(ours.logout)
    assert not ours.is_logged_in()
    assert await call(ours.host_status) == {}
    assert ours.is_logged_in()
    assert (await call(ours.make_request, "/ISAPI/Some/document", "PUT", "<b/>")).status_code == 200
    assert fake.writes[-1] == ("PUT", "/ISAPI/Some/document", "<b/>")


async def test_an_account_refused_and_a_panel_out_of_reach(serve: Serve) -> None:
    """``connect`` says False of the account only; out of reach, it raises as any request does."""
    server = await serve(panel())
    ours = HikAxPro(f"127.0.0.1:{server.port}", "operator", "another")
    assert await call(ours.connect) is False
    assert not ours.is_logged_in()
    with pytest.raises(UnexpectedResponseCodeError, match="401"):
        await call(ours.zone_status)
    await server.close()
    for ask in (ours.connect, ours.zone_status):
        with pytest.raises(ConnectionError) as caught:
            await call(ask)
        assert isinstance(caught.value, Unreachable)
    assert not ours.is_logged_in()


@pytest.mark.parametrize(
    ("level", "said"),
    [(None, None), (hikaxpro.USER_LEVEL_INSTALLER, "0"), (hikaxpro.USER_LEVEL_ADMIN_OPERATOR, "1")],
)
async def test_the_level_of_the_account(serve: Serve, level: int | None, said: str | None) -> None:
    """Said in every request, the login's too; not at all when nobody gave it."""
    heard = set()

    class Listening(FakeIsapiDevice):
        async def handle(self, request: web.Request) -> web.StreamResponse:
            heard.add(
                (request.path.startswith("/ISAPI/Security/session"), request.headers.get("X-Userlevel"))
            )
            return await super().handle(request)

    fake = Listening("camera_noio", session_login=True, overrides={f"{STATUS}host?format=json": (200, "{}")})
    server = await serve(fake)
    ours = HikAxPro(f"127.0.0.1:{server.port}", fake.username, fake.password, user_level=level)
    assert await call(ours.host_status) == {}
    assert heard == {(True, said), (False, said)}


async def test_an_account_refused_with_its_level(serve: Serve) -> None:
    """The session opened for the header is closed when the panel lets nobody in."""
    server = await serve(panel())
    ours = HikAxPro(f"127.0.0.1:{server.port}", "operator", "another", hikaxpro.USER_LEVEL_INSTALLER)
    assert await call(ours.connect) is False
    assert not ours.is_logged_in()


def test_the_modules_of_hikaxpro() -> None:
    """``consts`` and ``errors``, as attributes: what its integration reads."""
    assert hikaxpro.consts.Endpoints.OutputControl.format(2) == "/ISAPI/SecurityCP/control/outputs/2"
    assert hikaxpro.consts.Method.PUT == "PUT"
    assert hikaxpro.errors.UnexpectedResponseCodeError is UnexpectedResponseCodeError


def test_the_small_things() -> None:
    """The level of the log, the addresses, the status of any other fault, and the error nobody raises."""
    HikAxPro.set_logging_level(logging.ERROR)
    assert logging.getLogger(hikaxpro.__name__).level == logging.ERROR
    HikAxPro.set_logging_level(logging.NOTSET)
    assert HikAxPro.build_url("/a?b=1", is_json=True) == "/a?b=1&format=json"
    assert HikAxPro.build_url("/a") == "/a"
    assert hikaxpro._status_of(HikvisionError("another")) == 502
    assert "expected form" in str(IncorrectResponseContentError())
