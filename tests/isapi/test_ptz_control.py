"""PTZ beyond moving: positions, patrols, lens, auxiliaries, presets; of a camera and through a recorder.

No PTZ camera was measured: the answers below are made up, with every field a device may send,
its loose types (numbers and flags as text, in any case) and what it may leave out.
"""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import TYPE_CHECKING

import aiohttp
import pytest
from aiohttp import web

from aiohikvision.isapi.wire.faults import DeviceRejected, Unsupported
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.models.media import Preset, PtzCapability
from aiohikvision.models.ptz import (
    Auxiliary,
    AuxiliaryKind,
    Patrol,
    PatrolState,
    PatrolStop,
    PtzFeatures,
    PtzPosition,
)
from aiohikvision.parsers import ptz as documents
from aiohikvision.services import ptz as ptz_service
from aiohikvision.services.ptz import Ptz
from aiohikvision.services.write import VerifyMismatch
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

type Open = Callable[..., Awaitable[Ptz]]

OWN = "/ISAPI/PTZCtrl/channels/1"
RELAYED = "/ISAPI/ContentMgmt/PTZCtrlProxy/channels/1"
NS = 'version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema"'
OK = "<ResponseStatus><statusCode>1</statusCode><subStatusCode>ok</subStatusCode></ResponseStatus>"
NOT_SUPPORTED = (
    "<ResponseStatus><statusCode>4</statusCode><subStatusCode>notSupport</subStatusCode></ResponseStatus>"
)

CAPABILITIES = (
    f"<PTZChanelCap {NS}><AbsolutePanTiltPositionSpace><XRange/></AbsolutePanTiltPositionSpace>"
    "<ContinuousPanTiltSpace><XRange/></ContinuousPanTiltSpace><MomentaryZoomSpace/>"
    "<maxPresetNum>300</maxPresetNum><maxPatrolNum> 8 </maxPatrolNum>"
    "<PresetNameCap><maxPresetNameLen>32</maxPresetNameLen></PresetNameCap>"
    "<isSupportPosition3D>True</isSupportPosition3D><lockTime>600</lockTime>"
    "<isSupportPTZCtrlStatus>1</isSupportPTZCtrlStatus>"
    '<MoveAutoTracking><enabled opt="true,false">true</enabled></MoveAutoTracking></PTZChanelCap>'
)
RELAYED_CAPABILITIES = (
    f"<PTZChannelCap {NS}><id>1</id><enabled>true</enabled>"
    "<isSupportPosition3D>true</isSupportPosition3D></PTZChannelCap>"
)
PRESETS = (
    f"<PTZPresetList {NS}><PTZPreset><enabled>true</enabled><id>1</id>"
    "<presetName>Gate</presetName></PTZPreset></PTZPresetList>"
)
STATUS = (
    f"<PTZStatus {NS}><AbsoluteHigh><elevation>-105</elevation><azimuth>1805</azimuth>"
    "<absoluteZoom>10</absoluteZoom></AbsoluteHigh></PTZStatus>"
)
PATROLS = f"""<PTZPatrolList {NS}>
<PTZPatrol><enabled>true</enabled><id>1</id><patrolName>Night</patrolName><PatrolSequenceList>
<PatrolSequence><presetID>1</presetID><seqSpeed>30</seqSpeed><delay>15000</delay></PatrolSequence>
<PatrolSequence><presetID>2</presetID></PatrolSequence>
<PatrolSequence><presetID>0</presetID><seqSpeed>0</seqSpeed><delay>0</delay></PatrolSequence>
</PatrolSequenceList></PTZPatrol>
<PTZPatrol><enabled>false</enabled><id>2</id><patrolName/></PTZPatrol>
<PTZPatrol><patrolName>no id</patrolName></PTZPatrol>
</PTZPatrolList>"""
AUXILIARIES = f"""<PTZAuxList {NS}>
<PTZAux><id>1</id><type>WIPER</type><status>off</status></PTZAux>
<PTZAux><id>2</id><type>light</type><status>ON</status></PTZAux>
<PTZAux><id>3</id><type>laser</type></PTZAux>
<PTZAux><type>FAN</type></PTZAux>
</PTZAuxList>"""


