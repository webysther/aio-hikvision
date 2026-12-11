"""The image settings of a channel: what it offers, what it holds, and changing them."""

from __future__ import annotations

from typing import TYPE_CHECKING

import aiohttp
import pytest

from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.models.settings import SettingValue
from aiohikvision.services.settings import image
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

NS = 'version="2.0" xmlns="http://www.hikvision.com/ver20/XMLSchema"'
IMAGE = f"<ImageChannel {NS}><id>1</id><Color><brightnessLevel>50</brightnessLevel></Color></ImageChannel>"
CAPS = (
    f'<ImageChannel {NS}><Color><brightnessLevel min="0" max="100"/>'
    '<contrastLevel opt="low,high"/></Color></ImageChannel>'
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


def test_options_as_translation_keys() -> None:
    assert image.option_key("colorVuWhiteLight") == "colorvuwhitelight"
    # A shutter time cannot be a translation key: it stays as the device wrote it.
    assert image.option_key("1/25") == "1/25"


def test_a_level_whose_options_are_no_numbers_is_not_offered() -> None:
    found = image.parse_capabilities(parse(CAPS))
    assert set(found) == {"brightness"}
    assert (found["brightness"].minimum, found["brightness"].maximum) == (0, 100)


def test_no_document_offers_and_holds_nothing() -> None:
    assert image.parse_capabilities(None) == {}
    assert image.parse_values(None) == {}


async def test_reading_and_changing_a_channel(serve, session) -> None:
    device = FakeIsapiDevice(
        profile="nvr",
        documents={
            "/ISAPI/Image/channels/1": IMAGE,
            "/ISAPI/Image/channels/1/capabilities": CAPS,
            "/ISAPI/Image/channels/1/color": f"<Color {NS}><brightnessLevel>50</brightnessLevel></Color>",
        },
    )
    link = await _link(serve, session, device)
    assert set(await image.read_capabilities(link, "1")) == {"brightness"}
    assert await image.read_values(link, "1") == {"brightness": SettingValue("brightnessLevel", "50")}
    await image.write(link, "1", "brightness", "brightnessLevel", "70")
    # Only the section of the setting is sent back.
    assert [(method, path) for method, path, _ in device.writes] == [("PUT", "/ISAPI/Image/channels/1/color")]
    assert "<brightnessLevel>70</brightnessLevel>" in device.writes[-1][2]


async def test_a_channel_without_image_settings(serve, session) -> None:
    link = await _link(serve, session, FakeIsapiDevice(profile="nvr"))
    assert await image.read_capabilities(link, "1") == {}
    assert await image.read_values(link, "1") is None
