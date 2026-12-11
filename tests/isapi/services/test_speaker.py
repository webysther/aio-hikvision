"""The speaker and microphone volumes of a camera: what it offers, what it holds, and changing them."""

from __future__ import annotations

from typing import TYPE_CHECKING

import aiohttp
import pytest

from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.models.settings import SettingValue
from aiohikvision.services.settings import speaker
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

NS = 'version="2.0" xmlns="http://www.hikvision.com/ver20/XMLSchema"'
PATH = "/ISAPI/System/TwoWayAudio/channels/1"
SPEAKER_ONLY = f"<TwoWayAudioChannel {NS}><id>1</id><speakerVolume>60</speakerVolume></TwoWayAudioChannel>"
BOTH = (
    f"<TwoWayAudioChannel {NS}><id>1</id><speakerVolume>60</speakerVolume>"
    "<microphoneVolume>40</microphoneVolume></TwoWayAudioChannel>"
)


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


@pytest.mark.parametrize(
    "limits",
    ['min="0"', 'min="low" max="high"', 'min="10" max="10"'],
    ids=["no maximum", "not numbers", "empty range"],
)
def test_ranges_a_device_does_not_make_are_0_to_100(limits: str) -> None:
    caps = parse(f"<TwoWayAudioChannelCap {NS}><speakerVolume {limits}/></TwoWayAudioChannelCap>")
    found = speaker.parse_capabilities(parse(SPEAKER_ONLY), caps)
    assert (found["speaker_volume"].minimum, found["speaker_volume"].maximum) == (0, 100)


def test_only_the_volumes_the_document_has() -> None:
    document = parse(SPEAKER_ONLY)
    assert set(speaker.parse_capabilities(document, None)) == {"speaker_volume"}
    assert speaker.parse_values(document) == {"speaker_volume": SettingValue("speakerVolume", "60")}
    assert speaker.parse_capabilities(None, None) == {}
    assert speaker.parse_values(None) == {}


async def test_reading_and_changing_the_volumes(serve, session) -> None:
    device = FakeIsapiDevice(
        profile="nvr",
        documents={
            PATH: BOTH,
            f"{PATH}/capabilities": (
                f'<TwoWayAudioChannelCap {NS}><speakerVolume min="1" max="10"/></TwoWayAudioChannelCap>'
            ),
        },
    )
    link = await _link(serve, session, device)
    found = await speaker.read_capabilities(link, "1")
    assert (found["speaker_volume"].minimum, found["speaker_volume"].maximum) == (1, 10)
    assert (found["microphone_volume"].minimum, found["microphone_volume"].maximum) == (0, 100)
    assert await speaker.read_values(link, "1", {"microphone_volume"}) == {
        "microphone_volume": SettingValue("microphoneVolume", "40")
    }
    await speaker.write(link, "1", "speaker_volume", "speakerVolume", "7")
    assert [(method, path) for method, path, _ in device.writes] == [("PUT", PATH)]
    assert "<speakerVolume>7</speakerVolume>" in device.writes[-1][2]


async def test_a_camera_without_two_way_audio(serve, session) -> None:
    link = await _link(serve, session, FakeIsapiDevice(profile="nvr"))
    assert await speaker.read_capabilities(link, "1") == {}
    assert await speaker.read_values(link, "1") is None
