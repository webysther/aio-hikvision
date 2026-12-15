"""The account of a door station's line, the numbers it calls by P2P and its codecs."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any

import aiohttp
import pytest
from aiohttp import web

from aiohikvision import HikvisionError
from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.models.intercom import FieldLimits
from aiohikvision.models.voip import AccountRefused, P2pNumber, VoipAccount
from aiohikvision.parsers.voip import parse_codecs, parse_p2p_numbers
from aiohikvision.services.intercom.voip_account import Voip
from aiohikvision.services.write import VerifyMismatch
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

SIP = "/ISAPI/System/Network/SIP"
LINE = f"{SIP}/1"
P2P = f"{SIP}/SIPMgr/SIPP2PParams"
P2P_LIMITS = f"{SIP}/SIPMgr/SIPP2PCallInfo/capabilities?format=json"
CODECS = "/ISAPI/System/Audio/AudioCodingPriorityParams"
NOT_SUPPORTED = (
    403,
    "<ResponseStatus><statusCode>4</statusCode><subStatusCode>notSupport</subStatusCode></ResponseStatus>",
)
OK = {"statusCode": 1, "statusString": "OK", "subStatusCode": "ok"}
# A line with the settings a device may leave out, or add
LINE_DOCUMENT = (
    "<SIPServer><id>1</id><Standard><enabled>false</enabled><registerStatus>{registered}</registerStatus>"
    "<proxy></proxy><proxyPort>5060</proxyPort><userName></userName><authID></authID>{more}</Standard></SIPServer>"
)


@pytest.fixture
async def door(
    serve: Callable[[FakeIsapiDevice], Awaitable[TestServer]],
) -> AsyncIterator[tuple[Voip, FakeIsapiDevice]]:
    """Yield the SIP of a DS-KD8003 and the fake behind it."""
    fake = FakeIsapiDevice("door_station")
    # A DS-KD8003 answers these with and without the format; its answers were kept without
    for path in (P2P_LIMITS, f"{CODECS}?format=json", f"{CODECS}/capabilities?format=json"):
        fake.aliases[path] = path.partition("?")[0]
    server = await serve(fake)
    async with aiohttp.ClientSession() as session:
        link = IsapiLink(session, Endpoint("127.0.0.1", server.port), fake.username, fake.password)
        yield Voip(link), fake


def line_document(*, registered: bool = False, more: str = "") -> str:
    return LINE_DOCUMENT.format(registered=str(registered).lower(), more=more)


# ---------------------------------------------------------------- lines


async def test_every_line(door: tuple[Voip, FakeIsapiDevice]) -> None:
    """A DS-KD8003 has two: one registered, one nobody set up."""
    first, second = await door[0].lines()
    assert (first.line, first.enabled, first.number) == (1, True, "100")
    assert (second.line, second.enabled, second.server, second.number) == (2, False, "", "")


async def test_what_a_line_takes(door: tuple[Voip, FakeIsapiDevice]) -> None:
    """By the names of an account; nothing when the device does not say."""
    assert await door[0].limits() == {
        "server": FieldLimits(1, 64),
        "port": FieldLimits(1, 65535),
        "number": FieldLimits(1, 32),
        "user_name": FieldLimits(1, 32),
        "password": FieldLimits(1, 16),
        "display_name": FieldLimits(1, 32),
        "expires": FieldLimits(15, 99),
    }
    assert await door[0].limits(2) == {}


async def test_registering_an_account(
    door: tuple[Voip, FakeIsapiDevice], caplog: pytest.LogCaptureFixture
) -> None:
    """The whole account is written, its password last in the line, and never said."""
    voip, fake = door
    fake.documents[P2P] = json.dumps({"enabled": True})
    account = VoipAccount(
        server="pbx.example",
        port=5062,
        number="door",
        user_name="3cx-id",
        password="p<ss&word",
        display_name="Gate & garden",
        expires=30,
    )
    with caplog.at_level(logging.DEBUG):
        line = await voip.register(account)
    assert line.points_at("pbx.example", 5062)
    assert (line.number, line.user_name, line.display_name, line.expires) == (
        "door",
        "3cx-id",
        "Gate & garden",
        30,
    )
    # The number is what it registers as (authID), the user name what it logs in with (userName)
    (method, path, body), (_method, p2p, off) = fake.writes
    written = parse(body)
    assert (method, path) == ("PUT", LINE)
    assert (written.text("Standard/authID"), written.text("Standard/userName")) == ("door", "3cx-id")
    assert body.index("<expires>") < body.index("<password>") < body.index("</Standard>")
    assert written.text("Standard/password") == "p<ss&word"
    assert (p2p, json.loads(off)) == (P2P, {"enabled": False})
    for said in (caplog.text, repr(account), repr(line)):
        assert "ss&word" not in said
        assert "ss&amp;word" not in said


async def test_what_an_account_leaves_out_stays(door: tuple[Voip, FakeIsapiDevice]) -> None:
    """Only the user name follows the number; no password is sent."""
    voip, fake = door
    line = await voip.register(VoipAccount(server="192.0.2.30", number="200"))
    assert (line.number, line.user_name, line.port) == ("200", "200", 5060)
    assert (line.display_name, line.expires) == ("Door Station", 60)
    assert "password" not in fake.writes[-1][2]


async def test_a_line_with_other_settings(door: tuple[Voip, FakeIsapiDevice]) -> None:
    """A registrar of its own is set too, and so is a password it shows empty; without an expiry it goes last."""
    voip, fake = door
    account = VoipAccount(server="192.0.2.30", port=5070, number="200", password="made-up")
    fake.documents[LINE] = line_document(
        more="<registrar>192.0.2.9</registrar><registrarPort>5060</registrarPort><password></password>"
    )
    await voip.register(account)
    written = parse(fake.writes[-1][2])
    assert written.text("Standard/registrar") == "192.0.2.30"
    assert written.text("Standard/registrarPort") == "5070"
    assert written.text("Standard/password") == "made-up"

    fake.documents[LINE] = line_document()
    await voip.register(account)
    assert fake.writes[-1][2].endswith(
        "<authID>200</authID><password>made-up</password></Standard></SIPServer>"
    )
    with pytest.raises(Unsupported, match="displayName"):
        await voip.register(replace(account, display_name="Gate"))


@pytest.mark.parametrize(
    ("changes", "refused", "why"),
    [
        ({"password": "x" * 24}, "password", "at most 16 characters"),  # what VoIP Stack makes up
        ({"password": ""}, "password", "at least 1 characters"),
        ({"expires": 10}, "expires", "at least 15"),
        ({"port": 70000}, "port", "at most 65535"),
        ({"number": ""}, "number", "at least 1 characters"),
        ({"server": "192.0.2.30:5060"}, "server", "an address alone"),
        ({"server": "sip:pbx.example"}, "server", "an address alone"),
    ],
)
async def test_an_account_the_door_station_does_not_take(
    door: tuple[Voip, FakeIsapiDevice], changes: dict[str, Any], refused: str, why: str
) -> None:
    """The field and what it takes are said, never its value, and nothing is sent."""
    voip, fake = door
    account = replace(VoipAccount(server="192.0.2.30", number="200"), **changes)
    with pytest.raises(AccountRefused, match=why) as caught:
        await voip.register(account)
    assert caught.value.field == refused
    assert caught.value.limits == (await voip.limits())[refused]
    assert isinstance(caught.value, HikvisionError)
    assert "x" * 24 not in str(caught.value)
    assert fake.writes == []


def test_an_account_for_a_device_that_does_not_say_its_limits() -> None:
    """Only what nothing takes is refused; an IPv6 address is a server."""
    VoipAccount(server="2001:db8::1", number="200", password="x" * 40, expires=600).check({})
    with pytest.raises(AccountRefused, match="port"):
        VoipAccount(server="192.0.2.30", number="200", port=0).check({})


async def test_a_door_station_without_standard_sip(door: tuple[Voip, FakeIsapiDevice]) -> None:
    voip, fake = door
    fake.overrides |= {SIP: NOT_SUPPORTED, LINE: NOT_SUPPORTED}
    assert await voip.lines() == ()
    with pytest.raises(Unsupported, match="no standard SIP"):
        await voip.register(VoipAccount(server="192.0.2.30", number="200"))
    assert fake.writes == []


async def test_turning_a_line_off(door: tuple[Voip, FakeIsapiDevice]) -> None:
    """Its account stays; a line the door station does not have is refused."""
    voip, fake = door
    await voip.turn_off()
    written = parse(fake.writes[-1][2])
    assert written.text("Standard/enabled") == "false"
    assert written.text("Standard/authID") == "100"
    with pytest.raises(Unsupported):
        await voip.turn_off(3)


async def test_waiting_for_the_registration(door: tuple[Voip, FakeIsapiDevice]) -> None:
    """It answers as soon as the line is registered, and says so when it never is."""
    voip, fake = door
    answers = [line_document(), line_document(), line_document(registered=True)]
    fake.responders[LINE] = lambda _method, _body: web.Response(
        text=answers.pop(0) if len(answers) > 1 else answers[0], content_type="application/xml"
    )
    assert await voip.wait_registered(timeout=5, interval=0.01)
    answers[:] = [line_document()]
    assert not await voip.wait_registered(timeout=0.02, interval=0.01)


# ---------------------------------------------------------------- P2P


@dataclass
class Numbers:
    """The P2P numbers of a door station, a page of ``page`` at a time."""

    entries: dict[int, dict[str, Any]] = field(default_factory=dict)
    page: int = 30
    ignores: bool = False

    def attach(self, fake: FakeIsapiDevice) -> None:
        for command in ("Search", "Add", "Modify", "Delete"):
            handler = getattr(self, f"_{command.lower()}")
            fake.responders[f"{SIP}/SIPMgr/{command}SIPP2PCallInfo"] = self._answer(handler)

    def _answer(self, handler: Callable[[dict[str, Any]], dict[str, Any]]) -> Callable[..., web.Response]:
        return lambda _method, body: web.json_response(handler(json.loads(body)))

    def _search(self, asked: dict[str, Any]) -> dict[str, Any]:
        found, start = list(self.entries.values()), asked["searchResultPosition"]
        return {"matchResults": found[start : start + self.page], "totalMatches": len(found)}

    def _add(self, entry: dict[str, Any]) -> dict[str, Any]:
        if not self.ignores:
            new = max(self.entries, default=0) + 1
            self.entries[new] = {"P2PID": new, **entry}
        return OK

    def _modify(self, entry: dict[str, Any]) -> dict[str, Any]:
        if not self.ignores:
            self.entries[entry["P2PID"]] = entry
        return OK

    def _delete(self, asked: dict[str, Any]) -> dict[str, Any]:
        for entry in asked["P2PIDList"] if not self.ignores else ():
            self.entries.pop(entry["P2PID"])
        return OK


async def test_the_p2p_numbers(door: tuple[Voip, FakeIsapiDevice]) -> None:
    """Added, changed and removed, each read back, a page at a time."""
    voip, fake = door
    numbers = Numbers(page=1)
    numbers.attach(fake)
    assert await voip.p2p_numbers() == ()
    first = await voip.add_p2p_number(1, "192.0.2.20")
    second = await voip.add_p2p_number(2, "192.0.2.21", 5062, building=3)
    assert first == P2pNumber(1, 1, "192.0.2.20", 5060)
    assert second == P2pNumber(2, 2, "192.0.2.21", 5062, building=3)
    assert numbers.entries[2] == {
        "P2PID": 2,
        "callNumber": 2,
        "addressingFormatType": "ipv4Address",
        "ipV4Address": "192.0.2.21",
        "port": 5062,
        "buildingNumber": 3,
    }
    changed = await voip.change_p2p_number(replace(first, address="192.0.2.22"))
    assert await voip.p2p_numbers() == (changed, second)
    assert "192.0.2.22" not in repr(changed)
    await voip.remove_p2p_numbers(changed, second)
    assert numbers.entries == {}
    sent = len(fake.writes)
    await voip.remove_p2p_numbers()
    assert len(fake.writes) == sent


async def test_p2p_numbers_the_door_station_does_not_take(door: tuple[Voip, FakeIsapiDevice]) -> None:
    """Out of its capabilities: nothing is sent. One that does not say them decides itself."""
    voip, fake = door
    for number, address, port, why in (
        (10000, "192.0.2.20", 5060, "callNumber is from 1 to 9999"),
        (1, "192.0.2.20", 0, "port is from 1 to 65535"),
        (1, "2001:db8::1", 5060, "ipv4Address only, not ipv6Address"),
        (1, "pbx.example", 5060, "ipv4Address only, not hostName"),
    ):
        with pytest.raises(ValueError, match=why):
            await voip.add_p2p_number(number, address, port)
    assert fake.writes == []


async def test_a_door_station_that_does_not_say_what_a_number_takes(
    door: tuple[Voip, FakeIsapiDevice],
) -> None:
    voip, fake = door
    fake.overrides[P2P_LIMITS.partition("?")[0]] = NOT_SUPPORTED
    Numbers().attach(fake)
    assert await voip.p2p_limits() == {}
    assert (await voip.add_p2p_number(1, "pbx.example")).address == "pbx.example"


async def test_p2p_numbers_it_does_not_keep(door: tuple[Voip, FakeIsapiDevice]) -> None:
    voip, fake = door
    entry = {"P2PID": 1, "callNumber": 1, "ipV4Address": "192.0.2.20", "port": 5060}
    Numbers({1: entry}, ignores=True).attach(fake)
    (held,) = await voip.p2p_numbers()
    with pytest.raises(VerifyMismatch, match="did not keep"):
        await voip.add_p2p_number(1, "192.0.2.20")  # the one it had is not the one added
    with pytest.raises(VerifyMismatch, match="did not keep"):
        await voip.change_p2p_number(replace(held, port=5062))
    with pytest.raises(VerifyMismatch, match="kept a P2P number"):
        await voip.remove_p2p_numbers(held)


async def test_a_search_that_never_ends_stops(
    door: tuple[Voip, FakeIsapiDevice], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("aiohikvision.services.intercom.voip_account.MAX_PAGES", 3)
    answer: list[Any] = [{"totalMatches": 99, "matchResults": [{"P2PID": 1, "callNumber": 1}]}]
    door[1].responders[f"{SIP}/SIPMgr/SearchSIPP2PCallInfo"] = lambda _m, _b: web.json_response(answer[0])
    assert len(await door[0].p2p_numbers()) == 3
    answer[0] = []
    assert await door[0].p2p_numbers() == ()


async def test_switching_p2p(door: tuple[Voip, FakeIsapiDevice]) -> None:
    voip, fake = door
    await voip.set_p2p(enabled=True)
    assert json.loads(fake.writes[-1][2]) == {"enabled": True}
    del fake.documents[P2P]
    fake.overrides[P2P] = (200, '{"enabled": false}')
    with pytest.raises(VerifyMismatch, match="P2P stays off"):
        await voip.set_p2p(enabled=True)


# ---------------------------------------------------------------- codecs


async def test_the_codecs_of_a_call(door: tuple[Voip, FakeIsapiDevice]) -> None:
    voip, fake = door
    assert await voip.codecs() == ("G.711ulaw", "G.711alaw")
    assert "Opus" in await voip.codec_options()
    await voip.set_codecs(["G.711alaw", "Opus"])
    assert await voip.codecs() == ("G.711alaw", "Opus")
    await voip.set_codecs()
    assert await voip.codecs() == ("G.711ulaw", "G.711alaw")
    sent = len(fake.writes)
    for codecs, why in (((), "one codec or more"), (["Opus", "Opus"], "each once"), (["MP3"], "offers")):
        with pytest.raises(ValueError, match=why):
            await voip.set_codecs(codecs)
    assert len(fake.writes) == sent


async def test_codecs_it_does_not_keep_or_say(door: tuple[Voip, FakeIsapiDevice]) -> None:
    voip, fake = door
    fake.overrides[f"{CODECS}/capabilities"] = NOT_SUPPORTED
    assert await voip.codec_options() == ()
    fake.responders[CODECS] = lambda _method, _body: web.json_response({"priorityParamsList": []})
    with pytest.raises(VerifyMismatch, match="codecs"):
        await voip.set_codecs()


def test_odd_answers() -> None:
    """What lacks its id, its number or its rank is left out."""
    assert parse_p2p_numbers({"matchResults": [{"P2PID": 1}, {"callNumber": 1}, "x"]}) == ()
    assert parse_p2p_numbers(None) == ()
    assert parse_codecs({"priorityParamsList": [{"priorityID": 1}, {"audioEncoding": "Opus"}]}) == ()
