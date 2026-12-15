"""Number plates and the barrier gate, with made-up answers: no such camera was tried."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime, timedelta, timezone
from typing import TYPE_CHECKING

import aiohttp
import pytest
from aiohttp import web

from aiohikvision.behaviours import Behaviours
from aiohikvision.isapi.wire.faults import DeviceRejected, Unsupported
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.models.plates import (
    GateCommand,
    GateRules,
    ListedPlate,
    PaintColor,
    PlateAlert,
    PlateList,
    PlatePicture,
    PlateRecognition,
    PlateRegion,
    TravelDirection,
    VehicleType,
)
from aiohikvision.parsers.plates import (
    PAGE,
    parse_capture,
    parse_gate_count,
    parse_gate_rules,
    parse_lists,
    parse_plate_alert,
    parse_recognition,
    parse_repeats,
)
from aiohikvision.services.media import Recordings
from aiohikvision.services.plates import Plates
from aiohikvision.services.write import VerifyMismatch
from tests.fakes import FakeIsapiDevice
from tests.fakes.isapi import anpr_xml, picture_part, xml_part

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]
type Plated = Callable[[FakeIsapiDevice], Awaitable[Plates]]

NS = 'version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema"'
LISTS = "/ISAPI/Traffic/channels/1/searchLPListAudit"
RECOGNITION = "/ISAPI/Traffic/channels/1/vehicleDetect"
REPEATS = "/ISAPI/Traffic/channels/1/licensePlate/filtration"
CAPTURE = "/ISAPI/Traffic/MNPR/channels/1"
SEARCH = "/ISAPI/ContentMgmt/search"
TIME = "/ISAPI/System/time"
CAMERA_GATE = "/ISAPI/ITC/Entrance/barrierGateCtrl"
TERMINAL_GATE = "/ISAPI/Parking/channels/1/barrierGate"
PLATE = "TEST 123"
SETTINGS = (
    f"<VehicleDetectCfg {NS}><enabled>false</enabled><nation>EU</nation>"
    "<stateOrProvince>12</stateOrProvince><countryIndex>3</countryIndex><CRIndex>3</CRIndex>"
    "<VehicleDetectSceneList><VehicleDetectScene><id>1</id><enabled>false</enabled></VehicleDetectScene>"
    "</VehicleDetectSceneList></VehicleDetectCfg>"
)
OFFERED = (
    f'<VehicleDetectCfg {NS}><nation opt="EU,ER,EUandCIS,Mars"/>'
    '<countryIndex opt="1,2,3"/><CRIndex opt="0,3,256,x"/></VehicleDetectCfg>'
)


@pytest.fixture
async def plated(serve: Serve) -> AsyncIterator[Plated]:
    """Serve a fake device and return the plates service of its link."""
    async with aiohttp.ClientSession() as session:

        async def start(device: FakeIsapiDevice) -> Plates:
            server = await serve(device)
            link = IsapiLink(session, Endpoint("127.0.0.1", server.port), device.username, device.password)
            return Plates(link, Recordings(link, Behaviours()))

        yield start


def xml(text: str) -> web.Response:
    """Answer a document."""
    return web.Response(text=text, content_type="application/xml")


def refusal(sub_status: str = "notSupport", status: int = 403) -> web.Response:
    """Refuse a request, as a device without the resource does."""
    body = f"<ResponseStatus><statusCode>4</statusCode><subStatusCode>{sub_status}</subStatusCode></ResponseStatus>"
    return web.Response(status=status, text=body, content_type="application/xml")


def listed(*ids: int, total: int | None, status: str = "OK") -> str:
    """Write a page of the lists, a plate per id."""
    entries = "".join(
        f"<LicensePlateInfo><id>{n}</id><LicensePlate>P {n}</LicensePlate><type>whiteList</type></LicensePlateInfo>"
        for n in ids
    )
    counted = "" if total is None else f"<totalMatches>{total}</totalMatches>"
    return (
        f"<LPListAuditSearchResult {NS}><responseStatusStrg>{status}</responseStatusStrg>{counted}"
        f"<LicensePlateInfoList>{entries}</LicensePlateInfoList></LPListAuditSearchResult>"
    )


# ------------------------------------------------------------------ lists


def test_the_entries_of_the_lists() -> None:
    page, more = parse_lists(
        parse(
            f"<LPListAuditSearchResult {NS}><totalMatches>3</totalMatches><LicensePlateInfoList>"
            f"<LicensePlateInfo><id>a1</id><LicensePlate>{PLATE}</LicensePlate><type>blackList</type>"
            "<createTime>2026-10-01T08:00:00+02:00</createTime><direction>reverse</direction>"
            "<laneNo>2</laneNo></LicensePlateInfo>"
            "<LicensePlateInfo><id>2</id><type>whitelist</type><createTime>2026-10-01T08:00:00</createTime>"
            "<direction>unknown</direction></LicensePlateInfo>"
            "<LicensePlateInfo><type>otherVehicleList</type><createTime>yesterday</createTime>"
            "<direction>sideways</direction></LicensePlateInfo>"
            "<LicensePlateInfo/></LicensePlateInfoList></LPListAuditSearchResult>"
        ),
        0,
    )
    assert not more
    first = datetime(2026, 10, 1, 8, tzinfo=timezone(timedelta(hours=2)))
    assert page == (
        ListedPlate("a1", PLATE, PlateList.BLOCK, first, TravelDirection.REVERSE, 2),
        ListedPlate("2", None, PlateList.ALLOW, datetime(2026, 10, 1, 8, tzinfo=UTC)),
        ListedPlate(None, None, PlateList.OTHER, direction=TravelDirection.OTHER),
        ListedPlate(None, None, None),
    )
    assert PLATE not in repr(page)


async def test_the_lists_are_read_page_by_page(plated: Plated) -> None:
    device = FakeIsapiDevice()
    pages = iter([listed(1, 2, total=3), listed(3, total=3)])
    device.responders[LISTS] = lambda _method, _body: xml(next(pages))
    found = await (await plated(device)).lists()
    assert found is not None
    assert [entry.id for entry in found] == ["1", "2", "3"]
    questions = [body for _, _, body in device.writes]
    assert "<searchResultPosition>0</searchResultPosition>" in questions[0]
    assert "<searchResultPosition>2</searchResultPosition>" in questions[1]
    assert f"<maxResults>{PAGE}</maxResults>" in questions[0]
    # Every page belongs to the same search
    assert len({parse(question).text("searchID") for question in questions}) == 1


@pytest.mark.parametrize("total", [99, None])
async def test_a_device_that_repeats_its_last_page(plated: Plated, total: int | None) -> None:
    device = FakeIsapiDevice()
    device.responders[LISTS] = lambda _method, _body: xml(listed(1, total=total, status="MORE"))
    found = await (await plated(device)).lists()
    assert found is not None
    assert [entry.id for entry in found] == ["1"]


async def test_lists_that_are_empty_missing_or_not_xml(plated: Plated) -> None:
    device = FakeIsapiDevice()
    plates = await plated(device)
    device.responders[LISTS] = lambda _method, _body: xml(listed(total=0))
    assert await plates.lists() == ()
    device.responders[LISTS] = lambda _method, _body: web.Response(text="hello")
    assert await plates.lists() is None
    device.responders[LISTS] = lambda _method, _body: refusal()
    assert await plates.lists() is None
    asked = len(device.requests)
    assert await plates.lists() is None  # not asked again
    assert len(device.requests) == asked
    device.responders["/ISAPI/Traffic/channels/2/searchLPListAudit"] = lambda _method, _body: refusal(
        "badParameters", 400
    )
    with pytest.raises(DeviceRejected):
        await plates.lists(2)


async def test_lists_cut_short_keep_what_came(plated: Plated) -> None:
    device = FakeIsapiDevice()
    pages = iter([xml(listed(1, total=2)), refusal("lowPrivilege")])
    device.responders[LISTS] = lambda _method, _body: next(pages)
    found = await (await plated(device)).lists()
    assert found is not None
    assert len(found) == 1


async def test_the_lists_as_a_file(plated: Plated) -> None:
    device = FakeIsapiDevice()
    plates = await plated(device)
    assert await plates.lists_file() is None
    device = FakeIsapiDevice()
    device.documents["/ISAPI/Traffic/channels/2/licensePlateAuditData"] = "the file of the channel"
    plates = await plated(device)
    assert await plates.lists_file(2) == b"the file of the channel"
    device = FakeIsapiDevice()
    device.documents["/ISAPI/Traffic/plateList"] = "the file of the device"
    assert await (await plated(device)).lists_file() == b"the file of the device"


# --------------------------------------------------------------- pictures


def kept(*minutes: int, status: str = "OK") -> str:
    """Write a page of vehicle pictures, one per minute past eight."""
    items = "".join(
        f"<searchMatchItem><trackID>103</trackID><timeSpan><startTime>2026-10-01T08:{minute:02}:00Z</startTime>"
        f"<endTime>2026-10-01T08:{minute:02}:00Z</endTime></timeSpan><mediaSegmentDescriptor>"
        f"<playbackURI>rtsp://192.0.2.1/Streaming/tracks/103/?name=p{minute}</playbackURI>"
        "</mediaSegmentDescriptor></searchMatchItem>"
        for minute in minutes
    )
    return f"<CMSearchResult {NS}><responseStatusStrg>{status}</responseStatusStrg><matchList>{items}</matchList></CMSearchResult>"


async def test_the_pictures_of_a_plate(plated: Plated) -> None:
    device = FakeIsapiDevice()
    # A clock of UTC: the times of the search are written as they are
    now = datetime.now(UTC)
    device.documents[TIME] = f"<Time><localTime>{now:%Y-%m-%dT%H:%M:%S}+00:00</localTime></Time>"
    pages = iter([kept(5, 3, status="MORE"), kept(5, 3, status="MORE")])
    device.responders[SEARCH] = lambda _method, _body: xml(next(pages))
    plates = await plated(device)
    start, end = datetime(2026, 10, 1, 8, tzinfo=UTC), datetime(2026, 10, 1, 9, tzinfo=UTC)
    found = await plates.pictures(start, end, plate="A&B 1")
    assert found is not None
    assert [picture.name for picture in found] == ["p3", "p5"]
    question = parse(device.writes[0][2])
    assert question.text("trackIDList/trackID") == "103"
    assert question.text("timeSpanList/timeSpan/startTime") == "2026-10-01T08:00:00Z"
    assert question.text("contentTypeList/contentType") == "metadata"
    assert question.text("metadataList/SearchProperity/plateSearchMask") == "A&B 1"
    assert parse(device.writes[1][2]).text("searchResultPostion") == "2"
    device.responders[SEARCH] = lambda _method, _body: xml(kept())
    assert await plates.pictures(start, end) == ()
    assert "plateSearchMask" not in device.writes[-1][2]
    device.responders[SEARCH] = lambda _method, _body: refusal()
    assert await plates.pictures(start, end, plate=PLATE) is None


async def test_a_refused_search_names_no_plate(plated: Plated, caplog: pytest.LogCaptureFixture) -> None:
    device = FakeIsapiDevice()
    device.responders[SEARCH] = lambda _method, _body: refusal("badParameters", 400)
    plates = await plated(device)
    start = datetime(2026, 10, 1, 8, tzinfo=UTC)
    with caplog.at_level(logging.DEBUG), pytest.raises(DeviceRejected) as raised:
        await plates.pictures(start, start + timedelta(hours=1), plate=PLATE)
    assert PLATE not in caplog.text
    assert PLATE not in str(raised.value)


# ---------------------------------------------------------------- alerts


def test_the_alert_of_a_vehicle() -> None:
    alert = parse_plate_alert(
        parse(
            f"<EventNotificationAlert {NS}><channelID>1</channelID><dateTime>2026-10-01T08:00:00Z</dateTime>"
            "<eventType>ANPR</eventType><ANPR><country>DE</country><area>BY</area>"
            f"<licensePlate>{PLATE}</licensePlate><line>2</line><direction>forward</direction>"
            "<confidenceLevel>97</confidenceLevel><plateType>newEnergy</plateType>"
            "<plateColor>newEnergyGreen</plateColor><vehicleType>SUVMPV</vehicleType>"
            "<alarmDataType>1</alarmDataType>"
            "<vehicleInfo><vehicleType>1</vehicleType><color>blacks</color><speed>12</speed></vehicleInfo>"
            "<EntranceInfo><parkingID>7</parkingID><gateID>1</gateID></EntranceInfo>"
            "<pictureInfoList><pictureInfo><fileName>a.jpg</fileName><type>detectionPicture</type>"
            "<dataType>1</dataType><pictureURL>http://192.0.2.1/a.jpg</pictureURL></pictureInfo>"
            "<pictureInfo/></pictureInfoList>"
            f"<originalLicensePlate>{PLATE}</originalLicensePlate><CRIndex>3</CRIndex>"
            "<vehicleListName>allowList</vehicleListName></ANPR><UUID>u-1</UUID></EventNotificationAlert>"
        )
    )
    assert alert == PlateAlert(
        plate=PLATE,
        original_plate=PLATE,
        channel="1",
        time=datetime(2026, 10, 1, 8, tzinfo=UTC),
        confidence=97,
        direction=TravelDirection.FORWARD,
        lane=2,
        list=PlateList.ALLOW,
        list_name="allowList",
        country="DE",
        country_number=3,
        area="BY",
        plate_type="newEnergy",
        plate_color=PaintColor.NEW_ENERGY_GREEN,
        vehicle_type=VehicleType.SUV_MPV,
        vehicle_color=PaintColor.BLACK,
        speed=12,
        gate="1",
        parking_space="7",
        past=True,
        id="u-1",
        pictures=(
            PlatePicture("a.jpg", "detectionPicture", "http://192.0.2.1/a.jpg"),
            PlatePicture(None, None),
        ),
    )
    assert PLATE not in repr(alert)


def _anpr(inner: str, outer: str = "") -> PlateAlert | None:
    return parse_plate_alert(
        parse(f"<EventNotificationAlert><ANPR>{inner}</ANPR>{outer}</EventNotificationAlert>")
    )


def test_an_alert_that_says_little() -> None:
    assert _anpr("") == PlateAlert(plate=None)
    assert parse_plate_alert(None) is None
    assert (
        parse_plate_alert(
            parse("<EventNotificationAlert><eventType>VMD</eventType></EventNotificationAlert>")
        )
        is None
    )


@pytest.mark.parametrize(
    ("inner", "attribute", "value"),
    [
        ("<licensePlate>Unknown</licensePlate>", "plate", None),
        (
            "<licensePlate>unknown</licensePlate><originalLicensePlate>X 1</originalLicensePlate>",
            "plate",
            "X 1",
        ),
        ("<direction>unknown</direction>", "direction", None),
        ("<direction>up</direction>", "direction", TravelDirection.OTHER),
        ("<plateColor>tartan</plateColor>", "plate_color", PaintColor.OTHER),
        ("<plateColor>white</plateColor>", "plate_color", PaintColor.WHITE),
        ("<vehicleInfo><color>deepBlue</color></vehicleInfo>", "vehicle_color", PaintColor.DARK_BLUE),
        (
            "<vehicleInfo><vehicleType>2</vehicleType></vehicleInfo>",
            "vehicle_type",
            VehicleType.LARGE_VEHICLE,
        ),
        (
            "<vehicleType>unknown</vehicleType><vehicleInfo><vehicleType>0</vehicleType></vehicleInfo>",
            "vehicle_type",
            VehicleType.OTHER,
        ),
        ("<vehicleListName>blackList</vehicleListName>", "list", PlateList.BLOCK),
        ("<vehicleListName>Neighbours</vehicleListName>", "list", PlateList.OTHER),
        ("<confidenceLevel>high</confidenceLevel>", "confidence", None),
        ("<alarmDataType>0</alarmDataType>", "past", False),
    ],
)
def test_the_words_of_an_alert(inner: str, attribute: str, value: object) -> None:
    assert getattr(_anpr(inner), attribute) == value


def test_an_alert_sent_again_and_a_digital_channel() -> None:
    alert = _anpr("", "<dynChannelID>3</dynChannelID><isDataRetransmission>true</isDataRetransmission>")
    assert alert is not None
    assert (alert.channel, alert.past) == ("3", True)


async def test_reading_a_plate_now(plated: Plated) -> None:
    body = (
        xml_part(anpr_xml(PLATE))
        + picture_part(b"\xff\xd8plate\xff\xd9", "licensePlatePicture.jpg")
        + picture_part(b"\xff\xd8scene\xff\xd9")
        + picture_part(b"", "empty.jpg")
        + b"--boundary--\r\n"
    )
    device = FakeIsapiDevice()
    device.responders[CAPTURE] = lambda _method, _body: web.Response(
        body=body, headers={"Content-Type": "multipart/mixed; boundary=boundary"}
    )
    plates = await plated(device)
    capture = await plates.capture()
    assert capture is not None
    assert capture.alert.plate == PLATE
    assert capture.pictures == {
        "licensePlatePicture.jpg": b"\xff\xd8plate\xff\xd9",
        "picture2": b"\xff\xd8scene\xff\xd9",
    }
    assert capture.alert.pictures[0].name in capture.pictures
    assert PLATE not in repr(capture)
    assert await plates.capture(2) is None


def test_captures_without_an_alert_or_without_parts() -> None:
    alone = parse_capture("application/xml", anpr_xml(PLATE).encode())
    assert alone is not None
    assert (alone.alert.plate, alone.pictures) == (PLATE, {})
    assert parse_capture("text/plain", b"busy") is None
    assert parse_capture("multipart/mixed; boundary=boundary", picture_part(b"\xff\xd8", "a.jpg")) is None


# ------------------------------------------------------------ recognition


def test_how_a_channel_reads_plates() -> None:
    assert parse_recognition(parse(SETTINGS), parse(OFFERED)) == PlateRecognition(
        enabled=False,
        region=PlateRegion.EUROPE,
        regions=(PlateRegion.EUROPE, PlateRegion.CIS, PlateRegion.EUROPE_AND_CIS),
        country=3,
        countries=(0, 3, 256),
        state="12",
    )
    older = parse("<VehicleDetectCfg><countryIndex>2</countryIndex><nation>Mars</nation></VehicleDetectCfg>")
    offered = parse('<VehicleDetectCfg><countryIndex opt="1,2"/></VehicleDetectCfg>')
    assert parse_recognition(older, offered) == PlateRecognition(
        None, PlateRegion.OTHER, country=2, countries=(1, 2)
    )
    assert parse_recognition(older, None) == PlateRecognition(None, PlateRegion.OTHER, country=2)
    assert parse_recognition(None, None) is None


async def test_changing_how_a_channel_reads_plates(plated: Plated) -> None:
    device = FakeIsapiDevice(documents={RECOGNITION: SETTINGS, f"{RECOGNITION}/capabilities": OFFERED})
    plates = await plated(device)
    await plates.switch_recognition(on=True)
    # The scenes of the camera keep their own switch
    assert device.writes[-1] == (
        "PUT",
        RECOGNITION,
        SETTINGS.replace("<enabled>false</enabled><nation>", "<enabled>true</enabled><nation>"),
    )
    await plates.set_region(PlateRegion.CIS)
    await plates.set_country(256)
    assert "<countryIndex>253</countryIndex><CRIndex>256</CRIndex>" in device.writes[-1][2]
    settings = await plates.recognition()
    assert settings is not None
    assert (settings.enabled, settings.region, settings.country) == (True, PlateRegion.CIS, 256)
    await plates.set_country(2)
    assert "<countryIndex>2</countryIndex><CRIndex>2</CRIndex>" in device.writes[-1][2]
    with pytest.raises(ValueError, match="OTHER"):
        await plates.set_region(PlateRegion.OTHER)


async def test_a_camera_with_one_country_element_or_none(plated: Plated) -> None:
    only = "<VehicleDetectCfg><enabled>true</enabled>{}</VehicleDetectCfg>"
    device = FakeIsapiDevice(documents={RECOGNITION: only.format("<countryIndex>1</countryIndex>")})
    plates = await plated(device)
    await plates.set_country(3)
    assert device.writes[-1][2] == only.format("<countryIndex>3</countryIndex>")
    device.documents[RECOGNITION] = only.format("<CRIndex>1</CRIndex>")
    await plates.set_country(3)
    assert device.writes[-1][2] == only.format("<CRIndex>3</CRIndex>")
    device.documents[RECOGNITION] = only.format("")
    with pytest.raises(Unsupported):
        await plates.set_country(3)


async def test_a_setting_the_camera_did_not_keep(plated: Plated) -> None:
    device = FakeIsapiDevice()
    device.responders[RECOGNITION] = lambda method, _body: xml("" if method == "PUT" else SETTINGS)
    with pytest.raises(VerifyMismatch):
        await (await plated(device)).set_region(PlateRegion.ALL)


async def test_a_device_that_reads_no_plates(plated: Plated) -> None:
    plates = await plated(FakeIsapiDevice())
    assert await plates.recognition() is None
    assert await plates.ignores_repeats() is None
    assert await plates.gates() == 0
    assert await plates.gate_rules() == ()
    with pytest.raises(Unsupported):
        await plates.switch_recognition(on=True)
    with pytest.raises(Unsupported):
        await plates.ignore_repeats(on=True)


async def test_plates_read_again(plated: Plated) -> None:
    device = FakeIsapiDevice()
    kept_now = {"Filtration": {"enabled": False}}

    def filtration(method: str, body: str) -> web.Response:
        if method == "PUT":
            kept_now.update(json.loads(body))
            return web.json_response({"statusCode": 1, "subStatusCode": "ok"})
        return web.json_response(kept_now)

    device.responders[REPEATS] = filtration
    plates = await plated(device)
    assert await plates.ignores_repeats() is False
    await plates.ignore_repeats(on=True)
    assert await plates.ignores_repeats() is True


@pytest.mark.parametrize(
    ("document", "value"),
    [
        ({"Filtration": {"enabled": "True"}}, True),
        ({"Filtration": {}}, None),
        ({"Filtration": []}, None),
        ([], None),
    ],
)
def test_the_loose_types_of_the_repeats(document: object, value: object) -> None:
    assert parse_repeats(document) is value


# ------------------------------------------------------------ barrier gate


def test_the_number_of_gates() -> None:
    terminal = parse("<TMECap><isSupportBarrierGate>true</isSupportBarrierGate></TMECap>")
    camera = parse("<EntranceCap><supportBarrierGateNum>2</supportBarrierGateNum></EntranceCap>")
    without = parse("<EntranceCap><supportBarrierGateNum>0</supportBarrierGateNum></EntranceCap>")
    assert parse_gate_count(camera, None) == 2
    assert parse_gate_count(without, terminal) == 1
    assert parse_gate_count(without, parse("<TMECap/>")) == 0


async def test_the_gates_of_a_camera_and_of_a_terminal(plated: Plated) -> None:
    device = FakeIsapiDevice()
    device.documents["/ISAPI/ITC/Entrance/capabilities"] = (
        "<EntranceCap><supportBarrierGateNum>2</supportBarrierGateNum></EntranceCap>"
    )
    assert await (await plated(device)).gates() == 2
    device = FakeIsapiDevice()
    device.documents["/ISAPI/Parking/TME/capabilities"] = (
        "<TMECap><isSupportBarrierGate>true</isSupportBarrierGate></TMECap>"
    )
    assert await (await plated(device)).gates() == 1


@pytest.mark.parametrize(
    ("command", "word"),
    [
        (GateCommand.OPEN, "on"),
        (GateCommand.CLOSE, "off"),
        (GateCommand.STOP, "stop"),
        (GateCommand.LOCK, "locked"),
    ],
)
async def test_the_gate_of_a_camera(plated: Plated, command: GateCommand, word: str) -> None:
    device = FakeIsapiDevice()
    await (await plated(device)).command_gate(command, 2)
    # Told once: no second gate moves
    ((method, path, body),) = device.writes
    assert (method, path) == ("PUT", CAMERA_GATE)
    assert parse(body).text("barrietGateNum") == "2"
    assert parse(body).text("BarrierGateCtrlList/barrietGateOper") == word


@pytest.mark.parametrize(
    "command", [GateCommand.OPEN, GateCommand.CLOSE, GateCommand.LOCK, GateCommand.UNLOCK]
)
async def test_the_gate_of_a_parking_terminal(plated: Plated, command: GateCommand) -> None:
    device = FakeIsapiDevice()
    device.responders[CAMERA_GATE] = lambda _method, _body: refusal()
    await (await plated(device)).command_gate(command)
    method, path, body = device.writes[-1]
    assert (method, path) == ("PUT", TERMINAL_GATE)
    assert parse(body).text("ctrlMode") == command.value


async def test_a_gate_that_refuses(plated: Plated) -> None:
    device = FakeIsapiDevice()
    device.responders[CAMERA_GATE] = lambda _method, _body: refusal()
    device.responders[TERMINAL_GATE] = lambda _method, _body: refusal()
    plates = await plated(device)
    with pytest.raises(Unsupported):
        await plates.command_gate(GateCommand.OPEN)
    with pytest.raises(Unsupported):
        await plates.command_gate(GateCommand.STOP)
    # A gate that is there and refuses is not looked for elsewhere
    device.responders[CAMERA_GATE] = lambda _method, _body: refusal("deviceBusy", 503)
    device.writes.clear()
    with pytest.raises(DeviceRejected):
        await plates.command_gate(GateCommand.OPEN)
    assert [path for _, path, _ in device.writes] == [CAMERA_GATE]


async def test_what_a_camera_does_with_its_gate(plated: Plated) -> None:
    def rule(number: str, opens: str) -> str:
        return (
            f"<vehInfoManag><vehInfoManagNum>{number}</vehInfoManagNum>"
            f"<barrierGateOper>{opens}</barrierGateOper></vehInfoManag>"
        )

    rules = "".join(rule(*pair) for pair in (("0", "0"), ("1", "0"), ("2", "1"), ("9", "1"), ("", "1")))
    device = FakeIsapiDevice()
    device.documents["/ISAPI/ITC/Entrance/entranceParam"] = (
        f"<EntranceParamList {NS}><EntranceParam><laneNum>1</laneNum><bEnable>true</bEnable><ctrlMod>0</ctrlMod>"
        f"<vehInfoManagList>{rules}</vehInfoManagList><notCloseCarFollow>true</notCloseCarFollow></EntranceParam>"
        "<EntranceParam><ctrlMod>1</ctrlMod></EntranceParam><EntranceParam/></EntranceParamList>"
    )
    assert await (await plated(device)).gate_rules() == (
        GateRules(1, enabled=True, by_camera=True, opens_for=(PlateList.ALLOW,), waits_for_follower=True),
        GateRules(None, enabled=None, by_camera=False),
        GateRules(None, enabled=None, by_camera=None),
    )
    assert parse_gate_rules(None) == ()
