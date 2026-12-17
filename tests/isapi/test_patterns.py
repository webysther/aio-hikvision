"""Level 3: a device as an integration sees it, built only on level 2."""

from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import TYPE_CHECKING

import aiohttp
import pytest

import aiohikvision
from aiohikvision import Camera, DecoderConfig, Hikvision, Kind, StreamId, StreamKind, Supports
from aiohikvision.isapi.wire.faults import BadCredentials, NotIsapi
from aiohikvision.media.webcodecs import h264_codec
from aiohikvision.models.capabilities import Capabilities
from aiohikvision.parsers.capabilities import parse_capabilities
from tests.fakes import FakeIsapiDevice, FakeRtspServer
from tests.fakes.rtsp import SPS
from tests.rtsp.conftest import until

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from aiohttp.test_utils import TestServer

type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]
PATTERNS = Path(__file__).parents[2] / "src/aiohikvision/patterns"
FIXTURES = Path(__file__).parents[1] / "fakes/fixtures"
DOOR_STATION_CAPABILITIES = FIXTURES / "door_station/ISAPI_System_capabilities.xml"
DOOR_CONTROL = "/ISAPI/AccessControl/RemoteControl/door/capabilities"


def door_station_without_video(**overrides: tuple[int, str]) -> FakeIsapiDevice:
    """Return the door station, its capabilities showing neither isSupportSnapshot nor VideoCap."""
    document = (
        DOOR_STATION_CAPABILITIES.read_text()
        .replace("<VideoCap>\n</VideoCap>\n", "")
        .replace("<isSupportSnapshot>true</isSupportSnapshot>\n", "")
    )
    assert "VideoCap" not in document
    return FakeIsapiDevice(
        "door_station", overrides={"/ISAPI/System/capabilities": (200, document), **overrides}
    )


async def test_a_door_station_in_a_few_lines(serve: Serve) -> None:
    """Who it is, what it supports and its camera, answered by attributes; verbs ask the device."""
    fake = FakeIsapiDevice("door_station")
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert (hik.name, hik.model, str(hik.firmware)) == (
            "Door Station",
            "DS-KD8003-IME1(B)",
            "V3.7.3 build 260915",
        )
        assert hik.id == "dskd8003ime1b0120250101enfx0000001"
        assert hik.serial.startswith("DS-KD8003")
        assert hik.kind is Kind.DOOR_STATION
        assert hik.supports == Supports(
            snapshot=True,
            streaming=True,
            events=True,
            smart=False,
            ptz=False,
            two_way_audio=True,
            intercom=True,
            doors=True,
            holidays=False,
            inputs=4,
            outputs=2,
        )
        camera = hik.camera
        assert camera is not None
        assert [stream.id.isapi for stream in camera.streams] == ["101", "102"]
        assert camera.main is not None
        assert camera.sub is not None
        assert camera.sub.video is not None
        assert camera.sub.video.width == 1280
        assert (await camera.snapshot()).startswith(b"\xff\xd8")
        await camera.snapshot(StreamKind.SUB)
        assert fake.requests[-1] == ("GET", "/ISAPI/Streaming/channels/102/picture")
        assert (
            await camera.stream_url()
            == f"rtsp://operator:{fake.password}@127.0.0.1:554/Streaming/Channels/101"
        )
        assert (await camera.stream_url(StreamId(1, 2), credentials=False)).endswith("/Channels/102")
        assert (await hik.report()).device["model"] == "DS-KD8003-IME1(B)"
        await hik.check()
        # Level 2 is one step away, and level 1 one more
        assert hik.device.streaming is camera.streaming
        assert hik.device.link.endpoint.port == server.port
        assert repr(hik) == "<Hikvision door_station DS-KD8003-IME1(B) V3.7.3 build 260915>"
        assert repr(camera) == "<Camera 1: 101, 102>"
        session = hik.device.link._session
    # The session it opened is closed with it
    assert session.closed


async def test_a_recorder_has_a_camera_per_channel(serve: Serve) -> None:
    """A recorder's streams are grouped by channel: a camera each."""
    fake = FakeIsapiDevice("nvr")
    server = await serve(fake)
    async with aiohttp.ClientSession() as session:
        hik = await aiohikvision.connect(
            "127.0.0.1", fake.username, fake.password, port=server.port, session=session
        )
        assert hik.kind is Kind.RECORDER
        assert [camera.channel for camera in hik.cameras] == [1, 2, 3, 4, 5, 6]
        assert [stream.id.isapi for stream in hik.cameras[1].streams] == ["201", "202", "204"]
        await hik.cameras[2].snapshot()
        assert fake.requests[-1] == ("GET", "/ISAPI/Streaming/channels/301/picture")
        await hik.close()
        # A session it was given stays open
        assert not session.closed


