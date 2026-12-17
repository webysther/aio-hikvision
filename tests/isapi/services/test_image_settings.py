"""The image settings of a channel: what it offers, what it holds, and changing them."""

from __future__ import annotations

from typing import TYPE_CHECKING

import aiohttp
import pytest

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.models.settings import SettingCapability, SettingValue
from aiohikvision.services.settings import Setting, Settings, image
from tests.fakes import FakeIsapiDevice
from tests.fakes.isapi import FIXTURES

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

    type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]

NS = 'version="2.0" xmlns="http://www.hikvision.com/ver20/XMLSchema"'
IMAGE = f"<ImageChannel {NS}><id>1</id><Color><brightnessLevel>50</brightnessLevel></Color></ImageChannel>"
CAPS = (
    f'<ImageChannel {NS}><Color><brightnessLevel min="0" max="100"/>'
    '<contrastLevel opt="low,high"/></Color></ImageChannel>'
)
ROOT = "/ISAPI/Image/channels/1"
WITHOUT_LIGHT = f"<ImageChannel {NS}><id>1</id></ImageChannel>"
"""A channel's image document that leaves the supplement light out: it is read from its own resource."""
LIMITS = ("white_light_brightness_limit", "ir_light_brightness_limit")
REPORTED = (
    FIXTURES
    / "reports"
    / "DS-2CD2347G3-LIS2UY-SL_V5.11.1-build-260826"
    / "ISAPI_Image_channels_1_capabilities.xml"
).read_text()
"""How a DS-2CD2347G3-LIS2UY/SL (V5.11.1) describes its picture, from its report: a limit in the block
of each light mode."""
WHITE_LIMIT = '<whiteLightbrightLimit min="0" max="100"/>'
IR_LIMIT = '<irLightbrightLimit min="0" max="100"/>'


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


def test_the_limits_of_the_lights_are_shown_and_tried() -> None:
    """A user read and wrote both on a camera: shown from the start, as the brightness of each light."""
    for key in LIMITS:
        assert image.BY_KEY[key].tried
        assert image.BY_KEY[key].enabled_default


@pytest.mark.parametrize(
    ("described", "offered"),
    [
        pytest.param(REPORTED, LIMITS, id="every-mode"),
        pytest.param(
            f"<ImageChannel {NS}><SupplementLight><colorVuWhiteLightModeCfg>{WHITE_LIMIT}"
            "</colorVuWhiteLightModeCfg></SupplementLight></ImageChannel>",
            ("white_light_brightness_limit",),
            id="colorvu-alone",
        ),
        pytest.param(
            f"<ImageChannel {NS}><SupplementLight><IrLightModeCfg>{IR_LIMIT}</IrLightModeCfg>"
            "</SupplementLight></ImageChannel>",
            ("ir_light_brightness_limit",),
            id="infrared-alone",
        ),
        pytest.param(
            f'<ImageChannel {NS}><SupplementLight><whiteLightbrightnessLimit min="0" max="100"/>'
            '<irLightbrightnessLimit min="0" max="100"/></SupplementLight></ImageChannel>',
            LIMITS,
            id="documented",
        ),
    ],
)
def test_the_limits_offered(described: str, offered: tuple[str, ...]) -> None:
    """Each limit is offered from 0 to 100 wherever the capabilities describe it."""
    found = image.parse_capabilities(parse(described))
    assert {key: found[key] for key in LIMITS if key in found} == {
        key: SettingCapability(key, minimum=0, maximum=100) for key in offered
    }


@pytest.mark.parametrize(
    ("profile", "expected"),
    [
        pytest.param(
            "camera_g3",
            {
                "white_light_brightness_limit": SettingValue(
                    "EventIntelligenceModeCfg/whiteLightbrightLimit", "100"
                ),
                "ir_light_brightness_limit": SettingValue(
                    "EventIntelligenceModeCfg/irLightbrightLimit", "100"
                ),
            },
            id="event-intelligence",
        ),
        pytest.param(
            "camera_noio",
            {"ir_light_brightness_limit": SettingValue("IrLightModeCfg/irLightbrightLimit", "100")},
            id="infrared",
        ),
        pytest.param("camera_g2", {}, id="off"),
    ],
)
async def test_the_limits_follow_the_light_mode(
    serve: Serve, session: aiohttp.ClientSession, profile: str, expected: dict[str, SettingValue]
) -> None:
    """Each is read from the block of the light mode that is on; with the light off, neither is there."""
    link = await _link(serve, session, FakeIsapiDevice(profile, documents={ROOT: WITHOUT_LIGHT}))
    assert await image.read_values(link, "1", set(LIMITS)) == expected


