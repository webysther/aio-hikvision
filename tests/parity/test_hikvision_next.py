"""Parity with hikvision_next: its ISAPI client and the library, on the same fake devices.

hikvision_next's client (``isapi/`` of its integration) is asynchronous (httpx) and needs no Home
Assistant: it is imported alone, from its clone. It has no license: its code is run here, never
copied, and what is compared is what it reads and writes. Besides the library's fixtures, the
fake device serves hikvision_next's own device dumps, read from the clone too. Where a row's
work is in its integration (diagnostics, the binary sensors), the test says so.
"""

from __future__ import annotations

import contextlib
import json
import re
from typing import TYPE_CHECKING, Any, Final

import pytest
from aiohttp import web

from aiohikvision import Detection, Kind, PortKind
from aiohikvision.isapi.wire.faults import InsecureAuth
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.models.events import EventSource
from aiohikvision.models.system import AlarmServer
from aiohikvision.parsers.detections import paths
from aiohikvision.parsers.system import parse_alarm_servers
from aiohikvision.services.detections import DetectionExcluded
from tests.fakes import FakeIsapiDevice
from tests.fakes.isapi import event_xml
from tests.parity._harness import connect, load, row, writes, xml_differences
from tests.parity.test_pyhik import HOLIDAYS
from tests.upstream._hikvision_next import DUMPS, SOURCES, Dump

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from aiohttp.test_utils import TestServer

    from tests.parity.conftest import Certificate, Serve

pytestmark = [
    pytest.mark.parity,
    # hikvision_next hands httpx its documents as data=, which httpx deprecates
    pytest.mark.filterwarnings("ignore:Use 'content=:DeprecationWarning"),
]

PROJECT: Final = "next"
PROFILES: Final = ("camera_g2", "camera_g3", "camera_noio", "nvr", "door_station")
EVERY_DEVICE: Final = [
    *(pytest.param(profile, id=profile) for profile in PROFILES),
    *(pytest.param(dump, id=dump.stem) for dump in DUMPS),
]
"""The library's fake devices and hikvision_next's device dumps."""
RECORDERS: Final = [
    param for param in EVERY_DEVICE if param.id == "nvr" or re.match(r"i?DS-7", str(param.id))
]
"""The recorders among them."""

KINDS: Final = {
    "motiondetection": Detection.MOTION,
    "tamperdetection": Detection.TAMPER,
    "videoloss": Detection.VIDEO_LOSS,
    "scenechangedetection": Detection.SCENE_CHANGE,
    "fielddetection": Detection.INTRUSION,
    "linedetection": Detection.LINE_CROSSING,
    "regionentrance": Detection.REGION_ENTRANCE,
    "regionexiting": Detection.REGION_EXITING,
    "pir": Detection.PIR,
    "thermometry": Detection.THERMOMETRY,
}
"""hikvision_next's event ids and the library's detections."""


def isapi(module: str = "isapi") -> Any:
    """Return hikvision_next's client package, or a module of it, from its clone."""
    return load(
        "hikvision_next",
        module,
        under="custom_components/hikvision_next",
        requires=("httpx", "xmltodict"),
    )


@pytest.fixture
def device(request: pytest.FixtureRequest, tmp_path: Path) -> FakeIsapiDevice:
    """Serve a fake device: a profile of the library's, or a dump of hikvision_next's."""
    source: str | Path = request.param
    isapi()  # skipped without the clone
    return FakeIsapiDevice(source if isinstance(source, str) else Dump(source).profile(tmp_path))


@contextlib.asynccontextmanager
async def client(
    fake: FakeIsapiDevice, server: TestServer, *, read: bool = True, scheme: str = "http", **options: object
) -> AsyncIterator[Any]:
    """Make hikvision_next's client and have it read the device, as its integration sets up an entry."""
    made = isapi().ISAPIClient(f"{scheme}://127.0.0.1:{server.port}", fake.username, fake.password, **options)
    try:
        if read:
            made.pending_initialization = True
            await made.get_hardware_info()
            made.pending_initialization = False
        yield made
    finally:
        if made._session is not None:
            await made._session.aclose()


# ------------------------------------------------------------------------------------ connection


@row(PROJECT, "Asynchronous (asyncio)")
async def test_asynchronous(serve: Serve) -> None:
    """Both read the device in the event loop, without a thread.

    Before: ``await client.get_hardware_info()``. After: ``async with aiohikvision.connect(...) as hik``.
    """
    fake = FakeIsapiDevice("camera_g2")
    server = await serve(fake)
    async with client(fake, server) as theirs, connect(fake, server) as hik:
        assert hik.name == theirs.device_info.name


@row(PROJECT, "Digest authentication")
@pytest.mark.parametrize("profile", PROFILES)
async def test_digest_authentication(serve: Serve, profile: str) -> None:
    """Both log in to a device that offers digest only, without a refused login.

    Before: ``ISAPIClient("http://host", user, password)``. After: ``connect(host, user, password)``.
    """
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    async with client(fake, server) as theirs, connect(fake, server) as hik:
        assert hik.serial == theirs.device_info.serial_no
    assert fake.failed_logins == 0


@row(PROJECT, "Basic authentication")
async def test_basic_authentication(serve: Serve) -> None:
    """Both log in to a device that offers Basic only, over plain HTTP.

    Before: ``ISAPIClient(...)``, which takes Basic whenever it is offered. After: ``connect(...,
    allow_basic_over_http=True)``.
    """
    fake = FakeIsapiDevice("camera_g2", basic=True, digest=False)
    server = await serve(fake)
    async with client(fake, server) as theirs, connect(fake, server, allow_basic_over_http=True) as hik:
        assert hik.name == theirs.device_info.name
    assert fake.failed_logins == 0