async def test_a_device_awaited_then_used_in_async_with(serve: Serve) -> None:
    """An awaited connection is used in ``async with`` too; one made from a Device closes nothing."""
    fake = FakeIsapiDevice("door_station")
    server = await serve(fake)
    async with await aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        session = hik.device.link._session
        from_device = await Hikvision.from_device(hik.device)
        await from_device.close()
        assert not session.closed
    assert session.closed


async def test_a_camera_live(serve: Serve) -> None:
    """``camera.live()`` plays its main stream over RTSP, at the port and with the account of the device."""
    rtsp = FakeRtspServer()
    await rtsp.start()
    accesses = (
        '<AdminAccessProtocolList xmlns="http://www.isapi.org/ver20/XMLSchema"><AdminAccessProtocol>'
        f"<protocol>RTSP</protocol><portNo>{rtsp.port}</portNo></AdminAccessProtocol></AdminAccessProtocolList>"
    )
    fake = FakeIsapiDevice("door_station", overrides={"/ISAPI/Security/adminAccesses": (200, accesses)})
    rtsp.username, rtsp.password = fake.username, fake.password
    server = await serve(fake)
    try:
        async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
            camera = hik.camera
            assert camera is not None
            assert camera.hub is hik.hub
            async with camera.live() as view:
                assert view.stream == rtsp.url(account=False)
                await until(lambda: rtsp.playing)
                await rtsp.picture(key=True)
                await rtsp.flush()
                config = await anext(view)
                assert isinstance(config, DecoderConfig)
                assert config.codec == h264_codec(SPS)
            assert hik.hub.streams == (view.stream,)
        # Closing the device ends its live sessions: its reading thread sees it at the next picture
        await rtsp.picture()
        await rtsp.flush()
        await until(lambda: "TEARDOWN" in rtsp.methods())
    finally:
        await rtsp.stop()


async def test_a_camera_live_on_an_rtsp_port_given_by_hand(serve: Serve) -> None:
    """``rtsp_port`` replaces the port the device reports (554 here): its stream address and live use it."""
    rtsp = FakeRtspServer()
    await rtsp.start()
    fake = FakeIsapiDevice("door_station")
    rtsp.username, rtsp.password = fake.username, fake.password
    server = await serve(fake)
    try:
        async with aiohikvision.connect(
            "127.0.0.1", fake.username, fake.password, port=server.port, rtsp_port=rtsp.port
        ) as hik:
            camera = hik.camera
            assert camera is not None
            assert await camera.stream_url(credentials=False) == rtsp.url(account=False)
            async with camera.live() as view:
                assert view.stream == rtsp.url(account=False)
                await until(lambda: rtsp.playing)
            assert ("GET", "/ISAPI/Security/adminAccesses") not in fake.requests
    finally:
        await rtsp.stop()


async def test_a_camera_live_refused(serve: Serve) -> None:
    """RTSP refusing the account stops the device's link: no viewer nor request logs in again."""
    rtsp = FakeRtspServer()
    await rtsp.start()
    accesses = (
        '<AdminAccessProtocolList xmlns="http://www.isapi.org/ver20/XMLSchema"><AdminAccessProtocol>'
        f"<protocol>RTSP</protocol><portNo>{rtsp.port}</portNo></AdminAccessProtocol></AdminAccessProtocolList>"
    )
    fake = FakeIsapiDevice("door_station", overrides={"/ISAPI/Security/adminAccesses": (200, accesses)})
    rtsp.username, rtsp.password = fake.username, "another"
    server = await serve(fake)
    try:
        async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
            camera = hik.camera
            assert camera is not None
            async with camera.live() as view:
                with pytest.raises(aiohikvision.RtspAuthFailed):
                    await anext(view)
            assert isinstance(hik.device.link.blocked, BadCredentials)
            for _ in range(2):
                with pytest.raises(BadCredentials):
                    async with camera.live():
                        pass
            assert rtsp.failed_logins == 1
            hik.device.link.replace_credentials(fake.username, "another")
            rtsp.password = "another"
            async with camera.live():
                await until(lambda: rtsp.playing)
            assert rtsp.failed_logins == 1
    finally:
        await rtsp.stop()


