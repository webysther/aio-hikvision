"""The park action of a PTZ channel: what it offers, what it holds, and changing it."""

from __future__ import annotations

from typing import TYPE_CHECKING

import aiohttp
import pytest

from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.models.settings import SettingValue
from aiohikvision.services.settings import park
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

NS = 'version="2.0" xmlns="http://www.hikvision.com/ver20/XMLSchema"'
PATH = "/ISAPI/PTZCtrl/channels/1/parkaction"
CAPS_PATH = f"{PATH}/capabilities"
PRESETS_PATH = "/ISAPI/PTZCtrl/channels/1/presets"


def _park(action_type: str = "autoscan", number: str | None = "0") -> str:
    """A park action document, as a camera answers it; ``number`` None leaves its number out."""
    numbered = f"<ActionNum>{number}</ActionNum>" if number is not None else ""
    return (
        f"<ParkAction {NS}><enabled>true</enabled><Parktime>30</Parktime>"
        f"<Action><ActionType>{action_type}</ActionType>{numbered}</Action></ParkAction>"
    )


CAPS = f'<ParkAction {NS}><Parktime min="5" max="300"/><Action><ActionNum min="1" max="8"/></Action></ParkAction>'
PRESETS = (
    f"<PTZPresetList {NS}>"
    "<PTZPreset><enabled>true</enabled><id>2</id><presetName>Gate</presetName></PTZPreset>"
    "<PTZPreset><enabled>true</enabled><id>5</id><presetName/></PTZPreset>"
    "</PTZPresetList>"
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


def _camera(**documents: str) -> FakeIsapiDevice:
    """A PTZ camera answering ``documents`` (park, caps, presets), and refusing the rest."""
    paths = {"park": PATH, "caps": CAPS_PATH, "presets": PRESETS_PATH}
    return FakeIsapiDevice(profile="nvr", documents={paths[name]: text for name, text in documents.items()})


def test_capabilities_that_make_no_range_fall_back_to_the_web_interface() -> None:
    caps = parse(
        f'<ParkAction {NS}><Parktime min="5"/><Action><ActionType opt="preset"/>'
        '<ActionNum min="one" max="8"/></Action></ParkAction>'
    )
    found = park.parse_capabilities(parse(_park()), caps)
    assert (found["park_time"].minimum, found["park_time"].maximum) == park.DEFAULT_TIME
    assert (found["park_action_number"].minimum, found["park_action_number"].maximum) == park.DEFAULT_NUMBER
    # A single action type is no choice: the types of the web interface are offered.
    assert found["park_action_type"].options == park.DEFAULT_TYPES


def test_only_the_settings_the_document_has_are_offered() -> None:
    switch_only = parse(f"<ParkAction {NS}><enabled>true</enabled></ParkAction>")
    assert set(park.parse_capabilities(switch_only, None)) == {"park_action"}
    time_only = parse(f"<ParkAction {NS}><Parktime>30</Parktime></ParkAction>")
    assert set(park.parse_capabilities(time_only, None)) == {"park_time"}


def test_values_of_some_settings_and_of_a_document_without_them() -> None:
    document = parse(_park("preset", "3"))
    assert park.parse_values(document, {"park_action_number"}) == {
        "park_action_number": SettingValue("Action/ActionNum", "3")
    }
    assert set(park.parse_values(parse(_park(number=None)))) == {
        "park_action",
        "park_time",
        "park_action_type",
    }
    assert park.parse_values(None) == {}


def test_numbers_outside_what_the_device_reports_keep_those_of_the_web_interface() -> None:
    # A range that does not meet the patrols' 1-8 is no range for them.
    assert list(park.action_numbers("patrol", (20, 40), {})) == [str(n) for n in range(1, 9)]


async def test_reading_what_a_camera_offers(serve, session) -> None:
    link = await _link(serve, session, _camera(park=_park(), caps=CAPS))
    found = await park.read_capabilities(link, "1")
    assert set(found) == {"park_action", "park_time", "park_action_type", "park_action_number"}
    assert (found["park_time"].minimum, found["park_time"].maximum) == (5, 300)
    assert found["park_action_number"].maximum == 8
    values = await park.read_values(link, "1", {"park_time"})
    assert values == {"park_time": SettingValue("Parktime", "30")}


async def test_a_camera_without_a_park_action(serve, session) -> None:
    link = await _link(serve, session, _camera())
    assert await park.read_capabilities(link, "1") == {}
    assert await park.read_values(link, "1") is None


async def test_a_preset_after_a_scan_takes_the_first_preset(serve, session) -> None:
    device = _camera(park=_park("autoscan", "0"), presets=PRESETS)
    link = await _link(serve, session, device)
    await park.write(link, "1", "park_action_type", "Action/ActionType", "preset")
    written = device.writes[-1][2]
    assert "<ActionType>preset</ActionType><ActionNum>2</ActionNum>" in written


async def test_a_new_action_keeps_a_number_it_accepts(serve, session) -> None:
    device = _camera(park=_park("pattern", "3"), caps=CAPS)
    link = await _link(serve, session, device)
    await park.write(link, "1", "park_action_type", "Action/ActionType", "patrol")
    assert "<ActionType>patrol</ActionType><ActionNum>3</ActionNum>" in device.writes[-1][2]


async def test_a_scan_leaves_the_number_alone(serve, session) -> None:
    device = _camera(park=_park("preset", "4"))
    link = await _link(serve, session, device)
    await park.write(link, "1", "park_action_type", "Action/ActionType", "framescan")
    assert "<ActionType>framescan</ActionType><ActionNum>4</ActionNum>" in device.writes[-1][2]


async def test_an_action_without_a_number_is_sent_alone(serve, session) -> None:
    device = _camera(park=_park("autoscan", None))
    link = await _link(serve, session, device)
    await park.write(link, "1", "park_action_type", "Action/ActionType", "preset")
    written = device.writes[-1][2]
    assert "<ActionType>preset</ActionType>" in written
    assert "ActionNum" not in written


async def test_changing_the_park_time(serve, session) -> None:
    device = _camera(park=_park())
    link = await _link(serve, session, device)
    await park.write(link, "1", "park_time", "Parktime", "60")
    assert [(method, path) for method, path, _ in device.writes] == [("PUT", PATH)]
    assert "<Parktime>60</Parktime>" in device.writes[-1][2]