@row(PROJECT, "Basic authentication")
async def test_basic_over_http_needs_the_option(serve: Serve) -> None:
    """The library sends Basic over plain HTTP only when asked to.

    Differs: by design: a device that offers only Basic over plain HTTP raises ``InsecureAuth`` and
    is sent no password, which would cross the network in clear text, unless
    ``allow_basic_over_http=True``.
    """
    isapi()  # measured only where hikvision_next is cloned, as the rest of the row
    fake = FakeIsapiDevice("camera_g2", basic=True, digest=False)
    server = await serve(fake)
    with pytest.raises(InsecureAuth):
        async with connect(fake, server):
            pass


@row(PROJECT, "HTTPS with the device's own certificate")
async def test_https_with_the_devices_own_certificate(serve: Serve, device_certificate: Certificate) -> None:
    """Both read a device over HTTPS whose certificate is its own.

    Before: ``ISAPIClient("https://host", ..., verify_ssl=False)``, which does not check it. After:
    ``connect(..., https=True, ssl_context=context)``, the context trusting that certificate.
    """
    fake = FakeIsapiDevice("camera_g2")
    server = await serve(fake, ssl=device_certificate.server)
    async with (
        client(fake, server, scheme="https", verify_ssl=False) as theirs,
        connect(fake, server, ssl_context=device_certificate.client()) as hik,
    ):
        assert hik.name == theirs.device_info.name


@row(PROJECT, "Raw ISAPI request")
async def test_raw_isapi_request(serve: Serve) -> None:
    """Both send a request as given and return the device's answer as text.

    Before: the action ``hikvision_next.isapi_request`` (``client.request(method, path,
    present="xml", data=payload)``). After: ``await hik.device.link.call(method, path, body=...)``
    (``.text``).
    """
    fake = FakeIsapiDevice("camera_g2")
    server = await serve(fake)
    async with client(fake, server, read=False) as theirs, connect(fake, server) as hik:
        answer = await theirs.request("GET", "System/deviceInfo", present="xml")
        assert (await hik.device.link.call("GET", "/ISAPI/System/deviceInfo")).text == answer


# ------------------------------------------------------------------------------------ the device


@row(PROJECT, "Name, model, serial, firmware")
@pytest.mark.parametrize("device", EVERY_DEVICE, indirect=True)
async def test_name_model_serial_firmware(serve: Serve, device: FakeIsapiDevice) -> None:
    """Both read the same name, model, serial and firmware version.

    Before: ``client.device_info`` (``name``, ``model``, ``serial_no``, ``firmware``). After:
    ``hik.name``, ``hik.model``, ``hik.serial``, ``hik.firmware``. Differs: ``str(hik.firmware)``
    is the version and its build ("V5.7.3 build 220112").
    """
    server = await serve(device)
    async with client(device, server) as theirs, connect(device, server) as hik:
        info = theirs.device_info
        assert [hik.name, hik.model, hik.serial] == [info.name, info.model, info.serial_no]
        assert str(hik.firmware).split(" build")[0] == info.firmware


@row(PROJECT, "MAC address")
@pytest.mark.parametrize("device", EVERY_DEVICE, indirect=True)
async def test_mac_address(serve: Serve, device: FakeIsapiDevice) -> None:
    """Both read the device's MAC address.

    Before: ``client.device_info.mac_address``. After: ``hik.device.identity.mac``.
    """
    server = await serve(device)
    async with client(device, server) as theirs, connect(device, server) as hik:
        assert hik.device.identity.mac == theirs.device_info.mac_address


@row(PROJECT, "A stable id for unique IDs")
@pytest.mark.parametrize("device", EVERY_DEVICE, indirect=True)
async def test_a_stable_id_for_unique_ids(serve: Serve, device: FakeIsapiDevice) -> None:
    """Both know a device by its serial number, the library's without separators.

    Before: ``client.device_info.serial_no`` (the device's identifier; slugified in the unique
    IDs). After: ``hik.serial``, the same text, to keep those; ``hik.id`` for new ones. Differs:
    ``hik.id`` is the serial in lower case, letters and digits only.
    """
    server = await serve(device)
    async with client(device, server) as theirs, connect(device, server) as hik:
        serial = theirs.device_info.serial_no
        assert hik.serial == serial
        assert hik.id == re.sub(r"[\W_]", "", serial).lower()


@row(PROJECT, "Camera or recorder")
@pytest.mark.parametrize("device", EVERY_DEVICE, indirect=True)
async def test_camera_or_recorder(serve: Serve, device: FakeIsapiDevice) -> None:
    """Both tell a recorder from a camera.

    Before: ``client.device_info.is_nvr`` (more than one camera input in its capabilities).
    After: ``hik.kind is Kind.RECORDER``.
    """
    server = await serve(device)
    async with client(device, server) as theirs, connect(device, server) as hik:
        assert (hik.kind is Kind.RECORDER) is theirs.device_info.is_nvr


@row(PROJECT, "What the device can do, in short")
@pytest.mark.parametrize("device", EVERY_DEVICE, indirect=True)
async def test_what_the_device_can_do_in_short(serve: Serve, device: FakeIsapiDevice) -> None:
    """Both count the same inputs and outputs, and agree on holidays.

    Before: ``client.capabilities`` (``input_ports``, ``output_ports``, ``support_holiday_mode``).
    After: ``hik.supports`` (``inputs``, ``outputs``, ``holidays``). Differs: each is None where
    hikvision_next gives 0 or False, for a device that does not say.
    """
    server = await serve(device)
    async with client(device, server) as theirs, connect(device, server) as hik:
        can = theirs.capabilities
        ours = (hik.supports.inputs or 0, hik.supports.outputs or 0, bool(hik.supports.holidays))
        assert ours == (can.input_ports, can.output_ports, can.support_holiday_mode)


