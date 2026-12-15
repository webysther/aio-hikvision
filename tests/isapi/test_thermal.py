"""A thermal camera: what it measures, its rules and settings, fire, ships, screening, its alerts.

No thermal camera was measured: the answers below are made up, with the fields such a camera
may send, and with the loose types devices use (numbers and flags as text, missing fields).
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta, timezone
from typing import TYPE_CHECKING, Any

import aiohttp
import pytest
from aiohttp import web

from aiohikvision.isapi.wire.faults import NotIsapi, Unreachable, Unsupported
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.models.thermal import (
    AlarmCondition,
    AlarmRule,
    AlertRegion,
    Area,
    BlackBody,
    BurnPrevention,
    Compensation,
    DifferenceAlarm,
    DistanceUnit,
    FireDetection,
    Limit,
    Measurement,
    MeasuringMode,
    PastTemperature,
    PictureInPicture,
    PixelTemperatures,
    Position,
    RuleKind,
    Screening,
    ScreeningResult,
    ScreeningRule,
    Ship,
    ShipCount,
    ShipDetection,
    ShipScene,
    TemperatureUnit,
    ThermalAlert,
    ThermalAlertType,
    ThermalFeature,
    ThermalFunction,
    ThermometrySettings,
)
from aiohikvision.parsers import thermal as parsers
from aiohikvision.services import thermal as services
from aiohikvision.services.thermal import Thermal
from aiohikvision.services.write import VerifyMismatch
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

    type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]

CHANNEL = "/ISAPI/Thermal/channels/2"
OK = "<ResponseStatus><statusCode>1</statusCode><subStatusCode>ok</subStatusCode></ResponseStatus>"

THERMOMETRY = f"{CHANNEL}/thermometry/basicParam"
THERMOMETRY_DOCUMENT = """<ThermometryBasicParam version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">
<id>2</id><enabled>true</enabled><streamOverlay>true</streamOverlay><pictureOverlay>false</pictureOverlay>
<temperatureRange>-4-302</temperatureRange><temperatureUnit>degreeFahrenheit</temperatureUnit>
<emissivity>0.96</emissivity><distanceUnit>meter</distanceUnit><enviroTemperature>20</enviroTemperature>
<enviroHumidity>50</enviroHumidity><distance>30</distance><reflectiveEnable>false</reflectiveEnable>
<reflectiveTemperature>20.0</reflectiveTemperature><alert>120.0</alert><alarm>140.0</alarm>
<thermalOpticalTransmittance>1.000</thermalOpticalTransmittance>
<externalOpticsWindowCorrection>20.0</externalOpticsWindowCorrection>
<alertFilteringTime>0</alertFilteringTime><alarmFilteringTime>5</alarmFilteringTime>
<emissivityMode>customsettings</emissivityMode><toleranceTemperature>3.0</toleranceTemperature>
<vendorThing>kept</vendorThing></ThermometryBasicParam>"""
SETTINGS = ThermometrySettings(
    channel=2,
    enabled=True,
    unit=TemperatureUnit.FAHRENHEIT,
    temperature_range="-4-302",
    emissivity=0.96,
    emissivity_mode="customsettings",
    distance=30,
    distance_unit=DistanceUnit.METER,
    reflection=False,
    reflected_temperature=20.0,
    environment_temperature=20,
    humidity=50,
    transmittance=1.0,
    window_temperature=20.0,
    pre_alarm=120.0,
    alarm=140.0,
    tolerance=3.0,
    pre_alarm_delay=0,
    alarm_delay=5,
    stream_overlay=True,
    picture_overlay=False,
)

POINT_RULE = """<ThermometryRegion><id>1</id><enabled>true</enabled><name>REDACTED</name>
<emissivity>0.96</emissivity><distance>30</distance><reflectiveEnable>false</reflectiveEnable>
<type>point</type><Point><TempValue>36.5</TempValue><CalibratingCoordinates><positionX>500</positionX>
<positionY>400</positionY></CalibratingCoordinates></Point><distanceUnit>feet</distanceUnit>
</ThermometryRegion>"""
AREA_RULE = """<ThermometryRegion><id>2</id><enabled>false</enabled><name/><type>region</type>
<PupilParam><Region><RegionCoordinatesList/></Region></PupilParam>
<Region><highestTempValue>80.1</highestTempValue><lowestTempValue>20.2</lowestTempValue>
<averageTempValue>40.3</averageTempValue><diffTempValue>59.9</diffTempValue><RegionCoordinatesList>
<RegionCoordinates><positionX>0</positionX><positionY>0</positionY></RegionCoordinates>
<RegionCoordinates><positionX>100</positionX><positionY>0</positionY></RegionCoordinates>
<RegionCoordinates><positionX>100</positionX><positionY>100</positionY></RegionCoordinates>
</RegionCoordinatesList></Region></ThermometryRegion>"""
LINE_RULE = """<ThermometryRegion><id>3</id><type>line</type><Line><highestTempValue>50</highestTempValue>
<RegionCoordinatesList><RegionCoordinates><positionX>1</positionX><positionY>2</positionY></RegionCoordinates>
<RegionCoordinates><positionX>3</positionX><positionY>4</positionY></RegionCoordinates>
</RegionCoordinatesList></Line></ThermometryRegion>"""
PRESET = f"""<ThermometryScene><id>1</id><normalizedScreenSize><normalizedScreenWidth>1000</normalizedScreenWidth>
<normalizedScreenHeight>1000</normalizedScreenHeight></normalizedScreenSize><ThermometryRegionList>
{POINT_RULE}{AREA_RULE}{LINE_RULE}<ThermometryRegion><name>no id</name></ThermometryRegion>
</ThermometryRegionList></ThermometryScene>"""

ALARMS = f"{CHANNEL}/thermometry/1/alarmRules"
ALARMS_DOCUMENT = """<ThermometryAlarmRule><ThermometryAlarmModeList>
<ThermometryAlarmMode><id>1</id><enabled>false</enabled><name>REDACTED</name><rule>averageGreater</rule>
<alert>50.0</alert><alarm>55.0</alarm></ThermometryAlarmMode>
<ThermometryAlarmMode><id>2</id><enabled>true</enabled><rule>sideways</rule><alert>60.0</alert><alarm>65.0</alarm>
<threshold>1.0</threshold><alertFilteringTime>3</alertFilteringTime><alarmFilteringTime>6</alarmFilteringTime>
</ThermometryAlarmMode><ThermometryAlarmMode><enabled>true</enabled></ThermometryAlarmMode>
</ThermometryAlarmModeList><TemperatureDifferenceComparisonList><TemperatureDifferenceComparison>
<id>1</id><enabled>false</enabled><ruleID1>1</ruleID1><ruleID2>2</ruleID2><rule>highestGreater</rule>
<temperatureDifference>10.0</temperatureDifference></TemperatureDifferenceComparison>
</TemperatureDifferenceComparisonList></ThermometryAlarmRule>"""

LIVE = f"{CHANNEL}/thermometry/realTimethermometry/rules"
POINT_MEASURED: dict[str, Any] = {
    "relativeTime": 1,
    "absTime": 2,
    "ruleName": "REDACTED",
    "ruleID": "1",
    "ruleCalibType": 0,
    "presetNo": 1,
    "PointThermCfg": {"temperature": 97.7, "Point": {"positionX": 0.5, "positionY": 0.5}},
    "thermometryUnit": 1,
    "dataType": 0,
    "isFreezedata": "false",
    "centerPointTemperature": 90.1,
    "highestPointTemperature": 99.9,
    "lowestPointTemperature": 32,
}
AREA_MEASURED: dict[str, Any] = {
    "ruleID": 2,
    "ruleCalibType": 1,
    "LinePolygonThermCfg": {
        "MaxTemperature": "80.1",
        "MinTemperature": 20.2,
        "AverageTemperature": 40.3,
        "TemperatureDiff": 59.9,
    },
    "thermometryUnit": 0,
    "HighestPoint": {"positionX": 0.25, "positionY": 0},
    "LowestPoint": {"positionX": 0.75},
}
POINT_MEASUREMENT = Measurement(
    rule_id=1,
    unit=TemperatureUnit.FAHRENHEIT,
    kind=RuleKind.POINT,
    name="REDACTED",
    preset=1,
    temperature=97.7,
    center_point=90.1,
    highest_point=99.9,
    lowest_point=32.0,
    frozen=False,
)
AREA_MEASUREMENT = Measurement(
    rule_id=2,
    unit=TemperatureUnit.CELSIUS,
    kind=RuleKind.AREA,
    maximum=80.1,
    minimum=20.2,
    average=40.3,
    difference=59.9,
    hottest=Position(0.25, 0),
)


@pytest.fixture
async def device(serve: Serve) -> AsyncIterator[tuple[FakeIsapiDevice, Thermal]]:
    """Give a fake device, and the thermal service on its link."""
    fake = FakeIsapiDevice()
    server = await serve(fake)
    async with aiohttp.ClientSession() as session:
        link = IsapiLink(session, Endpoint("127.0.0.1", server.port or 0), fake.username, fake.password)
        yield fake, Thermal(link)


def multipart(*parts: tuple[str, bytes]) -> bytes:
    """Return parts (their content type and body) as a camera sends them."""
    return b"".join(
        b"--boundary\r\nContent-Type: %s\r\nContent-Length: %d\r\n\r\n%s\r\n"
        % (content_type.encode(), len(body), body)
        for content_type, body in parts
    )


def answer(body: bytes, content_type: str = "multipart/form-data; boundary=boundary") -> Callable[..., Any]:
    """Return a responder of the fake device that always gives a body."""
    return lambda _method, _body: web.Response(body=body, headers={"Content-Type": content_type})


# ------------------------------------------------------------------- what it has


async def test_a_device_without_anything_thermal(device: tuple[FakeIsapiDevice, Thermal]) -> None:
    """Every read gives None or nothing, and every write raises ``Unsupported``."""
    fake, thermal = device
    since = datetime(2026, 1, 1, tzinfo=UTC)
    for missing in (
        await thermal.features(),
        await thermal.function(2),
        await thermal.mode(2),
        await thermal.preset(1, 2),
        await thermal.thermometry(2),
        await thermal.fire_detection(2),
        await thermal.burn_prevention(2),
        await thermal.picture_in_picture(2),
        await thermal.screening(2),
        await thermal.screening_result(1, 2),
        await thermal.compensation(2),
        await thermal.black_body(2),
        await thermal.ship_detection(2),
        await thermal.ship_count(1, 2),
        await thermal.pixel_temperatures(2),
    ):
        assert missing is None
    fake.responders[f"{CHANNEL}/historyTemperature"] = lambda _method, _body: web.Response(
        status=403, text="<ResponseStatus><subStatusCode>notSupport</subStatusCode></ResponseStatus>"
    )
    for empty in (
        await thermal.measurements(2),
        await thermal.preset_measurements(1, 2),
        await thermal.history(1, since, (1,), 2),
        await thermal.alarm_rules(1, 2),
        await thermal.difference_alarms(1, 2),
        await thermal.screening_rules(2),
        await thermal.ship_scenes(2),
    ):
        assert empty == ()
    assert await thermal.limits(ThermalFeature.FIRE_DETECTION, 2) == {}
    fake.writes.clear()
    with pytest.raises(Unsupported):
        await thermal.change_fire_detection(2, enabled=True)
    with pytest.raises(Unsupported):
        await thermal.change_ship_detection(2, enabled=True)
    assert fake.writes == []


async def test_what_a_camera_says_it_does(device: tuple[FakeIsapiDevice, Thermal]) -> None:
    fake, thermal = device
    fake.documents[parsers.THERMAL_CAPABILITIES] = (
        "<ThermalCap><isSupportThermometry>true</isSupportThermometry>"
        "<isSupportFireDetection>false</isSupportFireDetection>"
        "<isSupportBurningPrevention>true</isSupportBurningPrevention></ThermalCap>"
    )
    fake.documents[f"{CHANNEL}/thermIntell"] = (
        "<ThermIntell><intellType>fireDetection</intellType></ThermIntell>"
    )
    fake.documents[f"{CHANNEL}/thermometryMode"] = "<ThermometryMode><mode>normal</mode></ThermometryMode>"
    assert await thermal.features() == frozenset({ThermalFeature.THERMOMETRY, ThermalFeature.BURN_PREVENTION})
    assert await thermal.function(2) is ThermalFunction.FIRE_DETECTION
    assert await thermal.mode(2) is MeasuringMode.NORMAL
    await thermal.set_mode(MeasuringMode.EXPERT, 2)
    assert await thermal.mode(2) is MeasuringMode.EXPERT


async def test_what_its_settings_take(device: tuple[FakeIsapiDevice, Thermal]) -> None:
    """A choice reads as the values of the model; a setting without a range is left out."""
    fake, thermal = device
    fake.documents[f"{THERMOMETRY}/capabilities"] = (
        '<ThermometryBasicParam><temperatureUnit opt="degreeCentigrade,degreeFahrenheit,degreeRankine"/>'
        '<temperatureRange opt="-20-150,0-550"/><emissivity min="0.01" max="1.00"/><alarm min="" max=""/>'
        "<distance/></ThermometryBasicParam>"
    )
    assert await thermal.limits(ThermalFeature.THERMOMETRY, 2) == {
        "unit": Limit(("celsius", "fahrenheit", "other")),
        "temperature_range": Limit(("-20-150", "0-550")),
        "emissivity": Limit((), 0.01, 1.0),
    }
    assert await thermal.limits(ThermalFeature.HISTORY, 2) == {}


# -------------------------------------------------------------------- settings


async def test_the_settings_of_the_thermometry(device: tuple[FakeIsapiDevice, Thermal]) -> None:
    fake, thermal = device
    fake.documents[THERMOMETRY] = THERMOMETRY_DOCUMENT
    assert await thermal.thermometry(2) == SETTINGS
    await thermal.change_thermometry(2, unit=TemperatureUnit.CELSIUS, emissivity=0.9, stream_overlay=False)
    assert fake.writes[-1][:2] == ("PUT", THERMOMETRY)
    # Only what was asked changed: the rest is as the camera wrote it, what nobody knows included
    assert fake.writes[-1][2] == (
        THERMOMETRY_DOCUMENT.replace("degreeFahrenheit", "degreeCentigrade")
        .replace("<emissivity>0.96", "<emissivity>0.9")
        .replace("<streamOverlay>true", "<streamOverlay>false")
    )


async def test_a_change_that_cannot_be_made(device: tuple[FakeIsapiDevice, Thermal]) -> None:
    """Nothing is written when it names nothing, a value without a word, or a missing setting."""
    fake, thermal = device
    fake.documents[THERMOMETRY] = (
        "<ThermometryBasicParam><temperatureUnit>degreeKelvin</temperatureUnit></ThermometryBasicParam>"
    )
    with pytest.raises(ValueError, match="at least one"):
        await thermal.change_thermometry(2)
    with pytest.raises(ValueError, match="at least one"):
        await thermal.change_ship_detection(2)
    with pytest.raises(ValueError, match="temperatureUnit"):
        await thermal.change_thermometry(2, unit=TemperatureUnit.OTHER)
    with pytest.raises(Unsupported, match="emissivity"):
        await thermal.change_thermometry(2, emissivity=0.5)
    assert fake.writes == []


@pytest.mark.parametrize(
    ("kept", "taken"),
    [("0.90", True), ("0.96", False), (None, True)],
    ids=["same_number", "old_value", "no_longer_shown"],
)
async def test_a_change_is_read_back(
    device: tuple[FakeIsapiDevice, Thermal], kept: str | None, taken: bool
) -> None:
    """The camera answers 200; what it reads back tells whether it took the value."""
    fake, thermal = device
    before = "<ThermometryBasicParam><emissivity>0.96</emissivity></ThermometryBasicParam>"
    after = before.replace(
        "<emissivity>0.96</emissivity>", f"<emissivity>{kept}</emissivity>" if kept else "<id>2</id>"
    )
    answers = iter([before, OK, after])
    fake.responders[THERMOMETRY] = lambda _method, _body: web.Response(text=next(answers))
    if taken:
        await thermal.change_thermometry(2, emissivity=0.9)
    else:
        with pytest.raises(VerifyMismatch) as raised:
            await thermal.change_thermometry(2, emissivity=0.9)
        assert raised.value.element == "emissivity"


async def test_an_answer_that_is_not_xml(device: tuple[FakeIsapiDevice, Thermal]) -> None:
    fake, thermal = device
    answers = iter(["<ThermometryMode><mode>normal</mode></ThermometryMode>", OK, "not xml"])
    fake.responders[f"{CHANNEL}/thermometryMode"] = lambda _method, _body: web.Response(text=next(answers))
    with pytest.raises(NotIsapi):
        await thermal.set_mode(MeasuringMode.EXPERT, 2)


async def test_fire_burn_prevention_and_picture_in_picture(device: tuple[FakeIsapiDevice, Thermal]) -> None:
    fake, thermal = device
    fake.documents[f"{CHANNEL}/fireDetection"] = (
        "<FireDetection><enabled>false</enabled><sensitivity>50</sensitivity><fireComfirmTime>2</fireComfirmTime>"
        "<fireRegionOverlay>1</fireRegionOverlay><detectionMode>singleFarme</detectionMode>"
        "<AlarmStrategy><strategyType>any</strategyType></AlarmStrategy>"
        "<SmokeDetection><enabled>false</enabled><sensitivity>40</sensitivity></SmokeDetection></FireDetection>"
    )
    fake.documents[f"{CHANNEL}/burningPrevention"] = (
        "<BurningPrevention><enabled>true</enabled><mode>automatic</mode><closedDuration>10</closedDuration>"
        "<shutterStatus>open</shutterStatus><protectionMode>shutterClose</protectionMode>"
        "<burningRecoveryEnabled>yes?</burningRecoveryEnabled></BurningPrevention>"
    )
    fake.documents[f"{CHANNEL}/pip"] = (
        "<ThermalPip><enabled>true</enabled><pipMode>fusion</pipMode><overlapType>thermalOverlapVisible</overlapType>"
        "<transparency>10</transparency><imageFusionRatio>75</imageFusionRatio><borderFusionRatio>100"
        "</borderFusionRatio><distance>2.5</distance></ThermalPip>"
    )
    assert await thermal.fire_detection(2) == FireDetection(
        2, False, 50, 2, "singleFarme", "any", False, 40, True
    )
    assert await thermal.burn_prevention(2) == BurnPrevention(
        2, True, "automatic", "shutterClose", 10, "open", None, None
    )
    assert await thermal.picture_in_picture(2) == PictureInPicture(
        2, True, "fusion", "thermalOverlapVisible", 10, 75, 100, 2.5
    )
    await thermal.change_fire_detection(2, smoke=True)
    changed = await thermal.fire_detection(2)
    assert changed is not None
    assert (changed.enabled, changed.smoke) == (False, True)
    await thermal.change_burn_prevention(2, closed_for=20)
    assert "<closedDuration>20</closedDuration>" in fake.writes[-1][2]
    await thermal.change_picture_in_picture(2, mode="normal")
    assert "<pipMode>normal</pipMode>" in fake.writes[-1][2]


# ----------------------------------------------------------------------- rules


async def test_the_rules_of_a_preset(device: tuple[FakeIsapiDevice, Thermal]) -> None:
    fake, thermal = device
    fake.documents[f"{CHANNEL}/thermometry/1"] = PRESET
    preset = await thermal.preset(1, 2)
    assert preset is not None
    assert (preset.id, preset.width, preset.height) == (1, 1000, 1000)
    point, area, line = preset.rules
    assert (point.kind, point.points, point.temperature) == (RuleKind.POINT, (Position(500, 400),), 36.5)
    assert (point.enabled, point.emissivity, point.distance_unit) == (True, 0.96, DistanceUnit.FEET)
    assert area.points == (Position(0, 0), Position(100, 0), Position(100, 100))
    assert (area.maximum, area.minimum, area.average, area.difference) == (80.1, 20.2, 40.3, 59.9)
    assert (area.enabled, area.name) == (False, None)
    assert (line.kind, line.maximum, line.points) == (RuleKind.LINE, 50.0, (Position(1, 2), Position(3, 4)))


@pytest.mark.parametrize(
    ("rule", "points"),
    [
        (POINT_RULE, (Position(10, 20),)),
        (LINE_RULE, (Position(5, 6), Position(7, 8))),
        # A camera that has no section for lines
        (LINE_RULE.replace("Line>", "Region>"), (Position(5, 6), Position(7, 8))),
        (AREA_RULE, (Position(0, 0), Position(9, 0), Position(9, 9), Position(0, 9))),
    ],
    ids=["point", "line", "line_as_region", "area"],
)
async def test_a_rule_drawn_anew(
    device: tuple[FakeIsapiDevice, Thermal], rule: str, points: tuple[Position, ...]
) -> None:
    fake, thermal = device
    path = f"{CHANNEL}/thermometry/1/regions/7"
    fake.documents[path] = rule
    await thermal.change_rule(1, 7, 2, points=points)
    assert parsers.parse_points(parse(fake.documents[path])) == points
    assert fake.documents[path].count("<PupilParam>") == rule.count("<PupilParam>")


async def test_a_rule_that_cannot_be_changed_so(device: tuple[FakeIsapiDevice, Thermal]) -> None:
    fake, thermal = device
    path = f"{CHANNEL}/thermometry/1/regions/1"
    fake.documents[path] = POINT_RULE
    with pytest.raises(ValueError, match="2 points"):
        await thermal.change_rule(1, 1, 2, points=(Position(1, 1), Position(2, 2)))
    fake.documents[path] = AREA_RULE
    with pytest.raises(ValueError, match="1 points"):
        await thermal.change_rule(1, 1, 2, points=(Position(1, 1),))
    fake.documents[path] = "<ThermometryRegion><type>circle</type></ThermometryRegion>"
    with pytest.raises(Unsupported, match="cannot be drawn"):
        await thermal.change_rule(1, 1, 2, points=(Position(1, 1),))
    fake.documents[path] = "<ThermometryRegion><type>line</type></ThermometryRegion>"
    with pytest.raises(Unsupported, match="RegionCoordinatesList"):
        await thermal.change_rule(1, 1, 2, points=(Position(1, 1), Position(2, 2)))
    assert fake.writes == []
    # The settings and the points in one write
    fake.documents[path] = POINT_RULE
    await thermal.change_rule(1, 1, 2, points=(Position(1, 2),), name="Boiler & <co>", enabled=False)
    assert len(fake.writes) == 1
    # A camera that answers 200 and keeps the old points
    fake.responders[path] = lambda method, _body: web.Response(text=OK if method == "PUT" else POINT_RULE)
    with pytest.raises(VerifyMismatch):
        await thermal.change_rule(1, 1, 2, points=(Position(1, 2),))


async def test_the_alarms_of_the_rules(device: tuple[FakeIsapiDevice, Thermal]) -> None:
    """The second alarm changes alone, though the first lacks elements it has."""
    fake, thermal = device
    fake.documents[ALARMS] = ALARMS_DOCUMENT
    assert await thermal.alarm_rules(1, 2) == (
        AlarmRule(1, False, "REDACTED", AlarmCondition.AVERAGE_ABOVE, 50.0, 55.0),
        AlarmRule(2, True, None, AlarmCondition.OTHER, 60.0, 65.0, 1.0, 3, 6),
    )
    assert await thermal.difference_alarms(1, 2) == (
        DifferenceAlarm(1, False, (1, 2), AlarmCondition.HIGHEST_ABOVE, 10.0),
    )
    await thermal.change_alarm_rule(
        1, 2, 2, alarm=70.5, condition=AlarmCondition.DIFFERENCE_BELOW, threshold=2.0
    )
    assert fake.writes[-1][2] == (
        ALARMS_DOCUMENT.replace("65.0", "70.5")
        .replace("sideways", "diffTempLess")
        .replace("<threshold>1.0", "<threshold>2.0")
        # The spaces around the elements of the item changed are not kept
        .replace("</alarmFilteringTime>\n", "</alarmFilteringTime>")
    )
    await thermal.change_difference_alarm(1, 1, 2, enabled=True, difference=12.0)
    alarm = (await thermal.difference_alarms(1, 2))[0]
    assert (alarm.enabled, alarm.difference) == (True, 12.0)
    with pytest.raises(Unsupported, match="ThermometryAlarmMode 9"):
        await thermal.change_alarm_rule(1, 9, 2, alarm=70.5)
    with pytest.raises(Unsupported, match="threshold"):
        await thermal.change_alarm_rule(1, 1, 2, threshold=2.0)
    # A list that no longer has the alarm is not checked
    answers = iter([ALARMS_DOCUMENT, OK, "<ThermometryAlarmRule/>"])
    fake.responders[ALARMS] = lambda _method, _body: web.Response(text=next(answers))
    await thermal.change_alarm_rule(1, 1, 2, alarm=70.5)


# ---------------------------------------------------------------- temperatures


async def test_what_the_rules_measure_now(device: tuple[FakeIsapiDevice, Thermal]) -> None:
    fake, thermal = device
    uploads = {"ThermometryUploadList": {"ThermometryUpload": [POINT_MEASURED, AREA_MEASURED]}}
    fake.responders[LIVE] = answer(multipart(("application/json", json.dumps(uploads).encode())))
    assert await thermal.measurements(2) == (POINT_MEASUREMENT, AREA_MEASUREMENT)
    one = json.dumps({"ThermometryUpload": AREA_MEASURED}).encode()
    fake.responders[f"{LIVE}/2"] = answer(one, "application/json")
    assert await thermal.measurements(2, 2) == (AREA_MEASUREMENT,)
    assert fake.requests[-1] == ("GET", f"{LIVE}/2?format=json")
    # An answer that ends without a measurement
    fake.responders[LIVE] = answer(multipart(("image/jpeg", b"\xff\xd8"), ("application/json", b"{}")))
    assert await thermal.measurements(2) == ()


async def test_a_camera_that_goes_on_measuring(
    device: tuple[FakeIsapiDevice, Thermal], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each measurement is given as it comes, and a camera that never sends one is given up on."""
    fake, thermal = device
    part = multipart(("application/json", json.dumps({"ThermometryUpload": AREA_MEASURED}).encode()))
    fake.responders[LIVE] = answer(part * 2)
    assert [answers async for answers in thermal.watch_measurements(2)] == [(AREA_MEASUREMENT,)] * 2
    monkeypatch.setattr(services, "MEASUREMENT_TIMEOUT", 0.0)
    with pytest.raises(Unreachable, match="in time"):
        await thermal.measurements(2)