@pytest.mark.parametrize(
    ("blocks", "expected"),
    [
        pytest.param(
            "<EventIntelligenceModeCfg><whiteLightbrightLimit>30</whiteLightbrightLimit>"
            "<irLightbrightLimit>30</irLightbrightLimit></EventIntelligenceModeCfg>"
            "<colorVuWhiteLightModeCfg><whiteLightbrightLimit>50</whiteLightbrightLimit></colorVuWhiteLightModeCfg>"
            "<IrLightModeCfg><irLightbrightLimit>50</irLightbrightLimit></IrLightModeCfg>"
            "<whiteLightbrightnessLimit>70</whiteLightbrightnessLimit>"
            "<irLightbrightnessLimit>70</irLightbrightnessLimit>",
            {
                "white_light_brightness_limit": SettingValue(
                    "EventIntelligenceModeCfg/whiteLightbrightLimit", "30"
                ),
                "ir_light_brightness_limit": SettingValue(
                    "EventIntelligenceModeCfg/irLightbrightLimit", "30"
                ),
            },
            id="event-intelligence-first",
        ),
        pytest.param(
            "<colorVuWhiteLightModeCfg><whiteLightbrightLimit>50</whiteLightbrightLimit></colorVuWhiteLightModeCfg>"
            "<IrLightModeCfg><irLightbrightLimit>50</irLightbrightLimit></IrLightModeCfg>"
            "<whiteLightbrightnessLimit>70</whiteLightbrightnessLimit>"
            "<irLightbrightnessLimit>70</irLightbrightnessLimit>",
            {
                "white_light_brightness_limit": SettingValue(
                    "colorVuWhiteLightModeCfg/whiteLightbrightLimit", "50"
                ),
                "ir_light_brightness_limit": SettingValue("IrLightModeCfg/irLightbrightLimit", "50"),
            },
            id="mode-block-before-documented",
        ),
    ],
)
def test_a_measured_block_wins_over_the_documented_spelling(
    blocks: str, expected: dict[str, SettingValue]
) -> None:
    """With several blocks in one document, the measured ones are read first, the documented spelling last."""
    document = parse(f"<ImageChannel {NS}><SupplementLight>{blocks}</SupplementLight></ImageChannel>")
    assert image.parse_values(document, set(LIMITS)) == expected


@pytest.mark.parametrize(
    ("profile", "key", "field"),
    [
        ("camera_g3", "white_light_brightness_limit", "EventIntelligenceModeCfg/whiteLightbrightLimit"),
        ("camera_g3", "ir_light_brightness_limit", "EventIntelligenceModeCfg/irLightbrightLimit"),
        ("camera_noio", "ir_light_brightness_limit", "IrLightModeCfg/irLightbrightLimit"),
    ],
)
async def test_a_limit_is_written_in_the_block_of_the_light_mode(
    serve: Serve, session: aiohttp.ClientSession, profile: str, key: str, field: str
) -> None:
    """Written where it was read, in the supplement light's own resource alone."""
    device = FakeIsapiDevice(profile, documents={ROOT: WITHOUT_LIGHT})
    link = await _link(serve, session, device)
    current = (await image.read_values(link, "1", {key}) or {})[key]
    setting = Setting(key, "1", SettingCapability(key, minimum=0, maximum=100))
    assert await Settings(link).write(setting, 40, current=current) == ()
    assert [(method, path) for method, path, _ in device.writes] == [("PUT", f"{ROOT}/supplementLight")]
    assert await image.read_values(link, "1", {key}) == {key: SettingValue(field, "40")}


async def test_no_white_limit_while_the_infrared_is_on(serve: Serve, session: aiohttp.ClientSession) -> None:
    """The document of the infrared mode has no block for the white light: nothing is sent."""
    device = FakeIsapiDevice("camera_noio", documents={ROOT: WITHOUT_LIGHT})
    link = await _link(serve, session, device)
    key = "white_light_brightness_limit"
    setting = Setting(key, "1", SettingCapability(key, minimum=0, maximum=100))
    with pytest.raises(Unsupported):
        await Settings(link).write(setting, 40)
    assert device.writes == []