@pytest.fixture
async def opened(
    serve: Callable[[FakeIsapiDevice], Awaitable[TestServer]],
) -> AsyncIterator[Open]:
    """Open the PTZ of a fake device."""
    async with aiohttp.ClientSession() as session:

        async def start(fake: FakeIsapiDevice, *, proxy: bool = False) -> Ptz:
            server = await serve(fake)
            link = IsapiLink(session, Endpoint("127.0.0.1", server.port), fake.username, fake.password)
            return Ptz(link, proxy=proxy)

        yield start


def refuse(fake: FakeIsapiDevice, path: str) -> None:
    """Have the device not know a path, writes too."""
    fake.responders[path] = lambda method, body: web.Response(
        status=403, text=NOT_SUPPORTED, content_type="application/xml"
    )


# ------------------------------------------------------------------ what it can do, where it looks


async def test_what_a_channel_can_do(opened: Open) -> None:
    fake = FakeIsapiDevice("camera_g3")
    fake.documents[f"{OWN}/capabilities"] = CAPABILITIES
    ptz = await opened(fake)
    assert await ptz.features() == PtzFeatures(
        controllable=None,
        absolute=True,
        momentary=True,
        position_3d=True,
        tells_position=True,
        lockable=True,
        auto_tracking=True,
        max_presets=300,
        max_patrols=8,
        preset_name_length=32,
    )
    assert await ptz.features(2) is None
    assert documents.parse_features(parse("<PTZChanelCap/>")) == PtzFeatures()


async def test_a_camera_without_ptz_answers_nothing(opened: Open) -> None:
    ptz = await opened(FakeIsapiDevice("camera_g3"))
    assert await ptz.position() is None
    assert await ptz.patrols() == ()
    assert await ptz.patrol_state(1) is None
    assert await ptz.auxiliaries() == ()
    assert await ptz.locked_for() is None
    assert await ptz.auto_tracking() is None
    with pytest.raises(Unsupported):
        await ptz.switch_auxiliary("1", on=True)
    with pytest.raises(Unsupported):
        await ptz.set_auto_tracking(on=True)


async def test_where_a_channel_looks(opened: Open) -> None:
    fake = FakeIsapiDevice("camera_g3")
    fake.documents[f"{OWN}/status"] = STATUS
    ptz = await opened(fake)
    assert await ptz.position() == PtzPosition(pan=180.5, tilt=-10.5, zoom=1.0)
    assert documents.parse_position(parse("<PTZStatus/>")) is None
    partial = parse(
        "<PTZStatus><AbsoluteHigh><azimuth>0</azimuth><elevation>?</elevation></AbsoluteHigh></PTZStatus>"
    )
    assert documents.parse_position(partial) == PtzPosition(pan=0)


def absolute(tilt: int | None, pan: int | None, zoom: int | None) -> str:
    """Return the document of an absolute move, in tenths."""
    axes = (("elevation", tilt), ("azimuth", pan), ("absoluteZoom", zoom))
    inner = "".join(f"<{name}>{value}</{name}>" for name, value in axes if value is not None)
    return f"<PTZData><AbsoluteHigh>{inner}</AbsoluteHigh></PTZData>"


async def test_moving_to_a_position_keeps_the_axes_left_out(opened: Open) -> None:
    fake = FakeIsapiDevice("camera_g3")
    ptz = await opened(fake)
    # The channel does not tell where it looks: only what is asked is sent
    await ptz.move_to(pan=90.25)
    assert fake.writes[-1] == ("PUT", f"{OWN}/absolute", absolute(None, 902, None))
    fake.documents[f"{OWN}/status"] = STATUS
    ptz.link.unsupported.clear()
    await ptz.move_to(pan=90)
    assert fake.writes[-1][2] == absolute(-105, 900, 10)
    await ptz.move_to(tilt=45.5, zoom=20)
    assert fake.writes[-1][2] == absolute(455, 1805, 200)
    reads = len(fake.requests)
    await ptz.move_to(pan=0, tilt=0, zoom=0)  # all of it given: nothing to read
    assert fake.writes[-1][2] == absolute(0, 0, 0)
    assert fake.requests[reads:] == [("PUT", f"{OWN}/absolute")]
    await ptz.move_to()
    assert len(fake.requests) == reads + 1


