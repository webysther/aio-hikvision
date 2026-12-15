"""Parity with pyHik: its ``HikCamera`` and ``ISAPIClient`` and the library, on the same fake device.

pyHik is synchronous (requests): each of its calls runs in a thread, against the fake device on
a real socket, and what it read or wrote is compared with what the library reads or writes for
the same feature row of ``docs/coverage.md``. pyHik spells some paths in another case than the
devices list them (``RegionEntrance``), which the devices answer: the fake device finds paths
whatever their case.
"""

from __future__ import annotations

import asyncio
import contextlib
import datetime
import json
import re
from typing import TYPE_CHECKING, Any, Final

import pytest
from defusedxml import ElementTree

from aiohikvision import Detection, EventSource, Kind, PortKind
from aiohikvision.isapi.wire.faults import BadCredentials, InsecureAuth
from aiohikvision.parsers.image_conflicts import Feature, flag_of
from tests.fakes import FakeIsapiDevice
from tests.fakes.isapi import event_xml, xml_part
from tests.isapi.services.test_image_conflicts import CAPABILITIES as IMAGE_CAPABILITIES
from tests.isapi.services.test_image_conflicts import MUTEX_WITH_WDR, PER_DIRECTION
from tests.isapi.services.test_image_conflicts import ROOT as IMAGE_ROOT
from tests.isapi.services.test_image_conflicts import Camera as ImageCamera
from tests.parity._harness import connect, first_change, load, row, writes, xml_differences

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Iterator, Sequence
    from pathlib import Path

    from tests.parity.conftest import Certificate, Serve

pytestmark = pytest.mark.parity

PROJECT: Final = "pyHik"
CAMERAS: Final = ("camera_g2", "camera_g3", "camera_noio")
PROFILES: Final = (*CAMERAS, "nvr", "door_station")
"""The fake devices: three cameras, a recorder and a door station."""
REQUIRES: Final = ("requests", "xmltodict")
# Made-up answers, in the documented form, for what no fixture holds
IO_STATUS: Final = """<IOPortStatusList version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">
<IOPortStatus><ioPortID>1</ioPortID><ioPortType>input</ioPortType><ioState>active</ioState></IOPortStatus>
<IOPortStatus><ioPortID>1</ioPortID><ioPortType>output</ioPortType><ioState>inactive</ioState></IOPortStatus>
</IOPortStatusList>"""
HOLIDAYS: Final = """<HolidayList version="2.0" xmlns="http://www.hikvision.com/ver20/XMLSchema">
<holiday><id>1</id><enabled>true</enabled><holidayName>New Year</holidayName><holidayMode>date</holidayMode>
<holidayDate><startDate>2026-01-01</startDate><endDate>2026-01-02</endDate></holidayDate></holiday>
<holiday><id>2</id><enabled>false</enabled><holidayName>Summer</holidayName><holidayMode>date</holidayMode>
<holidayDate><startDate>2026-08-01</startDate><endDate>2026-08-15</endDate></holidayDate></holiday>
</HolidayList>"""
VIDEO_ENCRYPTION: Final = """<VideoEncryption version="2.0" xmlns="http://www.hikvision.com/ver20/XMLSchema">
<enabled>true</enabled></VideoEncryption>"""


def pyhik(module: str = "hikvision") -> Any:
    """Return a module of pyHik, from its clone."""
    return load("pyHik", f"pyhik.{module}", requires=REQUIRES)


@contextlib.asynccontextmanager
async def camera(
    fake: FakeIsapiDevice, port: int | None, host: str = "127.0.0.1", **options: object
) -> AsyncIterator[Any]:
    """Make pyHik's ``HikCamera``, as Home Assistant does (it reads the device at once), and disconnect it.

    Its scheme comes from ``host``: ``https://127.0.0.1`` for HTTPS.
    """
    made = await asyncio.to_thread(pyhik().HikCamera, host, port, fake.username, fake.password, **options)
    try:
        yield made
    finally:
        await asyncio.to_thread(made.disconnect)
        made.hik_request.close()  # disconnect() closes the stream's session only


@contextlib.contextmanager
def client(fake: FakeIsapiDevice, port: int | None, **options: object) -> Iterator[Any]:
    """Make pyHik's ``ISAPIClient``, and close it."""
    made = pyhik("isapi").ISAPIClient("127.0.0.1", port, fake.username, fake.password, **options)
    try:
        yield made
    finally:
        made.close()


async def call(function: Any, *args: object, **kwargs: object) -> Any:
    """Run one of pyHik's calls in a thread."""
    return await asyncio.to_thread(function, *args, **kwargs)


# ------------------------------------------------------------------------------------ connection


@row(PROJECT, "Digest authentication")
@pytest.mark.parametrize("profile", PROFILES)
async def test_digest_authentication(serve: Serve, profile: str) -> None:
    """Both log in to a device that offers digest only, without a refused login.

    Before: ``HikCamera(host, port, user, password)`` (it tries Basic, then digest);
    ``ISAPIClient(...)`` (digest first). After: ``aiohikvision.connect(host, user, password, port=port)``.
    """
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    async with camera(fake, server.port) as cam:
        assert not cam.auth_failed
        with client(fake, server.port) as isapi:
            serial = await call(isapi.get_device_serial)
        async with connect(fake, server) as hik:
            assert hik.serial == serial == cam.serial_number
    assert fake.failed_logins == 0


@row(PROJECT, "Basic authentication")
async def test_basic_authentication(serve: Serve) -> None:
    """Both log in to a device that offers Basic only, over plain HTTP.

    Before: ``HikCamera(...)``, which tries Basic first. After: ``connect(...,
    allow_basic_over_http=True)``.
    """
    fake = FakeIsapiDevice("camera_g2", basic=True, digest=False)
    server = await serve(fake)
    async with camera(fake, server.port) as cam, connect(fake, server, allow_basic_over_http=True) as hik:
        assert not cam.auth_failed
        assert hik.name == cam.name
    assert fake.failed_logins == 0


@row(PROJECT, "Basic authentication")
async def test_basic_over_http_needs_the_option(serve: Serve) -> None:
    """The library sends Basic over plain HTTP only when asked to.

    Differs: by design: a device that offers only Basic over plain HTTP raises ``InsecureAuth`` and
    is sent no password, which would cross the network in clear text, unless
    ``allow_basic_over_http=True``.
    """
    pyhik()  # measured only where pyHik is cloned, as the rest of the row
    fake = FakeIsapiDevice("camera_g2", basic=True, digest=False)
    server = await serve(fake)
    with pytest.raises(InsecureAuth):
        async with connect(fake, server):
            pass


