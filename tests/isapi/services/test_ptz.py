# Copyright (c) 2026 yannik2480, MIT License
"""PTZ capabilities and presets."""

from __future__ import annotations

from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.models.settings import SettingValue
from aiohikvision.services.settings import park

NS = 'version="2.0" xmlns="http://www.hikvision.com/ver20/XMLSchema"'
CAPS = (
    f"<PTZChanelCap {NS}><ContinuousPanTiltSpace><XRange><Min>-100</Min><Max>100</Max></XRange>"
    "</ContinuousPanTiltSpace><ContinuousZoomSpace><XRange><Min>-100</Min><Max>100</Max>"
    "</XRange></ContinuousZoomSpace><maxPresetNum>300</maxPresetNum></PTZChanelCap>"
)
PRESETS = (
    f"<PTZPresetList {NS}>"
    "<PTZPreset><enabled>true</enabled><id>1</id><presetName>Gate</presetName></PTZPreset>"
    "<PTZPreset><enabled>true</enabled><id>2</id><presetName>Gate</presetName></PTZPreset>"
    "<PTZPreset><enabled>true</enabled><id>3</id><presetName/></PTZPreset>"
    "<PTZPreset><enabled>false</enabled><id>4</id><presetName>Unset</presetName></PTZPreset>"
    "</PTZPresetList>"
)


PARK = (
    f"<ParkAction {NS}><enabled>false</enabled><Parktime>30</Parktime>"
    "<Action><ActionType>preset</ActionType><ActionNum>1</ActionNum></Action></ParkAction>"
)
PARK_CAPS = (
    f'<ParkAction {NS}><enabled opt="true,false"/><Parktime min="5" max="300"/>'
    '<Action><ActionType opt="patrol,pattern,preset"/><ActionNum min="1" max="8"/></Action>'
    "</ParkAction>"
)


def test_park_action() -> None:
    found = park.parse_capabilities(parse(PARK), parse(PARK_CAPS))
    assert set(found) == {"park_action", "park_time", "park_action_type", "park_action_number"}
    assert (found["park_time"].minimum, found["park_time"].maximum) == (5, 300)
    assert found["park_action_type"].options == ("patrol", "pattern", "preset")
    assert found["park_action_number"].maximum == 8
    values = park.parse_values(parse(PARK))
    assert values["park_action_type"] == SettingValue("Action/ActionType", "preset")
    assert values["park_time"].value == "30"


def test_park_action_without_capabilities() -> None:
    found = park.parse_capabilities(parse(PARK), None)
    assert (found["park_time"].minimum, found["park_time"].maximum) == park.DEFAULT_TIME
    assert found["park_action_type"].options == park.DEFAULT_TYPES
    assert park.parse_capabilities(None, parse(PARK_CAPS)) == {}


def test_park_action_numbers() -> None:
    presets = {"1": "Gate", "3": "Preset 3"}
    assert park.action_numbers("preset", park.DEFAULT_NUMBER, presets) == presets
    assert list(park.action_numbers("preset", park.DEFAULT_NUMBER, {})) == [str(n) for n in range(1, 33)]
    assert list(park.action_numbers("patrol", park.DEFAULT_NUMBER, presets)) == [str(n) for n in range(1, 9)]
    assert list(park.action_numbers("Pattern", park.DEFAULT_NUMBER, {})) == ["1", "2", "3", "4"]
    # The device's range narrows the web interface numbers.
    assert list(park.action_numbers("preset", (1, 8), {})) == [str(n) for n in range(1, 9)]
    assert park.action_numbers("autoscan", park.DEFAULT_NUMBER, presets) == {}
    assert park.action_numbers(None, park.DEFAULT_NUMBER, presets) == {}