async def test_measurements_cut_short(
    device: tuple[FakeIsapiDevice, Thermal], monkeypatch: pytest.MonkeyPatch
) -> None:
    fake, thermal = device
    fake.responders[LIVE] = answer(b"{}", "application/json")
    assert await thermal.measurements(2) == ()  # signed in: the next answer read is the camera's

    async def broken(_response: aiohttp.ClientResponse) -> bytes:
        raise aiohttp.ClientPayloadError

    monkeypatch.setattr(aiohttp.ClientResponse, "read", broken)
    with pytest.raises(Unreachable, match="stopped"):
        _ = [answers async for answers in thermal.watch_measurements(2)]


async def test_what_the_rules_of_a_preset_measure(device: tuple[FakeIsapiDevice, Thermal]) -> None:
    fake, thermal = device
    info = {
        "id": "4",
        "maxTemperature": "41.5",
        "minTemperature": 20,
        "averageTemperature": 30.5,
        "MaxTemperaturePoint": {"positionX": "0.1", "positionY": "0.2"},
        "MinTemperaturePoint": {"positionX": 0.3, "positionY": 0.4},
        "isFreezedata": True,
    }
    document = {
        "ThermometryRulesTemperatureInfoList": {"ThermometryRulesTemperatureInfo": [info, {"id": ""}]}
    }
    fake.documents[f"{CHANNEL}/thermometry/1/rulesTemperatureInfo?format=json"] = json.dumps(document)
    assert await thermal.preset_measurements(1, 2) == (
        Measurement(
            rule_id=4,
            unit=TemperatureUnit.CELSIUS,
            preset=1,
            maximum=41.5,
            minimum=20.0,
            average=30.5,
            hottest=Position(0.1, 0.2),
            coldest=Position(0.3, 0.4),
            frozen=True,
        ),
    )