@row(PROJECT, "HTTPS with the device's own certificate")
async def test_https_with_the_devices_own_certificate(serve: Serve, device_certificate: Certificate) -> None:
    """Both read a device over HTTPS whose certificate is its own.

    Before: ``HikCamera("https://host", port, ..., verify_ssl=...)``, ``ISAPIClient(..., ssl=True,
    verify_ssl=...)``. After: ``connect(..., https=True, ssl_context=context)``.
    """
    fake = FakeIsapiDevice("camera_g2")
    server = await serve(fake, ssl=device_certificate.server)
    trust = str(device_certificate.authority)
    async with camera(fake, server.port, "https://127.0.0.1", verify_ssl=trust) as cam:
        assert not cam.auth_failed
    with client(fake, server.port, ssl=True, verify_ssl=trust) as isapi:
        name = await call(isapi.get_device_name)
    async with connect(fake, server, ssl_context=device_certificate.client()) as hik:
        assert hik.name == name == cam.name


@row(PROJECT, "Stops before the device locks the account")
async def test_stops_before_the_device_locks_the_account(serve: Serve) -> None:
    """With a wrong password, neither drives the account into the device's lock.

    Before: ``HikCamera`` sets ``auth_failed`` and its stream slows down after two refusals.
    After: ``connect()`` raises ``BadCredentials`` after one refusal, or ``LockedOut``, whose
    ``retry_after`` says when the device opens again.
    """
    fake = FakeIsapiDevice("camera_g2")
    fake.password = "another"  # noqa: S105  # the fake's, refusing the projects' password
    server = await serve(fake)
    wrong = FakeIsapiDevice("camera_g2")
    async with camera(wrong, server.port) as cam:
        assert cam.auth_failed
    theirs = fake.failed_logins
    with pytest.raises(BadCredentials):
        await connect(wrong, server)
    ours = fake.failed_logins - theirs
    assert ours <= theirs < fake.lock_after


@row(PROJECT, "Raw ISAPI request")
@pytest.mark.parametrize("profile", PROFILES)
async def test_raw_isapi_request(serve: Serve, profile: str) -> None:
    """Both send a request as given and return the device's answer as it came.

    Before: ``client.request_raw("GET", path)`` (``.content``). After: ``await
    hik.device.link.call("GET", path)`` (``.body``), or ``read_xml()`` to parse it.
    """
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    with client(fake, server.port) as isapi:
        theirs = await call(isapi.request_raw, "GET", "/ISAPI/System/deviceInfo")
    async with connect(fake, server) as hik:
        ours = await hik.device.link.call("GET", "/ISAPI/System/deviceInfo")
    assert theirs.status_code == ours.status
    assert theirs.content == ours.body


# ------------------------------------------------------------------------------------ the device


@row(PROJECT, "Hikvision's CGI, the paths without `/ISAPI` of older cameras")
async def test_a_camera_with_cgi_alone(serve: Serve) -> None:
    """A camera that has only CGI: both read who it is, what it notifies and motion turning on.

    Before: ``HikCamera(host, port, user, password)``. After: ``aiohikvision.connect(host, user,
    password, port=port)``, as for any camera. Differs: pyHik asks for each ISAPI path first, then
    for the older one; the library decides once, by who the camera is
    (``hik.device.link.cgi`` is then True), and also switches its motion detection. CGI numbers the
    triggers, and pyHik takes that number for the channel: the motion of a camera with one alarm
    input, its trigger 2, is on channel 2 there, which the alert stream never names; the library puts
    it on channel 1.
    """
    fake = FakeIsapiDevice("camera_g2", stream_parts=[motion], stream_hold=0.5).only_cgi()
    server = await serve(fake)
    async with camera(fake, server.port) as cam:
        name = cam.get_name
        notified = {
            (event, entry[1]) for event, entries in cam.current_event_states.items() for entry in entries
        }
        cam.start_stream()
        for _ in range(100):
            if ("GET", "/Event/notification/alertStream") in fake.requests:
                break
            await asyncio.sleep(0.02)
    async with connect(fake, server) as hik:
        assert hik.device.link.cgi
        assert hik.name == name == "Back Fence"
        assert hik.events is not None
        sensors = pyhik("constants").SENSOR_MAP
        assert {sensors[source.type] for source in hik.events.sources} == {event for event, _ in notified}
        assert ("Motion", 2) in notified  # the trigger's number, not a channel
        assert ("GET", "/Event/notification/alertStream") in fake.requests  # pyHik's, before ours
        source, state = await first_change(hik)
    assert (source, state.active) == (EventSource("vmd", 1), True)


@row(PROJECT, "Name, model, serial, firmware")
@pytest.mark.parametrize("profile", PROFILES)
async def test_name_model_serial_firmware(serve: Serve, profile: str) -> None:
    """Both read the same name, model, serial and firmware version.

    Before: ``cam.name``, ``cam.device_model``, ``cam.serial_number``, ``cam.firmware_version``
    (and ``firmware_build``); ``client.get_device_name()``… After: ``hik.name``, ``hik.model``,
    ``hik.serial``, ``hik.firmware``. Differs: ``str(hik.firmware)`` is the version and its build
    ("V5.7.3 build 220112"), which pyHik keeps apart.
    """
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    async with camera(fake, server.port) as cam, connect(fake, server) as hik:
        with client(fake, server.port) as isapi:
            info = [
                await call(getter)
                for getter in (
                    isapi.get_device_name,
                    isapi.get_device_model,
                    isapi.get_device_serial,
                    isapi.get_firmware_version,
                )
            ]
        assert info == [cam.name, cam.device_model, cam.serial_number, cam.firmware_version]
        assert [hik.name, hik.model, hik.serial] == info[:3]
        assert str(hik.firmware) == f"{cam.firmware_version} {cam.firmware_build}".strip()