async def test_a_camera_that_does_not_list_its_streams(serve: Serve) -> None:
    """Without a list of streams the camera of channel 1 is still there, on its main stream."""
    fake = FakeIsapiDevice("camera_g3")
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.kind is Kind.CAMERA
        camera = hik.camera
        assert camera is not None
        assert (camera.channel, camera.streams, camera.main, camera.sub) == (1, (), None, None)
        await camera.snapshot(StreamKind.THIRD)
        assert fake.requests[-1] == ("GET", "/ISAPI/Streaming/channels/103/picture")
        assert repr(camera) == "<Camera 1: no streams listed>"


async def test_a_device_without_video(serve: Serve) -> None:
    """A device whose capabilities show no video has no camera."""
    ns = 'xmlns="http://www.isapi.org/ver20/XMLSchema"'
    fake = FakeIsapiDevice(
        "camera_g3",
        overrides={"/ISAPI/System/capabilities": (200, f"<DeviceCap {ns}><EventCap/></DeviceCap>")},
    )
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.cameras == ()
        assert hik.camera is None
        assert hik.supports.streaming is False


async def test_a_door_station_whose_capabilities_show_no_video(serve: Serve) -> None:
    """Its calls imply a camera: the one /ISAPI/Streaming/channels lists, with its streams."""
    fake = door_station_without_video()
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.kind is Kind.DOOR_STATION
        assert hik.device.streaming is not None
        assert (hik.supports.streaming, hik.supports.snapshot) == (None, False)
        camera = hik.camera
        assert camera is not None
        assert camera.streaming is hik.device.streaming
        assert [stream.id.isapi for stream in camera.streams] == ["101", "102"]
        assert (await camera.snapshot()).startswith(b"\xff\xd8")
        assert hik.door_station is not None


@pytest.mark.parametrize("status", [403, 404, 500])
async def test_a_door_station_without_video_nor_streams(serve: Serve, status: int) -> None:
    """Showing no video, a door station whose /ISAPI/Streaming/channels fails has no camera."""
    fake = door_station_without_video(**{"/ISAPI/Streaming/channels": (status, "")})
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.device.streaming is not None
        assert hik.cameras == ()
        assert hik.camera is None
        assert hik.door_station is not None


async def test_a_door_station_whose_capabilities_show_no_events(serve: Serve) -> None:
    """Its calls and doors imply them: the device is asked, and may be subscribed to."""
    document = re.sub(r"<EventCap>.*?</EventCap>", "", DOOR_STATION_CAPABILITIES.read_text(), flags=re.DOTALL)
    assert "EventCap" not in document
    fake = FakeIsapiDevice("door_station", overrides={"/ISAPI/System/capabilities": (200, document)})
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.device.events is not None
        assert hik.events is not None
        assert hik.events.sources
        assert hik.supports.events is None  # not shown, nor ruled out


async def test_a_refused_account_closes_what_it_opened(serve: Serve) -> None:
    """A device that refuses the account raises, and the session opened for it is closed."""
    fake = FakeIsapiDevice("door_station")
    server = await serve(fake)
    connecting = aiohikvision.connect("127.0.0.1", fake.username, "wrong", port=server.port)
    with pytest.raises(BadCredentials):
        async with connecting:
            pass  # never reached
    assert connecting._client._session is None


async def test_a_web_session_login_reaches_the_link(serve: Serve) -> None:
    """``session_login`` logs in as the web page does, here to a device that has no such login."""
    fake = FakeIsapiDevice("door_station")
    server = await serve(fake)
    connecting = aiohikvision.connect(
        "127.0.0.1", fake.username, fake.password, port=server.port, session_login=True
    )
    with pytest.raises(NotIsapi, match="no web session login"):
        await connecting


async def test_basic_over_http_allowed_reaches_the_link(serve: Serve) -> None:
    """``allow_basic_over_http`` is the link's: off unless asked for."""
    fake = FakeIsapiDevice("door_station")
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.device.link._allow_basic_over_http is False
    async with aiohikvision.connect(
        "127.0.0.1", fake.username, fake.password, port=server.port, allow_basic_over_http=True
    ) as hik:
        assert hik.device.link._allow_basic_over_http is True
        assert hik.device.link.auth_scheme == "digest"