@row(PROJECT, "Reboot")
async def test_reboot(serve: Serve) -> None:
    """Both ask the device to restart with the same request.

    Before: ``await client.reboot()``. After: ``await hik.reboot()``.
    """
    fake = FakeIsapiDevice("camera_g2")
    server = await serve(fake)
    async with client(fake, server) as theirs, connect(fake, server) as hik:
        await theirs.reboot()
        first = [path for path, _ in writes(fake)]
        await hik.reboot()
        assert [path for path, _ in writes(fake)] == first == ["/ISAPI/System/reboot"]


@row(PROJECT, "An anonymized dump to report a device")
def test_an_anonymized_dump_to_report_a_device() -> None:
    """Both give a dump to report a device.

    Before: the diagnostics of its Home Assistant entry. After: ``await hik.report()``.
    """
    isapi()
    pytest.skip("hikvision_next's dump is its Home Assistant diagnostics, not loaded by the harness")


# ---------------------------------------------------------------------------- cameras and streams


@row(PROJECT, "The channels of a camera or recorder")
@pytest.mark.parametrize("device", EVERY_DEVICE, indirect=True)
async def test_the_channels_of_a_camera_or_recorder(serve: Serve, device: FakeIsapiDevice) -> None:
    """Both list the same video channels.

    Before: ``client.cameras`` (``.id``). After: ``hik.cameras`` (``.channel``) for a camera's own,
    ``await hik.channels()`` for a recorder's. Differs: a recorder's camera without any stream is
    no channel of the library's: ``await hik.device.system.proxy_channels()`` has it.
    """
    server = await serve(device)
    async with client(device, server) as theirs, connect(device, server) as hik:
        listed = {camera.id for camera in theirs.cameras}
        streaming = {camera.id for camera in theirs.cameras if camera.streams}
        if hik.kind is Kind.RECORDER:
            ours = {channel.camera.channel for channel in await hik.channels()}
        else:
            ours = {camera.channel for camera in hik.cameras}
        if not listed:
            pytest.skip("the fixture has no list of streams, where hikvision_next finds a camera's channels")
        assert streaming <= ours <= listed


@row(PROJECT, "A recorder's IP cameras: model and serial")
@pytest.mark.parametrize("device", RECORDERS, indirect=True)
async def test_a_recorders_ip_cameras_model_and_serial(serve: Serve, device: FakeIsapiDevice) -> None:
    """Both read who each camera behind a recorder is.

    Before: ``client.cameras`` (``name``, ``model``, ``serial_no``, ``firmware``, ``ip_addr``). After:
    ``await hik.device.system.proxy_channels()``, or ``channel.source`` of ``await hik.channels()``
    (``name``, ``model``, ``serial``, ``firmware``, ``address``). Differs: hikvision_next makes up the
    serial of a camera whose recorder gives none or repeats one, and writes "Unknown" for a missing
    model; the library gives what the recorder says, None when it says nothing.
    """
    server = await serve(device)
    async with client(device, server) as theirs, connect(device, server) as hik:
        made_up = f"{theirs.device_info.serial_no}_"
        ip_cameras = {
            camera.id: (
                camera.name,
                camera.model,
                None if camera.serial_no.startswith(made_up) else camera.serial_no,
                camera.firmware,
                camera.ip_addr,
            )
            for camera in theirs.cameras
            if hasattr(camera, "ip_addr")
        }
        sources = {source.id: source for source in await hik.device.system.proxy_channels()}
    assert sources.keys() == ip_cameras.keys()
    for number, (name, model, serial, firmware, address) in ip_cameras.items():
        source = sources[number]
        assert (source.name, source.model, source.firmware, source.address) == (
            name,
            None if model == "Unknown" else model,
            firmware,
            address,
        )
        assert serial is None or source.serial == serial


@row(PROJECT, "A DVR's analog channels")
@pytest.mark.parametrize("device", RECORDERS, indirect=True)
async def test_a_dvrs_analog_channels(serve: Serve, device: FakeIsapiDevice) -> None:
    """Both list the channels of a recorder's own video inputs.

    Before: the ``AnalogCamera`` of ``client.cameras``. After: the local ones of ``await
    hik.channels()`` (``channel.local``).
    """
    server = await serve(device)
    async with client(device, server) as theirs, connect(device, server) as hik:
        analog = [camera.id for camera in theirs.cameras if not hasattr(camera, "ip_addr")]
        local = [channel.camera.channel for channel in await hik.channels() if channel.local]
    assert local == analog


@row(PROJECT, "Each channel's streams (main, sub, third, transcoded)")
@pytest.mark.parametrize("device", EVERY_DEVICE, indirect=True)
async def test_each_channels_streams(serve: Serve, device: FakeIsapiDevice) -> None:
    """Both read the same streams of each channel, with their codec, size and sound.

    Before: ``camera.streams`` (``id``, ``codec``, ``width``, ``height``, ``audio``). After:
    ``camera.streams`` (``stream.id.isapi``, ``stream.video``, ``stream.audio``). Differs: the
    library lists the enabled streams, from one request; hikvision_next asks for each by its id,
    and keeps the switched off ones.
    """
    server = await serve(device)
    async with client(device, server) as theirs, connect(device, server) as hik:
        asked = {
            stream.id: (int(stream.width), int(stream.height), stream.audio)
            for camera in theirs.cameras
            for stream in camera.streams
            if stream.enabled == "true"
        }
        listed = {
            int(stream.id.isapi): (
                (stream.video.width, stream.video.height) if stream.video else None,
                stream.audio is not None,
            )
            for camera in hik.cameras
            for stream in camera.streams
        }
    if not asked:
        pytest.skip("the fixture has no stream hikvision_next asks for")
    ours = {number: (*(size or ()), sound) for number, (size, sound) in listed.items()}
    assert {number: ours.get(number) for number in asked} == asked


