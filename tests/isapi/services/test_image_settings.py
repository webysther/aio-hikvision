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
from tests.fakes.profiles import profile_document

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
LIMITS = (
    "white_light_brightness_limit",
    "ir_light_brightness_limit",
    "smart_white_light_brightness_limit",
    "smart_ir_light_brightness_limit",
)
"""The limit of each light, one per light mode: the white light's, the infrared's and the smart mode's two."""
REPORTED = profile_document("reports/DS-2CD2347G3-LIS2UY-SL_e89aef6d", "/ISAPI/Image/channels/1/capabilities")
"""How a DS-2CD2347G3-LIS2UY/SL (V5.11.1) describes its picture, from its report: a limit in the block
of each light mode."""
WHITE_LIMIT = '<whiteLightbrightLimit min="0" max="100"/>'
IR_LIMIT = '<irLightbrightLimit min="0" max="100"/>'
EVERY_BLOCK = f"""<?xml version="1.0" encoding="UTF-8"?>
<SupplementLight {NS}>
<supplementLightMode>eventIntelligence</supplementLightMode>
<mixedLightBrightnessRegulatMode>auto</mixedLightBrightnessRegulatMode>
<whiteLightBrightness>100</whiteLightBrightness>
<irLightBrightness>100</irLightBrightness>
<colorVuWhiteLightModeCfg>
<whiteLightbrightLimit>100</whiteLightbrightLimit>
</colorVuWhiteLightModeCfg>
<IrLightModeCfg>
<irLightbrightLimit>100</irLightbrightLimit>
</IrLightModeCfg>
<EventIntelligenceModeCfg>
<brightnessRegulatMode>auto</brightnessRegulatMode>
<whiteLightBrightness>100</whiteLightBrightness>
<irLightBrightness>100</irLightBrightness>
<whiteLightTime>60</whiteLightTime>
<associatedVMDHuman>true</associatedVMDHuman>
<whiteLightbrightLimit>50</whiteLightbrightLimit>
<irLightbrightLimit>5</irLightbrightLimit>
</EventIntelligenceModeCfg>
</SupplementLight>
"""
"""The supplement light of a DS-2CD2347G3-LIS2UY/SL (V5.11.1) as its user read it: the block of every
light mode at once, each with its own limits, whatever the mode on (the same in its four modes)."""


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
    """A user read and wrote them on a camera: shown from the start, as the brightness of each light."""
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
            ("white_light_brightness_limit", "ir_light_brightness_limit"),
            id="documented",
        ),
        pytest.param(
            f"<ImageChannel {NS}><SupplementLight><EventIntelligenceModeCfg>{WHITE_LIMIT}{IR_LIMIT}"
            "</EventIntelligenceModeCfg></SupplementLight></ImageChannel>",
            ("smart_white_light_brightness_limit", "smart_ir_light_brightness_limit"),
            id="smart-alone",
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
                "smart_white_light_brightness_limit": SettingValue(
                    "EventIntelligenceModeCfg/whiteLightbrightLimit", "100"
                ),
                "smart_ir_light_brightness_limit": SettingValue(
                    "EventIntelligenceModeCfg/irLightbrightLimit", "100"
                ),
            },
            id="smart",
        ),
        pytest.param(
            "camera_noio",
            {"ir_light_brightness_limit": SettingValue("IrLightModeCfg/irLightbrightLimit", "100")},
            id="infrared",
        ),
        pytest.param("camera_g2", {}, id="off"),
    ],
)
async def test_the_limits_of_the_block_a_camera_holds(
    serve: Serve, session: aiohttp.ClientSession, profile: str, expected: dict[str, SettingValue]
) -> None:
    """A camera that holds only the block of the light mode on has only that mode's limits; off, none."""
    link = await _link(serve, session, FakeIsapiDevice(profile, documents={ROOT: WITHOUT_LIGHT}))
    assert await image.read_values(link, "1", set(LIMITS)) == expected