@row(PROJECT, "MAC address")
@pytest.mark.parametrize("profile", PROFILES)
async def test_mac_address(serve: Serve, profile: str) -> None:
    """Both read the device's MAC address, written aa:bb:cc:dd:ee:ff.

    Before: ``cam.mac_address``. After: ``hik.device.identity.mac``.
    """
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    async with camera(fake, server.port) as cam, connect(fake, server) as hik:
        assert hik.device.identity.mac == cam.mac_address


@row(PROJECT, "A stable id for unique IDs")
@pytest.mark.parametrize("profile", PROFILES)
@pytest.mark.xfail(
    reason="by design: the library's id is its own (Identity.stable_id); the unique IDs made from "
    "pyHik's live on in Home Assistant core, which migrates them",
    strict=True,
)
async def test_a_stable_id_for_unique_ids(serve: Serve, profile: str) -> None:
    """Both give a device the same id at every connection, and the same id as each other.

    Before: ``cam.get_id`` (``deviceID`` when longer than 10 characters, else a UUID made from
    the serial and the MAC). After: ``hik.id``.
    """
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    async with camera(fake, server.port) as first, camera(fake, server.port) as second:
        assert first.get_id == second.get_id
    async with connect(fake, server) as hik, connect(fake, server) as again:
        assert hik.id == again.id
        assert hik.id == str(first.get_id)


@row(PROJECT, "Camera or recorder")
@pytest.mark.parametrize("profile", PROFILES)
async def test_camera_or_recorder(serve: Serve, profile: str) -> None:
    """Both tell a recorder from a camera.

    Before: ``cam.get_type`` (``"NVR"`` or ``"CAM"``), ``client.get_device_type()`` (the raw
    ``deviceType``). After: ``hik.kind`` (``Kind.RECORDER``, ``Kind.CAMERA``, ``Kind.DOOR_STATION``…).
    """
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    nvr = pyhik("constants").NVR_DEVICE
    async with camera(fake, server.port) as cam, connect(fake, server) as hik:
        assert (cam.get_type == nvr) is (hik.kind is Kind.RECORDER)


@row(PROJECT, "What the device can do, in short")
@pytest.mark.parametrize(
    "profile",
    [
        *CAMERAS,
        pytest.param(
            "nvr",
            marks=pytest.mark.xfail(
                reason="by design: Supports counts a recorder's own ports and reads holidays from its "
                "capabilities; pyHik counts every port listed, its cameras' too, and asks the holiday list",
                strict=True,
            ),
        ),
        "door_station",
    ],
)
async def test_what_the_device_can_do_in_short(serve: Serve, profile: str) -> None:
    """Both count the same inputs and outputs, and agree on holidays.

    Before: ``client.get_capabilities()`` (``num_io_inputs``, ``num_io_outputs``,
    ``support_holiday_mode``). After: ``hik.supports`` (``inputs``, ``outputs``, ``holidays``).
    Differs: a count is None where pyHik gives 0, for a device that does not list its ports.
    """
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    with client(fake, server.port) as isapi:
        theirs = await call(isapi.get_capabilities)
    async with connect(fake, server) as hik:
        assert (hik.supports.inputs or 0, hik.supports.outputs or 0, hik.supports.holidays) == (
            theirs.num_io_inputs,
            theirs.num_io_outputs,
            theirs.support_holiday_mode,
        )


@row(PROJECT, "Reboot")
async def test_reboot(serve: Serve) -> None:
    """Both ask the device to restart with the same request.

    Before: ``client.reboot()``. After: ``await hik.reboot()``.
    """
    fake = FakeIsapiDevice("camera_g2")
    server = await serve(fake)
    with client(fake, server.port) as isapi:
        await call(isapi.reboot)
    theirs = [path for path, _ in writes(fake)]
    async with connect(fake, server) as hik:
        await hik.reboot()
    assert [path for path, _ in writes(fake)] == theirs == ["/ISAPI/System/reboot"]


@row(PROJECT, "An anonymized dump to report a device")
@pytest.mark.parametrize("profile", PROFILES)
async def test_an_anonymized_dump_to_report_a_device(serve: Serve, profile: str, tmp_path: Path) -> None:
    """Both say the model and firmware, and neither gives the serial, the MAC, the name nor the password.

    Before: ``python -m pyhik dump`` (``pyhik.dump.dump(client, folder)``). After: ``await
    hik.report()``, ``python -m aiohikvision report <address>``.
    """
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    lines: list[str] = []
    with client(fake, server.port) as isapi:
        await call(
            pyhik("dump").dump, isapi, tmp_path, proxy=profile == "nvr", log=lines.append, with_events=True
        )
    theirs = "\n".join([*lines, *(path.read_text(errors="replace") for path in tmp_path.rglob("*.*"))])
    async with connect(fake, server) as hik:
        ours = json.dumps((await hik.report()).as_dict())
        secrets = [hik.serial, hik.device.identity.mac or "-", fake.password]
        if len(hik.name) > len("NVR"):  # a name such as "NVR" is no secret, and is in the model
            secrets.append(hik.name)
        for dump in (theirs, ours):
            assert hik.model in dump
            assert not [secret for secret in secrets if secret in dump]


# ---------------------------------------------------------------------------- cameras and streams


@row(PROJECT, "The channels of a camera or recorder")
@pytest.mark.parametrize("profile", PROFILES)
async def test_the_channels_of_a_camera_or_recorder(serve: Serve, profile: str) -> None:
    """Both list the same video channels.

    Before: ``cam.get_channels()`` (the channels with events, else 1); ``client.get_cameras()``
    (``.id``), from the list of streams. After: ``hik.cameras`` (``.channel``), ``await hik.channels()``.
    """
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    with client(fake, server.port) as isapi:
        listed = [info.id for info in await call(isapi.get_cameras)]
    async with camera(fake, server.port) as cam:
        theirs = await call(cam.get_channels)
    async with connect(fake, server) as hik:
        ours = [each.channel for each in hik.cameras]
    assert ours == theirs
    assert ours == listed or not listed  # a camera without the list of streams gives none


