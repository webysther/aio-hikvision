"""The finer settings of a picture: sections described apart, scenes, e-PTZ, thermal range.

The answers are made up from the elements the devices document, none is a capture: the types
are as loose as devices write them, and some elements are missing on purpose.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

import aiohttp
import pytest
from aiohttp import web

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.models.settings import SettingCapability, SettingValue
from aiohikvision.models.temperature_range import TemperatureRange
from aiohikvision.parsers.media import parse_temperature_range
from aiohikvision.services import settings as every_setting
from aiohikvision.services.settings import eptz, image, scenes, temperature_range
from aiohikvision.services.write import VerifyMismatch
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

    type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]

ROOT = "/ISAPI/Image/channels/1"

CAPABILITIES = """
<ImageChannel version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">
<id>1</id>
<WDR><mode opt="close,open"/><WDRContrastLevel min="0" max="100"/></WDR>
<Exposure><ExposureType opt="auto,pIris,pIris-General"/>
<pIris><pIrisType opt="AUTO,MANUAL"/><IrisLevel min="1" max="100"/></pIris>
<faceExposure><enabled opt="true,false"/><sensitivity min="0" max="100"/></faceExposure></Exposure>
<NoiseReduce><mode opt="close,general,advanced"/>
<AdvancedMode><FrameNoiseReduceLevel min="0" max="100"/><InterFrameNoiseReduceLevel min="0" max="100"/>
</AdvancedMode></NoiseReduce>
<NoiseReduce2D><noiseReduce2DEnable/><noiseReduce2DLevel min="0" max="100"/></NoiseReduce2D>
<DSS><enabled opt="true,false"/><DSSLevel opt="*2,*4,auto"/><slowShutterLevel min="1" max="6"/></DSS>
<Scene><mode opt="outdoor,indoor"/></Scene>
<corridor><enabled opt="true,false"/><mirror opt="on,off"/></corridor>
<Palettes><mode opt="WhiteHot,BlackHot,Rainbow"/></Palettes>
<FocusConfiguration/>
<isSupportHdr>true</isSupportHdr>
<isSupportLse>True</isSupportLse>
<isSupportMce>false</isSupportMce>
<isSupportScve>true</isSupportScve>
<isSupportBrightEnhance>true</isSupportBrightEnhance>
<isSupportJPEGParam>true</isSupportJPEGParam>
</ImageChannel>
"""
VALUES = """
<ImageChannel version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">
<id>1</id>
<WDR><mode>close</mode></WDR>
<Exposure><ExposureType>pIris-General</ExposureType><PIrisGeneral><irisLevel>50</irisLevel></PIrisGeneral>
</Exposure>
<corridor><enabled>false</enabled></corridor>
<Palettes><mode>WhiteHot</mode></Palettes>
<LSE><lseLevel>50</lseLevel></LSE>
<Hdr/>
</ImageChannel>
"""
HDR = (
    "<Hdr><hdrMode>close</hdrMode><HdrSwitch><hdrSwitchMode>open</hdrSwitchMode></HdrSwitch>"
    "<hdrLevel>level1</hdrLevel></Hdr>"
)
APART = {
    f"{ROOT}/hdr/capabilities": (
        '<Hdr><hdrMode opt="close, realHdr, digitalHdr"/>'
        '<HdrSwitch><hdrSwitchMode opt="open,timeCtrl,lightCtrl"/></HdrSwitch>'
        '<hdrLevel opt="level1,level2"/></Hdr>'
    ),
    f"{ROOT}/lse/capabilities": '<LSE><lseLevel min="0" max="100"/></LSE>',
    f"{ROOT}/svce/capabilities": '<Svce><enabled/><svceLevel min="0" max="100"/></Svce>',
    # This one has no capabilities of its own: the resource carries its ranges.
    f"{ROOT}/brightEnhance": (
        '<BrightEnhance><brightEnhanceEnabled opt="true,false">true</brightEnhanceEnabled>'
        '<brightEnhanceLevel min="0" max="100">40</brightEnhanceLevel></BrightEnhance>'
    ),
    f"{ROOT}/focusConfiguration/capabilities": (
        '<FocusConfiguration><focusStyle opt="AUTO,MANUAL,SEMIAUTOMATIC"/>'
        '<focusLimited opt="50,100,300"/><focusPosition/></FocusConfiguration>'
    ),
}


@pytest.fixture
async def session() -> AsyncIterator[aiohttp.ClientSession]:
    async with aiohttp.ClientSession() as client:
        yield client


async def _link(serve: Serve, session: aiohttp.ClientSession, device: FakeIsapiDevice) -> IsapiLink:
    server = await serve(device)
    return IsapiLink(session, Endpoint("127.0.0.1", server.port), device.username, device.password)


def _camera(**documents: str) -> FakeIsapiDevice:
    return FakeIsapiDevice("camera_g3", documents={f"{ROOT}{path}": text for path, text in documents.items()})


def _asked(device: FakeIsapiDevice) -> list[str]:
    """The paths of the picture asked for, in order, each once (a request is repeated to log in)."""
    return list(dict.fromkeys(path for _, path in device.requests if path.startswith(ROOT)))


def test_no_key_names_two_settings() -> None:
    own = [*scenes.SETTINGS, *eptz.SETTINGS]
    assert len(image.BY_KEY) == len(image.SETTINGS)
    assert not {setting.key for setting in own} & set(image.BY_KEY)
    others = {key for key, setting in every_setting.BY_KEY.items() if setting.source != "image"}
    assert not others & set(image.BY_KEY)
    assert {setting.section for setting in image.SETTINGS} >= set(image.SECTION_CAPABILITIES)


async def test_sections_named_only_by_the_capabilities_are_asked_for(
    serve: Serve, session: aiohttp.ClientSession
) -> None:
    device = _camera()
    device.documents = {f"{ROOT}/capabilities": CAPABILITIES, ROOT: VALUES, **APART}
    link = await _link(serve, session, device)
    offered = await image.read_capabilities(link, "1")
    assert set(offered) == {
        "wdr",
        "wdr_contrast_level",
        "exposure_mode",
        "iris_control",
        "iris_level",
        "face_exposure",
        "face_exposure_sensitivity",
        "noise_reduction",
        "noise_reduction_spatial_level",
        "noise_reduction_temporal_level",
        "noise_reduction_2d_level",  # its switch lists no options among others': not known to be one
        "slow_shutter",
        "slow_shutter_factor",
        "slow_shutter_level",
        "scene",
        "corridor_mode",
        "corridor_mirror",
        "palette",
        "hdr",
        "hdr_level",
        "hdr_trigger",
        "contrast_enhancement_level",
        "local_contrast",
        "local_contrast_level",
        "bright_enhancement",
        "bright_enhancement_level",
        "focus_mode",
        "focus_minimum_distance",
    }
    assert offered["hdr"].options == ("close", "realHdr", "digitalHdr")
    assert offered["bright_enhancement_level"] == SettingCapability(
        "bright_enhancement_level", minimum=0, maximum=100
    )
    # Only what is named: not mce, whose flag is off; the size of pictures is not served.
    assert _asked(device) == [
        f"{ROOT}/capabilities",
        f"{ROOT}/brightEnhance",
        f"{ROOT}/focusConfiguration/capabilities",
        f"{ROOT}/hdr/capabilities",
        f"{ROOT}/JPEGParam/capabilities",
        f"{ROOT}/lse/capabilities",
        f"{ROOT}/svce/capabilities",
    ]


async def test_values_left_out_of_the_image_are_read_from_their_section(
    serve: Serve, session: aiohttp.ClientSession
) -> None:
    device = _camera()
    device.documents = {ROOT: VALUES, f"{ROOT}/hdr": HDR, **APART}
    link = await _link(serve, session, device)
    keys = {
        "iris_level",
        "hdr",
        "hdr_trigger",
        "contrast_enhancement_level",
        "slow_shutter",
        "local_contrast",
    }
    assert await image.read_values(link, "1", keys) == {
        # The exposure mode has a level of its own, under another element.
        "iris_level": SettingValue("PIrisGeneral/irisLevel", "50"),
        "contrast_enhancement_level": SettingValue("lseLevel", "50"),
        "hdr": SettingValue("hdrMode", "close"),
        "hdr_trigger": SettingValue("HdrSwitch/hdrSwitchMode", "open"),
    }
    assert _asked(device) == [ROOT, f"{ROOT}/svce", f"{ROOT}/hdr"]
    # Every setting: the image document alone.
    device.requests.clear()
    every = await image.read_values(link, "1")
    assert every is not None
    assert "palette" in every
    assert "hdr" not in every
    assert _asked(device) == [ROOT]


async def test_a_section_is_written_to_its_own_resource(serve: Serve, session: aiohttp.ClientSession) -> None:
    device = _camera()
    device.documents = {ROOT: VALUES, f"{ROOT}/hdr": HDR}
    link = await _link(serve, session, device)
    assert await image.write(link, "1", "hdr", "hdrMode", "realHdr") == ()
    assert await image.write(link, "1", "palette", "mode", "Rainbow") == ()
    assert [path for _, path, _ in device.writes] == [f"{ROOT}/hdr", ROOT]  # no resource for the palette
    assert "<hdrMode>realHdr</hdrMode>" in device.writes[0][2]
    assert "<hdrLevel>level1</hdrLevel>" in device.writes[0][2]
    with pytest.raises(Unsupported):  # its mode is not the active one
        await image.write(link, "1", "wdr_contrast_level", "WDRContrastLevel", "10")


async def test_where_a_camera_is_mounted(serve: Serve, session: aiohttp.ClientSession) -> None:
    device = _camera(
        **{
            "/mountingScenario/capabilities": '<MountingScenario><mode opt="indoor,outdoor,road2"/></MountingScenario>',
            "/mountingScenario": "<MountingScenario><mode>indoor</mode></MountingScenario>",
            "/targetEnhancement/capabilities": (
                '<TargetEnhancementCap><enabled opt="true,false"/></TargetEnhancementCap>'
            ),
            "/targetEnhancement": "<TargetEnhancement><enabled>false</enabled></TargetEnhancement>",
        }
    )
    link = await _link(serve, session, device)
    assert await scenes.read_capabilities(link, "1") == {
        "mounting_scenario": SettingCapability("mounting_scenario", options=("indoor", "outdoor", "road2")),
        "target_enhancement": SettingCapability("target_enhancement"),
    }
    assert await scenes.read_values(link, "1", {"target_enhancement"}) == {
        "target_enhancement": SettingValue("enabled", "false")
    }
    await scenes.write(link, "1", "mounting_scenario", "mode", "road2")
    assert await scenes.read_values(link, "1") == {
        "mounting_scenario": SettingValue("mode", "road2"),
        "target_enhancement": SettingValue("enabled", "false"),
    }


async def test_a_camera_without_scenes(serve: Serve, session: aiohttp.ClientSession) -> None:
    device = _camera(
        **{"/mountingScenario/capabilities": '<MountingScenario><mode opt="indoor"/></MountingScenario>'}
    )
    link = await _link(serve, session, device)
    assert await scenes.read_capabilities(link, "1") == {}  # one scenario is no choice
    assert await scenes.read_values(link, "1") is None


EPTZ = {
    "EPTZMode": {
        "mode": "autoTrack",
        "AutoTrack": {"sensitivity": 50, "detectionTarget": ["human"], "ReginonList": [{"id": 1}]},
    }
}


async def test_what_moves_the_electronic_ptz(serve: Serve, session: aiohttp.ClientSession) -> None:
    capabilities = {
        "EPTZModeCap": {
            "mode": {"@opt": ["cruise", "autoTrack"]},
            "AutoTrackCap": {"sensitivity": {"@min": "0", "@max": 100}},
        }
    }
    device = _camera(
        **{
            "/EPTZ/mode/capabilities?format=json": json.dumps(capabilities),
            "/EPTZ/mode?format=json": json.dumps(EPTZ),
        }
    )
    link = await _link(serve, session, device)
    assert await eptz.read_capabilities(link, "1") == {
        "eptz_mode": SettingCapability("eptz_mode", options=("cruise", "autoTrack")),
        "eptz_tracking_sensitivity": SettingCapability("eptz_tracking_sensitivity", minimum=0, maximum=100),
    }
    assert await eptz.read_values(link, "1") == {
        "eptz_mode": SettingValue("mode", "autoTrack"),
        "eptz_tracking_sensitivity": SettingValue("AutoTrack/sensitivity", "50"),
    }
    await eptz.write(link, "1", "eptz_tracking_sensitivity", "AutoTrack/sensitivity", "80")
    sent = json.loads(device.writes[-1][2])["EPTZMode"]
    assert sent["AutoTrack"] == {"sensitivity": 80, "detectionTarget": ["human"], "ReginonList": [{"id": 1}]}
    await eptz.write(link, "1", "eptz_mode", "mode", "cruise")
    assert await eptz.read_values(link, "1", {"eptz_mode"}) == {"eptz_mode": SettingValue("mode", "cruise")}


async def test_a_camera_without_electronic_ptz(serve: Serve, session: aiohttp.ClientSession) -> None:
    link = await _link(serve, session, _camera())
    assert await eptz.read_capabilities(link, "1") == {}
    assert await eptz.read_values(link, "1") is None


def test_electronic_ptz_answers_with_something_missing() -> None:
    assert eptz.parse_capabilities({"EPTZModeCap": {"mode": {"@opt": ["cruise"]}}}) == {}
    assert eptz.parse_capabilities({"EPTZModeCap": {"AutoTrackCap": {"sensitivity": {"@min": 0}}}}) == {}
    assert eptz.parse_capabilities(["EPTZModeCap"]) == {}
    assert eptz.parse_values({"EPTZMode": {"mode": "", "AutoTrack": None}}) == {}


THERMAL = "<TempRange><mode>automatic</mode></TempRange>"


async def test_the_temperatures_of_a_thermal_picture(serve: Serve, session: aiohttp.ClientSession) -> None:
    device = _camera(**{"/tempRange": THERMAL})
    link = await _link(serve, session, device)
    assert await temperature_range.read(link, "1") == TemperatureRange(automatic=True)
    await temperature_range.write(link, "1", -5, 36.64)
    assert device.writes[-1][2].endswith(
        "<TempRange><mode>manual</mode><temperatureUpperLimit>36.6</temperatureUpperLimit>"
        "<temperatureLowerLimit>-5.0</temperatureLowerLimit></TempRange>"
    )
    await temperature_range.write(link, "1", 10, 20)  # limits already there
    assert await temperature_range.read(link, "1") == TemperatureRange(automatic=False, lower=10, upper=20)
    with pytest.raises(ValueError, match="not below"):
        await temperature_range.write(link, "1", 20, 20)
    with pytest.raises(ValueError, match="not below"):  # one and the same to a decimal
        await temperature_range.write(link, "1", 20.01, 20.02)
    assert len(device.writes) == 2


async def test_a_range_the_camera_does_not_keep_or_have(serve: Serve, session: aiohttp.ClientSession) -> None:
    device = _camera(**{"/tempRange": "<TempRange/>"})
    link = await _link(serve, session, device)
    with pytest.raises(Unsupported, match="no mode"):
        await temperature_range.write(link, "1", 0, 30)
    device.responders[f"{ROOT}/tempRange"] = lambda _method, _body: web.Response(
        text=THERMAL, content_type="application/xml"
    )
    with pytest.raises(VerifyMismatch):
        await temperature_range.write(link, "1", 0, 30)
    other = await _link(serve, session, _camera())
    assert await temperature_range.read(other, "1") is None
    with pytest.raises(Unsupported):
        await temperature_range.write(other, "1", 0, 30)


def test_a_range_written_loosely() -> None:
    document = parse(
        "<TempRange><mode>other</mode><temperatureUpperLimit>hot</temperatureUpperLimit>"
        "<temperatureLowerLimit> -20 </temperatureLowerLimit></TempRange>"
    )
    assert parse_temperature_range(document) == TemperatureRange(automatic=None, lower=-20)
    assert parse_temperature_range(None) is None