@row(PROJECT, "Snapshot")
async def test_snapshot(serve: Serve) -> None:
    """Both take the same picture of channel 1's main stream.

    Before: ``await client.get_camera_image(stream)``. After: ``await hik.camera.snapshot()``.
    """
    fake = FakeIsapiDevice("door_station")
    server = await serve(fake)
    async with client(fake, server) as theirs, connect(fake, server) as hik:
        assert hik.camera is not None
        assert await hik.camera.snapshot() == await theirs.get_camera_image(theirs.cameras[0].streams[0])


@row(PROJECT, "Snapshot at a given size")
async def test_snapshot_at_a_given_size(serve: Serve) -> None:
    """Both ask the device for a picture of a given size with the same request.

    Before: ``await client.get_camera_image(stream, width=...)``. After: ``await
    hik.device.streaming.snapshot(width=..., height=...)``. Differs: without a size,
    hikvision_next asks for the stream's own; the library leaves it to the device.
    """
    fake = FakeIsapiDevice("door_station")
    server = await serve(fake)
    async with client(fake, server) as theirs, connect(fake, server) as hik:
        stream = theirs.cameras[0].streams[0]
        await theirs.get_camera_image(stream)
        asked = fake.requests[-1]
        assert "videoResolutionWidth" in asked[1]
        assert hik.device.streaming is not None
        await hik.device.streaming.snapshot(width=int(stream.width), height=int(stream.height))
        assert fake.requests[-1] == asked


@row(PROJECT, "Snapshot relayed by the recorder, and a retry when the device is busy")
@pytest.mark.parametrize("answer", ["badXmlContent", "deviceError"])
async def test_snapshot_relayed_or_asked_again(
    serve: Serve, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, answer: str
) -> None:
    """Both take a channel's picture from the recorder's relay, or ask again after a device error.

    The refusals are the ones hikvision_next recorded, read from its clone. Before: ``await
    client.get_camera_image(stream)``. After: ``await hik.camera.snapshot()``.
    """
    isapi()
    monkeypatch.setattr("aiohikvision.services.streaming.SNAPSHOT_RETRY_DELAY", 0)
    refusal = (SOURCES / "ISAPI" / "Streaming.channels.x0y.picture" / f"{answer}.xml").read_bytes()
    recorder = next(dump for dump in DUMPS if dump.stem == "DS-7616NI-Q2")
    picture = b"\xff\xd8\xff\xe0picture\xff\xd9"
    taken: list[bytes] = []
    for _ in range(2):  # a device for each: the first refusal is its own
        fake = FakeIsapiDevice(Dump(recorder).profile(tmp_path))
        server = await serve(fake)
        asked: list[str] = []

        def answered(_method: str, _body: str, asked: list[str] = asked) -> web.Response:
            asked.append("picture")
            refused = answer == "badXmlContent" or len(asked) == 1
            return web.Response(
                body=refusal if refused else picture,
                content_type="application/xml" if refused else "image/jpeg",
            )

        fake.responders["/ISAPI/Streaming/channels/101/picture"] = answered
        if not taken:
            async with client(fake, server) as theirs:
                taken.append(await theirs.get_camera_image(theirs.get_camera_by_id(1).streams[0]))
        else:
            async with connect(fake, server) as hik:
                assert hik.camera is not None
                taken.append(await hik.camera.snapshot())
        relayed = [path for _, path in fake.requests if "StreamingProxy/channels/101/picture" in path]
        assert bool(relayed) is (answer == "badXmlContent")
    assert taken[0] == taken[1]
    assert taken[0].startswith(b"\xff\xd8")


def same_source(first: str | None, second: str) -> bool:
    """Tell whether two RTSP addresses are the same, the case of ``Channels`` apart."""
    return first is not None and first.replace("/Channels/", "/channels/") == second


@row(PROJECT, "RTSP address on the port the device reports")
@pytest.mark.parametrize("device", EVERY_DEVICE, indirect=True)
async def test_rtsp_address_on_the_port_the_device_reports(serve: Serve, device: FakeIsapiDevice) -> None:
    """Both give the same RTSP address of the main stream, the account in it.

    Before: ``client.get_stream_source(stream)``. After: ``await hik.camera.stream_url()``.
    """
    server = await serve(device)
    async with client(device, server) as theirs, connect(device, server) as hik:
        if not theirs.cameras or not theirs.cameras[0].streams:
            pytest.skip("the fixture has no stream hikvision_next asks for")
        stream = theirs.cameras[0].streams[0]
        camera = next(each for each in hik.cameras if each.channel == theirs.cameras[0].id)
        ours = next(each for each in camera.streams if int(each.id.isapi) == stream.id)
        # The library writes "Channels", as Hikvision does; devices take either
        assert same_source(await camera.stream_url(ours.id), theirs.get_stream_source(stream))


@row(PROJECT, "RTSP port given by hand")
async def test_rtsp_port_given_by_hand(serve: Serve) -> None:
    """Both give the RTSP address on a port given by hand, for a device behind port forwarding.

    Before: ``ISAPIClient(..., rtsp_port_forced=8554)``. After: ``connect(..., rtsp_port=8554)``.
    """
    fake = FakeIsapiDevice("door_station")
    server = await serve(fake)
    async with (
        client(fake, server, rtsp_port_forced=8554) as theirs,
        connect(fake, server, rtsp_port=8554) as hik,
    ):
        assert hik.camera is not None
        source = theirs.get_stream_source(theirs.cameras[0].streams[0])
        assert ":8554/" in source
        assert same_source(await hik.camera.stream_url(), source)