@row(PROJECT, "A recorder's IP cameras: model and serial")
async def test_a_recorders_ip_cameras_model_and_serial(serve: Serve) -> None:
    """Both read the model and firmware of each camera behind a recorder.

    Before: ``pyhik.dump.parse_proxy_cameras(document)`` (channel, model, firmware). After:
    ``await hik.channels()``: ``channel.source.model``, ``serial``, ``firmware``, ``online``.
    """
    fake = FakeIsapiDevice("nvr")
    server = await serve(fake)
    with client(fake, server.port) as isapi:
        listing = await call(isapi.request_raw, "GET", "/ISAPI/ContentMgmt/InputProxy/channels")
    theirs = [
        (int(cid), model, firmware)
        for cid, model, firmware in pyhik("dump").parse_proxy_cameras(listing.content)
    ]
    async with connect(fake, server) as hik:
        ours = [
            (channel.source.id, channel.source.model or "", channel.source.firmware or "")
            for channel in await hik.channels()
            if channel.source is not None
        ]
    assert ours == theirs


@row(PROJECT, "A DVR's analog channels")
@pytest.mark.parametrize("profile", ["door_station", "nvr"])
async def test_a_dvrs_analog_channels(serve: Serve, profile: str) -> None:
    """Both list the channels of the device's own video inputs.

    Before: ``pyhik.hikvision.get_video_channels(host, port, user, password)``. After: ``await
    hik.channels()``, the local ones (``channel.local``).
    """
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    theirs = await call(pyhik().get_video_channels, "127.0.0.1", server.port, fake.username, fake.password)
    async with connect(fake, server) as hik:
        ours = [channel.camera.channel for channel in await hik.channels()]
    assert ours == [channel.id for channel in theirs]


@row(PROJECT, "Each channel's streams (main, sub, third, transcoded)")
@pytest.mark.parametrize("profile", PROFILES)
async def test_each_channels_streams(serve: Serve, profile: str) -> None:
    """Both list the same streams of each channel.

    Before: ``client.get_streaming_channels()`` (``.id``: "101", "102"). After: ``camera.streams``
    (``stream.id.isapi``), ``camera.main``, ``camera.sub``.
    """
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    with client(fake, server.port) as isapi:
        theirs = sorted(stream.id for stream in await call(isapi.get_streaming_channels))
    async with connect(fake, server) as hik:
        ours = sorted(stream.id.isapi for cam in hik.cameras for stream in cam.streams)
    assert ours == theirs


@row(PROJECT, "Snapshot")
@pytest.mark.parametrize("profile", PROFILES)
async def test_snapshot(serve: Serve, profile: str) -> None:
    """Both take the same picture of channel 1's main stream.

    Before: ``cam.get_snapshot()``, ``client.get_snapshot()``. After: ``await hik.camera.snapshot()``.
    """
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    async with camera(fake, server.port) as cam:
        theirs = await call(cam.get_snapshot)
    with client(fake, server.port) as isapi:
        again = await call(isapi.get_snapshot)
    async with connect(fake, server) as hik:
        assert hik.camera is not None
        assert await hik.camera.snapshot() == theirs == again


@row(PROJECT, "Snapshot at a given size")
@pytest.mark.xfail(
    reason="the query names differ: the library asks videoResolutionWidth and videoResolutionHeight, as "
    "hikvision_next does, pyHik width and height; which ones devices honour is not measured",
    strict=True,
)
async def test_snapshot_at_a_given_size(serve: Serve) -> None:
    """Both ask the device for a picture of a given size with the same request.

    Before: ``client.get_snapshot(width=640, height=360)``. After: ``await
    hik.device.streaming.snapshot(width=640, height=360)``.
    """
    fake = FakeIsapiDevice("camera_g2")
    server = await serve(fake)
    with client(fake, server.port) as isapi:
        await call(isapi.get_snapshot, width=640, height=360)
    theirs = fake.requests[-1]
    async with connect(fake, server) as hik:
        assert hik.device.streaming is not None
        await hik.device.streaming.snapshot(width=640, height=360)
    assert fake.requests[-1] == theirs


@row(PROJECT, "RTSP port given by hand")
async def test_rtsp_port_given_by_hand(serve: Serve) -> None:
    """Both give the RTSP address on a port given by hand, for a device behind port forwarding.

    Before: ``ISAPIClient(..., rtsp_port=8554).get_rtsp_url()``. After: ``connect(...,
    rtsp_port=8554)``, then ``await hik.camera.stream_url()``.
    """
    fake = FakeIsapiDevice("camera_g2")
    server = await serve(fake)
    with client(fake, server.port, rtsp_port=8554) as isapi:
        theirs = isapi.get_rtsp_url()
    async with connect(fake, server, rtsp_port=8554) as hik:
        assert hik.camera is not None
        assert await hik.camera.stream_url() == theirs


@row(PROJECT, "Whether video encryption is on")
async def test_whether_video_encryption_is_on(serve: Serve) -> None:
    """Both read whether the device encrypts its video.

    Before: ``cam.get_video_encryption()``. After: ``await hik.video_encryption()``.
    """
    fake = FakeIsapiDevice(
        "camera_g2", overrides={"/ISAPI/Security/videoEncryption": (200, VIDEO_ENCRYPTION)}
    )
    server = await serve(fake)
    async with camera(fake, server.port) as cam, connect(fake, server) as hik:
        assert await hik.video_encryption() is await call(cam.get_video_encryption) is True


# ------------------------------------------------------------------------------------------ events


def motion() -> bytes:
    """Return a part of the alert stream: motion on channel 1, now (the library drops older ones)."""
    return xml_part(event_xml("VMD", when=datetime.datetime.now(datetime.UTC).isoformat()))


async def pyhik_change(cam: Any, sensor: str) -> list[bool]:
    """Return the states pyHik's callback saw for a sensor, while its stream thread read the device."""
    seen: list[bool] = []
    channel = 1
    target = f"{cam.get_id}.{sensor}.{channel}"
    cam.add_update_callback(lambda _message: seen.append(cam.fetch_attributes(sensor, channel)[0]), target)
    cam.start_stream()
    for _ in range(100):
        if seen:
            break
        await asyncio.sleep(0.02)
    await call(cam.disconnect)
    return seen


@row(PROJECT, "The alert stream")
@pytest.mark.parametrize("profile", CAMERAS)
async def test_the_alert_stream(serve: Serve, profile: str) -> None:
    """Both read motion turning on from the alert stream.

    Before: ``cam.start_stream()``, then ``cam.current_event_states``. After: ``async for source,
    state in hik.events.watch()``, or ``hik.events.run()`` and ``state(source)``.
    """
    fake = FakeIsapiDevice(profile, stream_parts=[motion], stream_hold=0.5)
    server = await serve(fake)
    async with camera(fake, server.port) as cam:
        theirs = await pyhik_change(cam, "Motion")
    async with connect(fake, server) as hik:
        source, state = await first_change(hik)
        ours = (source.kind, source.channel, state.active)
    assert True in theirs  # also called, with the state then, when the stream connects and drops
    assert ours == ("motion", 1, True)