async def test_what_it_measured_before(device: tuple[FakeIsapiDevice, Thermal]) -> None:
    fake, thermal = device
    fake.responders[f"{CHANNEL}/historyTemperature"] = answer(
        b"<HistoryTemperatureResult><thermometryUnit>kelvin</thermometryUnit><RuleInfoList><RuleInfo>"
        b"<ruleId>1</ruleId><TempInfoList><TempInfo><time>2026-01-01T10:00:00+02:00</time><tempValue>300.5"
        b"</tempValue></TempInfo><TempInfo><time>2026-01-01T10:01:00</time><tempValue>301</tempValue></TempInfo>"
        b"<TempInfo><time>later</time><tempValue>1</tempValue></TempInfo>"
        b"<TempInfo><time>2026-01-01T10:02:00</time><tempValue>nan</tempValue></TempInfo></TempInfoList>"
        b"</RuleInfo><RuleInfo><TempInfoList/></RuleInfo></RuleInfoList></HistoryTemperatureResult>",
        "application/xml",
    )
    zone = timezone(timedelta(hours=2))
    past = await thermal.history(3, datetime(2026, 1, 1, 9, tzinfo=zone), (1, 2), 2)
    assert past == (
        PastTemperature(1, datetime(2026, 1, 1, 10, tzinfo=zone), 300.5, TemperatureUnit.KELVIN),
        # Without an offset, as the camera wrote it
        PastTemperature(1, datetime(2026, 1, 1, 10, 1), 301.0, TemperatureUnit.KELVIN),  # noqa: DTZ001
    )
    method, _, query = fake.writes[-1]
    assert method == "POST"
    assert "<id>3</id><startTime>2026-01-01T09:00:00+02:00</startTime>" in query
    assert "<RuleIdList><ruleId>1</ruleId><ruleId>2</ruleId></RuleIdList>" in query