def test_each_mode_has_its_own_limits() -> None:
    """In a document that holds every mode's block, each limit is read from its own mode's block."""
    supplement_light = EVERY_BLOCK.split("?>", 1)[1]
    document = parse(f"<ImageChannel {NS}>{supplement_light}</ImageChannel>")
    assert image.parse_values(document, set(LIMITS)) == {
        "white_light_brightness_limit": SettingValue("colorVuWhiteLightModeCfg/whiteLightbrightLimit", "100"),
        "ir_light_brightness_limit": SettingValue("IrLightModeCfg/irLightbrightLimit", "100"),
        "smart_white_light_brightness_limit": SettingValue(
            "EventIntelligenceModeCfg/whiteLightbrightLimit", "50"
        ),
        "smart_ir_light_brightness_limit": SettingValue("EventIntelligenceModeCfg/irLightbrightLimit", "5"),
    }


def test_a_mode_block_wins_over_the_documented_spelling() -> None:
    """The white light's and the infrared's limits are read in their mode's block, then as documented."""
    blocks = (
        "<colorVuWhiteLightModeCfg><whiteLightbrightLimit>50</whiteLightbrightLimit></colorVuWhiteLightModeCfg>"
        "<IrLightModeCfg><irLightbrightLimit>50</irLightbrightLimit></IrLightModeCfg>"
        "<whiteLightbrightnessLimit>70</whiteLightbrightnessLimit>"
        "<irLightbrightnessLimit>70</irLightbrightnessLimit>"
    )
    document = parse(f"<ImageChannel {NS}><SupplementLight>{blocks}</SupplementLight></ImageChannel>")
    assert image.parse_values(document, set(LIMITS)) == {
        "white_light_brightness_limit": SettingValue("colorVuWhiteLightModeCfg/whiteLightbrightLimit", "50"),
        "ir_light_brightness_limit": SettingValue("IrLightModeCfg/irLightbrightLimit", "50"),
    }
    documented = parse(
        f"<ImageChannel {NS}><SupplementLight><whiteLightbrightnessLimit>70</whiteLightbrightnessLimit>"
        "<irLightbrightnessLimit>70</irLightbrightnessLimit></SupplementLight></ImageChannel>"
    )
    assert image.parse_values(documented, set(LIMITS)) == {
        "white_light_brightness_limit": SettingValue("whiteLightbrightnessLimit", "70"),
        "ir_light_brightness_limit": SettingValue("irLightbrightnessLimit", "70"),
    }