@row(PROJECT, "JSON alerts")
async def test_json_alerts(serve: Serve) -> None:
    """Both read an alert sent as JSON on the alert stream.

    Before: ``cam.start_stream()``, as for an XML alert. After: ``hik.events.watch()``, as for an
    XML alert.
    """

    def part() -> bytes:
        alert = {
            "ipAddress": "198.51.100.92",
            "channelID": 1,
            "dateTime": datetime.datetime.now(datetime.UTC).isoformat(),
            "activePostCount": 1,
            "eventType": "VMD",
            "eventState": "active",
            "eventDescription": "Motion alarm",
        }
        return xml_part(json.dumps(alert, indent=1), content_type="application/json; charset=UTF-8")

    fake = FakeIsapiDevice("camera_g2", stream_parts=[part], stream_hold=0.5)
    server = await serve(fake)
    async with camera(fake, server.port) as cam:
        theirs = await pyhik_change(cam, "Motion")
    async with connect(fake, server) as hik:
        source, state = await first_change(hik)
        ours = (source.kind, source.channel, state.active)
    assert True in theirs  # also called, with the state then, when the stream connects and drops
    assert ours == ("motion", 1, True)


@row(PROJECT, "Alerts posted to a notification host (push)")
async def test_alerts_posted_to_a_notification_host(serve: Serve) -> None:
    """Both take an alert the device posted to a notification host.

    Before: ``cam.process_stream(tree)`` with the posted XML parsed. After:
    ``hik.events.push(body, content_type)``.
    """
    fake = FakeIsapiDevice("camera_g2")
    server = await serve(fake)
    body = event_xml("VMD")
    async with camera(fake, server.port) as cam, connect(fake, server) as hik:
        cam.process_stream(ElementTree.fromstring(body), body)
        assert hik.events is not None
        assert hik.events.push(body.encode(), "application/xml") == 1
        source = next(source for source in hik.events.sources if source.kind == "motion")
        assert hik.events.state(source).active is cam.fetch_attributes("Motion", 1)[0] is True


@row(PROJECT, "Read the notification host")
@pytest.mark.parametrize("profile", PROFILES)
async def test_read_the_notification_host(serve: Serve, profile: str) -> None:
    """Both read where the device posts its alerts.

    Before: ``client.get_alarm_server_info()`` (the first host). After: ``await
    hik.device.events.alarm_servers()`` (every host).
    """
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    with client(fake, server.port) as isapi:
        theirs = await call(isapi.get_alarm_server_info)
    async with connect(fake, server) as hik:
        assert hik.device.events is not None
        hosts = await hik.device.events.alarm_servers()
    first = hosts[0] if hosts else None
    assert (first.host if first else "", first.port if first else 0) == (theirs.address, theirs.port)
    assert (first.path if first else "") == theirs.path
    assert (first.protocol if first else "").lower() == theirs.protocol.lower()


@row(PROJECT, "Which events the device notifies")
@pytest.mark.parametrize("profile", PROFILES)
async def test_which_events_the_device_notifies(serve: Serve, profile: str) -> None:
    """Both list the same events, by type and channel, from the device's triggers.

    Before: ``cam.current_event_states`` (friendly names, each with its channels). After:
    ``hik.events.sources`` (``source.type``, ``source.channel``, ``source.kind``). Differs: pyHik
    leaves video loss out (its watchdog) and keeps one entry for the types of one name (tamper);
    the library lists each.
    """
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    sensors = pyhik("constants").SENSOR_MAP
    async with camera(fake, server.port) as cam, connect(fake, server) as hik:
        assert hik.events is not None
        theirs = sorted(
            (name, entry[1]) for name, entries in cam.current_event_states.items() for entry in entries
        )
        ours = sorted(
            {
                (sensors[source.type], source.channel)
                for source in hik.events.sources
                if source.type in sensors and source.type != "videoloss"
            }
        )
    assert ours == theirs


def recognised(types: list[str]) -> list[str]:
    """Return the event types the library does not know (kind ``other``)."""
    from aiohikvision.models.events import EventSource  # noqa: PLC0415

    return [name for name in types if EventSource(name).kind == "other"]


@row(
    PROJECT,
    "Event types: motion, tamper, video loss, scene change, intrusion, line crossing, region entrance "
    "and exiting, PIR, inputs, disks, network, illegal access, face, defocus, thermometry",
)
def test_event_types_motion_tamper_and_more() -> None:
    """The library knows every event type pyHik names, but those of the next row.

    Before: ``pyhik.constants.SENSOR_MAP`` (type → friendly name). After: ``source.kind``
    ("motion"), ``source.type`` ("vmd"). Differs: pyHik drops ``duration`` alerts ("Ongoing
    Events"); the library reads them as the event they carry.
    """
    sensors = pyhik("constants").SENSOR_MAP
    others = {
        "videomismatch",
        "badvideo",
        "attendedbaggage",
        "unattendedbaggage",
        "recordingfailure",
        "duration",
    }
    assert recognised([name for name in sensors if name not in others]) == []


@row(PROJECT, "Event types: video mismatch, bad video, attended or unattended baggage, recording failure")
def test_event_types_video_mismatch_and_more() -> None:
    """The library knows the rarer event types pyHik names.

    Before: ``pyhik.constants.SENSOR_MAP``. After: ``source.kind`` ("video_mismatch", "bad_video",
    "attended_baggage", "unattended_baggage", "recording_failure").
    """
    sensors = pyhik("constants").SENSOR_MAP
    assert (
        recognised(["videomismatch", "badvideo", "attendedbaggage", "unattendedbaggage", "recordingfailure"])
        == []
    )
    assert {"videomismatch", "badvideo", "attendedbaggage", "unattendedbaggage", "recordingfailure"} <= set(
        sensors
    )