async def test_a_picture_with_the_temperature_of_each_pixel(device: tuple[FakeIsapiDevice, Thermal]) -> None:
    """The temperatures are the bytes the camera sent, and a picture may be missing."""
    fake, thermal = device
    path = f"{CHANNEL}/thermometry/jpegPicWithAppendData"
    sizes = {
        "channel": 2,
        "jpegPicLen": 4,
        "jpegPicWidth": 2,
        "jpegPicHeight": 1,
        "p2pDataLen": 4,
        "isFreezedata": False,
        "temperatureDataLength": 2,
        "scale": 100,
        "offset": 0,
    }
    description = json.dumps({"JpegPictureWithAppendData": sizes}).encode()
    data = b"\x0d\x0a\x00\x0a"
    fake.responders[path] = answer(
        multipart(
            ("application/json", description),
            ("image/pjpeg", b"\xff\xd8"),
            ("application/octet-stream", data),
        )
    )
    assert await thermal.pixel_temperatures(2) == PixelTemperatures(
        data=data,
        value_size=2,
        data_size=4,
        scale=100.0,
        offset=0.0,
        width=2,
        height=1,
        frozen=False,
        pictures=(b"\xff\xd8",),
    )
    fake.responders[path] = answer(description, "application/json")
    with pytest.raises(NotIsapi, match="no temperatures"):
        await thermal.pixel_temperatures(2)


