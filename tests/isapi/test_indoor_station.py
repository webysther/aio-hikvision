"""An indoor station: its scene, its alarm, its relays and the commands of its calls.

No indoor station was measured: the answers below are made up from the documented documents
(``SceneNowMode``, ``OutputSearch``, ``CallSignal``) and from what the Hikvision Doorbell add-on
reads and writes (``AlarmControlByPhoneCfg``). The rest of the device is the door station's
fixtures, which an indoor station shares (``VIS``).
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

import aiohttp
import pytest
from aiohttp import web

import aiohikvision
from aiohikvision import Device, Domain
from aiohikvision.isapi.wire.faults import DeviceRejected, NotIsapi
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.models.calls import CallStatus
from aiohikvision.models.capabilities import Capabilities, CapabilityTree
from aiohikvision.patterns.hikvision import Kind
from aiohikvision.patterns.indoor_station import IndoorStation
from aiohikvision.report import COVERAGE, REPORT_PATHS, Coverage, coverage
from aiohikvision.services.intercom import call_signal
from aiohikvision.services.intercom.call_signal import CallCommand, NoCall
from aiohikvision.services.intercom.indoor import (
    ALARM_PATH,
    MAX_RELAY_PAGES,
    RELAY_STATUS_PATH,
    SCENE_PATH,
    Indoor,
    Relay,
    Scene,
    parse_alarm,
    parse_relays,
    parse_scene,
    parse_scenes,
)
from aiohikvision.services.write import VerifyMismatch
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]

XMLNS = 'xmlns="http://www.isapi.org/ver20/XMLSchema"'
DEVICE_INFO = (
    f'<DeviceInfo version="2.0" {XMLNS}><deviceName>Indoor Station</deviceName>'
    "<model>DS-KH6320-WTE1</model><serialNumber>REDACTED</serialNumber>"
    "<macAddress>00:00:5e:00:53:02</macAddress><firmwareVersion>V2.2.8</firmwareVersion>"
    "<firmwareReleasedDate>build 260101</firmwareReleasedDate><deviceType>VIS</deviceType>"
    "<alarmOutNum>{outputs}</alarmOutNum><alarmInNum>8</alarmInNum></DeviceInfo>"
)
SYSTEM_CAPABILITIES = (
    f'<DeviceCap version="2.0" {XMLNS}><VideoIntercomCap>'
    "<isSupportCallSignal>true</isSupportCallSignal>"
    "<isSupportSceneManage>true</isSupportSceneManage>"
    "<isSupportAlarmControlByPhone>true</isSupportAlarmControlByPhone>"
    "</VideoIntercomCap></DeviceCap>"
)
INTERCOM_CAPABILITIES = (
    f'<VideoIntercomCap version="2.0" {XMLNS}><isSupportCallStatus>true</isSupportCallStatus>'
    "<isSupportCallSignal>true</isSupportCallSignal><isSupportSceneManage>true</isSupportSceneManage>"
    "<isSupportAlarmControlByPhone>true</isSupportAlarmControlByPhone></VideoIntercomCap>"
)
SCENE_CAPABILITIES = (
    f'<SceneNowMode version="2.0" {XMLNS}><nowMode opt="atHome,goOut,goToBed,custom,party"/></SceneNowMode>'
)
CALL_SIGNAL_CAPABILITIES = json.dumps(
    {"CallSignal": {"cmdType": {"@opt": ["answer", "reject", "bellTimeout", "hangUp", "deviceOnCall"]}}}
)


def scene_document(mode: str) -> str:
    return f'<SceneNowMode version="2.0" {XMLNS}><nowMode>{mode}</nowMode></SceneNowMode>'


def alarm_document(command: str) -> str:
    return f"<AlarmControlByPhoneCfg {XMLNS}><commandType>{command}</commandType></AlarmControlByPhoneCfg>"


def relay_page(*outputs: dict[str, Any], more: bool = False) -> dict[str, Any]:
    return {
        "OutputSearch": {
            "searchID": "1",
            "responseStatusStrg": "MORE" if more else "OK",
            "numOfMatches": len(outputs),
            "OutputList": [{"Output": output} for output in outputs],
        }
    }


def indoor_station(*, outputs: int = 2, relays: list[dict[str, Any]] | None = None) -> FakeIsapiDevice:
    """An indoor station: its relays answer the pages given, then none."""
    fake = FakeIsapiDevice(
        "door_station",
        overrides={
            "/ISAPI/System/deviceInfo": (200, DEVICE_INFO.format(outputs=outputs)),
            "/ISAPI/System/capabilities": (200, SYSTEM_CAPABILITIES),
            "/ISAPI/VideoIntercom/capabilities": (200, INTERCOM_CAPABILITIES),
            "/ISAPI/VideoIntercom/scene/nowMode/capabilities": (200, SCENE_CAPABILITIES),
            "/ISAPI/VideoIntercom/callSignal/capabilities?format=json": (200, CALL_SIGNAL_CAPABILITIES),
        },
    )
    fake.documents[SCENE_PATH] = scene_document("atHome")
    fake.documents[ALARM_PATH] = alarm_document("closeAlarm")
    pages = [relay_page({"id": 0, "name": "REDACTED", "status": "off"}, {"id": 1, "status": "on"})]
    if relays is not None:
        pages = [relay_page(*relays)]
    answers = iter(pages)

    def relay_status(method: str, body: str) -> web.Response:
        assert method == "POST"
        assert json.loads(body)["OutputCond"]["outputModuleNo"] == 0
        return web.json_response(next(answers, relay_page()))

    fake.responders[RELAY_STATUS_PATH.split("?", maxsplit=1)[0]] = relay_status
    return fake


@pytest.fixture
async def session() -> AsyncIterator[aiohttp.ClientSession]:
    async with aiohttp.ClientSession() as client:
        yield client


async def link_to(serve: Serve, session: aiohttp.ClientSession, fake: FakeIsapiDevice) -> IsapiLink:
    server = await serve(fake)
    return IsapiLink(session, Endpoint("127.0.0.1", server.port), fake.username, fake.password)


async def test_an_indoor_station_is_recognised(serve: Serve) -> None:
    """Its capabilities make it an indoor station: no door station is read of it."""
    fake = indoor_station()
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.kind is Kind.INDOOR_STATION
        assert hik.door_station is None
        indoor = hik.indoor_station
        assert isinstance(indoor, IndoorStation)
        assert indoor.device is hik.device
        assert hik.device.indoor is not None
        assert hik.device.capabilities.support(Domain.INDOOR_STATION).value == "present"
        info = indoor.info
        assert info.identity.model == "DS-KH6320-WTE1"
        assert info.scenes == (Scene.AT_HOME, Scene.OUT, Scene.ASLEEP, Scene.CUSTOM)  # "party" unknown
        assert info.alarm is True
        assert info.relays == (0, 1)
        # Its capabilities count no inputs nor outputs: its deviceInfo does
        assert (hik.supports.inputs, hik.supports.outputs) == (8, 2)
        assert info.call_commands == (
            CallCommand.ANSWER,
            CallCommand.REJECT,
            CallCommand.BELL_TIMEOUT,
            CallCommand.HANG_UP,
            CallCommand.DEVICE_ON_CALL,
        )
        assert info.call_status is True
        assert indoor.host == "127.0.0.1"
        assert await indoor.read_info() == info
        await indoor.check()


async def test_what_serves_an_indoor_station(serve: Serve, session: aiohttp.ClientSession) -> None:
    """Its calls are IndoorStation's; its events, speaker and access control are services of Device.

    No DoorStation is made for it, so nothing says ``door_station``.
    """
    fake = indoor_station()
    speaker = SYSTEM_CAPABILITIES.replace(
        "</DeviceCap>",
        "<AudioCap><audioOutputNums>1</audioOutputNums></AudioCap>"
        "<isSupportAccessControlCap>true</isSupportAccessControlCap></DeviceCap>",
    )
    fake.overrides["/ISAPI/System/capabilities"] = (200, speaker)
    device = await Device.from_link(await link_to(serve, session, fake))
    assert coverage(device) == {
        Domain.STREAMING: Coverage.SERVICE,
        Domain.EVENTS: Coverage.SERVICE,
        Domain.VIDEO_INTERCOM: Coverage.INDOOR_STATION,
        Domain.ACCESS_CONTROL: Coverage.SERVICE,
        Domain.TWO_WAY_AUDIO: Coverage.SERVICE,
        Domain.INDOOR_STATION: Coverage.INDOOR_STATION,
    }


async def test_a_door_station_is_no_indoor_station(serve: Serve) -> None:
    """A DS-KD8003 says false to the alarm from afar and nothing of scenes."""
    fake = FakeIsapiDevice("door_station")
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.kind is Kind.DOOR_STATION
        assert hik.indoor_station is None
        assert hik.device.indoor is None
        assert hik.device.capabilities.support(Domain.INDOOR_STATION).value == "absent"


def test_either_flag_shows_an_indoor_station() -> None:
    scenes = Capabilities(CapabilityTree({"DeviceCap/VideoIntercomCap/isSupportSceneManage": "true"}))
    alarm = Capabilities(CapabilityTree({"DeviceCap/VideoIntercomCap/isSupportAlarmControlByPhone": "true"}))
    assert Kind.of("VIS", scenes) is Kind.INDOOR_STATION
    assert Kind.of(None, alarm) is Kind.INDOOR_STATION
    assert Kind.of("VIS", Capabilities()) is Kind.DOOR_STATION
    assert COVERAGE[Domain.INDOOR_STATION] is Coverage.INDOOR_STATION
    # Its reads are in a device's report, GET only
    assert (SCENE_PATH, Domain.INDOOR_STATION) in REPORT_PATHS
    assert (ALARM_PATH, Domain.INDOOR_STATION) in REPORT_PATHS


async def test_what_it_offers_when_it_says_little(serve: Serve, session: aiohttp.ClientSession) -> None:
    """No relay status: one relay per alarm output; no capabilities: nothing offered."""
    fake = indoor_station(outputs=2, relays=[])
    fake.overrides.update(
        {
            "/ISAPI/VideoIntercom/capabilities": (404, ""),
            "/ISAPI/VideoIntercom/scene/nowMode/capabilities": (404, ""),
            "/ISAPI/VideoIntercom/callSignal/capabilities?format=json": (404, ""),
        }
    )
    link = await link_to(serve, session, fake)
    identity = (await Device.from_link(link)).identity
    info = await Indoor(link).read(identity)
    assert info.relays == (0, 1)
    assert (info.scenes, info.alarm, info.call_commands, info.call_status) == ((), False, (), False)
    none = indoor_station(outputs=0, relays=[])
    link = await link_to(serve, session, none)
    assert (await Indoor(link).read((await Device.from_link(link)).identity)).relays == ()
    # A count of relays is taken before the alarm outputs
    counted = indoor_station(outputs=2, relays=[])
    info_with_relays = DEVICE_INFO.format(outputs=2).replace(
        "</DeviceInfo>", "<relayNum>3</relayNum></DeviceInfo>"
    )
    counted.overrides["/ISAPI/System/deviceInfo"] = (200, info_with_relays)
    link = await link_to(serve, session, counted)
    assert (await Indoor(link).read((await Device.from_link(link)).identity)).relays == (0, 1, 2)


async def test_its_scene(serve: Serve, session: aiohttp.ClientSession) -> None:
    fake = indoor_station()
    indoor = Indoor(await link_to(serve, session, fake))
    assert await indoor.read_scene() is Scene.AT_HOME
    await indoor.set_scene(Scene.ASLEEP)
    assert ("PUT", SCENE_PATH) in [(method, path) for method, path, _ in fake.writes]
    assert "<nowMode>goToBed</nowMode>" in fake.documents[SCENE_PATH]
    assert await indoor.read_scene() is Scene.ASLEEP


async def test_a_scene_that_does_not_stick(serve: Serve, session: aiohttp.ClientSession) -> None:
    fake = indoor_station()
    fake.responders[SCENE_PATH] = lambda _method, _body: web.Response(
        text=scene_document("atHome"), content_type="application/xml"
    )
    indoor = Indoor(await link_to(serve, session, fake))
    with pytest.raises(VerifyMismatch):
        await indoor.set_scene(Scene.OUT)


def test_scenes_as_written() -> None:
    assert parse_scene(parse(scene_document(" GOOUT "))) is Scene.OUT
    assert parse_scene(parse(scene_document("party"))) is None
    assert parse_scene(None) is None
    assert parse_scenes(None) == ()
    assert [scene.written for scene in Scene] == ["atHome", "goOut", "goToBed", "custom"]


async def test_its_alarm(serve: Serve, session: aiohttp.ClientSession) -> None:
    fake = indoor_station()
    indoor = Indoor(await link_to(serve, session, fake))
    assert await indoor.read_alarm() is False
    await indoor.set_alarm(armed=True)
    assert "<commandType>setupAlarm</commandType>" in fake.documents[ALARM_PATH]
    assert await indoor.read_alarm() is True
    await indoor.set_alarm(armed=False)
    assert await indoor.read_alarm() is False


def test_alarm_states_as_written() -> None:
    assert parse_alarm(parse(alarm_document("SetupAlarm"))) is True
    assert parse_alarm(parse(alarm_document("closeAlarm"))) is False
    assert parse_alarm(parse(alarm_document("somethingElse"))) is None
    assert parse_alarm(None) is None


async def test_its_relays(serve: Serve, session: aiohttp.ClientSession) -> None:
    fake = indoor_station()
    indoor = Indoor(await link_to(serve, session, fake))
    assert await indoor.read_relays() == (Relay(0, "REDACTED", on=False), Relay(1, None, on=True))
    await indoor.set_relay(1, on=True)
    await indoor.set_relay(0, on=False)
    written = [(path, json.loads(body)) for method, path, body in fake.writes if method == "PUT"]
    assert written == [
        ("/ISAPI/SecurityCP/control/outputs/1?format=json", {"OutputsCtrl": {"switch": "open"}}),
        ("/ISAPI/SecurityCP/control/outputs/0?format=json", {"OutputsCtrl": {"switch": "close"}}),
    ]


async def test_relays_on_several_pages(serve: Serve, session: aiohttp.ClientSession) -> None:
    """The pages are read while the device says more follow, and no further than the limit."""
    fake = indoor_station()
    pages = iter([relay_page({"id": 0}, more=True), relay_page({"id": 1, "status": "offline"})])
    fake.responders["/ISAPI/SecurityCP/status/outputStatus"] = lambda _method, _body: web.json_response(
        next(pages)
    )
    indoor = Indoor(await link_to(serve, session, fake))
    assert await indoor.read_relays() == (Relay(0), Relay(1))
    positions = [json.loads(body)["OutputCond"]["searchResultPosition"] for _, _, body in fake.writes]
    assert positions == [0, 1]
    endless = indoor_station()
    endless.responders["/ISAPI/SecurityCP/status/outputStatus"] = lambda _method, _body: web.json_response(
        relay_page({"id": 0}, more=True)
    )
    indoor = Indoor(await link_to(serve, session, endless))
    assert len(await indoor.read_relays()) == MAX_RELAY_PAGES


@pytest.mark.parametrize(
    ("status", "body"),
    [
        (
            403,
            "<ResponseStatus><statusCode>4</statusCode><subStatusCode>notSupport</subStatusCode></ResponseStatus>",
        ),
        (403, ""),
        (
            400,
            "<ResponseStatus><statusCode>6</statusCode><subStatusCode>badParameters</subStatusCode></ResponseStatus>",
        ),
    ],
)
async def test_a_device_without_relay_status(
    serve: Serve, session: aiohttp.ClientSession, status: int, body: str
) -> None:
    """Unsupported, forbidden or refused as unknown: it has no relays to read."""
    fake = indoor_station()
    fake.responders["/ISAPI/SecurityCP/status/outputStatus"] = lambda _method, _body: web.Response(
        status=status, text=body, content_type="application/xml"
    )
    indoor = Indoor(await link_to(serve, session, fake))
    assert await indoor.read_relays() == ()


async def test_relay_status_that_fails(serve: Serve, session: aiohttp.ClientSession) -> None:
    fake = indoor_station()
    fake.responders["/ISAPI/SecurityCP/status/outputStatus"] = lambda _method, _body: web.Response(
        status=500,
        text="<ResponseStatus><statusCode>3</statusCode><subStatusCode>deviceError</subStatusCode></ResponseStatus>",
        content_type="application/xml",
    )
    indoor = Indoor(await link_to(serve, session, fake))
    with pytest.raises(DeviceRejected):
        await indoor.read_relays()
    fake.responders["/ISAPI/SecurityCP/status/outputStatus"] = lambda _method, _body: web.Response(
        text="not json", content_type="application/json"
    )
    with pytest.raises(NotIsapi):
        await indoor.read_relays()


def test_relays_as_written() -> None:
    document = relay_page({"id": "2", "status": "notRelated"}, {"name": "no id"}, {"id": 3, "status": "OFF"})
    document["OutputSearch"]["OutputList"].append("not an entry")
    assert parse_relays(document) == (Relay(2), Relay(3, on=False))
    assert parse_relays({"OutputSearch": {"OutputList": "none"}}) == ()
    assert parse_relays(None) == ()


async def test_its_calls(serve: Serve, session: aiohttp.ClientSession) -> None:
    fake = indoor_station()
    fake.overrides["/ISAPI/VideoIntercom/callStatus?format=json"] = (
        200,
        json.dumps({"CallStatus": {"status": "ring"}}),
    )
    indoor = Indoor(await link_to(serve, session, fake))
    assert await indoor.call_status() is CallStatus.RINGING
    await indoor.answer_call()
    await indoor.reject_call()
    await indoor.hang_up()
    sent = [json.loads(body) for method, path, body in fake.writes if path == call_signal.CALL_SIGNAL_PATH]
    assert [body["CallSignal"]["cmdType"] for body in sent] == ["answer", "reject", "hangUp"]


NO_REQUEST = json.dumps(
    {"statusCode": "4", "subStatusCode": "Unknow", "errorMsg": "noRequest", "errorCode": 1073770506}
)
"""What an indoor station answers a call command when it says it has no call (Hikvision-Addons #172:
a DS-KH6320-WTE1 told to hang up with none)."""


@pytest.mark.parametrize("status", [200, 400, 403])
@pytest.mark.parametrize("error_code", [True, False])
async def test_a_call_command_without_a_call(
    serve: Serve, session: aiohttp.ClientSession, status: int, *, error_code: bool
) -> None:
    """``NoCall``, a ``DeviceRejected``: the device says it has no call; the command is sent again next time.

    By its ``errorCode``, or by its ``errorMsg`` alone.
    """
    answer = json.loads(NO_REQUEST)
    if not error_code:
        del answer["errorCode"]
    fake = indoor_station()
    fake.responders[call_signal.CALL_SIGNAL_PATH.split("?", maxsplit=1)[0]] = lambda _method, _body: (
        web.Response(status=status, text=json.dumps(answer), content_type="application/json")
    )
    link = await link_to(serve, session, fake)
    indoor = Indoor(link)
    for command in (indoor.answer_call, indoor.reject_call, indoor.hang_up):
        with pytest.raises(NoCall) as raised:
            await command()
        assert isinstance(raised.value, DeviceRejected)
        assert raised.value.error_code == (call_signal.NO_REQUEST if error_code else None)
        assert raised.value.translation_key == "no_call"
    assert len([path for _method, path, _body in fake.writes if path == call_signal.CALL_SIGNAL_PATH]) == 3
    assert link.unsupported == set()


async def test_a_call_command_refused_otherwise(serve: Serve, session: aiohttp.ClientSession) -> None:
    """Any other refusal is the device's own fault, as before (Hikvision-Addons #149: badXmlContent)."""
    fake = indoor_station()
    fake.responders[call_signal.CALL_SIGNAL_PATH.split("?", maxsplit=1)[0]] = lambda _method, _body: (
        web.json_response(
            {"statusCode": 6, "statusString": "Invalid Content", "subStatusCode": "badXmlContent"}, status=400
        )
    )
    with pytest.raises(DeviceRejected) as raised:
        await Indoor(await link_to(serve, session, fake)).answer_call()
    assert not isinstance(raised.value, NoCall)
    assert raised.value.sub_status == "badXmlContent"