@row(PROJECT, "An event turns off when the device stops posting it")
async def test_an_event_turns_off_when_the_device_stops_posting_it(serve: Serve) -> None:
    """Both turn an event off once the device has not posted it for 5 seconds, not before.

    Before: ``cam.update_stale()``, run with each packet. After: nothing to call: ``hik.events``
    turns them off; ``hik.events.off_after`` changes the 5 seconds.
    """
    fake = FakeIsapiDevice("camera_g2")
    server = await serve(fake)
    body = event_xml("VMD")
    async with camera(fake, server.port) as cam, connect(fake, server) as hik:
        assert hik.events is not None
        cam.process_stream(ElementTree.fromstring(body), body)
        hik.events.push(body.encode(), "application/xml")
        source = next(source for source in hik.events.sources if source.kind == "motion")
        posted = hik.events.state(source).changed
        assert posted is not None
        for after, still in ((4.9, True), (5.1, False)):
            entry = cam.fetch_attributes("Motion", 1)
            entry[3] = datetime.datetime.now() - datetime.timedelta(seconds=after)  # noqa: DTZ005  # pyHik's clock
            cam.update_stale()
            expired = hik.events._states.expire(posted + datetime.timedelta(seconds=after))
            assert cam.fetch_attributes("Motion", 1)[0] is still
            assert (source not in expired) is still


@row(PROJECT, "A callback when an event changes")
async def test_a_callback_when_an_event_changes(serve: Serve) -> None:
    """Both call back when an event turns on.

    Before: ``cam.add_update_callback(callback, f"{cam.get_id}.Motion.1")``. After:
    ``hik.events.subscribe(callback, source)``, which returns the function that stops it.
    """
    fake = FakeIsapiDevice("camera_g2")
    server = await serve(fake)
    body = event_xml("VMD")
    async with camera(fake, server.port) as cam, connect(fake, server) as hik:
        assert hik.events is not None
        theirs: list[str] = []
        ours: list[bool] = []
        cam.add_update_callback(theirs.append, f"{cam.get_id}.Motion.1")
        source = next(source for source in hik.events.sources if source.kind == "motion")
        events = hik.events
        events.subscribe(lambda: ours.append(events.state(source).active), source)
        cam.process_stream(ElementTree.fromstring(body), body)
        events.push(body.encode(), "application/xml")
    assert len(theirs) == len(ours) == 1
    assert ours == [True]


# -------------------------------------------------------------------------------------- detections


@row(PROJECT, "Motion detection on and off")
@pytest.mark.parametrize("profile", PROFILES)
async def test_motion_detection_on_and_off(serve: Serve, profile: str) -> None:
    """Both read whether motion detection is on, and switch it with the same document.

    Before: ``cam.current_motion_detection_state``, ``cam.enable_motion_detection()``,
    ``disable_motion_detection()``; ``client.set_detection_enabled("motionDetection", on)``.
    After: ``(await hik.camera.detections())[Detection.MOTION]``, ``await
    hik.camera.switch(Detection.MOTION, on=...)``.
    """
    fake = FakeIsapiDevice(profile, ignore_case=True)
    server = await serve(fake)
    async with camera(fake, server.port) as cam, connect(fake, server) as hik:
        assert hik.camera is not None
        enabled = cam.current_motion_detection_state
        assert (await hik.camera.detections())[Detection.MOTION] is enabled
        start: dict[str, str] = {}  # the document each round starts from: the device's, then the last written
        for on in (not enabled, enabled):
            writes(fake)
            await call(cam.enable_motion_detection if on else cam.disable_motion_detection)
            theirs = writes(fake)
            fake.documents.update(start)
            with client(fake, server.port) as isapi:
                await call(isapi.set_detection_enabled, "motionDetection", on)
            again = writes(fake)
            fake.documents.update(start)
            await hik.camera.switch(Detection.MOTION, on=on)
            ours = writes(fake)
            assert [path for path, _ in theirs] == [path for path, _ in again] == [path for path, _ in ours]
            assert xml_differences(theirs[0][1], ours[0][1]) == []
            assert xml_differences(again[0][1], ours[0][1]) == []
            start = dict(ours)


SMART: Final = {
    Detection.LINE_CROSSING: "lineDetection",
    Detection.INTRUSION: "fieldDetection",
    Detection.REGION_ENTRANCE: "regionEntrance",
    Detection.REGION_EXITING: "regionExiting",
    Detection.TAMPER: "tamperDetection",
    Detection.SCENE_CHANGE: "sceneChangeDetection",
    Detection.VIDEO_LOSS: "videoLoss",
}
"""The detections of the row, by the library's name and pyHik's."""


@row(PROJECT, "Line crossing, intrusion, region entrance and exiting, tamper, scene change, video loss")
@pytest.mark.parametrize("profile", PROFILES)
async def test_line_crossing_intrusion_and_more(serve: Serve, profile: str) -> None:
    """Both read the same detections as on or off, and switch each with the same document.

    Before: ``client.get_detection_enabled(name, channel)``, ``set_detection_enabled(name, on,
    channel)``. After: ``await camera.detections()``, ``await camera.switch(detection, on=...)``.
    """
    fake = FakeIsapiDevice(profile, ignore_case=True)
    server = await serve(fake)
    errors = pyhik("isapi").ISAPIError
    async with connect(fake, server) as hik:
        assert hik.camera is not None
        ours = await hik.camera.detections()
        with client(fake, server.port) as isapi:
            for detection, name in SMART.items():
                try:
                    theirs = await call(isapi.get_detection_enabled, name, hik.camera.channel)
                except errors:
                    theirs = None
                assert ours.get(detection) is theirs, detection
                if theirs is None:
                    continue
                writes(fake)
                await call(isapi.set_detection_enabled, name, not theirs, hik.camera.channel)
                written = writes(fake)
                await hik.camera.switch(detection, on=not theirs)
                assert [path for path, _ in writes(fake)] == [path for path, _ in written]


# ------------------------------------------------------------------------------- inputs and outputs