# ------------------------------------------------------------------- screening


async def test_the_screening_of_people(device: tuple[FakeIsapiDevice, Thermal]) -> None:
    fake, thermal = device
    fake.documents[f"{CHANNEL}/faceThermometry"] = (
        "<FaceThermometry><faceThermometryEnabled>true</faceThermometryEnabled><thermometrShowEnabled>false"
        "</thermometrShowEnabled><alarmEnabled>true</alarmEnabled><alarmIntervalTime>1.5</alarmIntervalTime>"
        "<mode>targeting</mode></FaceThermometry>"
    )
    rule = (
        "<ThermometryRegion><id>1</id><name>REDACTED</name><sensitivity>3</sensitivity><targetSpeed>4</targetSpeed>"
        "<alarmTemperature>37.5</alarmTemperature><alarmRule>highestGreater</alarmRule><Region>"
        "<RegionCoordinatesList><RegionCoordinates><positionX>1</positionX><positionY>2</positionY>"
        "</RegionCoordinates></RegionCoordinatesList></Region></ThermometryRegion>"
    )
    fake.documents[f"{CHANNEL}/faceThermometry/regions"] = (
        f"<FaceThermometryRegionList>{rule}<ThermometryRegion><name/></ThermometryRegion></FaceThermometryRegionList>"
    )
    fake.documents[f"{CHANNEL}/faceThermometry/regions/1"] = rule
    assert await thermal.screening(2) == Screening(2, True, "targeting", True, 1.5, False, None)
    await thermal.change_screening(2, enabled=False)
    assert "<faceThermometryEnabled>false</faceThermometryEnabled>" in fake.writes[-1][2]
    assert await thermal.screening_rules(2) == (
        ScreeningRule(
            id=1,
            name="REDACTED",
            sensitivity=3,
            target_speed=4,
            alarm_temperature=37.5,
            condition=AlarmCondition.HIGHEST_ABOVE,
            points=(Position(1, 2),),
        ),
    )
    await thermal.change_screening_rule(1, 2, alarm_temperature=38)
    assert fake.writes[-1][:2] == ("PUT", f"{CHANNEL}/faceThermometry/regions/1")
    assert "<alarmTemperature>38</alarmTemperature>" in fake.writes[-1][2]