@pytest.mark.parametrize(
    ("device_type", "document", "kind"),
    [
        ("VIS", None, Kind.DOOR_STATION),
        ("IPCamera", None, Kind.CAMERA),
        ("IPDome", None, Kind.CAMERA),
        ("HybirdNVR", None, Kind.RECORDER),
        ("DVR", None, Kind.RECORDER),
        (None, "<DeviceCap><VideoIntercomCap/></DeviceCap>", Kind.DOOR_STATION),
        (None, "<DeviceCap><isSupportSnapshot>true</isSupportSnapshot></DeviceCap>", Kind.CAMERA),
        ("AccessControl", None, Kind.OTHER),
    ],
)
def test_what_a_device_is(device_type: str | None, document: str | None, kind: Kind) -> None:
    """The kind of a device comes from its deviceType, and from its domains when that says little."""
    from aiohikvision.isapi.wire.xmlview import parse  # noqa: PLC0415  # only this test

    capabilities = parse_capabilities(parse(document)) if document else Capabilities()
    assert Kind.of(device_type, capabilities) is kind


@pytest.mark.parametrize(
    ("device_type", "sub_type", "model", "kind"),
    [
        # Indoor stations that say VIS, as a door station does: by their subDeviceType
        # (Hikvision-Addons #260, #327: an indoor station sold under another brand), or by their model
        # (Hikvision-Addons #372, V2.2.36, which says no subDeviceType)
        ("VIS", "indoor", "DS-KH6320-WTE1", Kind.INDOOR_STATION),
        ("VIS", "indoor", "SMA-VIPTS1-700407", Kind.INDOOR_STATION),
        ("VIS", None, "DS-KH9310-WTE1(B)", Kind.INDOOR_STATION),
        # Indoor stations of V2.1 and V2.2 that say DVR (Hikvision-Addons #144, #139, #243, #260)
        ("DVR", None, "DS-KH6320-WTE1", Kind.INDOOR_STATION),
        ("DVR", None, "DS-KH6320Y-WTE2", Kind.INDOOR_STATION),
        ("DVR", None, "DS-KH8350-WTE1", Kind.INDOOR_STATION),
        # Older intercoms: Talkback (a DS-KD8003-IME1 on V2.0.8, Hikvision-Addons #194), and
        # EmbeddedNetVIS (doorbells and an indoor station of the first generation: #191, #196, #84)
        ("Talkback", None, "DS-KD8003-IME1", Kind.DOOR_STATION),
        ("Talkback", None, "Hikvision device", Kind.DOOR_STATION),
        ("EmbeddedNetVIS", None, "DS-KB6403-WIP", Kind.DOOR_STATION),
        ("EmbeddedNetVIS", None, "DS-KB8112-IM", Kind.DOOR_STATION),
        ("EmbeddedNetVIS", None, "DS-KH8301-WT", Kind.INDOOR_STATION),
        # Door stations stay door stations, by their subDeviceType, model or deviceType
        ("VIS", "doorStation", "DS-KD8003-IME1(B)", Kind.DOOR_STATION),
        ("VIS", "villaDoorStation", "DS-KV6113-WPE1(C)", Kind.DOOR_STATION),
        ("Vis", None, "DS-KV8113-WME1(B)", Kind.DOOR_STATION),
        ("VIS", None, "VDM10-VM-2W-2.0", Kind.DOOR_STATION),
        # Recorders that say IPC (hikvision_next #23, #255, #108, #178, #360, #34, #38, #50; pyHik #8,
        # #10, #57): by their model, as these say nothing else
        ("IPC", None, "DS-7616NI-E2/16P", Kind.RECORDER),
        ("IPC", None, "DS-7608NI-E2/A", Kind.RECORDER),
        ("IPC", None, "DS-7108N-SN/P", Kind.RECORDER),
        ("IPC", None, "DS-7108HQHI-K1", Kind.RECORDER),
        ("IPC", None, "DS-7208HQHI-K1/E", Kind.RECORDER),
        ("IPC", None, "iDS-7208HUHI-M1/S", Kind.RECORDER),
        ("IPC", None, "iDS-7204HUHI-M1/FA/A", Kind.RECORDER),
        ("IPC", None, "DS-7204HUHI-K1", Kind.RECORDER),
        ("IPC", None, "ERI-K104-P4", Kind.RECORDER),
        # Others as before
        ("IPCamera", None, "DS-2CD2347G3-LIY", Kind.CAMERA),
        ("ACS", "accessControlTerminal", "DS-K1T342MFWX", Kind.OTHER),
        ("PWA", None, "DS-PWA64-L-WE", Kind.OTHER),
    ],
)
def test_what_a_device_is_by_who_it_says_it_is(
    device_type: str, sub_type: str | None, model: str, kind: Kind
) -> None:
    """Its subDeviceType and the start of its model correct a deviceType that misleads."""
    assert Kind.of(device_type, Capabilities(), model=model, sub_type=sub_type) is kind


