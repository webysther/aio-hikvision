"""The touch screen of a door station, against the answers of a DS-KD8003 with a DS-KD-TDM."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import TYPE_CHECKING

import aiohttp
import pytest
from aiohttp import web

from aiohikvision.isapi.wire.faults import Unreachable, Unsupported
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.models.settings import SettingCapability, SettingValue
from aiohikvision.services.intercom import DoorStationInfo, Intercom
from aiohikvision.services.intercom import screen as screen_module
from aiohikvision.services.intercom.screen import (
    PictureRefused,
    ScreenLimits,
    ScreenPicture,
    ScreenProgram,
    ScreenText,
    SubModule,
    parse_limits,
    parse_program,
    parse_sub_modules,
    parse_text,
    upload_body,
)
from aiohikvision.services.settings import screen
from aiohikvision.services.system import System
from aiohikvision.services.write import VerifyMismatch, patch_json_and_verify
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

OK = "<ResponseStatus><statusCode>1</statusCode><subStatusCode>ok</subStatusCode></ResponseStatus>"
PICTURES = "/ISAPI/Publish/MaterialMgr/material"
PAGE = "/ISAPI/Publish/ProgramMgr/program/1/page/1"
JPEG = b"\xff\xd8\xff\xe0" + bytes(64) + b"\xff\xd9"
FIXTURES = Path(__file__).parent.parent / "fakes" / "fixtures" / "door_station"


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


async def test_the_sub_modules_of_a_door_station(serve, session) -> None:
    door = await opened(serve, session, FakeIsapiDevice("door_station"))
    assert door.info is not None
    assert door.info.sub_modules == (SubModule(1, "DS-KD-TDM", online=True, firmware="V1.0.3 build250519"),)


def test_sub_modules_a_door_station_does_not_list() -> None:
    assert parse_sub_modules(None) == ()
    assert parse_sub_modules({"SubModules": "none"}) == ()
    assert parse_sub_modules({"SubModules": [{"id": "x"}, {"id": 2, "status": "offline"}, "junk"]}) == (
        SubModule(2, "", online=False),
    )


async def test_the_settings_of_its_screen(serve, session) -> None:
    door = await opened(serve, session, FakeIsapiDevice("door_station"))
    settings = {setting.ref: setting for setting in await door.read_settings()}
    # The screen is sub module 1: its settings are on that channel
    assert settings[("screen_brightness", "1")].capability == SettingCapability(
        "screen_brightness", minimum=1, maximum=10
    )
    assert settings[("keypad_tone", "1")].capability == SettingCapability("keypad_tone")
    assert settings[("home_screen", "1")].capability.options == ("dial", "contacts", "callButton", "card")
    assert settings[("screen_theme", "1")].capability.options == ("dark", "light")
    values = await door.read_setting_values(tuple(settings.values()))
    assert values[("screen_brightness", "1")] == SettingValue("Backlight/brightness", "10")
    assert values[("keypad_tone", "1")].value == "true"
    assert values[("home_screen", "1")].value == "card"
    assert values[("screen_theme", "1")].value == "dark"


async def test_changing_the_settings_of_its_screen(serve, session) -> None:
    device = FakeIsapiDevice("door_station")
    door = await opened(serve, session, device)
    settings = {setting.ref: setting for setting in await door.read_settings()}
    path = "/ISAPI/VideoIntercom/SubModules/1/Configurations?format=json"
    await door.write_setting(settings[("screen_brightness", "1")], 7)
    method, written, body = device.writes[-1]
    assert (method, written) == ("PUT", path)
    # Only the brightness changes, as a JSON number, nested where the device keeps it
    assert json.loads(body)["SubModulesCfg"] == {
        "Backlight": {"brightness": 7},
        "enableKeypadTone": True,
        "customInterface": "card",
        "themeMode": "dark",
    }
    await door.write_setting(settings[("keypad_tone", "1")], False)
    assert json.loads(device.writes[-1][2])["SubModulesCfg"]["enableKeypadTone"] is False
    await door.write_setting(settings[("screen_theme", "1")], "light")
    assert json.loads(device.writes[-1][2])["SubModulesCfg"]["themeMode"] == "light"


async def test_a_door_station_without_sub_modules_has_no_screen_settings(serve, session) -> None:
    device = FakeIsapiDevice(
        "door_station", overrides={"/ISAPI/VideoIntercom/SubModules?format=json": (404, "")}
    )
    door = await opened(serve, session, device)
    assert door.info is not None
    assert door.info.sub_modules == ()
    assert not [setting for setting in await door.read_settings() if setting.spec.source == "screen"]


def test_screen_settings_a_device_does_not_describe() -> None:
    assert screen.parse_capabilities(None) == {}
    described = screen.parse_capabilities(
        {
            "SubModulesCfg": {
                "Backlight": {"brightness": {"@min": 5, "@max": 5}},
                "enableKeypadTone": ["true", "false"],
                "customInterface": {"@opt": ["card"]},
                "themeMode": 3,
            }
        }
    )
    # An empty range, one choice and no list of choices are left out; the list of a switch is read
    assert described == {"keypad_tone": SettingCapability("keypad_tone")}
    assert screen.parse_capabilities({"SubModulesCfg": {"Backlight": {"brightness": {"@min": "x"}}}}) == {}
    assert screen.parse_values({"SubModulesCfg": {"Backlight": 3}}) == {}
    assert screen.parse_values({"SubModulesCfg": {"themeMode": "dark"}}, {"keypad_tone"}) == {}


async def test_what_its_screen_saver_takes_and_shows(serve, session) -> None:
    door = await opened(serve, session, FakeIsapiDevice("door_station"))
    assert await door.screen.limits() == ScreenLimits(
        max_pictures=5, max_bytes=1_048_576, width=600, height=1024, shown_at_once=1, seconds=(1, 120)
    )
    assert await door.screen.pictures() == (
        ScreenPicture(7, "winter.jpg", 370904),
        ScreenPicture(8, "summer.jpg", 354693),
        ScreenPicture(9, "spring.jpg", 369456),
        ScreenPicture(10, "autumn.jpg", 404175),
    )
    assert await door.screen.program() == ScreenProgram(1, "Pictures", (10,), 5)
    assert await door.screen.text() == ScreenText(enabled=False, content="")


async def test_a_door_station_that_shows_no_pictures(serve, session) -> None:
    device = FakeIsapiDevice(
        "door_station",
        overrides={
            "/ISAPI/Publish/capabilities": (404, ""),
            "/ISAPI/Publish/ProgramMgr/program": (404, ""),
            "/ISAPI/Publish/MaterialMgr/material": (404, ""),
            "/ISAPI/Publish/TerminalMgr/CustomText?format=json": (404, ""),
        },
    )
    door = await opened(serve, session, device)
    assert await door.screen.limits() is None
    assert await door.screen.pictures() == ()
    assert await door.screen.program() is None
    assert await door.screen.text() is None
    with pytest.raises(Exception, match="no program"):
        await door.screen.show([7])
    with pytest.raises(Exception, match="no text"):
        await door.screen.set_text(enabled=True)


def test_limits_and_programs_a_door_station_half_describes() -> None:
    assert parse_limits(None, None, None) is None
    assert (
        parse_limits(
            parse("<PublishServerCap><isSupportProgramMgr>false</isSupportProgramMgr></PublishServerCap>"),
            None,
            None,
        )
        is None
    )
    # Without the capabilities of its pictures and page: what a DS-KD8003 takes
    assert parse_limits(
        parse("<PublishServerCap><maxStaticMaterialNum>3</maxStaticMaterialNum></PublishServerCap>"),
        None,
        None,
    ) == ScreenLimits(3, 1_048_576, None, None, 1, (1, 120))
    assert parse_program(None, None) is None
    assert parse_program(parse("<Program><programName>x</programName></Program>"), None) is None
    assert parse_program(parse("<Program><id>2</id></Program>"), None) == ScreenProgram(2, "", (), None)
    assert parse_text({"CustomText": "x"}) is None


async def test_showing_a_picture(serve, session) -> None:
    device = FakeIsapiDevice("door_station")
    door = await opened(serve, session, device)
    await door.screen.show([9])
    method, path, body = device.writes[-1]
    assert (method, path) == ("PUT", PAGE)
    assert "<materialNo>9</materialNo>" in body
    assert "<duration>5</duration>" in body  # the program's time is kept
    assert (await door.screen.program()) == ScreenProgram(1, "Pictures", (9,), 5)
    await door.screen.show([7, 8], seconds=12)
    assert (await door.screen.program()) == ScreenProgram(1, "Pictures", (7, 8), 12)


async def test_a_picture_the_door_station_does_not_show(serve, session) -> None:
    device = FakeIsapiDevice("door_station")
    door = await opened(serve, session, device)
    page = (FIXTURES / "ISAPI_Publish_ProgramMgr_program_1_page_1.xml").read_text()

    def ignores(method: str, body: str) -> web.Response:
        # It answers 200 to the write, and keeps showing picture 10
        return web.Response(text=OK if method == "PUT" else page, content_type="application/xml")

    device.responders[PAGE] = ignores
    with pytest.raises(VerifyMismatch):
        await door.screen.show([9])


async def test_adding_and_removing_a_picture(serve, session) -> None:
    device = FakeIsapiDevice("door_station")
    calls: list[tuple[str, str]] = []

    def pictures(method: str, body: str) -> web.Response:
        calls.append((method, body))
        if method == "POST":
            return web.Response(
                text="<ResponseStatus><statusCode>1</statusCode><ID>11</ID></ResponseStatus>",
                content_type="application/xml",
            )
        return web.Response(text="<MaterialList/>", content_type="application/xml")

    def upload(method: str, body: str) -> web.Response:
        calls.append((method, body))
        return web.Response(text=OK, content_type="application/xml")

    def removed(method: str, body: str) -> web.Response:
        calls.append((method, ""))
        return web.Response(text=OK, content_type="application/xml")

    device.responders[PICTURES] = pictures
    device.responders[f"{PICTURES}/11/upload"] = upload
    device.responders[f"{PICTURES}/11"] = removed
    door = await opened(serve, session, device)
    added = await door.screen.add_picture("front & back.JPG", JPEG)
    # Without its extension, which the door station adds as it lists it
    assert added == ScreenPicture(11, "front & back.jpg", len(JPEG))
    (post, description), (upload_method, form) = calls[0], calls[1]
    assert post == "POST"
    assert "<materialName>front &amp; back</materialName>" in description
    assert f"<fileSize>{len(JPEG)}</fileSize>" in description
    assert upload_method == "POST"
    assert 'name="file"; filename="front & back"' in form
    await door.screen.remove_picture(11)
    assert calls[-1] == ("DELETE", "")


async def test_a_picture_the_door_station_refuses(serve, session) -> None:
    device = FakeIsapiDevice("door_station")
    calls: list[str] = []

    def pictures(method: str, body: str) -> web.Response:
        return web.Response(
            text="<ResponseStatus><ID>12</ID></ResponseStatus>", content_type="application/xml"
        )

    def upload(method: str, body: str) -> web.Response:
        refused = "<ResponseStatus><statusCode>4</statusCode><subStatusCode>maxPicMaterial</subStatusCode></ResponseStatus>"
        return web.Response(status=400, text=refused, content_type="application/xml")

    def removed(method: str, body: str) -> web.Response:
        calls.append(method)
        return web.Response(text=OK, content_type="application/xml")

    device.responders[PICTURES] = pictures
    device.responders[f"{PICTURES}/12/upload"] = upload
    device.responders[f"{PICTURES}/12"] = removed
    door = await opened(serve, session, device)
    with pytest.raises(PictureRefused) as raised:
        await door.screen.add_picture("big.jpg", JPEG)
    assert raised.value.sub_status == "maxPicMaterial"
    assert raised.value.translation_key == "picture_refused"
    # Its description is not left behind
    assert calls == ["DELETE"]
    # Not a JPG: refused before anything is sent
    with pytest.raises(PictureRefused):
        await door.screen.add_picture("x.png", b"\x89PNG")


async def test_an_upload_not_answered_in_time(serve, session, monkeypatch) -> None:
    device = FakeIsapiDevice("door_station")
    calls: list[str] = []

    async def upload(method: str, body: str) -> web.Response:
        await asyncio.sleep(1)
        return web.Response(text=OK, content_type="application/xml")

    def removed(method: str, body: str) -> web.Response:
        calls.append(method)
        return web.Response(text=OK, content_type="application/xml")

    device.responders[PICTURES] = lambda method, body: web.Response(
        text="<ResponseStatus><ID>14</ID></ResponseStatus>", content_type="application/xml"
    )
    device.responders[f"{PICTURES}/14/upload"] = upload
    device.responders[f"{PICTURES}/14"] = removed
    monkeypatch.setattr(screen_module, "UPLOAD_TIMEOUT", 0.2)
    door = await opened(serve, session, device)
    with pytest.raises(Unreachable):
        await door.screen.add_picture("slow.jpg", JPEG)
    # Its description is not left behind
    assert calls == ["DELETE"]

    # Nor is the error hidden when the door station cannot even delete it
    device.responders[f"{PICTURES}/14"] = lambda method, body: web.Response(status=404, text="")
    with pytest.raises(Unreachable):
        await door.screen.add_picture("slow.jpg", JPEG)


async def test_a_picture_without_an_id(serve, session) -> None:
    device = FakeIsapiDevice("door_station")
    device.responders[PICTURES] = lambda method, body: web.Response(text=OK, content_type="application/xml")
    door = await opened(serve, session, device)
    with pytest.raises(PictureRefused, match="no id"):
        await door.screen.add_picture("a.jpg", JPEG)


def test_the_form_of_a_picture() -> None:
    body = upload_body("a.jpg", JPEG, "b0")
    assert body.startswith(b'--b0\r\nContent-Disposition: form-data; name="name"\r\n\r\na.jpg\r\n')
    assert b'name="size"\r\n\r\n' + str(len(JPEG)).encode() in body
    assert body.endswith(JPEG + b"\r\n--b0--\r\n")


async def test_the_text_of_its_screen(serve, session) -> None:
    device = FakeIsapiDevice("door_station")
    door = await opened(serve, session, device)
    await door.screen.set_text(enabled=True, content="Ring and wait")
    assert await door.screen.text() == ScreenText(enabled=True, content="Ring and wait")
    await door.screen.set_text(enabled=False)
    assert await door.screen.text() == ScreenText(enabled=False, content="Ring and wait")
    device.responders["/ISAPI/Publish/TerminalMgr/CustomText"] = lambda method, body: web.Response(
        text=OK if method == "PUT" else json.dumps({"CustomText": {"enabled": False, "content": ""}}),
        content_type="application/json",
    )
    with pytest.raises(VerifyMismatch):
        await door.screen.set_text(content="ignored")


async def test_a_nested_value_the_device_does_not_keep(serve, session) -> None:
    device = FakeIsapiDevice("door_station")
    door = await opened(serve, session, device)
    path = "/ISAPI/VideoIntercom/SubModules/1/Configurations"
    kept = json.dumps({"SubModulesCfg": {"Backlight": {"brightness": 10}}})
    device.responders[path] = lambda method, body: web.Response(
        text=OK if method == "PUT" else kept, content_type="application/json"
    )
    with pytest.raises(VerifyMismatch):
        await patch_json_and_verify(
            door.link, f"{path}?format=json", "SubModulesCfg", {"Backlight/brightness": 3}
        )
    with pytest.raises(Unsupported):
        await patch_json_and_verify(
            door.link, f"{path}?format=json", "SubModulesCfg", {"Backlight/contrast": 3}
        )
    with pytest.raises(Unsupported):
        await patch_json_and_verify(
            door.link, f"{path}?format=json", "SubModulesCfg", {"Missing/x": 3}, skip_missing=True
        )


async def test_a_name_the_door_station_does_not_take(serve, session) -> None:
    device = FakeIsapiDevice("door_station")
    refused = "<ResponseStatus><statusCode>4</statusCode><subStatusCode>fileNameIncorrect</subStatusCode></ResponseStatus>"
    device.responders[PICTURES] = lambda method, body: web.Response(
        status=400, text=refused, content_type="application/xml"
    )
    door = await opened(serve, session, device)
    with pytest.raises(PictureRefused) as raised:
        await door.screen.add_picture("a-b", JPEG)
    assert raised.value.sub_status == "fileNameIncorrect"


async def test_an_added_picture_as_the_door_station_lists_it(serve, session) -> None:
    device = FakeIsapiDevice("door_station")
    listed = (
        "<MaterialList><Material><id>13</id><materialName>front.jpg</materialName>"
        "<StaticMaterial><staticMaterialType>picture</staticMaterialType><fileSize>99</fileSize>"
        "</StaticMaterial></Material></MaterialList>"
    )
    device.responders[PICTURES] = lambda method, body: web.Response(
        text="<ResponseStatus><ID>13</ID></ResponseStatus>" if method == "POST" else listed,
        content_type="application/xml",
    )
    device.responders[f"{PICTURES}/13/upload"] = lambda method, body: web.Response(
        text=OK, content_type="application/xml"
    )
    door = await opened(serve, session, device)
    assert await door.screen.add_picture("front", JPEG) == ScreenPicture(13, "front.jpg", 99)