async def test_what_the_screening_found(device: tuple[FakeIsapiDevice, Thermal]) -> None:
    """The result comes before its pictures, which are left out."""
    fake, thermal = device
    path = f"{CHANNEL}/faceThermometry/regions/1/detectionInfo"
    result = (
        b"<FaceThermDetectionInfo><id>1</id><name>REDACTED</name><time>2026-01-01T10:00:00Z</time>"
        b"<faceDetectionState>true</faceDetectionState><alarmTemperature>38.2</alarmTemperature>"
        b"<ruleTemperature>37.5</ruleTemperature><averageTemperature>36.9</averageTemperature>"
        b"<alarmRule>highestGreater</alarmRule></FaceThermDetectionInfo>"
    )
    fake.responders[path] = answer(multipart(("application/xml", result), ("image/pjpeg", b"\xff\xd8")))
    assert await thermal.screening_result(1, 2) == ScreeningResult(
        rule_id=1,
        name="REDACTED",
        time=datetime(2026, 1, 1, 10, tzinfo=UTC),
        face=True,
        temperature=38.2,
        limit=37.5,
        minimum=None,
        average=36.9,
        condition=AlarmCondition.HIGHEST_ABOVE,
    )
    fake.responders[path] = answer(b"<FaceThermDetectionInfo/>", "application/xml")
    assert await thermal.screening_result(1, 2) is None