@pytest.mark.parametrize("axis", [{"pan": 361}, {"pan": -1}, {"tilt": -91}, {"tilt": 271}, {"zoom": 101}])
async def test_a_position_out_of_range_is_not_sent(opened: Open, axis: dict[str, float]) -> None:
    fake = FakeIsapiDevice("camera_g3")
    ptz = await opened(fake)
    with pytest.raises(ValueError, match="goes from"):
        await ptz.move_to(**axis)
    assert fake.requests == []


async def test_the_3d_positioning_in_either_spelling_of_its_path(opened: Open) -> None:
    fake = FakeIsapiDevice("camera_g3")
    ptz = await opened(fake)
    document = (
        "<Position3D><StartPoint><positionX>10</positionX><positionY>20</positionY></StartPoint>"
        "<EndPoint><positionX>255</positionX><positionY>0</positionY></EndPoint></Position3D>"
    )
    await ptz.position_3d((10, 20), (255, 0))
    assert fake.writes == [("PUT", f"{OWN}/position3D", document)]
    refuse(fake, f"{OWN}/position3D")
    await ptz.position_3d((10, 20), (255, 0))
    assert fake.writes[-1] == ("PUT", "/ISAPI/PTZCtrl/Channels/1/position3D", document)
    with pytest.raises(ValueError, match="x goes from 0 to 255"):
        await ptz.position_3d((256, 0), (0, 0))


# ------------------------------------------------------------------ moves


async def test_a_move_the_device_ends(opened: Open) -> None:
    fake = FakeIsapiDevice("camera_g3")
    ptz = await opened(fake)
    await ptz.momentary(0.5, pan=-40)
    assert fake.writes == [
        (
            "PUT",
            f"{OWN}/momentary",
            "<PTZData><pan>-40</pan><tilt>0</tilt><zoom>0</zoom>"
            "<Momentary><duration>500</duration></Momentary></PTZData>",
        )
    ]
    with pytest.raises(ValueError, match="millisecond or more"):
        await ptz.momentary(0, pan=10)
    with pytest.raises(ValueError, match="tilt goes from -100 to 100"):
        await ptz.momentary(1, tilt=101)


async def test_what_keeps_moving_has_its_stop(opened: Open) -> None:
    fake = FakeIsapiDevice("camera_g3")
    ptz = await opened(fake)
    lens = "/ISAPI/System/Video/inputs/channels/1"
    await ptz.auto_pan(60)
    await ptz.stop_auto_pan()
    await ptz.focus(-60)
    await ptz.stop_focus()
    await ptz.iris(100)
    await ptz.stop_iris()
    await ptz.start_patrol(3)
    await ptz.pause_patrol(3)
    await ptz.stop_patrol(3)
    assert fake.writes == [
        ("PUT", f"{OWN}/autoPan", "<autoPanData><autoPan>60</autoPan></autoPanData>"),
        ("PUT", f"{OWN}/autoPan", "<autoPanData><autoPan>0</autoPan></autoPanData>"),
        ("PUT", f"{lens}/focus", "<FocusData><focus>-60</focus></FocusData>"),
        ("PUT", f"{lens}/focus", "<FocusData><focus>0</focus></FocusData>"),
        ("PUT", f"{lens}/iris", "<IrisData><iris>100</iris></IrisData>"),
        ("PUT", f"{lens}/iris", "<IrisData><iris>0</iris></IrisData>"),
        ("PUT", f"{OWN}/patrols/3/start", ""),
        ("PUT", f"{OWN}/patrols/3/pause", ""),
        ("PUT", f"{OWN}/patrols/3/stop", ""),
    ]
    with pytest.raises(ValueError, match="auto pan goes from 0 to 100"):
        await ptz.auto_pan(-1)