# ------------------------------------------------------------------------------------------ events


def parsed(body: str) -> Any:
    """Return what hikvision_next reads from a posted alert."""
    return isapi().ISAPIClient.parse_event_notification(body)


def kind_of(event_id: str) -> str:
    """Return the library's kind of an event hikvision_next names (its ids spell some types its way)."""
    return EventSource({"motiondetection": "vmd"}.get(event_id, event_id)).kind


@row(PROJECT, "Alerts posted to a notification host (push)")
async def test_alerts_posted_to_a_notification_host(serve: Serve) -> None:
    """Both take an alert the device posted to a notification host.

    Before: the view of ``/api/hikvision``, through ``ISAPIClient.parse_event_notification(xml)``.
    After: ``hik.events.push(body, content_type)``.
    """
    fake = FakeIsapiDevice("camera_g2")
    server = await serve(fake)
    body = event_xml("VMD")
    alert = parsed(body)
    async with connect(fake, server) as hik:
        assert hik.events is not None
        assert hik.events.push(body.encode(), "application/xml") == 1
        (source,) = [each for each in hik.events.sources if hik.events.state(each).active]
        assert (source.kind, source.channel) == (kind_of(alert.event_id), alert.channel_id)


@row(PROJECT, "Read the notification host")
@pytest.mark.parametrize("device", EVERY_DEVICE, indirect=True)
async def test_read_the_notification_host(serve: Serve, device: FakeIsapiDevice) -> None:
    """Both read where the device posts its alerts.

    Before: ``await client.get_alarm_server()`` (the first host). After: ``await
    hik.device.events.alarm_servers()`` (every host).
    """
    server = await serve(device)
    async with client(device, server) as theirs, connect(device, server) as hik:
        if not theirs.capabilities.support_alarm_server:
            pytest.skip("the device has no notification host")
        first = await theirs.get_alarm_server()
        assert hik.device.events is not None
        ours = (await hik.device.events.alarm_servers())[0]
    assert (ours.port, ours.path, ours.protocol.lower()) == (
        first.port_no,
        first.url or "/",
        first.protocol_type.lower(),
    )
    assert ours.host in {first.ip_address, first.host_name}


@row(PROJECT, "Set the notification host")
@pytest.mark.parametrize("address", ["192.0.2.50", "ha.example.org"])
@pytest.mark.parametrize("profile", ["camera_g2", "nvr", "door_station"])
async def test_set_the_notification_host(serve: Serve, profile: str, address: str) -> None:
    """Both point the device's first notification host at a server, leaving the others.

    Before: ``await client.set_alarm_server("http://192.0.2.50:8123", "/api/hikvision")``. After:
    ``await hik.device.events.set_alarm_server(AlarmServer(1, "192.0.2.50", 8123, "/api/hikvision"))``.
    """
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    async with client(fake, server) as theirs, connect(fake, server) as hik:
        assert hik.device.events is not None
        slot = (await hik.device.events.alarm_servers())[0].id
        await theirs.set_alarm_server(f"http://{address}:8123", "/api/hikvision")
        ((path, body),) = writes(fake)
        await hik.device.events.set_alarm_server(AlarmServer(slot, address, 8123, "/api/hikvision"))
        ((our_path, our_body),) = writes(fake)
    assert our_path == path
    assert parse_alarm_servers(parse(our_body)) == parse_alarm_servers(parse(body))
    for element in ("addressingFormatType", "parameterFormatType", "httpAuthenticationMethod"):
        ours, first = (parse(each).all("HttpHostNotification")[0].text(element) for each in (our_body, body))
        assert ours == first, element


@row(PROJECT, "Which events the device notifies")
@pytest.mark.parametrize("device", EVERY_DEVICE, indirect=True)
async def test_which_events_the_device_notifies(serve: Serve, device: FakeIsapiDevice) -> None:
    """The library lists every event hikvision_next does, by kind and channel.

    Before: ``client.supported_events`` (``id``, ``channel_id`` or ``io_port_id``), the ones notified
    to the surveillance center (``"center"``). After: ``hik.events.sources`` (``source.kind``,
    ``source.channel``). Differs: the library also lists the event types hikvision_next leaves out.
    """
    server = await serve(device)
    known = isapi("isapi.const").EVENTS
    async with client(device, server) as theirs, connect(device, server) as hik:
        assert hik.events is not None
        notified = {
            (kind_of(event.id), event.io_port_id if event.id == "io" else event.channel_id)
            for event in theirs.supported_events
            if event.id in known and "center" in event.notifications
        }
        ours = {(source.kind, source.channel) for source in hik.events.sources}
    assert notified - ours == set()


@row(
    PROJECT,
    "Event types: motion, tamper, video loss, scene change, intrusion, line crossing, region entrance "
    "and exiting, PIR, inputs, disks, network, illegal access, face, defocus, thermometry",
)
def test_event_types_motion_tamper_and_more() -> None:
    """The library knows every event type hikvision_next names.

    Before: the event ids of ``isapi.const.EVENTS`` ("motiondetection"). After: ``source.kind``
    ("motion"), ``source.type`` ("vmd"). Differs: hikvision_next's ids are its own; keep a map from
    ``source.kind`` to them where they are part of unique IDs.
    """
    const = isapi("isapi.const")
    names = [*const.EVENTS, *(name.lower() for name in const.EVENTS_ALTERNATE_ID)]
    assert [name for name in names if EventSource(name).kind == "other"] == []


ALERTS: Final = sorted((SOURCES / "ISAPI" / "EventNotificationAlert").glob("*.xml"))
"""The alerts hikvision_next recorded, in its clone."""


