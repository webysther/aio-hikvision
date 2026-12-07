"""The ringback tone of a door station, against the answers of a DS-KD8003."""

from __future__ import annotations

import io
import json
import wave
from typing import TYPE_CHECKING

import aiohttp
import pytest
from aiohttp import web

import aiohikvision
from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.services.intercom import DoorStationInfo, Intercom
from aiohikvision.services.intercom.ringback import (
    RingbackCapabilities,
    RingbackLimits,
    RingbackTone,
    is_wav,
    parse_capabilities,
    parse_slots,
    parse_tone,
    tone_name,
)
from aiohikvision.services.system import System
from aiohikvision.services.write import VerifyMismatch
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

CAPABILITIES = "/ISAPI/VideoIntercom/ringBackTone/capabilities?format=json"
PARAMS = "/ISAPI/VideoIntercom/ringBackTone/params?format=json"
NOT_SUPPORTED = (
    "<ResponseStatus><statusCode>4</statusCode><subStatusCode>notSupport</subStatusCode></ResponseStatus>"
)
OK = "<ResponseStatus><statusCode>1</statusCode><subStatusCode>ok</subStatusCode></ResponseStatus>"
# What the door station reads with the test tone set (2026-12-07).
SET = (
    '{"RingParam":[{"enable":true,"ringID":1,"ringName":"ringback-test","ringSize":48044,"ringType":"wav"}]}'
)
NONE = '{"RingParam":[]}'