async def test_the_lens_moves_for_a_time_then_stops(opened: Open) -> None:
    """It stops after its time, when it is cancelled, and when the device refuses the move."""
    fake = FakeIsapiDevice("camera_g3")
    ptz = await opened(fake)
    await ptz.focus_for(0, 60)
    await ptz.iris_for(0, -60)
    assert [body for _, _, body in fake.writes] == [
        "<FocusData><focus>60</focus></FocusData>",
        "<FocusData><focus>0</focus></FocusData>",
        "<IrisData><iris>-60</iris></IrisData>",
        "<IrisData><iris>0</iris></IrisData>",
    ]
    moved = asyncio.Event()
    answer = OK

    def focus(method: str, body: str) -> web.Response:
        moved.set()
        return web.Response(status=200 if answer == OK else 403, text=answer, content_type="application/xml")

    fake.responders["/ISAPI/System/Video/inputs/channels/1/focus"] = focus
    moving = asyncio.create_task(ptz.focus_for(60, 30))
    await moved.wait()
    moving.cancel()
    with pytest.raises(asyncio.CancelledError):
        await moving
    assert fake.writes[-1][2] == "<FocusData><focus>0</focus></FocusData>"
    answer = NOT_SUPPORTED
    with pytest.raises(Unsupported):
        await ptz.focus_for(60, 30)
    assert [body for _, _, body in fake.writes[-2:]] == [
        "<FocusData><focus>30</focus></FocusData>",
        "<FocusData><focus>0</focus></FocusData>",
    ]
    written = len(fake.writes)
    with pytest.raises(ValueError, match="focus goes from"):
        await ptz.focus_for(60, 101)
    assert len(fake.writes) == written


async def test_the_focus_by_itself_and_the_lens_initialized(opened: Open) -> None:
    fake = FakeIsapiDevice("camera_g3")
    ptz = await opened(fake)
    await ptz.focus_once()
    await ptz.reset_lens()
    assert fake.writes == [
        ("PUT", f"{OWN}/onepushfoucs/start", ""),
        ("PUT", f"{OWN}/onepushfoucs/reset", ""),
    ]


# ------------------------------------------------------------------ presets and patrols


async def test_a_preset_stored_and_removed(opened: Open) -> None:
    fake = FakeIsapiDevice("camera_g3")
    ptz = await opened(fake)
    await ptz.set_preset(4, "Gate & garden")
    assert fake.writes == [
        (
            "PUT",
            f"{OWN}/presets/4",
            "<PTZPreset><enabled>true</enabled><id>4</id>"
            "<presetName>Gate &amp; garden</presetName></PTZPreset>",
        )
    ]
    fake.responders[f"{OWN}/presets/5"] = lambda method, body: web.Response(
        text=OK if method != "GET" else "<PTZPreset><id>5</id><presetName>Preset 5</presetName></PTZPreset>",
        content_type="application/xml",
    )
    with pytest.raises(VerifyMismatch):
        await ptz.set_preset(5, "Hall")
    await ptz.remove_preset(5)
    assert fake.requests[-1] == ("DELETE", f"{OWN}/presets/5")
    refuse(fake, f"{OWN}/presets/6")
    with pytest.raises(Unsupported):
        await ptz.remove_preset(6)


async def test_the_patrols_and_what_they_do(opened: Open) -> None:
    fake = FakeIsapiDevice("camera_g3")
    fake.documents[f"{OWN}/patrols"] = PATROLS
    fake.documents[f"{OWN}/patrols/1/status"] = (
        f"<PTZPatrolStatus {NS}><patrolID>1</patrolID><patrolStatus>Running</patrolStatus></PTZPatrolStatus>"
    )
    ptz = await opened(fake)
    assert await ptz.patrols() == (
        Patrol(1, "Night", stops=(PatrolStop(1, 30, timedelta(seconds=15)), PatrolStop(2))),
        Patrol(2, None, enabled=False),
    )
    assert await ptz.patrol_state(1) is PatrolState.RUNNING