def compare_alerts(alerts: list[Path]) -> None:
    """Check both read the same event, channel and target from each alert."""
    isapi()
    if not alerts:
        pytest.skip("hikvision_next's clone has no such alert")
    from aiohikvision.isapi.wire.feed import frame_from_xml  # noqa: PLC0415
    from aiohikvision.services.events import source_of  # noqa: PLC0415

    for path in alerts:
        theirs = parsed(path.read_text())
        frame = frame_from_xml(parse(path.read_bytes()))
        assert frame is not None, path.stem
        source = source_of(frame)
        assert source is not None, path.stem
        assert source.kind == kind_of(theirs.event_id), path.stem
        number = theirs.io_port_id if theirs.event_id == "io" else theirs.channel_id
        assert source.channel == (number or 1), path.stem
        target = theirs.target_type or theirs.detection_target
        assert frame.targets == ((target.lower(),) if target else ()), path.stem


@row(PROJECT, "Duration alerts, read as the event they carry")
def test_duration_alerts() -> None:
    """Both read a ``duration`` alert as the event it relates to.

    Before: ``parse_event_notification(xml).event_id``. After: nothing to do: the event itself turns
    on in ``hik.events``.
    """
    compare_alerts([path for path in ALERTS if b"<eventType>duration" in path.read_bytes()])


@row(PROJECT, "Detection target, target type, region")
def test_detection_target_target_type_region() -> None:
    """Both read what a detection saw.

    Before: ``alert.detection_target``, ``target_type``, ``region_id``. After: ``state.target``; the
    region in the frames of ``hik.device.events.feed()``.
    """
    compare_alerts(ALERTS)


# -------------------------------------------------------------------------------------- detections


async def compare_detections(
    serve: Serve, fake: FakeIsapiDevice, wanted: frozenset[Detection], *, needs_one: bool = True
) -> None:
    """Read and switch each detection of ``wanted`` a device has, with both, and compare.

    Every channel is compared; a detection switched is put back, so each starts from the device's.
    """
    server = await serve(fake)
    compared = 0
    async with client(fake, server) as theirs, connect(fake, server) as hik:
        assert hik.device.detections is not None
        for event in theirs.supported_events:
            detection = KINDS.get(event.id)
            if detection not in wanted or not event.url:
                continue
            channel = event.channel_id or 1
            try:
                document = await theirs.request("GET", event.url, present="xml", use_forbidden_cache=False)
            except Exception:  # noqa: BLE001, S112  # hikvision_next's errors: the dump has no answer for it
                continue
            enabled = await theirs.get_event_enabled_state(event)
            state = await hik.device.detections.read(detection, channel)
            assert state is not None, event
            assert state.enabled is enabled, event
            writes(fake)
            await theirs.set_event_enabled_state(channel, event, not enabled)
            ((path, body),) = writes(fake)
            assert document  # what both start from: the device's, as writes() forgets what was written
            await hik.device.detections.switch(detection, channel, on=not enabled)
            ((our_path, our_body),) = writes(fake)
            if our_path.lower() == path.lower():
                assert xml_differences(body, our_body) == []
            else:  # a recorder that serves both: the library takes the channel's own path first
                assert path.lower() in {each.lower() for each in paths(detection, channel)}
            compared += 1
    if needs_one and not compared:
        pytest.skip("the device has no such detection")


@row(PROJECT, "Motion detection on and off")
@pytest.mark.parametrize("device", EVERY_DEVICE, indirect=True)
async def test_motion_detection_on_and_off(serve: Serve, device: FakeIsapiDevice) -> None:
    """Both read whether motion detection is on, and switch it with the same document.

    Before: ``await client.get_event_enabled_state(event)``, ``await
    client.set_event_enabled_state(channel, event, on)``. After: ``await camera.detections()``,
    ``await camera.switch(Detection.MOTION, on=...)``.
    """
    device.ignore_case = True
    await compare_detections(serve, device, frozenset({Detection.MOTION}))


@row(PROJECT, "Line crossing, intrusion, region entrance and exiting, tamper, scene change, video loss")
@pytest.mark.parametrize("device", EVERY_DEVICE, indirect=True)
async def test_line_crossing_intrusion_and_more(serve: Serve, device: FakeIsapiDevice) -> None:
    """Both read the same detections as on or off, and switch each with the same document.

    Before: ``await client.get_event_enabled_state(event)``, ``await
    client.set_event_enabled_state(channel, event, on)``. After: ``await camera.detections()``,
    ``await camera.switch(Detection.LINE_CROSSING, on=...)`` (``INTRUSION``, ``REGION_ENTRANCE``,
    ``REGION_EXITING``, ``TAMPER``, ``SCENE_CHANGE``, ``VIDEO_LOSS``).
    """
    device.ignore_case = True
    others = {Detection.MOTION, Detection.PIR, Detection.THERMOMETRY}
    await compare_detections(serve, device, frozenset(set(KINDS.values()) - others))


@row(PROJECT, "PIR on and off")
@pytest.mark.parametrize("device", EVERY_DEVICE, indirect=True)
async def test_pir_on_and_off(serve: Serve, device: FakeIsapiDevice) -> None:
    """Both read whether the PIR sensor is on, and switch it with the same document.

    Before: ``await client.get_event_enabled_state(event)``, ``await
    client.set_event_enabled_state(channel, event, on)``, the event's id "pir". After:
    ``(await camera.detections()).get(Detection.PIR)``, ``await camera.switch(Detection.PIR, on=...)``.
    """
    device.ignore_case = True
    await compare_detections(serve, device, frozenset({Detection.PIR}))