@row(PROJECT, "Alarm inputs and relay outputs, those of a recorder's cameras too")
@pytest.mark.parametrize("profile", PROFILES)
async def test_alarm_inputs_and_relay_outputs(serve: Serve, profile: str) -> None:
    """Both list the same alarm inputs and relay outputs, those of a recorder's cameras too.

    Before: ``client.get_input_ports()``, ``get_output_ports()``, with ``proxy=True`` for a
    recorder's cameras. After: ``hik.ports`` (``port.kind``, ``port.id``, ``port.proxy``).
    """
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    theirs = []
    with client(fake, server.port) as isapi:
        for proxy in (False, True):
            theirs += [
                (PortKind.INPUT, int(port.id), proxy) for port in await call(isapi.get_input_ports, proxy)
            ]
            theirs += [
                (PortKind.OUTPUT, int(port.id), proxy) for port in await call(isapi.get_output_ports, proxy)
            ]
    async with connect(fake, server) as hik:
        assert sorted((port.kind, port.id, port.proxy) for port in hik.ports) == sorted(theirs)


@row(PROJECT, "Whether each is active")
async def test_whether_each_is_active(serve: Serve) -> None:
    """Both read whether each input and output is active, from the device's list of states.

    Before: ``client.get_io_status()``. After: ``await hik.io_states()``.
    """
    fake = FakeIsapiDevice("camera_g2", overrides={"/ISAPI/System/IO/status": (200, IO_STATUS)})
    server = await serve(fake)
    with client(fake, server.port) as isapi:
        theirs = {(state.type, int(state.id)): state.active for state in await call(isapi.get_io_status)}
    async with connect(fake, server) as hik:
        states = await hik.io_states()
        ours = {(port.kind.value, port.id): active for port, active in states.items()}
    assert ours == theirs


@row(PROJECT, "Switch an output")
@pytest.mark.parametrize("on", [True, False])
async def test_switch_an_output(serve: Serve, on: bool) -> None:
    """Both drive a relay output with the same request and document.

    Before: ``client.set_output_active("1", on)``. After: ``await hik.set_output(port, on=on)``.
    """
    fake = FakeIsapiDevice("camera_g2")
    server = await serve(fake)
    with client(fake, server.port) as isapi:
        await call(isapi.set_output_active, "1", on)
    theirs = writes(fake)
    async with connect(fake, server) as hik:
        port = next(port for port in hik.ports if port.kind is PortKind.OUTPUT and port.id == 1)
        await hik.set_output(port, on=on)
    ours = writes(fake)
    assert [path for path, _ in ours] == [path for path, _ in theirs]
    assert xml_differences(theirs[0][1], ours[0][1], namespaces=False) == []


@row(PROJECT, "Arm or disarm an input")
async def test_arm_or_disarm_an_input(serve: Serve) -> None:
    """Both read whether an input is armed, and arm or disarm it with the same document.

    Before: ``client.get_input_enabled("1")``, ``set_input_enabled("1", on)``. After: ``await
    hik.device.io.armed()``, ``await hik.device.io.arm(port, on=...)``.
    """
    fake = FakeIsapiDevice("camera_g2")
    # The port of the list on its own path, as devices serve it (the fixture holds only the list)
    listing = fake._index["/ISAPI/System/IO/inputs"][1]
    port_document = re.search(r"<IOInputPort .*?</IOInputPort>", listing, flags=re.DOTALL)
    assert port_document is not None
    fake.documents["/ISAPI/System/IO/inputs/1"] = port_document[0]
    server = await serve(fake)
    with client(fake, server.port) as isapi:
        armed = await call(isapi.get_input_enabled, "1")
        await call(isapi.set_input_enabled, "1", not armed)
    theirs = writes(fake)
    fake.documents["/ISAPI/System/IO/inputs/1"] = port_document[0]
    async with connect(fake, server) as hik:
        assert hik.device.io is not None
        assert (await hik.device.io.armed() or {}).get("1") is armed
        port = next(port for port in hik.ports if port.kind is PortKind.INPUT and port.id == 1)
        await hik.device.io.arm(port, on=not armed)
    ours = writes(fake)
    assert [path for path, _ in ours] == [path for path, _ in theirs]
    assert xml_differences(theirs[0][1], ours[0][1]) == []


# ----------------------------------------------------------------------------------------- picture


@row(PROJECT, "Image settings: their ranges, values, and a change, through a recorder too")
async def test_image_settings(serve: Serve) -> None:
    """Both read the same image settings, ranges and values; a change is written with the same document.

    The door station's capture has no resource per section: both write the channel's whole document.

    Before: ``client.get_image_settings(1)`` (``path``, ``value``, ``min_value``, ``max_value``,
    ``options``), ``client.set_image_setting("Color/brightnessLevel", "40")``. After: ``await
    hik.camera.image()`` (``str(setting)``, ``value``, ``minimum``, ``maximum``, ``options``),
    ``await hik.camera.set_image(setting, 40)``.
    """
    fake = FakeIsapiDevice("door_station")
    server = await serve(fake)
    with client(fake, server.port) as isapi:
        theirs = {
            setting.path: (setting.value, setting.min_value, setting.max_value, tuple(setting.options))
            for setting in await call(isapi.get_image_settings, 1)
        }
        await call(isapi.set_image_setting, "Color/brightnessLevel", "40")
    written = writes(fake)
    async with connect(fake, server) as hik:
        assert hik.camera is not None
        settings = await hik.camera.image()
        ours = {
            str(setting): (setting.value, setting.minimum, setting.maximum, setting.options)
            for setting in settings
        }
        assert ours == theirs
        brightness = next(setting for setting in settings if str(setting) == "Color/brightnessLevel")
        await hik.camera.set_image(brightness, 40)
    mine = writes(fake)
    assert [path for path, _ in mine] == [path for path, _ in written]
    assert xml_differences(written[0][1], mine[0][1]) == []


CONFLICT_PATHS: Final = ("WDR/mode", "BLC/enabled", "BLC/BLCMode", "HLC/enabled")
"""The elements a conflict or a linked select changes, read on the camera after each change."""


async def pyhik_image_change(
    serve: Serve, rules: dict[tuple[Feature, Feature], str], changes: Sequence[tuple[str, str]]
) -> tuple[list[tuple[bool, dict[str, str]]], dict[str, str | None]]:
    """Make the changes with pyHik on a camera that refuses features on together by ``rules``.

    Return what each change answered (whether it went through, what else it changed) and the
    camera's elements of :data:`CONFLICT_PATHS` after the last.
    """
    double, fake = image_camera(rules)
    server = await serve(fake)
    answers = []
    with client(fake, server.port) as isapi:
        for path, value in changes:
            settings = {setting.path: setting for setting in await call(isapi.get_image_settings, 1)}
            if settings[path].linked_enabled_path is not None:
                result = await call(isapi.set_image_linked_setting, settings[path], value)
            else:
                result = await call(isapi.set_image_setting, path, value)
            answers.append((result.success, dict(result.also_changed)))
    return answers, {path: double.text(path) for path in CONFLICT_PATHS}