@pytest.mark.parametrize(
    ("written", "state"),
    [
        ("<patrolStatus>paused</patrolStatus>", PatrolState.PAUSED),
        ("<patrolStatus>stopped</patrolStatus>", PatrolState.STOPPED),
        ("<patrolStatus>resting</patrolStatus>", PatrolState.OTHER),
        ("", PatrolState.OTHER),
    ],
)
def test_the_state_of_a_patrol(written: str, state: PatrolState) -> None:
    assert documents.parse_patrol_state(parse(f"<PTZPatrolStatus>{written}</PTZPatrolStatus>")) is state


# ------------------------------------------------------------------ auxiliaries, lock, tracking


async def test_the_wiper_and_the_light(opened: Open) -> None:
    fake = FakeIsapiDevice("camera_g3")
    fake.documents[f"{OWN}/auxcontrols"] = AUXILIARIES
    fake.documents[f"{OWN}/auxcontrols/1"] = (
        f"<PTZAux {NS}><id>1</id><type>WIPER</type><status>off</status></PTZAux>"
    )
    ptz = await opened(fake)
    assert await ptz.auxiliaries() == (
        Auxiliary("1", AuxiliaryKind.WIPER, on=False),
        Auxiliary("2", AuxiliaryKind.LIGHT, on=True),
        Auxiliary("3", AuxiliaryKind.OTHER),
    )
    await ptz.switch_auxiliary("1", on=True)
    assert fake.writes == [
        (
            "PUT",
            f"{OWN}/auxcontrols/1",
            f"<PTZAux {NS}><id>1</id><type>WIPER</type><status>on</status></PTZAux>",
        )
    ]
    await ptz.switch_auxiliary("1", on=False)
    assert "<status>off</status>" in fake.writes[-1][2]


async def test_the_lock(opened: Open) -> None:
    fake = FakeIsapiDevice("camera_g3")
    ptz = await opened(fake)
    await ptz.lock(120)
    assert fake.writes == [("PUT", f"{OWN}/lockPTZ", "<LockPTZ><lockTime>120</lockTime></LockPTZ>")]
    assert await ptz.locked_for() == 120
    await ptz.unlock()
    assert await ptz.locked_for() == 0
    with pytest.raises(ValueError, match="0 seconds or more"):
        await ptz.lock(-1)


async def test_the_tracking_of_what_moves(opened: Open) -> None:
    fake = FakeIsapiDevice("camera_g3")
    path = f"{OWN}/moveAutoTracking?format=json"
    fake.documents[path] = '{"MoveAutoTracking": {"enabled": false}}'
    ptz = await opened(fake)
    assert await ptz.auto_tracking() is False
    await ptz.set_auto_tracking(on=True)
    assert fake.writes == [("PUT", path, '{"MoveAutoTracking": {"enabled": true}}')]
    assert await ptz.auto_tracking() is True


@pytest.mark.parametrize(
    ("document", "expected"),
    [
        ({"MoveAutoTracking": {"enabled": "true"}}, True),
        ({"MoveAutoTracking": {"enabled": 0}}, False),
        ({"MoveAutoTracking": {}}, None),
        ({"MoveAutoTracking": "on"}, None),
        ({}, None),
        ([], None),
    ],
)
def test_the_tracking_in_loose_types(document: object, expected: bool | None) -> None:
    assert documents.parse_auto_tracking(document) is expected


# ------------------------------------------------------------------ through a recorder


async def test_what_is_read_through_a_recorder(opened: Open) -> None:
    fake = FakeIsapiDevice("nvr")
    fake.documents[f"{RELAYED}/capabilities"] = RELAYED_CAPABILITIES
    fake.documents[f"{RELAYED}/patrols"] = PATROLS
    ptz = await opened(fake, proxy=True)
    features = await ptz.features()
    assert features == PtzFeatures(controllable=True, position_3d=True)
    assert await ptz.capabilities() is None  # it says that the control is on, not what moves
    assert await ptz.presets() == ()
    assert [patrol.id for patrol in await ptz.patrols()] == [1, 2]
    fake.documents[f"{RELAYED}/presets"] = PRESETS
    ptz.link.unsupported.clear()
    assert await ptz.presets() == (Preset(1, "Gate"),)
    fake.documents[f"{RELAYED}/capabilities"] = CAPABILITIES
    assert await ptz.capabilities() == PtzCapability(pan_tilt=True, presets=(Preset(1, "Gate"),))


