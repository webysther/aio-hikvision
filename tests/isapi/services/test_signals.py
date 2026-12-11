"""The strobe light and the siren of a camera: what it offers, what it holds, and changing them."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

import aiohttp
import pytest

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.models.settings import SettingValue
from aiohikvision.services.settings import signals
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

STROBE = "/ISAPI/Event/triggers/notifications/channels/1/whiteLightAlarm?format=json"
STROBE_CAPS = "/ISAPI/Event/triggers/notifications/channels/1/whiteLightAlarm/capabilities?format=json"
SIREN = "/ISAPI/Event/triggers/notifications/AudioAlarm?format=json"
SIREN_CAPS = "/ISAPI/Event/triggers/notifications/AudioAlarm/capabilities?format=json"


@pytest.fixture
async def session() -> AsyncIterator[aiohttp.ClientSession]:
    async with aiohttp.ClientSession() as client:
        yield client


async def _link(
    serve: Callable[[FakeIsapiDevice], Awaitable[TestServer]],
    session: aiohttp.ClientSession,
    device: FakeIsapiDevice,
) -> IsapiLink:
    server = await serve(device)
    return IsapiLink(session, Endpoint("127.0.0.1", server.port), device.username, device.password)


def _camera(documents: dict[str, Any]) -> FakeIsapiDevice:
    """A camera answering the JSON ``documents`` by path, and refusing the rest."""
    return FakeIsapiDevice(
        profile="nvr", documents={path: json.dumps(doc) for path, doc in documents.items()}
    )


def test_ranges_a_strobe_does_not_make() -> None:
    def caps(duration: Any) -> dict[str, Any]:
        return {"WhiteLightAlarmCap": {"durationTime": duration}}

    assert signals.parse_strobe_capabilities(caps({"@min": 1})) == {}
    assert signals.parse_strobe_capabilities(caps({"@min": None, "@max": 60})) == {}
    assert signals.parse_strobe_capabilities(caps({"@min": "one", "@max": 60})) == {}


def test_a_siren_document_without_its_capabilities() -> None:
    assert signals.parse_siren_capabilities(None) == {}
    assert signals.parse_siren_capabilities({"AudioAlarmCap": []}) == {}


def test_a_siren_without_sounds_still_offers_its_volume() -> None:
    found = signals.parse_siren_capabilities({"AudioAlarmCap": {"audioVolume": {"@min": 1, "@max": 100}}})
    assert set(found) == {"siren_volume"}


def test_sounds_without_an_id_are_left_out() -> None:
    found = signals.parse_siren_capabilities(
        {
            "AudioAlarmCap": {
                "AlertAudioTypeListCap": [
                    "not a sound",
                    {"alertAudioDescription": "no id"},
                    {"alertAudioID": 1, "alertAudioDescription": "Siren"},
                    {"alertAudioID": 2},
                ]
            }
        }
    )
    # A sound without a description is shown by its id.
    assert found["siren_sound"].options == ("1", "2")
    assert found["siren_sound"].labels == ("Siren", "2")


async def test_reading_what_a_camera_offers(serve, session) -> None:
    link = await _link(
        serve,
        session,
        _camera(
            {
                STROBE_CAPS: {
                    "WhiteLightAlarmCap": {
                        "durationTime": {"@min": 1, "@max": 60},
                        "frequency": {"@opt": "high,medium,low"},
                    }
                },
                SIREN_CAPS: {
                    "AudioAlarmCap": {
                        "audioTypeListCap": [
                            {"audioID": 1, "audioDescription": "Siren"},
                            {"audioID": 2, "audioDescription": "Warning"},
                        ],
                        "alarmTimes": {"@min": 1, "@max": 50},
                    }
                },
                STROBE: {"WhiteLightAlarm": {"durationTime": 20, "frequency": "high"}},
                SIREN: {"AudioAlarm": {"audioID": 2, "audioVolume": 80, "alarmTimes": 5}},
            }
        ),
    )
    strobe = await signals.read_strobe_capabilities(link, "1")
    assert set(strobe) == {"strobe_duration", "strobe_frequency"}
    siren = await signals.read_siren_capabilities(link, "1")
    assert set(siren) == {"siren_sound", "siren_repeats"}
    assert await signals.read_strobe_values(link, "1", {"strobe_frequency"}) == {
        "strobe_frequency": SettingValue("frequency", "high")
    }
    assert await signals.read_siren_values(link, "1") == {
        "siren_sound": SettingValue("audioID", "2"),
        "siren_volume": SettingValue("audioVolume", "80"),
        "siren_repeats": SettingValue("alarmTimes", "5"),
    }


async def test_a_camera_without_a_strobe_or_a_siren(serve, session) -> None:
    link = await _link(serve, session, _camera({}))
    assert await signals.read_strobe_capabilities(link, "1") == {}
    assert await signals.read_siren_capabilities(link, "1") == {}
    assert await signals.read_strobe_values(link, "1") is None
    assert await signals.read_siren_values(link, "1") is None


async def test_an_empty_document_holds_no_values(serve, session) -> None:
    link = await _link(serve, session, _camera({STROBE: {}, SIREN: {}}))
    assert await signals.read_strobe_values(link, "1") is None
    assert await signals.read_siren_values(link, "1") is None


async def test_changing_the_strobe(serve, session) -> None:
    device = _camera({STROBE: {"WhiteLightAlarm": {"durationTime": 20, "frequency": "high"}}})
    link = await _link(serve, session, device)
    await signals.write_strobe(link, "1", "strobe_frequency", "frequency", "low")
    await signals.write_strobe(link, "1", "strobe_duration", "durationTime", "45")
    # The frequency is a text, the duration a number.
    assert json.loads(device.writes[0][2]) == {"WhiteLightAlarm": {"durationTime": 20, "frequency": "low"}}
    assert json.loads(device.writes[1][2]) == {"WhiteLightAlarm": {"durationTime": 45, "frequency": "low"}}


async def test_a_sound_goes_where_the_firmware_keeps_it(serve, session) -> None:
    device = _camera({SIREN: {"AudioAlarm": {"audioID": 1, "audioVolume": 80}}})
    link = await _link(serve, session, device)
    await signals.write_siren(link, "1", "siren_sound", "alertAudioID", "3")
    await signals.write_siren(link, "1", "siren_volume", "audioVolume", "40")
    assert json.loads(device.writes[0][2]) == {"AudioAlarm": {"audioID": 3, "audioVolume": 80}}
    assert json.loads(device.writes[1][2]) == {"AudioAlarm": {"audioID": 3, "audioVolume": 40}}


async def test_triggering_the_siren_plays_its_sound(serve, session) -> None:
    device = _camera({SIREN: {"AudioAlarm": {"alertAudioID": 7, "audioVolume": 80}}})
    link = await _link(serve, session, device)
    await signals.trigger_siren(link)
    assert device.writes == [
        ("PUT", "/ISAPI/Event/triggers/notifications/AudioAlarm/7/test?format=json", "{}"),
    ]


async def test_a_siren_without_a_sound_cannot_be_triggered(serve, session) -> None:
    device = _camera({SIREN: {"AudioAlarm": {"audioVolume": 80}}})
    link = await _link(serve, session, device)
    with pytest.raises(Unsupported, match="no siren sound"):
        await signals.trigger_siren(link)
    assert device.writes == []