@pytest.mark.parametrize(
    ("profile", "key", "field"),
    [
        ("camera_g3", "smart_white_light_brightness_limit", "EventIntelligenceModeCfg/whiteLightbrightLimit"),
        ("camera_g3", "smart_ir_light_brightness_limit", "EventIntelligenceModeCfg/irLightbrightLimit"),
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


@pytest.mark.parametrize(
    ("key", "written", "kept"),
    [
        pytest.param(
            "white_light_brightness_limit",
            "<colorVuWhiteLightModeCfg>\n<whiteLightbrightLimit>40</whiteLightbrightLimit>",
            "<whiteLightbrightLimit>50</whiteLightbrightLimit>",
            id="white",
        ),
        pytest.param(
            "smart_white_light_brightness_limit",
            "<whiteLightbrightLimit>40</whiteLightbrightLimit>\n<irLightbrightLimit>5</irLightbrightLimit>",
            "<colorVuWhiteLightModeCfg>\n<whiteLightbrightLimit>100</whiteLightbrightLimit>",
            id="smart-white",
        ),
    ],
)
async def test_a_limit_is_written_in_its_mode_block_alone(
    serve: Serve, session: aiohttp.ClientSession, key: str, written: str, kept: str
) -> None:
    """Writing one mode's limit leaves the other modes' limits as they were."""
    device = FakeIsapiDevice(
        "camera_g3", documents={ROOT: WITHOUT_LIGHT, f"{ROOT}/supplementLight": EVERY_BLOCK}
    )
    link = await _link(serve, session, device)
    current = (await image.read_values(link, "1", {key}) or {})[key]
    setting = Setting(key, "1", SettingCapability(key, minimum=0, maximum=100))
    await Settings(link).write(setting, 40, current=current)
    [(method, path, body)] = device.writes
    assert (method, path) == ("PUT", f"{ROOT}/supplementLight")
    assert written in body
    assert kept in body


BRIGHTNESS = (
    "white_light_brightness",
    "ir_light_brightness",
    "smart_white_light_brightness",
    "smart_ir_light_brightness",
)
"""The brightness of each light while the control is manual: the white light's and the infrared's modes',
directly under SupplementLight, and the smart mode's two, in its block."""
EVERY_MODE_SET = f"""<?xml version="1.0" encoding="UTF-8"?>
<SupplementLight {NS}>
<supplementLightMode>eventIntelligence</supplementLightMode>
<mixedLightBrightnessRegulatMode>manual</mixedLightBrightnessRegulatMode>
<whiteLightBrightness>100</whiteLightBrightness>
<irLightBrightness>100</irLightBrightness>
<colorVuWhiteLightModeCfg>
<whiteLightbrightLimit>60</whiteLightbrightLimit>
</colorVuWhiteLightModeCfg>
<IrLightModeCfg>
<irLightbrightLimit>15</irLightbrightLimit>
</IrLightModeCfg>
<EventIntelligenceModeCfg>
<brightnessRegulatMode>manual</brightnessRegulatMode>
<whiteLightBrightness>70</whiteLightBrightness>
<irLightBrightness>25</irLightBrightness>
<whiteLightTime>60</whiteLightTime>
<associatedVMDHuman>true</associatedVMDHuman>
<whiteLightbrightLimit>50</whiteLightbrightLimit>
<irLightbrightLimit>5</irLightbrightLimit>
</EventIntelligenceModeCfg>
</SupplementLight>
"""
"""The same camera's supplement light once its user gave each mode values of its own in the camera's web
page (aiohikvision #1): smart auto 5 and 50, white auto 60, infrared auto 15, smart manual 25 and 70,
white and infrared manual 100. The control, changed in any mode, changed in both its elements."""
CONTROL = "light_brightness_control"
SMART_CONTROL = "EventIntelligenceModeCfg/brightnessRegulatMode"
MIXED_CONTROL = "mixedLightBrightnessRegulatMode"


def _light_device(document: str = EVERY_MODE_SET) -> FakeIsapiDevice:
    return FakeIsapiDevice("camera_g3", documents={ROOT: WITHOUT_LIGHT, f"{ROOT}/supplementLight": document})


def test_the_brightness_of_the_lights_are_shown_and_tried() -> None:
    """Shown from the start, as the limits are."""
    for key in BRIGHTNESS:
        assert image.BY_KEY[key].tried
        assert image.BY_KEY[key].enabled_default


def test_each_mode_has_its_own_brightness() -> None:
    """The white light's and the infrared's modes read theirs at the top, the smart mode in its block."""
    supplement_light = EVERY_MODE_SET.split("?>", 1)[1]
    document = parse(f"<ImageChannel {NS}>{supplement_light}</ImageChannel>")
    assert image.parse_values(document, {*BRIGHTNESS, *LIMITS, CONTROL}) == {
        CONTROL: SettingValue(SMART_CONTROL, "manual"),
        "white_light_brightness": SettingValue("whiteLightBrightness", "100"),
        "ir_light_brightness": SettingValue("irLightBrightness", "100"),
        "smart_white_light_brightness": SettingValue("EventIntelligenceModeCfg/whiteLightBrightness", "70"),
        "smart_ir_light_brightness": SettingValue("EventIntelligenceModeCfg/irLightBrightness", "25"),
        "white_light_brightness_limit": SettingValue("colorVuWhiteLightModeCfg/whiteLightbrightLimit", "60"),
        "ir_light_brightness_limit": SettingValue("IrLightModeCfg/irLightbrightLimit", "15"),
        "smart_white_light_brightness_limit": SettingValue(
            "EventIntelligenceModeCfg/whiteLightbrightLimit", "50"
        ),
        "smart_ir_light_brightness_limit": SettingValue("EventIntelligenceModeCfg/irLightbrightLimit", "5"),
    }


@pytest.mark.parametrize(
    ("key", "written", "kept"),
    [
        pytest.param(
            "white_light_brightness",
            "<whiteLightBrightness>40</whiteLightBrightness>\n<irLightBrightness>100</irLightBrightness>",
            "<whiteLightBrightness>70</whiteLightBrightness>",
            id="white",
        ),
        pytest.param(
            "smart_ir_light_brightness",
            "<whiteLightBrightness>70</whiteLightBrightness>\n<irLightBrightness>40</irLightBrightness>",
            "<whiteLightBrightness>100</whiteLightBrightness>\n<irLightBrightness>100</irLightBrightness>",
            id="smart-infrared",
        ),
    ],
)
async def test_a_brightness_is_written_for_its_mode_alone(
    serve: Serve, session: aiohttp.ClientSession, key: str, written: str, kept: str
) -> None:
    """Writing one mode's brightness leaves the other modes' as they were."""
    device = _light_device()
    link = await _link(serve, session, device)
    current = (await image.read_values(link, "1", {key}) or {})[key]
    setting = Setting(key, "1", SettingCapability(key, minimum=0, maximum=100))
    assert await Settings(link).write(setting, 40, current=current) == ()
    [(method, path, body)] = device.writes
    assert (method, path) == ("PUT", f"{ROOT}/supplementLight")
    assert written in body
    assert kept in body


@pytest.mark.parametrize(
    "document",
    [
        pytest.param(EVERY_MODE_SET, id="both-manual"),
        pytest.param(
            EVERY_MODE_SET.replace(
                f"<{MIXED_CONTROL}>manual</{MIXED_CONTROL}>", f"<{MIXED_CONTROL}>auto</{MIXED_CONTROL}>"
            ),
            id="twin-left-behind",
        ),
    ],
)
async def test_the_control_is_written_in_both_its_elements(
    serve: Serve, session: aiohttp.ClientSession, document: str
) -> None:
    """As the camera's web page does: both elements read the value after one write, and no other key changed."""
    device = _light_device(document)
    link = await _link(serve, session, device)
    current = (await image.read_values(link, "1", {CONTROL}) or {})[CONTROL]
    assert current.field == SMART_CONTROL
    setting = Setting(CONTROL, "1", SettingCapability(CONTROL, options=("auto", "manual")))
    assert await Settings(link).write(setting, "auto", current=current) == ()
    [(_, _, body)] = device.writes
    assert f"<{MIXED_CONTROL}>auto</{MIXED_CONTROL}>" in body
    assert "<brightnessRegulatMode>auto</brightnessRegulatMode>" in body


async def test_the_twin_written_is_told(serve: Serve, session: aiohttp.ClientSession) -> None:
    """A change of a channel's picture names the twin among the other elements it wrote."""
    link = await _link(serve, session, _light_device())
    changed = await image.change(link, (ROOT,), f"SupplementLight/{MIXED_CONTROL}", "auto")
    assert changed == {f"SupplementLight/{SMART_CONTROL}": "auto"}


async def test_a_twin_the_document_lacks_is_not_added(serve: Serve, session: aiohttp.ClientSession) -> None:
    """A camera that holds the control once has it written there alone."""
    document = EVERY_MODE_SET.replace(f"<{MIXED_CONTROL}>manual</{MIXED_CONTROL}>\n", "")
    device = _light_device(document)
    link = await _link(serve, session, device)
    assert await image.change(link, (ROOT,), f"SupplementLight/{SMART_CONTROL}", "auto") == {}
    [(_, _, body)] = device.writes
    assert MIXED_CONTROL not in body


def test_an_element_of_no_twin_has_none() -> None:
    assert image.twins_of("Color/brightnessLevel") == ()
    assert image.twins_of(f"supplementlight/{MIXED_CONTROL.lower()}") == (f"SupplementLight/{SMART_CONTROL}",)