@pytest.mark.parametrize(
    ("proxied", "kind"),
    [
        # IP cameras it reaches: a recorder (hikvision_next #23, a DS-7616NI-E2/16P that says IPC)
        ("<inputProxyNums>16</inputProxyNums>", Kind.RECORDER),
        # None, as a camera says
        ("<inputProxyNums>0</inputProxyNums>", Kind.CAMERA),
        ("", Kind.CAMERA),
    ],
)
def test_a_recorder_by_the_cameras_it_reaches(proxied: str, kind: Kind) -> None:
    """A device that reaches IP cameras is a recorder, whatever its deviceType and model say."""
    from aiohikvision.isapi.wire.xmlview import parse  # noqa: PLC0415  # only this test

    document = f"<DeviceCap><SysCap>{proxied}</SysCap><VideoCap/></DeviceCap>"
    assert Kind.of("IPC", parse_capabilities(parse(document)), model="DS-0000NVR") is kind


async def test_an_indoor_station_that_says_vis(serve: Serve) -> None:
    """An indoor station whose capabilities show none of its flags, by its subDeviceType.

    A DS-KH6320-WTE1 (V2.2.100, Hikvision-Addons #260) says VIS and ``indoor``.
    """
    info = (
        (FIXTURES / "door_station/ISAPI_System_deviceInfo.xml")
        .read_text()
        .replace("DS-KD8003-IME1(B)", "DS-KH6320-WTE1")
        .replace("<subDeviceType>doorStation</subDeviceType>", "<subDeviceType>indoor</subDeviceType>")
    )
    fake = FakeIsapiDevice(
        "door_station",
        overrides={"/ISAPI/System/deviceInfo": (200, info)},
    )
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.kind is Kind.INDOOR_STATION
        assert hik.door_station is None
        assert hik.indoor_station is not None


async def test_a_door_station_that_says_talkback(serve: Serve) -> None:
    """A DS-KD8003-IME1 on V2.0.8 says Talkback (Hikvision-Addons #194): a door station, by its model.

    Its intercom says nothing here: it is taken at its word, as one that says VIS.
    """
    info = (
        (FIXTURES / "door_station/ISAPI_System_deviceInfo.xml")
        .read_text()
        .replace("DS-KD8003-IME1(B)", "DS-KD8003-IME1")
        .replace("V3.7.3", "V2.0.8")
        .replace("<deviceType>VIS</deviceType>", "<deviceType>Talkback</deviceType>")
        .replace("<subDeviceType>doorStation</subDeviceType>\n", "")
    )
    fake = FakeIsapiDevice(
        "door_station",
        overrides={
            "/ISAPI/System/deviceInfo": (200, info),
            "/ISAPI/VideoIntercom/capabilities": (404, ""),
            DOOR_CONTROL: (404, ""),
        },
    )
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert (hik.device.identity.device_type, hik.device.identity.sub_type) == ("Talkback", None)
        assert hik.kind is Kind.DOOR_STATION
        assert hik.door_station is not None
        assert hik.door_station.info.doors == ()


async def test_a_recorder_that_says_ipc(serve: Serve) -> None:
    """A recorder that says IPC, its model anonymized: by the IP cameras it reaches."""
    info = (
        (FIXTURES / "nvr/ISAPI_System_deviceInfo.xml")
        .read_text()
        .replace(">NVR</deviceType>", ">IPC</deviceType>")
    )
    fake = FakeIsapiDevice("nvr", overrides={"/ISAPI/System/deviceInfo": (200, info)})
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.device.identity.device_type == "IPC"
        assert hik.kind is Kind.RECORDER


def test_a_device_that_says_nothing_supports_nothing_known() -> None:
    """Without capabilities every answer is None: unknown, not absent."""
    supports = Supports.of(Capabilities())
    assert supports == Supports(None, None, None, None, None, None, None, None, None, None, None)


def test_level_3_is_built_on_level_2_only() -> None:
    """The patterns never reach the wire: they go through Device and its services."""
    for source in PATTERNS.glob("*.py"):
        for node in ast.walk(ast.parse(source.read_text())):
            if isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith(("aiohikvision.isapi", "aiohikvision.parsers")), source


def test_the_names_of_level_3() -> None:
    """Level 3 is what the package offers first."""
    for name in ("connect", "Hikvision", "Camera", "Kind", "Supports"):
        assert name in aiohikvision.__all__
    assert Hikvision.__module__ == Camera.__module__ == "aiohikvision.patterns.hikvision"