async def test_it_opens_a_door(serve: Serve, session: aiohttp.ClientSession) -> None:
    fake = indoor_station()
    await Indoor(await link_to(serve, session, fake)).open_door(2)
    ((method, path, body),) = fake.writes
    assert (method, path) == ("PUT", "/ISAPI/AccessControl/RemoteControl/door/2")
    command = parse(body)
    assert [command.text(name) for name in ("channelNo", "cmd", "controlType")] == ["1", "open", "monitor"]


def test_call_commands_as_written() -> None:
    assert call_signal.parse_call_commands({"CallSignal": {"cmdType": {"@opt": "answer, hangUp,dance"}}}) == (
        CallCommand.ANSWER,
        CallCommand.HANG_UP,
    )
    assert call_signal.parse_call_commands(
        {"CallSignal": {"cmdType": {"@opt": ["reject", 7, "reject"]}}}
    ) == (CallCommand.REJECT,)
    assert call_signal.parse_call_commands({"CallSignal": {"cmdType": {"@opt": 3}}}) == ()
    assert call_signal.parse_call_commands(None) == ()
    assert CallCommand.of("deviceOnCall") is CallCommand.DEVICE_ON_CALL
    assert CallCommand.of("device_on_call") is None
    assert CallCommand.BELL_TIMEOUT.written == "bellTimeout"


async def test_call_commands_of_a_door_station(serve: Serve, session: aiohttp.ClientSession) -> None:
    """A DS-KD8003 lists all seven (its capabilities, anonymized), at level 2 only."""
    link = await link_to(serve, session, FakeIsapiDevice("door_station"))
    assert await call_signal.read_call_commands(link) == tuple(CallCommand)