async def test_the_compensation_and_the_black_body(device: tuple[FakeIsapiDevice, Thermal]) -> None:
    fake, thermal = device
    fake.documents[f"{CHANNEL}/bodyTemperatureCompensation"] = (
        "<BodyTemperatureCompensation><type>auto</type><ManualParam><compensationValue>0.5</compensationValue>"
        "<environmentalTemperature>25.0</environmentalTemperature><temperatureCompensation>false"
        "</temperatureCompensation></ManualParam><AutoParam><compensationValue>0.3</compensationValue>"
        "<smartCorrection>-0.2</smartCorrection><environmentalTemperature>24.5</environmentalTemperature>"
        "<temperatureCompensation>true</temperatureCompensation></AutoParam></BodyTemperatureCompensation>"
    )
    fake.documents[f"{CHANNEL}/blackBody"] = (
        "<ThermalBlackBody><emissivity>0.97</emissivity><distance>2.0</distance><temperature>35.0</temperature>"
        "<CentrePoint><CalibratingCoordinates><positionX>0</positionX><positionY>500</positionY>"
        "</CalibratingCoordinates></CentrePoint><enabled>true</enabled></ThermalBlackBody>"
    )
    assert await thermal.compensation(2) == Compensation(2, "auto", False, 0.5, 25.0, True, 0.3, -0.2, 24.5)
    await thermal.change_compensation(2, mode="manual", manual_value=-1.0)
    changed = await thermal.compensation(2)
    assert changed is not None
    assert (changed.mode, changed.manual_value, changed.automatic_value) == ("manual", -1.0, 0.3)
    assert await thermal.black_body(2) == BlackBody(2, True, 35.0, 0.97, 2.0, Position(0, 500))
    await thermal.change_black_body(2, temperature=36.5)
    assert "<temperature>36.5</temperature>" in fake.writes[-1][2]


# ----------------------------------------------------------------------- ships


async def test_the_ships(device: tuple[FakeIsapiDevice, Thermal]) -> None:
    fake, thermal = device
    ships = f"{CHANNEL}/shipsDetection"
    basic = {
        "enabled": True,
        "horizontalHeight": 12.5,
        "displayShipInfoOnStreamEnabled": False,
        "backToSceneTime": 15,
    }
    fake.documents[f"{ships}/basicParam?format=json"] = json.dumps({"basicParam": basic})
    assert await thermal.ship_detection(2) == ShipDetection(2, True, False, 12.5, 15)
    # It has no advanced settings: nothing is written to them
    with pytest.raises(Unsupported):
        await thermal.change_ship_detection(2, sensitivity=2)
    thermal.link.unsupported.clear()
    advanced = {"targetDetectionThreshold": "3", "targetGenerationSpeed": 3}
    fake.documents[f"{ships}/advanceParam?format=json"] = json.dumps({"advanceParam": advanced})
    await thermal.change_ship_detection(2, overlay=True, sensitivity=2)
    assert [path for _, path, _ in fake.writes] == [
        f"{ships}/basicParam?format=json",
        f"{ships}/advanceParam?format=json",
    ]
    assert await thermal.ship_detection(2) == ShipDetection(2, True, True, 12.5, 15, 2, 3)

    scenes = {
        "ShipsDetectionSceneList": [{"ShipsDetectionScene": {"sid": 1, "sceneName": "REDACTED"}}, {"x": 1}]
    }
    fake.documents[f"{ships}?format=json"] = json.dumps(scenes)
    assert await thermal.ship_scenes(2) == (ShipScene(1, "REDACTED"),)
    count = {
        "sid": 1,
        "upShipsCount": 2,
        "downShipsCount": 3,
        "leftShipsCount": 0,
        "totalCount": "5",
        "beginTime": "",
    }
    fake.documents[f"{ships}/1/shipsDetectionCount?format=json"] = json.dumps({"ShipsDetectionCount": count})
    assert await thermal.ship_count(1, 2) == ShipCount(1, 5, 2, 3, 0, None, None)


# ---------------------------------------------------------------------- alerts

CORNERS = "".join(
    f"<RegionCoordinates><positionX>{x}</positionX><positionY>{y}</positionY></RegionCoordinates>"
    for x, y in ((1, 2), (3, 4), (5, 6))
)
POINTS = (Position(1, 2), Position(3, 4), Position(5, 6))


def alert_xml(event: str, entry: str, state: str = "active") -> str:
    """Return the XML of an alert with one region."""
    return (
        f"<EventNotificationAlert><channelID>2</channelID><dateTime>2026-01-01T10:00:00+00:00</dateTime>"
        f"<eventType>{event}</eventType><eventState>{state}</eventState><DetectionRegionList>"
        f"<DetectionRegionEntry>{entry}</DetectionRegionEntry></DetectionRegionList></EventNotificationAlert>"
    )


@pytest.mark.parametrize(
    ("event", "condition", "expected"),
    [
        ("TMA", "", (ThermalAlertType.ALARM, None)),
        (
            "TMPA",
            "<ruleType>lowest temp is lower than</ruleType><alarmRuleTemperature>45</alarmRuleTemperature>",
            (ThermalAlertType.PRE_ALARM, AlarmCondition.LOWEST_BELOW),
        ),
    ],
)
def test_the_alert_of_a_temperature(event: str, condition: str, expected: tuple[Any, Any]) -> None:
    entry = (
        f"<regionID>3</regionID><RegionCoordinatesList>{CORNERS}</RegionCoordinatesList><{event}>"
        "<thermometryUnit>fahrenheit</thermometryUnit><ruleTemperature>50.0</ruleTemperature>"
        "<currTemperature>61.5</currTemperature><ruleCalibType>region</ruleCalibType><MaximumTemperaturePoint>"
        "<RegionCoordinates><positionX>7</positionX><positionY>8</positionY></RegionCoordinates>"
        f"</MaximumTemperaturePoint><presetNo>1</presetNo>{condition}</{event}>"
    )
    alert = parsers.parse_alert(parse(alert_xml(event, entry, "inactive")))
    assert alert == ThermalAlert(
        type=expected[0],
        active=False,
        channel=2,
        time=datetime(2026, 1, 1, 10, tzinfo=UTC),
        regions=(
            AlertRegion(
                id=3,
                kind=RuleKind.AREA,
                preset=1,
                unit=TemperatureUnit.FAHRENHEIT,
                temperature=61.5,
                limit=50.0,
                pre_alarm_limit=45.0 if condition else None,
                condition=expected[1],
                points=POINTS,
                hottest=Position(7, 8),
            ),
        ),
    )


