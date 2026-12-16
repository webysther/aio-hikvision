"""The inputs, load and settings of a door station, against the answers of a DS-KD8003."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING

import aiohttp
import pytest

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.models.settings import SettingCapability, SettingKind, SettingValue
from aiohikvision.services import health
from aiohikvision.services import settings as adjust
from aiohikvision.services.intercom import DoorStationHealth, DoorStationInfo, Intercom
from aiohikvision.services.intercom.inputs import Input, InputUse, input_use, parse_inputs
from aiohikvision.services.settings import (
    Setting,
    access,
    audio,
    backlight,
    buttons,
    calls,
    doors,
    motion,
    overlays,
    priority,
    streams,
)
from aiohikvision.services.streaming import Streaming
from aiohikvision.services.system import System
from aiohikvision.services.write import VerifyMismatch
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

IMAGE_CHANNEL = """<ImageChannel><id>1</id><IrcutFilter><IrcutFilterType>auto</IrcutFilterType>
<nightToDayFilterLevel>4</nightToDayFilterLevel></IrcutFilter>
<powerLineFrequency><powerLineFrequencyMode>60hz</powerLineFrequencyMode></powerLineFrequency>
<Color><brightnessLevel>50</brightnessLevel></Color></ImageChannel>"""


class Station(Intercom):
    """The intercom of a door station on its own link, as level 3 has it (who it is read here)."""

    async def read_info(self) -> DoorStationInfo:
        return await self.read(await System(self.link).identity())

    async def check(self) -> None:
        await System(self.link).identity()


def _station(session: aiohttp.ClientSession, host: str, username: str, password: str, port: int) -> Station:
    return Station(IsapiLink(session, Endpoint(host, port), username, password))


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
    door = _station(session, "127.0.0.1", device.username, device.password, server.port)
    await door.read_info()
    return door


async def test_the_inputs_and_what_they_read(serve, session) -> None:
    door = await opened(serve, session, FakeIsapiDevice("door_station"))
    assert door.info is not None
    assert door.info.inputs == (
        Input(1, "AI1", InputUse.DOOR_CONTACT, (InputUse.DOOR_CONTACT,)),
        Input(2, "AI2", InputUse.DISABLED, (InputUse.DISABLED, InputUse.DOOR_CONTACT)),
        Input(3, "AI3", InputUse.EXIT_BUTTON, (InputUse.EXIT_BUTTON,)),
        Input(4, "AI4", InputUse.DISABLED, (InputUse.DISABLED, InputUse.EXIT_BUTTON)),
    )
    # Its web page can change them: they are read again, and kept
    device = FakeIsapiDevice("door_station")
    door = await opened(serve, session, device)
    device.overrides["/ISAPI/System/IO/inputs"] = (
        200,
        "<IOInputPortList><IOInputPort><id>2</id><IOUseType>doorStatus</IOUseType></IOInputPort>"
        "<IOInputPort><IOUseType>openDoor</IOUseType></IOInputPort></IOInputPortList>",
    )
    assert [item.use for item in await door.read_inputs()] == [InputUse.DOOR_CONTACT]
    assert door.info is not None
    assert door.info.inputs[0].number == 2


def test_inputs_a_device_does_not_list() -> None:
    assert parse_inputs(None) == ()
    assert input_use("something") is InputUse.OTHER
    assert input_use(None) is InputUse.OTHER
    listed = parse(
        "<IOInputPortList><IOInputPort><id>1</id><IOUseType>disable</IOUseType></IOInputPort></IOInputPortList>"
    )
    capabilities = parse(
        "<IOInputPortList><IOInputPort><IOUseType opt='doorStatus'/></IOInputPort>"
        "<IOInputPort><id>1</id><IOUseType/></IOInputPort></IOInputPortList>"
    )
    assert parse_inputs(listed, capabilities) == (Input(1, None, InputUse.DISABLED),)


async def test_inputs_of_a_device_without_them(serve, session) -> None:
    device = FakeIsapiDevice("door_station")
    device.overrides["/ISAPI/System/IO/inputs"] = (404, "")
    door = await opened(serve, session, device)
    assert door.info is not None
    assert door.info.inputs == ()
    assert await door.read_inputs() == ()


async def test_how_loaded_it_is(serve, session) -> None:
    door = await opened(serve, session, FakeIsapiDevice("door_station"))
    # The DS-KD8003 of the capture: five clients streaming, the CPU at 88%
    assert await door.read_health() == DoorStationHealth(cpu_percent=88, video_sessions=5)


async def test_load_without_the_cpu_leaves_the_access_log_alone(serve, session) -> None:
    device = FakeIsapiDevice("door_station")
    door = await opened(serve, session, device)
    device.requests.clear()
    # Each read of /ISAPI/System/status is an entry in a DS-KD8003's access log
    assert await door.read_health(cpu=False) == DoorStationHealth(cpu_percent=None, video_sessions=5)
    assert ("GET", "/ISAPI/System/status") not in device.requests


async def test_load_a_device_does_not_say(serve, session) -> None:
    device = FakeIsapiDevice("door_station")
    door = await opened(serve, session, device)
    device.overrides["/ISAPI/System/status"] = (404, "")
    device.overrides["/ISAPI/Streaming/status"] = (404, "")
    assert await door.read_health() == DoorStationHealth()
    assert await door.read_video_clients() is None
    assert health.parse_session_count(parse("<StreamingStatus/>")) is None
    negative = parse("<StreamingStatus><totalStreamingSessions>-1</totalStreamingSessions></StreamingStatus>")
    assert health.parse_session_count(negative) is None


CALL_PRIORITY = "/ISAPI/VideoIntercom/callPriority?format=json"
FIXTURES = Path(__file__).parent.parent / "fakes" / "fixtures" / "door_station"


def _priorities(*priorities: tuple[list[str], int]) -> str:
    return json.dumps(
        {
            "CallPriority": {
                "Priorities": [
                    {"targets": {"unitType": units}, "priority": number, "timeout": timeout}
                    for number, (units, timeout) in enumerate(priorities)
                ]
            }
        }
    )


async def test_how_long_it_rings_its_voip_line(serve, session) -> None:
    # The door station of the fixtures calls its VoIP line first, for 60 s of 30 to 120
    device = FakeIsapiDevice("door_station")
    door = await opened(serve, session, device)
    settings = {setting.ref: setting for setting in await door.read_settings()}
    ring = settings[("voip_ring_time", "1")]
    assert ring.capability == SettingCapability("voip_ring_time", minimum=30, maximum=120)
    assert ring.spec.seconds
    assert ring.spec.enabled_default
    values = await door.read_setting_values((ring,))
    assert values[ring.ref] == SettingValue("timeout", "60")
    await door.write_setting(ring, 90)
    method, path, body = device.writes[-1]
    assert (method, path) == ("PUT", CALL_PRIORITY)
    # Only the timeout of the VoIP line's priority changes, sent as a number
    sent = json.loads(body)["CallPriority"]["Priorities"]
    assert [(p["priority"], p["timeout"], p["targets"]["unitType"]) for p in sent] == [
        (0, 90, ["VoIP"]),
        (1, 60, []),
        (2, 60, []),
    ]
    with pytest.raises(ValueError, match="30 to 120"):
        await door.write_setting(ring, 20)
    assert len(device.writes) == 1


async def test_the_voip_line_rings_at_its_own_priority(serve, session) -> None:
    # Called second, after an indoor station: the timeout of its own priority
    device = FakeIsapiDevice("door_station")
    device.overrides[CALL_PRIORITY] = (200, _priorities((["indoor"], 30), (["VoIP"], 45)))
    door = await opened(serve, session, device)
    ring = next(s for s in await door.read_settings() if s.key == "voip_ring_time")
    assert (await door.read_setting_values((ring,)))[ring.ref].value == "45"
    assert priority.parse_values(json.loads(_priorities((["VoIP"], 45))), {"talk_time"}) == {}


async def test_a_ring_time_it_does_not_keep(serve, session) -> None:
    device = FakeIsapiDevice("door_station")
    door = await opened(serve, session, device)
    ring = next(s for s in await door.read_settings() if s.key == "voip_ring_time")
    # It answers the write, and keeps its old timeout
    device.overrides[CALL_PRIORITY] = (200, _priorities((["VoIP"], 60)))
    with pytest.raises(VerifyMismatch, match="timeout"):
        await door.write_setting(ring, 90)
    # No priority calls the VoIP line any more
    device.overrides[CALL_PRIORITY] = (200, _priorities((["indoor"], 60)))
    with pytest.raises(Unsupported):
        await door.write_setting(ring, 90)


async def test_no_ring_time_without_a_voip_line_or_its_range(serve, session) -> None:
    caps = json.loads(
        (FIXTURES / "ISAPI_VideoIntercom_callPriority_capabilities_format_json.json").read_text()
    )
    voip = json.loads(_priorities((["VoIP"], 60)))
    assert priority.parse_capabilities(voip, caps)
    # No priority calls the VoIP line, or it has no timeout
    assert priority.parse_capabilities(json.loads(_priorities((["indoor"], 60))), caps) == {}
    no_timeout = {"CallPriority": {"Priorities": [{"targets": {"unitType": ["VoIP"]}}]}}
    assert priority.parse_capabilities(no_timeout, caps) == {}
    assert priority.parse_values(no_timeout) == {}
    assert priority.voip_priority(None) is None
    assert priority.voip_priority({"CallPriority": {"Priorities": ["VoIP"]}}) is None
    # No capabilities, a timeout without its range, or a range that is no range
    assert priority.parse_capabilities(voip, None) == {}
    assert priority.parse_capabilities(voip, {"CallPriority": {"Priorities": {"timeout": 60}}}) == {}
    no_number = {"CallPriority": {"Priorities": {"timeout": {"@min": "a", "@max": 120}}}}
    assert priority.parse_capabilities(voip, no_number) == {}
    no_range = {"CallPriority": {"Priorities": {"timeout": {"@min": 60, "@max": 60}}}}
    assert priority.parse_capabilities(voip, no_range) == {}
    # A door station without call priorities offers and answers nothing
    device = FakeIsapiDevice("door_station", overrides={CALL_PRIORITY: (404, "")})
    door = await opened(serve, session, device)
    assert "voip_ring_time" not in {setting.key for setting in await door.read_settings()}
    assert await priority.read_values(door.link, "1") is None


MOTION = "/ISAPI/System/Video/inputs/channels/1/motionDetection"


@pytest.mark.parametrize(("written", "step"), [('step="20"', 20), ("", 1), ('step="0"', 1), ('step="x"', 1)])
def test_the_step_of_a_level(written: str, step: int) -> None:
    """Many cameras take a sensitivity of 0, 20, 40… only: their capabilities say so."""
    document = parse(
        "<MotionDetection><MotionDetectionLayout>"
        f'<sensitivityLevel min="0" max="100" {written}>60</sensitivityLevel>'
        "</MotionDetectionLayout></MotionDetection>"
    )
    assert motion.parse_capabilities(document) == {
        "motion_sensitivity": SettingCapability("motion_sensitivity", minimum=0, maximum=100, step=step)
    }


async def test_its_motion_detection(serve, session) -> None:
    # A DS-KD8003 (V3.7.3): on, sensitivity 2 of 1 to 6
    device = FakeIsapiDevice("door_station")
    door = await opened(serve, session, device)
    settings = {setting.ref: setting for setting in await door.read_settings()}
    detection, level = settings[("motion_detection", "1")], settings[("motion_sensitivity", "1")]
    assert detection.capability == SettingCapability("motion_detection")
    assert level.capability == SettingCapability("motion_sensitivity", minimum=1, maximum=6)
    values = await door.read_setting_values((detection, level))
    assert values[detection.ref] == SettingValue("enabled", "true")
    assert values[level.ref] == SettingValue("MotionDetectionLayout/sensitivityLevel", "2")
    assert detection.read(values[detection.ref]) is True
    # A new sensitivity changes only that level
    await door.write_setting(level, 4)
    method, path, body = device.writes[-1]
    assert (method, path) == ("PUT", MOTION)
    assert "<sensitivityLevel>4</sensitivityLevel>" in body
    assert "<enabled>true</enabled>" in body
    # Switching it off keeps its grid
    await door.write_setting(detection, False)
    body = device.writes[-1][2]
    assert "<enabled>false</enabled>" in body
    assert "<regionType>grid</regionType>" in body
    assert (await door.read_setting_values((detection,)))[detection.ref].value == "false"
    with pytest.raises(ValueError, match="1 to 6"):
        await door.write_setting(level, 7)


async def test_motion_its_capabilities_do_not_offer(serve, session) -> None:
    # Only one choice, no range, or a range that is no range
    caps = parse(
        "<MotionDetection><enabled opt='true'>true</enabled><MotionDetectionLayout>"
        "<sensitivityLevel>2</sensitivityLevel></MotionDetectionLayout></MotionDetection>"
    )
    assert motion.parse_capabilities(caps) == {}
    flat = parse(
        "<MotionDetection><MotionDetectionLayout><sensitivityLevel min='3' max='3'>3</sensitivityLevel>"
        "</MotionDetectionLayout></MotionDetection>"
    )
    assert motion.parse_capabilities(flat) == {}
    assert motion.parse_capabilities(parse("<MotionDetection/>")) == {}
    assert motion.parse_values(None) == {}
    assert (
        motion.parse_values(parse("<MotionDetection><enabled>true</enabled></MotionDetection>"), {"x"}) == {}
    )
    # A camera without motion detection offers and answers nothing
    gone = {MOTION: (404, ""), f"{MOTION}/capabilities": (404, "")}
    door = await opened(serve, session, FakeIsapiDevice("door_station", overrides=gone))
    assert not {s.key for s in await door.read_settings()} & {"motion_detection", "motion_sensitivity"}
    assert await motion.read_values(door.link, "1") is None


BACKLIGHT = "/ISAPI/VideoIntercom/SubModuleBacklight?format=json"
BACKLIGHT_CAPS = "/ISAPI/VideoIntercom/SubModuleBacklight/capabilities?format=json"


async def test_when_its_buttons_light_up(serve, session) -> None:
    # A DS-KD8003 (V3.7.3): automatic, of on, off, automatic and custom (18:00 to 06:00)
    device = FakeIsapiDevice("door_station")
    door = await opened(serve, session, device)
    settings = {setting.ref: setting for setting in await door.read_settings()}
    mode = settings[("button_backlight", "1")]
    assert mode.capability.options == ("on", "off", "auto", "custom")
    assert (await door.read_setting_values((mode,)))[mode.ref] == SettingValue("backlightMode", "auto")
    # A new mode keeps the custom hours
    await door.write_setting(mode, "off")
    method, path, body = device.writes[-1]
    assert (method, path) == ("PUT", BACKLIGHT)
    assert json.loads(body) == {
        "backlightMode": "off",
        "customBacklightTime": {"beginTime": "18:00:00", "endTime": "06:00:00"},
        "hostSyncEnabled": True,
    }
    assert (await door.read_setting_values((mode,)))[mode.ref].value == "off"
    with pytest.raises(ValueError, match="dim"):
        await door.write_setting(mode, "dim")


async def test_a_backlight_it_does_not_keep(serve, session) -> None:
    kept = json.dumps({"backlightMode": "auto"})
    device = FakeIsapiDevice("door_station", overrides={BACKLIGHT: (200, kept)})
    door = await opened(serve, session, device)
    mode = next(setting for setting in await door.read_settings() if setting.key == "button_backlight")
    with pytest.raises(VerifyMismatch, match="'auto' instead of 'on'"):
        await door.write_setting(mode, "on")
    # A document without a mode cannot be changed
    device.overrides[BACKLIGHT] = (200, "{}")
    with pytest.raises(Unsupported):
        await backlight.write(door.link, "1", "button_backlight", "backlightMode", "on")


async def test_no_backlight_without_its_modes(serve, session) -> None:
    # One mode is no choice; capabilities without modes, or none at all, offer nothing
    one = {"SubModuleBacklightCap": {"backlightMode": {"@opt": ["auto"]}}}
    assert backlight.parse_capabilities(one) == {}
    assert backlight.parse_capabilities({"SubModuleBacklightCap": {}}) == {}
    assert backlight.parse_capabilities(None) == {}
    assert backlight.parse_values({"backlightMode": "auto"}, {"x"}) == {}
    assert backlight.parse_values({"backlightMode": 1}) == {}
    gone = {BACKLIGHT: (404, ""), BACKLIGHT_CAPS: (404, "")}
    door = await opened(serve, session, FakeIsapiDevice("door_station", overrides=gone))
    assert "button_backlight" not in {setting.key for setting in await door.read_settings()}
    assert await backlight.read_values(door.link, "1") is None


CALL_BUTTON = "/ISAPI/VideoIntercom/keyCfg/1"


async def test_the_number_its_button_calls(serve, session) -> None:
    # A DS-KD8003 (V3.7.3): one call button, which calls room 1 (of 1 to 9999)
    device = FakeIsapiDevice("door_station")
    door = await opened(serve, session, device)
    assert door.info is not None
    assert door.info.call_buttons == (1,)
    settings = {setting.ref: setting for setting in await door.read_settings()}
    number = settings[("call_button_number", "1")]
    assert number.capability == SettingCapability("call_button_number", minimum=1, maximum=9999)
    assert number.spec.enabled_default is False
    assert (await door.read_setting_values((number,)))[number.ref] == SettingValue("callNumber", "1")
    await door.write_setting(number, 2)
    method, path, body = device.writes[-1]
    assert (method, path) == ("PUT", CALL_BUTTON)
    assert "<callNumber>2</callNumber>" in body
    assert "<callMethod>callNumber</callMethod>" in body
    assert (await door.read_setting_values((number,)))[number.ref].value == "2"


def test_buttons_that_call_no_number() -> None:
    caps = parse("<KeyCfg><callNumber min='1' max='9999'/></KeyCfg>")
    # A button that calls the management center has no number to set
    center = parse("<KeyCfg><callMethod>manageCenter</callMethod><callNumber>1</callNumber></KeyCfg>")
    assert buttons.parse_capabilities(center, caps) == {}
    room = parse("<KeyCfg><callMethod>callNumber</callMethod><callNumber>1</callNumber></KeyCfg>")
    # Without a range, or with one that is no range
    assert buttons.parse_capabilities(room, None) == {}
    assert buttons.parse_capabilities(room, parse("<KeyCfg><callNumber min='1'/></KeyCfg>")) == {}
    assert buttons.parse_capabilities(room, parse("<KeyCfg><callNumber min='5' max='5'/></KeyCfg>")) == {}
    assert buttons.parse_capabilities(None, caps) == {}
    assert buttons.parse_values(None) == {}
    assert buttons.parse_values(room, {"x"}) == {}
    assert buttons.parse_values(parse("<KeyCfg/>")) == {}
    # The ids keyCfg lists; one that is no number is left out
    listed = parse("<KeyCfgList><KeyCfg><id>1</id></KeyCfg><KeyCfg><id>x</id></KeyCfg><KeyCfg/></KeyCfgList>")
    assert buttons.parse_call_buttons(listed) == (1,)
    assert buttons.parse_call_buttons(None) == ()


async def test_a_door_station_without_call_buttons(serve, session) -> None:
    gone = {"/ISAPI/VideoIntercom/keyCfg": (404, "")}
    door = await opened(serve, session, FakeIsapiDevice("door_station", overrides=gone))
    assert door.info is not None
    assert door.info.call_buttons == ()
    assert "call_button_number" not in {setting.key for setting in await door.read_settings()}
    # A button it does not have
    assert await buttons.read_capabilities(door.link, "9") == {}
    assert await buttons.read_values(door.link, "9") is None


async def test_the_settings_it_offers(serve, session) -> None:
    door = await opened(serve, session, FakeIsapiDevice("door_station"))
    offered = {setting.ref: setting.capability for setting in await door.read_settings()}
    # The image settings of its camera, as its capabilities list them; its BLC is left out:
    # it offers "ture,false"
    assert offered[("day_night", "1")].options == ("day", "night", "auto", "schedule")
    assert offered[("day_night_sensitivity", "1")] == SettingCapability(
        "day_night_sensitivity", minimum=0, maximum=7
    )
    assert offered[("power_line_frequency", "1")].options == ("50hz", "60hz")
    assert offered[("wdr", "1")].options == ("close", "open")
    assert ("blc", "1") not in offered
    # Its volumes, 0 to 10
    for key in ("input_volume", "output_volume", "talk_volume"):
        assert offered[(key, "1")] == SettingCapability(key, minimum=0, maximum=10)
    # How long each door stays open: its doors have no capabilities, so the guide's range
    assert offered[("open_time", "1")] == SettingCapability("open_time", minimum=1, maximum=255)
    assert ("open_time", "2") in offered
    # The name of each door, of the length its capabilities say (32 on a DS-KD8003)
    assert offered[("door_name", "1")] == SettingCapability("door_name", minimum=1, maximum=32)
    assert ("door_name", "2") in offered
    # What it says when a door opens
    assert offered[("door_voice_prompt", "1")] == SettingCapability("door_voice_prompt")
    assert offered[("door_voice_prompt_type", "1")].options == ("long", "short", "doorIsOpen")


async def test_the_values_of_its_settings(serve, session) -> None:
    device = FakeIsapiDevice("door_station")
    device.overrides["/ISAPI/Image/channels/1"] = (200, IMAGE_CHANNEL)
    door = await opened(serve, session, device)
    settings = await door.read_settings()
    values = await door.read_setting_values(settings)
    assert values[("day_night", "1")] == SettingValue("IrcutFilterType", "auto")
    assert values[("power_line_frequency", "1")].value == "60hz"
    assert values[("output_volume", "1")] == SettingValue("AudioOutVolumelist/AudioOutVlome/volume", "7")
    assert values[("talk_volume", "1")].value == "7"
    assert values[("input_volume", "1")].value == "7"
    assert values[("open_time", "1")] == SettingValue("openDuration", "1")
    assert values[("open_time", "2")].value == "7"
    assert values[("door_name", "1")] == SettingValue("doorName", "Door1")
    assert values[("door_name", "2")].value == "Door2"
    assert values[("door_voice_prompt", "1")] == SettingValue("openDoorVoicePromptEnabled", "true")
    assert values[("door_voice_prompt_type", "1")].value == "doorIsOpen"
    # A setting whose document does not answer is left out
    assert ("sharpness", "1") not in values


async def test_changing_its_settings(serve, session) -> None:
    """Typed values, written to the element each one was read from."""
    device = FakeIsapiDevice("door_station")
    door = await opened(serve, session, device)
    settings = {setting.ref: setting for setting in await door.read_settings()}
    values = await door.read_setting_values(tuple(settings.values()))
    talk = ("talk_volume", "1")
    await door.write_setting(settings[talk], 5, current=values[talk])
    method, path, body = device.writes[-1]
    assert (method, path) == ("PUT", "/ISAPI/System/Audio/AudioOut/channels/1")
    assert "<talkVolume>5</talkVolume>" in body
    assert "<volume>7</volume>" in body
    await door.write_setting(settings[("open_time", "2")], 10)
    assert device.writes[-1][1] == "/ISAPI/AccessControl/Door/param/2"
    assert "<openDuration>10</openDuration>" in device.writes[-1][2]
    # A door's name, without the spaces around it, escaped in the document
    await door.write_setting(settings[("door_name", "1")], " Gate & garden ")
    method, path, body = device.writes[-1]
    assert (method, path) == ("PUT", "/ISAPI/AccessControl/Door/param/1")
    assert "<doorName>Gate &amp; garden</doorName>" in body
    assert "<openDuration>1</openDuration>" in body
    await door.write_setting(settings[("door_voice_prompt", "1")], False)
    method, path, body = device.writes[-1]
    assert path == "/ISAPI/AccessControl/AcsCfg?format=json"
    assert json.loads(body)["AcsCfg"] == {
        "openDoorVoicePromptEnabled": False,
        "openDoorVoicePromptType": "doorIsOpen",
        "uploadVerificationPic": True,
    }
    await door.write_setting(settings[("door_voice_prompt_type", "1")], "short")
    assert json.loads(device.writes[-1][2])["AcsCfg"]["openDoorVoicePromptType"] == "short"


async def test_a_value_the_device_does_not_take_is_not_sent(serve, session) -> None:
    """Out of range, not an option, or of another type: ValueError, and nothing is written."""
    device = FakeIsapiDevice("door_station")
    door = await opened(serve, session, device)
    settings = {setting.ref: setting for setting in await door.read_settings()}
    for ref, wrong in (
        (("open_time", "2"), 0),
        (("open_time", "2"), 256),
        (("open_time", "2"), "10"),
        (("open_time", "2"), True),
        (("door_voice_prompt", "1"), "false"),
        (("door_voice_prompt_type", "1"), "loud"),
        (("door_voice_prompt_type", "1"), 3),
        (("door_name", "1"), ""),
        (("door_name", "1"), "   "),
        (("door_name", "1"), "x" * 33),
        (("door_name", "1"), 1),
    ):
        with pytest.raises(ValueError, match=ref[0]):
            await door.write_setting(settings[ref], wrong)
    assert device.writes == []


def test_a_setting_knows_how_it_is_read() -> None:
    """Its spec and ref, and a value the device wrote read as its type."""
    setting = Setting("open_time", "2", SettingCapability("open_time", minimum=1, maximum=255))
    assert setting.ref == ("open_time", "2")
    assert setting.spec.source == "door"
    assert setting.spec.kind is SettingKind.NUMBER
    assert setting.spec.seconds
    assert setting.read(SettingValue("openDuration", "10")) == 10
    assert setting.read(SettingValue("openDuration", "ten")) is None
    switch = Setting("door_voice_prompt", "1", SettingCapability("door_voice_prompt"))
    assert setting.written(255) == "255"
    assert switch.read(SettingValue("openDoorVoicePromptEnabled", "True")) is True
    assert switch.written(True) == "true"
    choice = Setting(
        "door_voice_prompt_type",
        "1",
        SettingCapability("door_voice_prompt_type", options=("short", "doorIsOpen")),
    )
    assert choice.read(SettingValue("openDoorVoicePromptType", "short")) == "short"
    assert choice.written("doorIsOpen") == "doorIsOpen"
    name = Setting("door_name", "1", SettingCapability("door_name", minimum=1, maximum=32))
    assert name.spec.kind is SettingKind.TEXT
    assert name.spec.source == "door"
    assert name.read(SettingValue("doorName", "Gate")) == "Gate"
    assert name.written(" Gate ") == "Gate"
    assert name.written("x" * 32) == "x" * 32
    unbounded = Setting("door_name", "1", SettingCapability("door_name"))
    assert unbounded.written("") == ""


def test_volumes_and_doors_a_device_does_not_describe() -> None:
    assert audio.parse_capabilities("AudioOut", None) == {}
    assert audio.parse_values("AudioOut", None) == {}
    no_range = parse(
        "<AudioOutCap><AudioOutVolumelist><AudioOutVlome><volume/></AudioOutVlome></AudioOutVolumelist></AudioOutCap>"
    )
    assert audio.parse_capabilities("AudioOut", no_range) == {}
    flat = parse(
        "<AudioOutCap><AudioOutVolumelist><AudioOutVlome><volume min='5' max='5'/>"
        "</AudioOutVlome></AudioOutVolumelist></AudioOutCap>"
    )
    assert audio.parse_capabilities("AudioOut", flat) == {}
    current = parse(
        "<AudioOut><AudioOutVolumelist><AudioOutVlome><volume>3</volume></AudioOutVlome></AudioOutVolumelist></AudioOut>"
    )
    assert audio.parse_values("AudioOut", current, {"talk_volume"}) == {}

    assert doors.parse_capabilities(None, None) == {}
    param = parse("<DoorParam><openDuration>3</openDuration></DoorParam>")
    ranged = parse("<DoorParam><openDuration min='1' max='60'/></DoorParam>")
    assert doors.parse_capabilities(param, ranged)["open_time"].maximum == 60
    broken = parse("<DoorParam><openDuration min='x'/></DoorParam>")
    assert doors.parse_capabilities(param, broken)["open_time"].maximum == 255
    upside_down = parse("<DoorParam><openDuration min='9' max='2'/></DoorParam>")
    assert doors.parse_capabilities(param, upside_down)["open_time"].minimum == 1
    assert doors.parse_values(param, {"name"}) == {}
    assert doors.parse_values(parse("<DoorParam/>")) == {}
    # A name without a range in the capabilities takes the length a DS-KD8003 takes
    named = parse("<DoorParam><doorName>Gate</doorName></DoorParam>")
    assert doors.parse_capabilities(named, None) == {
        "door_name": SettingCapability("door_name", minimum=1, maximum=32)
    }
    lengths = parse("<DoorParam><doorName min='1' max='16'/></DoorParam>")
    assert doors.parse_capabilities(named, lengths)["door_name"].maximum == 16
    assert doors.parse_values(named, {"door_name"}) == {"door_name": SettingValue("doorName", "Gate")}
    assert doors.parse_values(named, {"open_time"}) == {}
    assert doors.parse_values(None) == {}

    assert access.parse_capabilities(None) == {}
    assert access.parse_capabilities({"AcsCfg": {"openDoorVoicePromptType": {"@opt": ["long"]}}}) == {}
    assert access.parse_values({"AcsCfg": []}) == {}


async def test_volumes_of_a_device_without_audio(serve, session) -> None:
    device = FakeIsapiDevice("door_station")
    door = await opened(serve, session, device)
    for resource in ("AudioIn", "AudioOut"):
        device.overrides[f"/ISAPI/System/Audio/{resource}/channels/1"] = (404, "")
    assert await audio.read_values(door.link, "1") is None
    # Only the documents of the wanted volumes are read
    assert await audio.read_values(door.link, "1", {"input_volume"}) is None


async def test_doors_of_a_device_without_door_parameters(serve, session) -> None:
    device = FakeIsapiDevice("door_station", overrides={"/ISAPI/AccessControl/Door/param/1": (404, "")})
    door = await opened(serve, session, device)
    assert await doors.read_capabilities(door.link, "1") == {}
    assert await doors.read_values(door.link, "1") is None


def test_the_channel_sources_stay_those_of_cameras() -> None:
    # hikvision_bridge walks adjust.SOURCES for every channel of every device: the sources
    # of door stations stay apart, so that it asks its cameras nothing new.
    assert set(adjust.SOURCES) == {"image", "strobe", "siren", "speaker", "park"}
    assert set(adjust.DOOR_STATION_SOURCES) == {
        "audio",
        "door",
        "access",
        "screen",
        "calls",
        "priority",
        "motion",
        "button",
        "backlight",
        "overlays",
        "stream",
        "reader",
    }
    # Asked of each camera, by whoever wants them: no capability says it has them
    assert set(adjust.PICTURE_SOURCES) == {"scenes", "eptz"}
    assert adjust.source_of("scenes") is adjust.PICTURE_SOURCES["scenes"]
    assert adjust.BY_KEY["talk_time"].source == "calls"
    assert adjust.BY_KEY["voip_ring_time"].source == "priority"
    assert adjust.BY_KEY["open_time"].source == "door"
    assert adjust.BY_KEY["door_name"].source == "door"
    assert adjust.source_of("door") is adjust.DOOR_STATION_SOURCES["door"]


def _with_call_times() -> FakeIsapiDevice:
    # A DS-KD8003 (V3.7.3) gives the range of each call time as attributes of its value
    return FakeIsapiDevice("door_station")


async def test_how_long_its_calls_last(serve, session) -> None:
    door = await opened(serve, session, _with_call_times())
    settings = {setting.ref: setting for setting in await door.read_settings()}
    assert settings[("talk_time", "1")].capability == SettingCapability("talk_time", minimum=90, maximum=1800)
    assert settings[("max_ring_time", "1")].capability.maximum == 255
    assert settings[("message_time", "1")].capability.minimum == 30
    # Seconds; the talk time is the one shown by default
    assert settings[("talk_time", "1")].spec.seconds
    assert settings[("talk_time", "1")].spec.enabled_default
    assert not settings[("max_ring_time", "1")].spec.enabled_default
    values = await door.read_setting_values(tuple(settings.values()))
    assert values[("talk_time", "1")] == SettingValue("talkTime", "600")
    assert values[("max_ring_time", "1")].value == "65"
    assert values[("message_time", "1")].value == "30"


async def test_changing_how_long_its_calls_last(serve, session) -> None:
    device = _with_call_times()
    door = await opened(serve, session, device)
    settings = {setting.ref: setting for setting in await door.read_settings()}
    await door.write_setting(settings[("talk_time", "1")], 300)
    method, path, body = device.writes[-1]
    assert (method, path) == ("PUT", "/ISAPI/VideoIntercom/operationTime")
    # Only the talk time changes
    assert "<talkTime>300</talkTime>" in body
    assert "<maxRingTime>65</maxRingTime>" in body
    assert "<messageTime>30</messageTime>" in body
    with pytest.raises(ValueError, match="90 to 1800"):
        await door.write_setting(settings[("talk_time", "1")], 60)
    assert len(device.writes) == 1


async def test_call_times_without_their_range_are_not_offered(serve, session) -> None:
    # A door station without operationTime capabilities: no call time
    no_caps = {"/ISAPI/VideoIntercom/operationTime/capabilities": (404, "")}
    door = await opened(serve, session, FakeIsapiDevice("door_station", overrides=no_caps))
    assert not {setting.key for setting in await door.read_settings()} & {
        "talk_time",
        "max_ring_time",
        "message_time",
    }
    # A time without min and max, or with a range that is no range, is left out
    caps = parse(
        "<OperationTimeCap><talkTime>90</talkTime><maxRingTime min='65' max='65'/>"
        "<messageTime min='a' max='60'/></OperationTimeCap>"
    )
    assert calls.parse_capabilities(caps) == {}
    assert calls.parse_capabilities(parse("<OperationTimeCap/>")) == {}
    assert calls.parse_values(None) == {}
    assert (
        calls.parse_values(parse("<OperationTime><talkTime>90</talkTime></OperationTime>"), {"message_time"})
        == {}
    )
    # A device without call times answers nothing
    device = FakeIsapiDevice("door_station", overrides={"/ISAPI/VideoIntercom/operationTime": (404, "")})
    door = await opened(serve, session, device)
    assert await calls.read_values(door.link, "1") is None


OVERLAYS = "/ISAPI/System/Video/inputs/channels/1/overlays"


async def test_what_its_camera_writes_over_its_picture(serve, session) -> None:
    # A DS-KD8003 (V3.7.3): the date and its name, both shown
    device = FakeIsapiDevice("door_station")
    door = await opened(serve, session, device)
    settings = {setting.ref: setting for setting in await door.read_settings()}
    date, name = settings[("date_overlay", "1")], settings[("name_overlay", "1")]
    assert date.capability == SettingCapability("date_overlay")
    assert name.capability == SettingCapability("name_overlay")
    assert not date.spec.enabled_default
    values = await door.read_setting_values((date, name))
    assert values[date.ref] == SettingValue("DateTimeOverlay/enabled", "true")
    assert name.read(values[name.ref]) is True
    # Hiding its name keeps the date, and the name itself
    await door.write_setting(name, False)
    method, path, body = device.writes[-1]
    assert (method, path) == ("PUT", OVERLAYS)
    assert "<channelNameOverlay" in body
    assert "<name>Door Station</name>" in body
    assert "<displayDate>true</displayDate>" in body
    assert (await door.read_setting_values((name,)))[name.ref].value == "false"


def test_overlays_its_capabilities_do_not_offer() -> None:
    # One choice is no switch; an overlay the capabilities do not have is not offered
    one = parse(
        "<VideoOverlay><DateTimeOverlay><enabled opt='true'>true</enabled></DateTimeOverlay></VideoOverlay>"
    )
    assert overlays.parse_capabilities(one) == {}
    assert overlays.parse_capabilities(parse("<VideoOverlay/>")) == {}
    assert overlays.parse_capabilities(None) == {}
    assert overlays.parse_values(None) == {}
    shown = parse("<VideoOverlay><DateTimeOverlay><enabled>true</enabled></DateTimeOverlay></VideoOverlay>")
    assert overlays.parse_values(shown, {"name_overlay"}) == {}


async def test_how_often_its_streams_send_a_whole_picture(serve, session) -> None:
    # A DS-KD8003 (V3.7.3): every 60 frames on both streams, of 1 to 400
    device = FakeIsapiDevice("door_station")
    door = await opened(serve, session, device)
    settings = {setting.ref: setting for setting in await door.read_settings()}
    main, sub = settings[("keyframe_interval", "101")], settings[("keyframe_interval", "102")]
    assert main.capability == SettingCapability("keyframe_interval", minimum=1, maximum=400)
    assert sub.capability.maximum is not None
    assert ("keyframe_interval", "1") not in settings
    values = await door.read_setting_values((main, sub))
    assert values[main.ref] == SettingValue("Video/GovLength", "60")
    # A shorter interval changes only the main stream's
    await door.write_setting(main, 30)
    method, path, body = device.writes[-1]
    assert (method, path) == ("PUT", "/ISAPI/Streaming/channels/101")
    assert "<GovLength>30</GovLength>" in body
    assert "<keyFrameInterval>2000</keyFrameInterval>" in body
    assert (await door.read_setting_values((main,)))[main.ref].value == "30"
    with pytest.raises(ValueError, match="1 to 400"):
        await door.write_setting(main, 401)


async def test_the_video_and_sound_of_its_streams(serve, session) -> None:
    # A DS-KD8003 (V3.7.3): the main stream in H.264, 1920x1080 at 30 a second, variable
    # bitrate up to 4096 kbit/s at the highest quality, G.711 µ-law sound
    device = FakeIsapiDevice("door_station")
    door = await opened(serve, session, device)
    settings = {setting.ref: setting for setting in await door.read_settings()}
    main = {key: setting for (key, stream), setting in settings.items() if stream == "101"}
    assert main["video_codec"].capability.options == ("H.264", "MJPEG", "H.265")
    assert main["resolution"].capability.options == ("1920x1080", "1280x720")
    assert main["frame_rate"].capability.options == ("15", "30")
    assert main["bitrate_control"].capability.options == ("VBR", "CBR")
    assert main["video_quality"].capability.options == ("1", "20", "40", "60", "80", "100")
    assert main["max_bitrate"].capability == SettingCapability("max_bitrate", minimum=2048, maximum=8192)
    assert main["audio_codec"].capability.options == ("G.711ulaw", "G.711alaw")
    assert settings[("max_bitrate", "102")].capability.maximum == 2048
    assert all(main[key].spec.enabled_default for key in main if key != "keyframe_interval")
    values = await door.read_setting_values(tuple(main.values()))
    assert {key: values[main[key].ref].value for key in main} == {
        "video_codec": "H.264",
        "resolution": "1920x1080",
        "frame_rate": "30",
        "bitrate_control": "VBR",
        "video_quality": "100",
        "max_bitrate": "4096",
        "keyframe_interval": "60",
        "audio_codec": "G.711ulaw",
    }
    assert values[main["max_bitrate"].ref].field == "Video/vbrUpperCap"

    # The resolution writes its width and its height; the frame rate in hundredths
    await door.write_setting(main["resolution"], "1280x720", current=values[main["resolution"].ref])
    body = device.writes[-1][2]
    assert "<videoResolutionWidth>1280</videoResolutionWidth>" in body
    assert "<videoResolutionHeight>720</videoResolutionHeight>" in body
    await door.write_setting(main["frame_rate"], "15")
    assert "<maxFrameRate>1500</maxFrameRate>" in device.writes[-1][2]
    await door.write_setting(main["audio_codec"], "G.711alaw")
    assert "<audioCompressionType>G.711alaw</audioCompressionType>" in device.writes[-1][2]
    now = await door.read_setting_values(tuple(main.values()))
    assert now[main["resolution"].ref].value == "1280x720"
    assert now[main["frame_rate"].ref].value == "15"

    # Under a constant bitrate, the maximum is its rate: written there, whatever it was read from
    await door.write_setting(main["bitrate_control"], "CBR")
    await door.write_setting(main["max_bitrate"], 2048, current=values[main["max_bitrate"].ref])
    body = device.writes[-1][2]
    assert "<constantBitRate>2048</constantBitRate>" in body
    assert "<vbrUpperCap>4096</vbrUpperCap>" in body
    now = await door.read_setting_values((main["max_bitrate"],))
    assert now[main["max_bitrate"].ref] == SettingValue("Video/constantBitRate", "2048")
    with pytest.raises(ValueError, match="MJPEG"):
        await door.write_setting(main["video_codec"], "VP9")


def test_the_frame_rates_and_resolutions_a_stream_may_have() -> None:
    # Fractions of a picture a second; something else is shown as it is
    assert streams.frames_per_second("50") == "0.5"
    assert streams.frames_per_second("full") == "full"
    assert streams.frame_rate_written("0.5") == "50"
    # Widths and heights that do not pair, or a single choice, offer nothing
    unpaired = parse(
        "<StreamingChannel><Video><videoResolutionWidth opt='1920,1280'/>"
        "<videoResolutionHeight opt='1080'/><videoCodecType opt='H.264'/></Video></StreamingChannel>"
    )
    assert streams.parse_capabilities(unpaired) == {}
    assert streams.parse_values(parse("<StreamingChannel><Video/></StreamingChannel>")) == {}


async def test_streams_without_their_interval(serve, session) -> None:
    # No range, or a range that is no range, offers nothing; a stream it does not have neither
    assert (
        streams.parse_capabilities(
            parse("<StreamingChannel><Video><GovLength>60</GovLength></Video></StreamingChannel>")
        )
        == {}
    )
    flat = parse(
        "<StreamingChannel><Video><GovLength min='60' max='60'>60</GovLength></Video></StreamingChannel>"
    )
    assert streams.parse_capabilities(flat) == {}
    assert streams.parse_capabilities(None) == {}
    assert streams.parse_values(None) == {}
    assert streams.parse_values(parse("<StreamingChannel/>")) == {}
    assert streams.parse_values(parse("<StreamingChannel/>"), {"brightness"}) == {}
    gone = {
        "/ISAPI/Streaming/channels/102/capabilities": (404, ""),
        "/ISAPI/Streaming/channels/102": (404, ""),
    }
    door = await opened(serve, session, FakeIsapiDevice("door_station", overrides=gone))
    assert ("keyframe_interval", "102") not in {s.ref for s in await door.read_settings()}
    assert await streams.read_values(door.link, "102") is None


async def test_the_time_it_keeps(serve, session) -> None:
    # A DS-KD8003 (V3.7.3), set by NTP, in central European time
    door = await opened(serve, session, FakeIsapiDevice("door_station"))
    clock = await door.read_clock()
    assert clock is not None
    assert clock.mode == "ntp"
    assert clock.local_time == datetime(2026, 1, 1, 11, 0, tzinfo=UTC)
    assert clock.time_zone is not None
    assert clock.time_zone.startswith("CST-1:00:00")
    assert clock.ahead_of(datetime(2026, 1, 1, 10, 58, tzinfo=UTC)) == timedelta(minutes=2)
    assert await System(door.link).clock() == clock


async def test_a_time_it_does_not_tell(serve, session) -> None:
    # Without an offset its time is unknown; without a mode, or the document, no clock
    plain = "<Time><timeMode>manual</timeMode><localTime>2026-01-01T12:00:00</localTime></Time>"
    device = FakeIsapiDevice("door_station", overrides={"/ISAPI/System/time": (200, plain)})
    door = await opened(serve, session, device)
    clock = await door.read_clock()
    assert clock is not None
    assert (clock.mode, clock.local_time, clock.time_zone) == ("manual", None, None)
    assert clock.ahead_of(datetime.now(UTC)) is None
    device.overrides["/ISAPI/System/time"] = (
        200,
        "<Time><timeMode>NTP</timeMode><localTime>soon</localTime></Time>",
    )
    clock = await door.read_clock()
    assert clock is not None
    assert clock.local_time is None
    device.overrides["/ISAPI/System/time"] = (200, "<Time><localTime>2026-01-01T12:00:00Z</localTime></Time>")
    assert await door.read_clock() is None
    gone = FakeIsapiDevice("door_station", overrides={"/ISAPI/System/time": (404, "")})
    assert await (await opened(serve, session, gone)).read_clock() is None


async def test_who_takes_the_video_sessions(serve, session) -> None:
    """Each session names the address it goes to, so one that has two comes twice."""
    door = await opened(serve, session, FakeIsapiDevice("door_station"))
    clients = await door.read_video_clients()
    assert clients == ("192.0.2.10", "192.0.2.11", "192.0.2.12", "192.0.2.12", "192.0.2.10")
    assert len(clients) == (await door.read_health(cpu=False)).video_sessions
    assert await Streaming(door.link).session_clients() == clients


@pytest.mark.parametrize(
    ("status", "clients"),
    [
        ("<totalStreamingSessions>0</totalStreamingSessions>", ()),
        ("<totalStreamingSessions>2</totalStreamingSessions>", None),  # open, and nobody named
        ("", None),
        (
            "<totalStreamingSessions>1</totalStreamingSessions><StreamingSessionStatusList>"
            "<StreamingSessionStatus><clientAddress><ipv6Address>2001:db8::1</ipv6Address></clientAddress>"
            "</StreamingSessionStatus></StreamingSessionStatusList>",
            ("2001:db8::1",),
        ),
    ],
)
def test_the_clients_of_a_status(status: str, clients: tuple[str, ...] | None) -> None:
    """Nobody is not the same as no answer."""
    assert health.parse_session_clients(parse(f"<StreamingStatus>{status}</StreamingStatus>")) == clients