def _wav(seconds: float = 0.1) -> bytes:
    """Return a WAV of silence as the door station took one: 8 kHz, mono, 16-bit PCM."""
    rate = 8000
    out = io.BytesIO()
    with wave.open(out, "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(rate)
        file.writeframes(bytes(2 * int(rate * seconds)))
    return out.getvalue()


class Station(Intercom):
    """The intercom of a door station on its own link (who it is read here)."""

    async def read_info(self) -> DoorStationInfo:
        return await self.read(await System(self.link).identity())


@pytest.fixture
async def session() -> AsyncIterator[aiohttp.ClientSession]:
    async with aiohttp.ClientSession() as client:
        yield client


async def opened(
    serve: Callable[[FakeIsapiDevice], Awaitable[TestServer]],
    session: aiohttp.ClientSession,
    device: FakeIsapiDevice,
) -> Station:
    server = await serve(device)
    door = Station(IsapiLink(session, Endpoint("127.0.0.1", server.port), device.username, device.password))
    await door.read_info()
    return door


def test_the_models_are_exported() -> None:
    assert aiohikvision.RingbackLimits is RingbackLimits
    assert aiohikvision.RingbackTone is RingbackTone


async def test_the_limits_of_its_ringback_tone(serve, session) -> None:
    door = await opened(serve, session, FakeIsapiDevice("door_station"))
    assert await door.read_ringback_limits() == RingbackLimits(max_bytes=819200, max_name_length=32)


async def test_a_door_station_without_a_ringback_tone(serve, session) -> None:
    device = FakeIsapiDevice("door_station", overrides={CAPABILITIES: (403, NOT_SUPPORTED)})
    door = await opened(serve, session, device)
    assert await door.read_ringback_limits() is None
    with pytest.raises(Unsupported):
        await door.set_ringback("chime", _wav())
    # Nothing was sent
    assert device.uploads == []


def test_capabilities_that_import_no_wav() -> None:
    capabilities = {
        "ringID": {"@min": 1, "@max": 1},
        "ringName": {"@min": 1, "@max": 32},
        "ringSize": {"@min": 1, "@max": 819200},
        "ringType": {"@opt": "wav,mp3"},
    }
    assert parse_capabilities({"RingBackToneCap": capabilities}) == RingbackCapabilities(
        RingbackLimits(819200, 32), ring_id=1
    )
    assert parse_capabilities({"RingBackToneCap": {**capabilities, "isSupportImportData": False}}) is None
    assert parse_capabilities({"RingBackToneCap": {**capabilities, "ringType": {"@opt": ["mp3"]}}}) is None
    assert parse_capabilities({"RingBackToneCap": {**capabilities, "ringType": "wav"}}) is None
    assert parse_capabilities({"RingBackToneCap": {**capabilities, "ringSize": {"@max": True}}}) is None
    assert parse_capabilities({"RingBackToneCap": {**capabilities, "ringID": None}}) is None
    assert parse_capabilities({"RingBackToneCap": []}) is None
    assert parse_capabilities(None) is None


async def test_no_ringback_tone_set(serve, session) -> None:
    door = await opened(serve, session, FakeIsapiDevice("door_station"))
    assert await door.read_ringback() is None


async def test_the_ringback_tone_set(serve, session) -> None:
    device = FakeIsapiDevice("door_station")
    device.documents[PARAMS] = SET
    door = await opened(serve, session, device)
    assert await door.read_ringback() == RingbackTone("ringback-test", 48044, enabled=True)


def test_params_written_otherwise() -> None:
    assert parse_tone({"RingParam": [{"ringName": None, "ringSize": "48044"}]}) == RingbackTone(
        "", 0, enabled=False
    )
    assert parse_tone({"RingParam": ["junk"]}) is None
    assert parse_tone({"RingParam": {}}) is None
    assert parse_tone(None) is None
    assert parse_slots({"RingParam": [{"ringID": 1}, {"ringID": "2"}]}) == (1,)


async def test_setting_the_ringback_tone(serve, session) -> None:
    device = FakeIsapiDevice("door_station")
    door = await opened(serve, session, device)
    wav = _wav()
    await door.set_ringback("Chime.WAV", wav)
    # The file first, raw, to the first slot; then its params, enabled
    assert device.uploads[-2] == ("/ISAPI/VideoIntercom/ringBackTone?ringID=1", "audio/wav", wav)
    path, content_type, body = device.uploads[-1]
    assert (path, content_type) == (PARAMS, "application/json")
    assert json.loads(body) == {
        "RingParam": [
            {"enable": True, "ringID": 1, "ringName": "Chime", "ringSize": len(wav), "ringType": "wav"}
        ]
    }
    assert await door.read_ringback() == RingbackTone("Chime", len(wav), enabled=True)


async def test_a_ringback_tone_the_door_station_does_not_keep(serve, session) -> None:
    # Its params read as before the write
    device = FakeIsapiDevice("door_station", overrides={PARAMS: (200, NONE)})
    door = await opened(serve, session, device)
    with pytest.raises(VerifyMismatch):
        await door.set_ringback("chime", _wav())


@pytest.mark.parametrize(
    ("name", "wav", "reason"),
    [
        ("chime", b"ID3\x04" + bytes(64), "WAV"),
        ("chime", b"RIFF" + bytes(4) + b"AVI " + bytes(64), "WAV"),
        ("  .wav", _wav(), "name"),
        ("chime", _wav(seconds=60), "819200 bytes"),
        ("a" * 33, _wav(), "32 bytes"),
        # The door station counts UTF-8 bytes: 11 characters of 3 bytes are 33
        ("音" * 11, _wav(), "32 bytes"),
    ],
)
async def test_a_ringback_tone_refused_before_it_is_sent(serve, session, name, wav, reason) -> None:
    device = FakeIsapiDevice("door_station")
    door = await opened(serve, session, device)
    with pytest.raises(ValueError, match=reason):
        await door.set_ringback(name, wav)
    assert device.uploads == []


def test_what_a_ringback_tone_is() -> None:
    assert is_wav(_wav())
    assert not is_wav(b"RIFF")
    assert tone_name(" doorbell.wav ") == "doorbell"
    assert tone_name("doorbell.mp3") == "doorbell.mp3"


async def test_removing_the_ringback_tone(serve, session) -> None:
    device = FakeIsapiDevice("door_station")
    device.documents[PARAMS] = SET

    def delete(method: str, _body: str) -> web.Response:
        assert method == "DELETE"
        device.documents[PARAMS] = NONE
        return web.Response(text=OK, content_type="application/xml")

    device.responders["/ISAPI/VideoIntercom/ringBackTone/1"] = delete
    door = await opened(serve, session, device)
    await door.remove_ringback()
    assert ("DELETE", "/ISAPI/VideoIntercom/ringBackTone/1?format=json") in device.requests
    assert await door.read_ringback() is None


async def test_removing_no_ringback_tone_sends_nothing(serve, session) -> None:
    device = FakeIsapiDevice("door_station")
    door = await opened(serve, session, device)
    await door.remove_ringback()
    assert not [request for request in device.requests if request[0] == "DELETE"]


async def test_a_ringback_tone_the_door_station_keeps(serve, session) -> None:
    device = FakeIsapiDevice("door_station")
    device.documents[PARAMS] = SET
    device.responders["/ISAPI/VideoIntercom/ringBackTone/1"] = lambda _method, _body: web.Response(
        text=OK, content_type="application/xml"
    )
    door = await opened(serve, session, device)
    with pytest.raises(VerifyMismatch):
        await door.remove_ringback()