@row(PROJECT, "Thermometry on and off")
@pytest.mark.parametrize("device", EVERY_DEVICE, indirect=True)
async def test_thermometry_on_and_off(serve: Serve, device: FakeIsapiDevice) -> None:
    """Both read whether a thermal camera measures temperature, and switch it with the same document.

    Before: ``await client.get_event_enabled_state(event)``, ``await
    client.set_event_enabled_state(channel, event, on)``, the event's id "thermometry". After:
    ``(await camera.detections()).get(Detection.THERMOMETRY)``, ``await
    camera.switch(Detection.THERMOMETRY, on=...)``.
    """
    device.ignore_case = True
    await compare_detections(serve, device, frozenset({Detection.THERMOMETRY}))


@row(PROJECT, "Detections that exclude each other, checked before switching on (`mutexFunction`)")
async def test_detections_that_exclude_each_other(serve: Serve) -> None:
    """Both ask the device what excludes a detection, with the same question, and write nothing then.

    Before: ``client.set_event_enabled_state()`` raises ``ISAPISetEventStateMutexError``
    (``mutex_issues``). After: ``camera.switch()`` raises ``DetectionExcluded`` (``exclusions``);
    ``await camera.exclusions(detection)`` asks without switching.
    """
    asked: list[object] = []
    answer = {"MutexFunctionList": [{"mutexFunction": "linedetection", "channelID": [1]}]}

    def excluded(_method: str, body: str) -> web.Response:
        asked.append(json.loads(body))
        return web.json_response(answer)

    fake = FakeIsapiDevice("camera_g2", ignore_case=True)
    status, capabilities = fake._index["/ISAPI/System/capabilities"]
    flag = "<isSupportGetmutexFuncErrMsg>true</isSupportGetmutexFuncErrMsg>"
    capabilities = re.sub(r"<isSupportGetmutexFuncErrMsg>.*?</isSupportGetmutexFuncErrMsg>", "", capabilities)
    fake.overrides["/ISAPI/System/capabilities"] = (
        status,
        capabilities.replace("</DeviceCap>", f"{flag}</DeviceCap>"),
    )
    motion = "/ISAPI/System/Video/inputs/channels/1/motionDetection"
    fake.overrides[motion] = (
        200,
        fake._index[motion][1].replace("<enabled>true</enabled>", "<enabled>false</enabled>", 1),
    )
    fake.responders["/ISAPI/System/mutexFunction"] = excluded
    server = await serve(fake)
    async with client(fake, server) as theirs, connect(fake, server) as hik:
        event = next(each for each in theirs.supported_events if each.id == "motiondetection")
        with pytest.raises(isapi().ISAPISetEventStateMutexError) as refused:
            await theirs.set_event_enabled_state(1, event, True)
        assert hik.camera is not None
        with pytest.raises(DetectionExcluded) as ours:
            await hik.camera.switch(Detection.MOTION, on=True)
    assert asked[0] == asked[1]
    assert [(KINDS[issue.event_id], tuple(issue.channels)) for issue in refused.value.mutex_issues] == [
        (each.detection, each.channels) for each in ours.value.exclusions
    ]
    assert [path for path, _ in writes(fake)] == []


# ------------------------------------------------------------------------------- inputs and outputs


@row(PROJECT, "Alarm inputs and relay outputs, those of a recorder's cameras too")
@pytest.mark.parametrize("device", EVERY_DEVICE, indirect=True)
async def test_alarm_inputs_and_relay_outputs(serve: Serve, device: FakeIsapiDevice) -> None:
    """The library lists every input and output hikvision_next makes entities of.

    Before: the ``io`` events of ``client.supported_events`` (``io_port_id``, ``is_proxy``), and
    ``client.capabilities.output_ports``, counted. After: ``hik.ports`` (``port.kind``, ``port.id``,
    ``port.proxy``).
    """
    server = await serve(device)
    async with client(device, server) as theirs, connect(device, server) as hik:
        inputs = {(event.io_port_id, event.is_proxy) for event in theirs.supported_events if event.id == "io"}
        outputs = {(number, False) for number in range(1, theirs.capabilities.output_ports + 1)}
        if not inputs and not outputs:
            pytest.skip("the device has no alarm input or output")
        if not any(path.startswith("/ISAPI/System/IO/") and path.endswith("puts") for path in device._index):
            pytest.skip("hikvision_next never asks for the list of ports: the dump has none to read")
        if not any(path.startswith("/ISAPI/ContentMgmt/IOProxy/") for path in device._index):
            inputs = {(number, proxy) for number, proxy in inputs if not proxy}  # no list of those either
        ours = {kind: {(port.id, port.proxy) for port in hik.ports if port.kind is kind} for kind in PortKind}
    assert inputs - ours[PortKind.INPUT] == set()
    assert outputs - ours[PortKind.OUTPUT] == set()


@row(PROJECT, "Whether each is active")
@pytest.mark.parametrize("active", [True, False])
async def test_whether_each_is_active(serve: Serve, active: bool) -> None:
    """Both read whether an input and an output are active.

    Before: ``await client.get_io_port_status("input", 1)``, one request each. After: ``await
    hik.io_states()``, every port at once, from the device's list, or port by port when it has none.
    """
    fake = FakeIsapiDevice("camera_g2")
    for number, kind in enumerate(("inputs", "outputs")):
        state = "active" if active is (number == 0) else "inactive"
        fake.documents[f"/ISAPI/System/IO/{kind}/1/status"] = (
            '<IOPortStatus version="2.0" xmlns="http://www.hikvision.com/ver20/XMLSchema"><ioPortID>1</ioPortID>'
            f"<ioPortType>{kind[:-1]}</ioPortType><ioState>{state}</ioState></IOPortStatus>"
        )
    server = await serve(fake)
    async with client(fake, server) as theirs, connect(fake, server) as hik:
        ours = {(port.kind, port.id): on for port, on in (await hik.io_states()).items() if not port.proxy}
        for kind in PortKind:
            assert ours[kind, 1] is await theirs.get_io_port_status(kind.value, 1)