async def test_moves_through_a_recorder(opened: Open, monkeypatch: pytest.MonkeyPatch) -> None:
    """A zoom goes alone, a turn without a zoom of 0, and a stop stops every axis."""
    monkeypatch.setattr(ptz_service, "STEP_SECONDS", 0)
    fake = FakeIsapiDevice("nvr")
    ptz = await opened(fake, proxy=True)
    stopped = "<PTZData><pan>0</pan><tilt>0</tilt><zoom>0</zoom></PTZData>"
    await ptz.step("zoom_in")
    await ptz.move(pan=-30)
    await ptz.move(pan=10, tilt=20, zoom=30)
    await ptz.stop()
    assert fake.writes == [
        ("PUT", f"{RELAYED}/continuous", document)
        for document in (
            "<PTZData><zoom>50</zoom></PTZData>",
            stopped,
            "<PTZData><pan>-30</pan><tilt>0</tilt></PTZData>",
            "<PTZData><pan>10</pan><tilt>20</tilt><zoom>30</zoom></PTZData>",
            stopped,
        )
    ]


async def test_commands_through_a_recorder(opened: Open) -> None:
    fake = FakeIsapiDevice("nvr")
    ptz = await opened(fake, proxy=True)
    await ptz.goto(2)
    await ptz.start_patrol(1)
    await ptz.position_3d((0, 0), (255, 255))
    await ptz.focus(60)
    await ptz.focus_once()
    assert [path for _, path, _ in fake.writes] == [
        f"{RELAYED}/presets/2/goto",
        f"{RELAYED}/patrols/1/start",
        f"{RELAYED}/position3D",
        "/ISAPI/ContentMgmt/InputProxy/channels/1/video/focus",
        f"{RELAYED}/onepushfoucs/start",
    ]
    refuse(fake, f"{RELAYED}/onepushfoucs/start")
    await ptz.focus_once()
    assert fake.writes[-1][1] == f"{OWN}/onepushfoucs/start"
    refuse(fake, f"{RELAYED}/lockPTZ")
    with pytest.raises(Unsupported):
        await ptz.lock(10)


async def test_the_same_class_moves_a_camera_of_its_own(opened: Open) -> None:
    fake = FakeIsapiDevice("camera_g3")
    fake.documents[f"{OWN}/capabilities"] = CAPABILITIES
    ptz = await opened(fake)
    assert await ptz.capabilities() == PtzCapability(pan_tilt=True)
    await ptz.goto(1)
    await ptz.move(pan=5)
    assert fake.writes == [
        ("PUT", f"{OWN}/presets/1/goto", ""),
        ("PUT", f"{OWN}/continuous", "<PTZData><pan>5</pan><tilt>0</tilt><zoom>0</zoom></PTZData>"),
    ]


async def test_a_refusal_is_the_devices(opened: Open) -> None:
    """A device that has the feature and refuses now raises its own fault, and is not asked elsewhere."""
    fake = FakeIsapiDevice("camera_g3")
    fake.responders[f"{OWN}/position3D"] = lambda method, body: web.Response(
        status=400,
        text="<ResponseStatus><statusCode>2</statusCode><subStatusCode>deviceBusy</subStatusCode></ResponseStatus>",
        content_type="application/xml",
    )
    ptz = await opened(fake)
    with pytest.raises(DeviceRejected):
        await ptz.position_3d((0, 0), (1, 1))
    assert len(fake.writes) == 1


def test_the_codes() -> None:
    """The codes a consumer may have stored."""
    assert {state.name: state.code for state in PatrolState} == {
        "RUNNING": 1,
        "PAUSED": 2,
        "STOPPED": 3,
        "OTHER": 4,
    }
    assert {kind.name: kind.code for kind in AuxiliaryKind} == {
        "LIGHT": 1,
        "WIPER": 2,
        "FAN": 3,
        "HEATER": 4,
        "OTHER": 5,
    }