async def library_image_change(
    serve: Serve, rules: dict[tuple[Feature, Feature], str], changes: Sequence[tuple[str, str]]
) -> tuple[list[tuple[bool, dict[str, str]]], dict[str, str | None]]:
    """Make the changes with the library on the same camera; return as :func:`pyhik_image_change`."""
    double, fake = image_camera(rules)
    server = await serve(fake)
    answers = []
    async with connect(fake, server) as hik:
        assert hik.camera is not None
        for path, value in changes:
            settings = {str(setting): setting for setting in await hik.camera.image()}
            changed = await hik.camera.set_image(settings[path], value)
            # It names the switch of a linked select it wrote too; pyHik names only what it switched off
            answers.append((True, {each: v for each, v in changed.items() if each != flag_of(path)}))
    return answers, {path: double.text(path) for path in CONFLICT_PATHS}


def image_camera(rules: dict[tuple[Feature, Feature], str]) -> tuple[ImageCamera, FakeIsapiDevice]:
    """Return a camera with BLC and HLC on and WDR off that refuses features on together by ``rules``.

    The library's double of its image conflict tests: pyHik's own capture of a DS-2CD2385G1
    (its values and capabilities), each section on a resource of its own as well.
    """
    double = ImageCamera(rules=rules)
    fake = FakeIsapiDevice("camera_g3")
    fake.documents[f"{IMAGE_ROOT}/capabilities"] = IMAGE_CAPABILITIES
    double.install(fake)
    return double, fake


@row(PROJECT, "Conflicting settings resolved (WDR, HLC, BLC, defog), linked selects, per-feature fallback")
@pytest.mark.parametrize(
    ("rules", "changes"),
    [
        pytest.param(MUTEX_WITH_WDR, [("WDR/mode", "open")], id="one-code-both-ways"),
        pytest.param(
            PER_DIRECTION, [("WDR/mode", "open"), ("HLC/enabled", "true")], id="a-code-per-direction"
        ),
        pytest.param(MUTEX_WITH_WDR, [("BLC/BLCMode", "CLOSE"), ("BLC/BLCMode", "UP")], id="linked-select"),
    ],
)
async def test_conflicting_settings_resolved(
    serve: Serve, rules: dict[tuple[Feature, Feature], str], changes: list[tuple[str, str]]
) -> None:
    """Both switch off what the camera's refusal names, then change; the camera ends the same.

    Each also says what else it changed; a linked select (BLC's area) is written with its
    section's switch.

    Before: ``client.set_image_setting(path, value)`` and
    ``client.set_image_linked_setting(setting, value)`` (``result.also_changed``). After: ``await
    hik.camera.set_image(setting, value)``, which returns what else changed. Differs: what it
    returns names the switch of a linked select too, which pyHik leaves out; and the library writes
    a section's own resource, where pyHik writes the whole document first and a section only when
    that is refused (the camera ends in the same state).
    """
    theirs = await pyhik_image_change(serve, rules, changes)
    ours = await library_image_change(serve, rules, changes)
    assert ours == theirs


# ------------------------------------------------------------------------------ recording and storage


@row(PROJECT, "Disks and NAS: status, capacity, free space")
@pytest.mark.parametrize("profile", PROFILES)
async def test_disks_and_nas(serve: Serve, profile: str) -> None:
    """Both read the same disks, with their status, capacity and free space.

    Before: ``client.get_storage_devices()`` (``capacity``, ``free_space``). After: ``await
    hik.disks()`` (``disk.capacity_mb``, ``disk.free_mb``). Differs: the sizes are in megabytes
    where pyHik's are in bytes; a device without storage gives no disk, where a door station's
    refusal makes pyHik raise ``ISAPIAuthError``.
    """
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    with client(fake, server.port) as isapi:
        try:
            listed = await call(isapi.get_storage_devices)
        except pyhik("isapi").ISAPIAuthError:
            assert profile == "door_station"  # no storage: pyHik takes its 403 for a refusal
            listed = []
        theirs = [
            (int(disk.id), disk.type == "NAS", disk.status, disk.capacity, disk.free_space) for disk in listed
        ]
    megabyte = 1024 * 1024
    async with connect(fake, server) as hik:
        ours = [
            (
                disk.id,
                disk.nas,
                disk.status,
                None if disk.capacity_mb is None else disk.capacity_mb * megabyte,
                None if disk.free_mb is None else disk.free_mb * megabyte,
            )
            for disk in await hik.disks()
        ]
    assert ours == theirs


@row(PROJECT, "Holiday mode")
async def test_holiday_mode(serve: Serve) -> None:
    """Both read the holidays, and enable one with the same document.

    Before: ``client.get_holidays()``, ``client.set_holiday_enabled(id, on)``. After: ``await
    hik.device.system.holidays()``, ``await hik.device.system.set_holiday(id, enabled=...)``.
    """
    fake = FakeIsapiDevice("camera_g2", ignore_case=True)
    fake.documents["/ISAPI/System/Holidays"] = HOLIDAYS
    server = await serve(fake)
    with client(fake, server.port) as isapi:
        theirs = [
            (int(day.id), day.name, day.enabled, day.start, day.end) for day in await call(isapi.get_holidays)
        ]
        await call(isapi.set_holiday_enabled, 2, True)
    written = [(path, body) for verb, path, body in fake.writes if verb == "PUT"]
    fake.writes.clear()
    fake.documents["/ISAPI/System/Holidays"] = HOLIDAYS
    async with connect(fake, server) as hik:
        assert hik.device.system is not None
        ours = [
            (
                day.id,
                day.name,
                day.enabled,
                day.start and day.start.isoformat(),
                day.end and day.end.isoformat(),
            )
            for day in await hik.device.system.holidays()
        ]
        await hik.device.system.set_holiday(2, enabled=True)
    assert ours == theirs
    mine = [(path, body) for verb, path, body in fake.writes if verb == "PUT"]
    assert [path for path, _ in mine] == [path for path, _ in written]
    assert xml_differences(written[0][1], mine[0][1]) == []
