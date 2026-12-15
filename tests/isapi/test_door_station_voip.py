"""The VoIP line of a door station and its P2P mode, against the answers of a DS-KD8003."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING

import aiohttp
import pytest
from aiohttp import web

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.services.intercom import Intercom
from aiohikvision.services.intercom.voip import (
    VoipLine,
    parse_p2p,
    parse_voip_first,
    parse_voip_line,
    turn_off_p2p,
)
from aiohikvision.services.write import VerifyMismatch
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

FIXTURES = Path(__file__).parents[1] / "fakes" / "fixtures" / "door_station"
LINE = "/ISAPI/System/Network/SIP/1"
P2P = "/ISAPI/System/Network/SIP/SIPMgr/SIPP2PParams"
NOT_SUPPORTED = (
    403,
    "<ResponseStatus><statusCode>4</statusCode><subStatusCode>notSupport</subStatusCode></ResponseStatus>",
)
# A line nobody set up: off, without a server, a number or a user name
UNSET_LINE = """<SIPServer><id>1</id><Standard><enabled>false</enabled>
<registerStatus>false</registerStatus><proxy></proxy><proxyPort>5060</proxyPort><userName></userName>
<displayName></displayName><authID></authID><expires>60</expires></Standard></SIPServer>"""


@pytest.fixture
async def session() -> AsyncIterator[aiohttp.ClientSession]:
    async with aiohttp.ClientSession() as client:
        yield client


async def opened(
    serve: Callable[[FakeIsapiDevice], Awaitable[TestServer]],
    session: aiohttp.ClientSession,
    device: FakeIsapiDevice,
) -> Intercom:
    server = await serve(device)
    return Intercom(IsapiLink(session, Endpoint("127.0.0.1", server.port), device.username, device.password))


async def test_the_line_that_calls_home_assistant(serve, session) -> None:
    # A DS-KD8003 (V3.7.3) registered with Home Assistant (192.0.2.20) as number 100
    door = await opened(serve, session, FakeIsapiDevice("door_station"))
    line = await door.read_voip_line()
    assert line == VoipLine(
        line=1,
        enabled=True,
        registered=True,
        server="192.0.2.20",
        port=5060,
        number="100",
        user_name="100",
        display_name="Door Station",
        expires=60,
    )
    assert line.points_at("192.0.2.20", 5060)
    assert not line.points_at("192.0.2.21", 5060)
    assert not line.points_at("192.0.2.20", 5062)
    # Its answer is followed by the tail of an older one: only the JSON is read
    assert await door.read_p2p() is False


async def test_pointing_the_line_elsewhere(serve, session) -> None:
    device = FakeIsapiDevice("door_station")
    door = await opened(serve, session, device)
    await door.point_voip_line("192.0.2.21", 5062)
    # Only the line is written: its numbers and name stay, and P2P was already off
    assert [(method, path) for method, path, _ in device.writes] == [("PUT", LINE)]
    line = await door.read_voip_line()
    assert line is not None
    assert line.points_at("192.0.2.21", 5062)
    assert (line.number, line.user_name, line.display_name) == ("100", "100", "Door Station")


async def test_a_line_nobody_set_up(serve, session) -> None:
    device = FakeIsapiDevice("door_station")
    device.documents[LINE] = UNSET_LINE
    device.documents[P2P] = json.dumps({"enabled": True})
    door = await opened(serve, session, device)
    assert await door.read_p2p() is True
    await door.point_voip_line("192.0.2.20", 5060, number="200")
    line = await door.read_voip_line()
    assert line is not None
    assert line.points_at("192.0.2.20", 5060)
    assert (line.number, line.user_name) == ("200", "200")
    # P2P goes off, so that the line registers
    method, path, body = device.writes[-1]
    assert (method, path, json.loads(body)) == ("PUT", P2P, {"enabled": False})
    assert await door.read_p2p() is False


async def test_a_line_that_does_not_change(serve, session) -> None:
    kept = (FIXTURES / "ISAPI_System_Network_SIP_1.xml").read_text()
    device = FakeIsapiDevice("door_station", overrides={LINE: (200, kept)})
    door = await opened(serve, session, device)
    with pytest.raises(VerifyMismatch, match="proxy"):
        await door.point_voip_line("192.0.2.21", 5060)


async def test_p2p_that_stays_on(serve, session) -> None:
    device = FakeIsapiDevice("door_station", overrides={P2P: (200, json.dumps({"enabled": True}))})
    door = await opened(serve, session, device)
    with pytest.raises(VerifyMismatch, match="P2P stays on"):
        await door.point_voip_line("192.0.2.20", 5060)


async def test_a_door_station_without_standard_sip(serve, session) -> None:
    device = FakeIsapiDevice("door_station", overrides={LINE: NOT_SUPPORTED, P2P: NOT_SUPPORTED})
    door = await opened(serve, session, device)
    assert await door.read_voip_line() is None
    assert await door.read_p2p() is None
    with pytest.raises(Unsupported, match="no standard SIP"):
        await door.point_voip_line("192.0.2.20", 5060)
    assert device.writes == []


async def test_p2p_without_its_switch(serve, session) -> None:
    device = FakeIsapiDevice("door_station", overrides={P2P: (200, "{}")})
    door = await opened(serve, session, device)
    assert await door.read_p2p() is None
    with pytest.raises(Unsupported, match="whether P2P is on"):
        await turn_off_p2p(door.link)


def test_what_a_line_says() -> None:
    assert parse_voip_line(None) is None
    assert parse_voip_line(parse("<SIPServer><id>1</id></SIPServer>")) is None
    line = parse_voip_line(
        parse("<SIPServer><Standard><enabled>TRUE</enabled><proxyPort>x</proxyPort></Standard></SIPServer>"),
        2,
    )
    assert line == VoipLine(2, True, False, "", None, "", "", "", None)
    assert parse_p2p({"enabled": "yes"}) is None
    assert parse_p2p([]) is None


def test_the_number_and_the_user_name_are_not_mixed_up() -> None:
    """A DS-KD8003 whose Number is 100 and Register User Name is gate registers as sip:100@…."""
    line = parse_voip_line(
        parse("<SIPServer><Standard><userName>gate</userName><authID>100</authID></Standard></SIPServer>")
    )
    assert line is not None
    assert (line.number, line.user_name) == ("100", "gate")


PRIORITY = "/ISAPI/VideoIntercom/callPriority?format=json"


def _priorities(*targets: list[str]) -> dict[str, object]:
    """An answer of callPriority: the targets of priority 0, 1, ... with 60 s each."""
    return {
        "CallPriority": {
            "Priorities": [
                {"targets": {"unitType": units}, "priority": rank, "timeout": 60}
                for rank, units in enumerate(targets)
            ]
        }
    }


def test_whether_the_voip_line_rings_first() -> None:
    assert parse_voip_first(_priorities(["VoIP"], [], [])) is True
    # With an indoor station at once: they ring together
    assert parse_voip_first(_priorities(["indoor", "VoIP"], [], [])) is True
    # Behind an indoor station: after its timeout
    assert parse_voip_first(_priorities(["indoor"], ["VoIP"], [])) is False
    # A priority that calls nobody does not hold it back
    assert parse_voip_first(_priorities([], ["VoIP"], [])) is True
    # No priority calls it, or the answer does not say
    assert parse_voip_first(_priorities(["indoor"], [], [])) is None
    assert parse_voip_first({"CallPriority": {"Priorities": "none"}}) is None
    assert parse_voip_first(None) is None
    assert parse_voip_first({"CallPriority": {"Priorities": [{"targets": {"unitType": ["VoIP"]}}]}}) is None


async def test_the_voip_line_of_a_ds_kd8003_rings_first(serve, session) -> None:
    door = await opened(serve, session, FakeIsapiDevice("door_station"))
    assert await door.read_voip_first() is True


async def test_ringing_the_voip_line_first(serve, session) -> None:
    device = FakeIsapiDevice("door_station")
    device.documents[PRIORITY] = json.dumps(_priorities(["indoor"], ["VoIP", "platform"], []))
    door = await opened(serve, session, device)
    assert await door.read_voip_first() is False

    await door.ring_voip_first()

    # It joins the first priority, keeping the indoor station there, and leaves its own
    written = json.loads(device.writes[-1][2])
    assert written == _priorities(["indoor", "VoIP"], ["platform"], [])
    assert await door.read_voip_first() is True


async def test_a_priority_without_targets_gets_them(serve, session) -> None:
    device = FakeIsapiDevice("door_station")
    document = _priorities([], ["VoIP"])
    del document["CallPriority"]["Priorities"][0]["targets"]  # type: ignore[index]  # built above
    device.documents[PRIORITY] = json.dumps(document)
    door = await opened(serve, session, device)

    await door.ring_voip_first()

    assert json.loads(device.writes[-1][2]) == _priorities(["VoIP"], [])


async def test_ringing_first_needs_priorities(serve, session) -> None:
    device = FakeIsapiDevice("door_station")
    device.documents[PRIORITY] = json.dumps({"CallPriority": {"Priorities": []}})
    door = await opened(serve, session, device)
    with pytest.raises(Unsupported):
        await door.ring_voip_first()
    assert device.writes == []


async def test_a_door_that_keeps_its_order_is_told(serve, session) -> None:
    behind = json.dumps(_priorities(["indoor"], ["VoIP"]))

    def unchanged(method: str, body: str) -> web.Response:
        # It accepts the write and keeps the order it had
        if method == "GET":
            return web.Response(text=behind, content_type="application/json")
        return web.Response(text="<ResponseStatus><statusCode>1</statusCode></ResponseStatus>")

    device = FakeIsapiDevice("door_station", responders={"/ISAPI/VideoIntercom/callPriority": unchanged})
    door = await opened(serve, session, device)
    with pytest.raises(VerifyMismatch):
        await door.ring_voip_first()