@row(PROJECT, "Switch an output")
@pytest.mark.parametrize("on", [True, False])
async def test_switch_an_output(serve: Serve, on: bool) -> None:
    """Both drive a relay output with the same request and document.

    Before: ``await client.set_output_port_state(1, on)``. After: ``await hik.set_output(port, on=on)``.
    """
    fake = FakeIsapiDevice("camera_g2")
    server = await serve(fake)
    async with client(fake, server) as theirs, connect(fake, server) as hik:
        await theirs.set_output_port_state(1, on)
        ((path, body),) = writes(fake)
        port = next(port for port in hik.ports if port.kind is PortKind.OUTPUT and port.id == 1)
        await hik.set_output(port, on=on)
        ((our_path, our_body),) = writes(fake)
    assert our_path == path
    # The library's document says its version, as devices write it; hikvision_next's does not
    assert xml_differences(body, our_body.replace(' version="2.0"', ""), namespaces=False) == []


# ----------------------------------------------------------------------------------------- picture


TEXT_OVERLAYS: Final = "/ISAPI/System/Video/inputs/channels/1/overlays/text"


def overlay(text: str, *, enabled: bool) -> str:
    """Return a camera's list of texts, one in it."""
    return (
        '<TextOverlayList version="2.0" xmlns="http://www.hikvision.com/ver20/XMLSchema"><TextOverlay>'
        f"<id>1</id><enabled>{str(enabled).lower()}</enabled><positionX>16</positionX>"
        f"<positionY>570</positionY><displayText>{text}</displayText></TextOverlay></TextOverlayList>"
    )


@row(PROJECT, "Custom text written over the video")
async def test_custom_text_written_over_the_video(serve: Serve) -> None:
    """Both write a text over the picture; hikvision_next the whole list, the library one text of it.

    Before: the action ``hikvision_next.isapi_request``, with the list written by hand (its
    blueprint). After: ``await camera.text_overlays()``, ``await camera.set_text_overlay(1, text="21
    °C", enabled=True)``. Differs: the library writes the one text, and leaves the others alone.
    """
    fake = FakeIsapiDevice("camera_g2")
    server = await serve(fake)
    fake.overrides[TEXT_OVERLAYS] = (200, overlay("", enabled=False))
    single = re.search(r"<TextOverlay>.*</TextOverlay>", overlay("", enabled=False))
    assert single is not None
    async with client(fake, server) as theirs, connect(fake, server) as hik:
        await theirs.request(
            "PUT",
            TEXT_OVERLAYS.removeprefix("/ISAPI/"),
            present="xml",
            data=overlay("21 °C", enabled=True).encode(),
        )
        ((_, body),) = writes(fake)
        fake.documents[f"{TEXT_OVERLAYS}/1"] = single[0]
        assert hik.camera is not None
        await hik.camera.set_text_overlay(1, text="21 °C", enabled=True)
        ((_, our_body),) = writes(fake)
    (written,) = parse(body).all("TextOverlay")
    ours = parse(our_body)
    for element in ("id", "enabled", "positionX", "positionY", "displayText"):
        assert ours.text(element) == written.text(element), element


# ------------------------------------------------------------------------------ recording and storage


@row(PROJECT, "Disks and NAS: status, capacity, free space")
@pytest.mark.parametrize("device", EVERY_DEVICE, indirect=True)
async def test_disks_and_nas(serve: Serve, device: FakeIsapiDevice) -> None:
    """Both read the same disks, with their status, capacity and free space.

    Before: ``client.storage`` (``id``, ``type``, ``status``, ``capacity``, ``freespace``, in MB).
    After: ``await hik.disks()`` (``id``, ``nas``, ``path``, ``status``, ``capacity_mb``, ``free_mb``).
    """
    server = await serve(device)
    async with client(device, server) as theirs, connect(device, server) as hik:
        ours = [
            (disk.id, disk.path if disk.nas else disk.name, disk.status, disk.capacity_mb, disk.free_mb)
            for disk in await hik.disks()
        ]
    assert ours == [
        (disk.id, disk.name, disk.status, disk.capacity, disk.freespace) for disk in theirs.storage
    ]


@row(PROJECT, "Holiday mode")
async def test_holiday_mode(serve: Serve) -> None:
    """Both read whether the first holiday is on, and switch it with the same document.

    Before: ``await client.get_holiday_enabled_state()``, ``await
    client.set_holiday_enabled_state(on)``. After: ``await hik.device.system.holidays()``, ``await
    hik.device.system.set_holiday(1, enabled=...)``. Differs: switched on, hikvision_next also moves
    the holiday, a year from today, whatever it was; the library leaves its dates.
    """
    # As recorders write it: each element with its own attributes, where hikvision_next reads #text
    holidays = HOLIDAYS.replace("<enabled>", '<enabled opt="true,false">').replace(
        "<holidayMode>", '<holidayMode opt="date,month,week">'
    )
    fake = FakeIsapiDevice("nvr")
    fake.documents["/ISAPI/System/Holidays"] = holidays
    server = await serve(fake)
    async with client(fake, server) as theirs, connect(fake, server) as hik:
        assert hik.device.system is not None
        first = (await hik.device.system.holidays())[0]
        assert first.enabled is await theirs.get_holiday_enabled_state() is True
        await theirs.set_holiday_enabled_state(False)
        ((path, body),) = writes(fake)
        fake.documents["/ISAPI/System/Holidays"] = holidays  # as before: writes() forgot it
        await hik.device.system.set_holiday(first.id, enabled=False)
        ((our_path, our_body),) = writes(fake)
    assert our_path == path
    assert xml_differences(body, our_body) == []