def test_the_alert_of_a_difference() -> None:
    measured = {
        "thermometryUnit": "celsius",
        "ruleTemperatureDiff": 5.0,
        "currTemperatureDiff": 7.5,
        "ruleCalibType": "line",
        "alarmType": "MaxTemperature",
        "alarmRule": "greater",
    }
    corners = [{"RegionCoordinates": {"positionX": 0.1, "positionY": 0.2}}]
    entry = {"AlarmRuleList": [{"alarmID": 4, "RegionCoordinatesList": corners}], "TDA": measured}
    alert = parsers.parse_alert(
        {"eventType": "TDA", "dynChannelID": 33, "DetectionRegionList": [{"DetectionRegionEntry": entry}]}
    )
    assert alert == ThermalAlert(
        type=ThermalAlertType.DIFFERENCE,
        active=True,
        channel=33,
        regions=(
            AlertRegion(
                id=4,
                kind=RuleKind.LINE,
                unit=TemperatureUnit.CELSIUS,
                difference=7.5,
                difference_limit=5.0,
                condition=AlarmCondition.HIGHEST_ABOVE,
                points=(Position(0.1, 0.2),),
            ),
        ),
    )


def test_the_alert_of_an_interval() -> None:
    """Of the whole picture in the normal mode, of each rule in the expert mode."""
    interval = {"id": 1, "minTemperature": 35.0, "maxTemperature": 37.0}
    where = {"positionX": 0.5, "positionY": 0.6}
    normal = {"currTemperature": 36.0, "CurrTemperaturePoint": where, "TemperatureInterval": interval}
    event = {"eventType": "temperatureIntervalMeasurement", "eventState": "active"}

    def regions(measured: dict[str, Any]) -> tuple[AlertRegion, ...]:
        alert = parsers.parse_alert({**event, "TemperatureIntervalMeasurement": measured})
        assert alert is not None
        assert alert.type is ThermalAlertType.INTERVAL
        return alert.regions

    assert regions({"thermometryUnit": "celsius", "NormalMode": normal}) == (
        AlertRegion(
            unit=TemperatureUnit.CELSIUS, temperature=36.0, interval=(35.0, 37.0), hottest=Position(0.5, 0.6)
        ),
    )
    corner = {"Point": {"positionX": 0.1, "positionY": 0.2}}
    entries = [
        {"DetectionRegionEntry": {"id": 1, "name": "REDACTED", "type": "point", "Point": where}},
        {"DetectionRegionEntry": {"id": 2, "type": "line", "Line": [corner]}},
        {"DetectionRegionEntry": {"id": 3, "type": "blob", "Region": [corner], "TemperatureInterval": {}}},
    ]
    assert regions({"mode": "expert", "ExpertMode": {"DetectionRegionList": entries}}) == (
        AlertRegion(id=1, name="REDACTED", kind=RuleKind.POINT, points=(Position(0.5, 0.6),)),
        AlertRegion(id=2, kind=RuleKind.LINE, points=(Position(0.1, 0.2),)),
        AlertRegion(id=3, kind=RuleKind.OTHER, points=(Position(0.1, 0.2),)),
    )
    assert regions({}) == ()


def test_the_alert_of_a_fire() -> None:
    fire = (
        "<regionID>1</regionID><FireDetection><FireRegion><x>1</x><y>2</y><width>3</width>{height}</FireRegion>"
        "<HighestPoint><x>5</x><y>6</y></HighestPoint><temperatureUnit>celsius</temperatureUnit>"
        "<fireMaxTemperature>88</fireMaxTemperature><targetDistance>-1</targetDistance></FireDetection>"
    )
    seen = [
        parsers.parse_alert(parse(alert_xml("fireDetection", fire.format(height=height))))
        for height in ("<height>4</height>", "")
    ]
    assert [alert.regions[0].fire for alert in seen if alert] == [Area(1, 2, 3, 4), None]
    assert seen[0] is not None
    assert seen[0].type is ThermalAlertType.FIRE
    region = seen[0].regions[0]
    assert (region.temperature, region.unit, region.distance) == (88.0, TemperatureUnit.CELSIUS, -1)
    assert region.hottest == Position(5, 6)


def test_the_alerts_of_ships_and_of_the_camera_itself() -> None:
    ship = {"id": 7, "shipsLength": 20.5, "shipsHeight": 5, "shipsWidth": 6}
    entry = {"ShipsDetection": {"shipsInfoList": [{"shipsInfo": ship}]}}
    dredger = parsers.parse_alert(
        {
            "eventType": "dredgerDetection",
            "DetectionRegionList": [{"DetectionRegionEntry": entry}],
            "sid": 1,
            "sceneName": "REDACTED",
        }
    )
    assert dredger == ThermalAlert(
        type=ThermalAlertType.DREDGER,
        active=True,
        regions=(AlertRegion(ships=(Ship(7, 20.5, 5.0, 6.0),)),),
        scene=1,
        scene_name="REDACTED",
    )
    fault = parsers.parse_alert({"eventType": "thermalCalibrationFileException", "channelID": 1})
    assert fault == ThermalAlert(ThermalAlertType.CALIBRATION_FAULT, active=True, channel=1)


@pytest.mark.parametrize("document", [None, [], {}, {"eventType": "VMD"}, parse("<EventNotificationAlert/>")])
def test_what_is_no_thermal_alert(document: object) -> None:
    assert parsers.parse_alert(document) is None
