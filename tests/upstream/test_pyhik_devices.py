"""The fake devices, served on a socket, read by this library as pyHik reads them.

pyHik is what the ``hikvision`` integration of Home Assistant runs on. Connected to the same fake
devices (three cameras, a recorder and a door station, and a camera whose picture is pyHik's
DS-2CD2385G1), it reads and writes what is pinned below; where this library reads otherwise on
purpose, the test says so.
"""

from __future__ import annotations

import json
import re
from datetime import UTC, date, datetime, timedelta
from typing import TYPE_CHECKING, Final

import pytest

import aiohikvision
from aiohikvision import AlarmServer, Detection, Disk, EventSource, Holiday, Kind, PortKind
from aiohikvision.isapi.wire.faults import BadCredentials
from aiohikvision.services.events import describe
from tests.fakes import FakeIsapiDevice
from tests.fakes.isapi import event_xml, xml_part
from tests.fakes.profiles import profile_document
from tests.fakes.served import connect, first_change, writes, xml_differences
from tests.isapi.services.test_image_conflicts import CAPABILITIES as IMAGE_CAPABILITIES
from tests.isapi.services.test_image_conflicts import MUTEX_WITH_WDR, PER_DIRECTION
from tests.isapi.services.test_image_conflicts import ROOT as IMAGE_ROOT
from tests.isapi.services.test_image_conflicts import Camera as ImageCamera
from tests.upstream import fixture

if TYPE_CHECKING:
    from aiohikvision.parsers.image_conflicts import Feature
    from tests.fakes.served import Certificate
    from tests.upstream.conftest import Serve

CAMERAS: Final = ("camera_g2", "camera_g3", "camera_noio")
"""The fake cameras."""
PROFILES: Final = (*CAMERAS, "nvr", "door_station")
"""The fake devices: three cameras, a recorder and a door station."""
FIRMWARE: Final = "V1.0.0 build 260101"
"""The firmware of the fake cameras and recorder, its version and build as one."""
STREAM_HOLD: Final = 0.5
"""Seconds the fake device keeps its alert stream open after its alerts, as devices keep it open."""
PICTURE: Final = b"\xff\xd8\xff\xe0fakejpeg\xff\xd9"
"""The picture the fake devices give of any stream."""
NOWHERE: Final = "0.0.0.0"  # noqa: S104  # an empty slot of a device's list of hosts, not an address bound
"""The host of a notification slot a camera holds unused."""
REBOOT: Final = "/ISAPI/System/reboot"
"""Where a device is asked to restart."""
RTSP_PORT: Final = 8554
"""An RTSP port given by hand, as a router forwards it to the device: never listened on."""
MOTION: Final = "/ISAPI/System/Video/inputs/channels/1/motionDetection"
"""The motion detection of channel 1."""
INPUT: Final = "/ISAPI/System/IO/inputs/1"
"""The first alarm input."""
HOLIDAYS_PATH: Final = "/ISAPI/System/Holidays"
"""The list of holidays."""
# Made up, in the documented form, for what no fixture holds
HOLIDAYS: Final = """<HolidayList version="2.0" xmlns="http://www.hikvision.com/ver20/XMLSchema">
<holiday><id>1</id><enabled>true</enabled><holidayName>New Year</holidayName><holidayMode>date</holidayMode>
<holidayDate><startDate>2026-01-01</startDate><endDate>2026-01-02</endDate></holidayDate></holiday>
<holiday><id>2</id><enabled>false</enabled><holidayName>Summer</holidayName><holidayMode>date</holidayMode>
<holidayDate><startDate>2026-08-01</startDate><endDate>2026-08-15</endDate></holidayDate></holiday>
</HolidayList>"""
"""Two holidays, the second off."""
VIDEO_ENCRYPTION: Final = """<VideoEncryption version="2.0" xmlns="http://www.hikvision.com/ver20/XMLSchema">
<enabled>true</enabled></VideoEncryption>"""
"""The video encrypted, said as older firmware says it: in XML."""


# ------------------------------------------------------------------------------------ connection


WHO: Final = {
    "camera_g2": (
        "Back Fence",
        "DS-0000CAM-G2A",
        "TESTSERIAL301",
        FIRMWARE,
        "00:00:5e:00:53:13",
        Kind.CAMERA,
        "testserial301",
    ),
    "camera_g3": (
        "Front Yard",
        "DS-0000CAM-G3A",
        "TESTSERIAL201",
        FIRMWARE,
        "00:00:5e:00:53:12",
        Kind.CAMERA,
        "testserial201",
    ),
    "camera_noio": (
        "IP CAMERA",
        "DS-0000CAM-G3B",
        "TESTSERIAL401",
        FIRMWARE,
        "00:00:5e:00:53:14",
        Kind.CAMERA,
        "testserial401",
    ),
    "nvr": (
        "NVR",
        "DS-0000NVR-T8",
        "TESTSERIAL101",
        FIRMWARE,
        "00:00:5e:00:53:11",
        Kind.RECORDER,
        "testserial101",
    ),
    "door_station": (
        "Door Station",
        "DS-KD8003-IME1(B)",
        "DS-KD8003-IME1(B)0120250101ENFX0000001",
        "V3.7.3 build 260915",
        "00:00:5e:00:53:01",
        Kind.DOOR_STATION,
        "dskd8003ime1b0120250101enfx0000001",
    ),
}
"""Who each device is: name, model, serial, firmware, MAC address, kind and id."""


@pytest.mark.parametrize("profile", PROFILES)
async def test_who_the_device_is(serve: Serve, profile: str) -> None:
    """Its name, model, serial, firmware, MAC address, kind and id, read over digest without a refused login.

    pyHik reads the same name, model, serial and MAC address, and keeps the firmware's version
    and build apart. The id is this library's own on purpose: the serial in lower case without
    separators, so the same at every connection, and never the ``deviceID`` pyHik takes when it
    is long enough (Home Assistant migrates the unique IDs it made of pyHik's).
    """
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    async with connect(fake, server) as hik:
        who = (hik.name, hik.model, hik.serial, str(hik.firmware), hik.device.identity.mac, hik.kind, hik.id)
    assert who == WHO[profile]
    assert fake.failed_logins == 0


async def test_a_wrong_password_costs_one_refused_login(serve: Serve) -> None:
    """``connect()`` raises ``BadCredentials`` after a single refused login, far from the device's lock."""
    fake = FakeIsapiDevice("camera_g2")
    server = await serve(fake)
    with pytest.raises(BadCredentials):
        await aiohikvision.connect("127.0.0.1", fake.username, f"{fake.password}-wrong", port=server.port)
    assert fake.failed_logins == 1
    assert fake.failed_logins < fake.lock_after


async def test_https_with_the_devices_own_certificate(serve: Serve, device_certificate: Certificate) -> None:
    """``connect(..., https=True, ssl_context=...)`` reads a device whose certificate is its own.

    The context trusts the certificate the device made for itself, as pyHik's ``verify_ssl``
    is given the file of the certificate to trust.
    """
    fake = FakeIsapiDevice("camera_g2")
    server = await serve(fake, ssl=device_certificate.server)
    async with connect(fake, server, ssl_context=device_certificate.client()) as hik:
        assert hik.device.link.endpoint.scheme == "https"
        assert hik.name == "Back Fence"


@pytest.mark.parametrize("profile", PROFILES)
async def test_a_raw_request_returns_the_answer_as_it_came(serve: Serve, profile: str) -> None:
    """``link.call()`` sends a request as given and returns the device's answer byte for byte.

    As pyHik's ``request_raw``: the status, and the document as the device wrote it.
    """
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    async with connect(fake, server) as hik:
        reply = await hik.device.link.call("GET", "/ISAPI/System/deviceInfo")
    assert (reply.status, reply.body) == (
        200,
        profile_document(profile, "/ISAPI/System/deviceInfo").encode(),
    )


# ------------------------------------------------------------------------------------ the device


SUPPORTS: Final = {
    "camera_g2": (1, 1, False),
    "camera_g3": (1, 1, False),
    "camera_noio": (None, None, False),
    "nvr": (4, 1, True),
    "door_station": (4, 2, False),
}
"""How many inputs and outputs each device has, and whether it keeps holidays."""


@pytest.mark.parametrize("profile", PROFILES)
async def test_what_the_device_can_do_in_short(serve: Serve, profile: str) -> None:
    """Its inputs, outputs and holidays, from its capabilities.

    A count is None, unknown, for a camera whose capabilities count no port, where pyHik says 0.
    A recorder counts its own ports on purpose: not the outputs of its cameras it lists with them
    (``hik.ports`` has those), which pyHik counts too; and it keeps holidays because its
    capabilities say so, where pyHik asks for the list, which this recorder refuses.
    """
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    async with connect(fake, server) as hik:
        supports = hik.supports
    assert (supports.inputs, supports.outputs, supports.holidays) == SUPPORTS[profile]


async def test_a_reboot_is_one_request(serve: Serve) -> None:
    """``hik.reboot()`` sends the one request pyHik's ``reboot()`` sends, and nothing else.

    Connecting writes nothing: the reboot is the only write the device takes.
    """
    fake = FakeIsapiDevice("camera_g2")
    server = await serve(fake)
    async with connect(fake, server) as hik:
        asked = len(fake.requests)
        await hik.reboot()
        assert fake.requests[asked:] == [("PUT", REBOOT)]
    assert [(method, path) for method, path, _ in fake.writes] == [("PUT", REBOOT)]


@pytest.mark.parametrize("profile", PROFILES)
async def test_a_report_names_the_model_not_the_household(serve: Serve, profile: str) -> None:
    """``hik.report()`` says the model and the firmware, never the serial, MAC address, password or name.

    The name is masked without being given as a secret; a recorder named "NVR" keeps it, in its
    model. pyHik's dump leaves the same out.
    """
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    async with connect(fake, server) as hik:
        report = await hik.report()
    name, model, serial, firmware, mac, _, _ = WHO[profile]
    assert (report.device["model"], report.device["firmware"]) == (model, firmware)
    text = report.to_json()
    hidden = [serial, mac, fake.password, *([] if name in model else [name])]
    assert [secret for secret in hidden if secret in text] == []


# ---------------------------------------------------------------------------- cameras and streams


STREAMS: Final[dict[str, list[tuple[int, tuple[str, ...]]]]] = {
    "camera_g2": [(1, ())],
    "camera_g3": [(1, ())],
    "camera_noio": [(1, ())],
    "nvr": [
        (1, ("101", "102", "104")),
        (2, ("201", "202", "204")),
        (3, ("301", "302", "304")),
        (4, ("401", "402", "404")),
        (5, ("501", "502", "504")),
        (6, ("601", "602", "604")),
    ],
    "door_station": [(1, ("101", "102"))],
}
"""The cameras of each device in order, a channel each, with the ISAPI ids of its streams."""


@pytest.mark.parametrize("profile", PROFILES)
async def test_the_cameras_and_their_streams(serve: Serve, profile: str) -> None:
    """A camera per channel, in order, with its streams: main, sub and, on the recorder, a fourth.

    The fake cameras do not list their streams (they have no ``/ISAPI/Streaming/channels``):
    each has the camera of channel 1 alone, without streams. pyHik lists the same channels and
    streams.
    """
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    async with connect(fake, server) as hik:
        cameras = [
            (camera.channel, tuple(stream.id.isapi for stream in camera.streams)) for camera in hik.cameras
        ]
    assert cameras == STREAMS[profile]


RECORDER_CAMERAS: Final = (
    (1, "DS-0000CAM-G3A", "TESTSERIAL201"),
    (2, "DS-0000CAM-G3B", "TESTSERIAL502"),
    (3, "DS-0000CAM-G3C", "TESTSERIAL503"),
    (4, "DS-0000CAM-G2A", "TESTSERIAL301"),
    (5, "DS-0000CAM-G2B", "TESTSERIAL505"),
    (6, "DS-0000CAM-G3D", "TESTSERIAL506"),
)
"""The IP camera the recorder reaches on each channel: its model and serial."""


@pytest.mark.parametrize(
    ("profile", "channels"),
    [
        pytest.param("door_station", [(1, True, None)], id="door_station"),
        pytest.param(
            "nvr",
            [
                (channel, False, (channel, model, serial, FIRMWARE, True))
                for channel, model, serial in RECORDER_CAMERAS
            ],
            id="nvr",
        ),
    ],
)
async def test_where_each_channel_comes_from(
    serve: Serve, profile: str, channels: list[tuple[int, bool, tuple[object, ...] | None]]
) -> None:
    """A door station's channel is its own; each of the recorder's is an IP camera, with its model.

    pyHik finds the same channels of a device, and the same model and firmware of each camera
    behind a recorder.
    """
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    async with connect(fake, server) as hik:
        found = [
            (
                channel.camera.channel,
                channel.local,
                None
                if channel.source is None
                else (
                    channel.source.id,
                    channel.source.model,
                    channel.source.serial,
                    channel.source.firmware,
                    channel.online,
                ),
            )
            for channel in await hik.channels()
        ]
    assert found == channels


@pytest.mark.parametrize("profile", PROFILES)
async def test_a_snapshot_is_the_picture_of_the_main_stream(serve: Serve, profile: str) -> None:
    """A snapshot is the picture of channel 1's main stream, byte for byte, as pyHik takes it."""
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    async with connect(fake, server) as hik:
        assert hik.camera is not None
        assert await hik.camera.snapshot() == PICTURE
        assert fake.requests[-1] == ("GET", "/ISAPI/Streaming/channels/101/picture")


async def test_a_snapshot_at_a_size(serve: Serve) -> None:
    """A picture at a size is asked for with ``videoResolutionWidth`` and ``videoResolutionHeight``.

    As hikvision_next asks for it, on purpose, where pyHik asks with ``width`` and ``height``:
    which names devices honour is not measured, and a camera that refuses the size gives its own.
    """
    fake = FakeIsapiDevice("camera_g2")
    server = await serve(fake)
    async with connect(fake, server) as hik:
        streaming = hik.device.streaming
        assert streaming is not None
        assert await streaming.snapshot(width=640, height=360) == PICTURE
        assert fake.requests[-1] == (
            "GET",
            "/ISAPI/Streaming/channels/101/picture?videoResolutionWidth=640&videoResolutionHeight=360",
        )


async def test_the_stream_address_on_an_rtsp_port_given_by_hand(serve: Serve) -> None:
    """With ``rtsp_port``, the main stream's address has the account and that port.

    As pyHik's ``get_rtsp_url`` of an ``ISAPIClient`` given ``rtsp_port``: a device behind port
    forwarding. A camera that lists no streams has its main stream's address too, and the port the
    device reports is then never asked for.
    """
    fake = FakeIsapiDevice("camera_g2")
    server = await serve(fake)
    async with connect(fake, server, rtsp_port=RTSP_PORT) as hik:
        assert hik.camera is not None
        address = await hik.camera.stream_url()
    assert address == f"rtsp://{fake.username}:{fake.password}@127.0.0.1:{RTSP_PORT}/Streaming/Channels/101"
    assert ("GET", "/ISAPI/Security/adminAccesses") not in fake.requests


async def test_whether_the_video_is_encrypted(serve: Serve) -> None:
    """A camera that says in XML that its video is encrypted is read so, as pyHik reads it.

    The library asks in JSON first; this camera answers only as older firmware does, in XML.
    """
    fake = FakeIsapiDevice(
        "camera_g2", overrides={"/ISAPI/Security/videoEncryption": (200, VIDEO_ENCRYPTION)}
    )
    server = await serve(fake)
    async with connect(fake, server) as hik:
        assert await hik.video_encryption() is True


# ------------------------------------------------------------------------------------------ events


def motion_now() -> bytes:
    """Return an alert of the alert stream: motion on channel 1, dated now (one from before is dropped)."""
    return xml_part(event_xml("VMD", when=datetime.now(UTC).isoformat()))


@pytest.mark.parametrize("profile", CAMERAS)
async def test_motion_on_the_alert_stream(serve: Serve, profile: str) -> None:
    """An XML alert on a camera's alert stream turns motion on channel 1 on, as pyHik reads it.

    The cameras notify different events (``camera_noio`` has no input); the alert is read alike on each.
    """
    fake = FakeIsapiDevice(profile, stream_parts=[motion_now], stream_hold=STREAM_HOLD)
    server = await serve(fake)
    async with connect(fake, server) as hik:
        source, state = await first_change(hik)
    assert (source, state.active) == (EventSource("vmd", 1), True)


async def test_a_json_alert_on_the_alert_stream(serve: Serve) -> None:
    """An alert sent as JSON on the alert stream is read as an XML one: motion on channel 1 turns on."""

    def alert() -> bytes:
        body = {
            "ipAddress": "198.51.100.92",
            "channelID": 1,
            "dateTime": datetime.now(UTC).isoformat(),  # now: an alert from before the connection is dropped
            "activePostCount": 1,
            "eventType": "VMD",
            "eventState": "active",
            "eventDescription": "Motion alarm",
        }
        return xml_part(json.dumps(body, indent=1), content_type="application/json; charset=UTF-8")

    fake = FakeIsapiDevice("camera_g2", stream_parts=[alert], stream_hold=STREAM_HOLD)
    server = await serve(fake)
    async with connect(fake, server) as hik:
        source, state = await first_change(hik)
    assert (source, state.active) == (EventSource("vmd", 1), True)


HOME_ASSISTANT: Final = AlarmServer(1, "198.51.100.4", 8123, "/api/hikvision", "http")
"""The notification host the fake cameras and recorder post to first."""
HOSTS: Final = {
    "camera_g2": (
        HOME_ASSISTANT,
        AlarmServer(2, NOWHERE, 80, "/", "http"),
        AlarmServer(3, NOWHERE, 80, "/", "http"),
    ),
    "camera_g3": (
        HOME_ASSISTANT,
        AlarmServer(2, NOWHERE, 80, "/", "http"),
        AlarmServer(3, NOWHERE, 80, "/", "http"),
    ),
    "camera_noio": (
        HOME_ASSISTANT,
        AlarmServer(2, NOWHERE, 80, "/", "http"),
        AlarmServer(3, NOWHERE, 80, "/", "http"),
    ),
    "nvr": (HOME_ASSISTANT,),
    "door_station": (AlarmServer(1, "192.0.2.20", 8123, "/api/hikvision", "http"),),
}
"""Where each device posts its alerts."""


@pytest.mark.parametrize("profile", PROFILES)
async def test_the_notification_hosts(serve: Serve, profile: str) -> None:
    """Every host the device posts its alerts to: address, port, path and protocol.

    pyHik reads the first of them alike.
    """
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    async with connect(fake, server) as hik:
        assert hik.device.events is not None
        assert await hik.device.events.alarm_servers() == HOSTS[profile]


NOTIFIED: Final = {
    "camera_g2": (
        15,
        "io 1, vmd 1, tamperdetection 1, diskfull 1, diskerror 1, nicbroken 1, ipconflict 1, illaccess 1, "
        "linedetection 1, fielddetection 1, badvideo 1, regionentrance 1, regionexiting 1, "
        "storagedetection 1, facesnap 1",
    ),
    "camera_g3": (
        14,
        "io 1, vmd 1, tamperdetection 1, diskfull 1, diskerror 1, nicbroken 1, ipconflict 1, illaccess 1, "
        "defocus 1, linedetection 1, fielddetection 1, regionentrance 1, regionexiting 1, storagedetection 1",
    ),
    "camera_noio": (
        14,
        "vmd 1, tamperdetection 1, diskfull 1, diskerror 1, nicbroken 1, ipconflict 1, illaccess 1, "
        "defocus 1, linedetection 1, fielddetection 1, audioexception 1, regionentrance 1, regionexiting 1, "
        "storagedetection 1",
    ),
    "nvr": (
        93,
        "vmd 1-6, videoloss 1-6, fielddetection 1-6, linedetection 1-6, facedetection 1-6, facesnap 1-6, "
        "audioexception 2-3, regionentrance 1-6, regionexiting 1-6, defocus 1-3,6, scenechangedetection 1-6, "
        "thermometry 1-3,6, facecontrast 1-6, whitelistfacecontrast 1-6, facecontrastsuccess 1-6, "
        "facecontrastfailure 1-6, diskfull 1, diskerror 1, ipconflict 1, illaccess 1, recordingfailure 1",
    ),
    "door_station": (1, "vmd 1"),
}
"""How many events each device notifies, and which, by type and channels."""


@pytest.mark.parametrize("profile", PROFILES)
async def test_the_events_each_device_notifies(serve: Serve, profile: str) -> None:
    """Each event the device notifies, by type and channel, from its triggers.

    pyHik finds the same events of the types it names, but video loss, which it leaves to a
    watchdog of its own.
    """
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    async with connect(fake, server) as hik:
        assert hik.events is not None
        sources = hik.events.sources
    assert (len(sources), describe(sources)) == NOTIFIED[profile]


KINDS: Final = {
    "vmd": "motion",
    "linedetection": "line_crossing",
    "fielddetection": "intrusion",
    "videoloss": "video_loss",
    "tamperdetection": "tamper",
    "shelteralarm": "tamper",
    "defocus": "defocus",
    "diskfull": "storage",
    "diskerror": "storage",
    "nicbroken": "network",
    "ipconflict": "network",
    "illaccess": "illegal_access",
    "videomismatch": "video_mismatch",
    "badvideo": "bad_video",
    "pir": "pir",
    "facedetection": "face",
    "scenechangedetection": "scene_change",
    "io": "io",
    "unattendedbaggage": "unattended_baggage",
    "attendedbaggage": "attended_baggage",
    "recordingfailure": "recording_failure",
    "regionexiting": "region_exiting",
    "regionentrance": "region_entrance",
    "thermometry": "thermometry",
}
"""The event types pyHik gives a name to, with the kind of each here."""


def test_the_kind_of_each_event_type_pyhik_names() -> None:
    """Every event type pyHik names is one this library knows: none is ``other``.

    But ``duration``, no event of its own: a duration alert is read as the event it carries.
    """
    assert {name: EventSource(name).kind for name in KINDS} == KINDS


async def test_an_alert_posted_to_a_notification_host(serve: Serve) -> None:
    """An alert the device posts, pushed as it came, turns motion on and calls its subscriber once.

    As pyHik's ``process_stream`` with the posted XML, and its ``add_update_callback``.
    """
    fake = FakeIsapiDevice("camera_g2")
    server = await serve(fake)
    async with connect(fake, server) as hik:
        events = hik.events
        assert events is not None
        motion = EventSource("vmd", 1)
        seen: list[bool] = []
        events.subscribe(lambda: seen.append(events.state(motion).active), motion)
        assert events.push(event_xml("VMD").encode(), "application/xml") == 1
        assert seen == [True]


async def test_an_event_turns_off_five_seconds_after_its_last_post(serve: Serve) -> None:
    """A motion the device stopped posting turns off once 5 seconds pass without a post, not before.

    Devices post "active" and seldom "inactive"; pyHik waits 5 seconds too.
    """
    fake = FakeIsapiDevice("camera_g2")
    server = await serve(fake)
    async with connect(fake, server) as hik:
        events = hik.events
        assert events is not None
        assert events.push(event_xml("VMD").encode(), "application/xml") == 1
        motion = EventSource("vmd", 1)
        posted = events.state(motion).changed
        assert posted is not None
        assert events._states.expire(posted + timedelta(seconds=4.9)) == []
        assert events.state(motion).active
        assert events._states.expire(posted + timedelta(seconds=5.1)) == [motion]
        assert not events.state(motion).active


# -------------------------------------------------------------------------------------- detections


DETECTIONS: Final = {
    "camera_g2": {
        Detection.MOTION: True,
        Detection.LINE_CROSSING: False,
        Detection.INTRUSION: False,
        Detection.REGION_ENTRANCE: True,
        Detection.REGION_EXITING: False,
    },
    "camera_g3": {
        Detection.MOTION: True,
        Detection.LINE_CROSSING: False,
        Detection.INTRUSION: False,
        Detection.REGION_ENTRANCE: True,
        Detection.REGION_EXITING: False,
    },
    "camera_noio": {
        Detection.MOTION: True,
        Detection.LINE_CROSSING: False,
        Detection.INTRUSION: False,
        Detection.REGION_ENTRANCE: False,
        Detection.REGION_EXITING: False,
    },
    "nvr": {
        Detection.MOTION: True,
        Detection.LINE_CROSSING: False,
        Detection.INTRUSION: False,
        Detection.REGION_ENTRANCE: True,
    },
    "door_station": {Detection.MOTION: True},
}
"""Whether each detection of channel 1 is on."""
SMART: Final = {
    Detection.LINE_CROSSING: "/ISAPI/Smart/LineDetection/1",
    Detection.INTRUSION: "/ISAPI/Smart/FieldDetection/1",
    Detection.REGION_ENTRANCE: "/ISAPI/Smart/regionEntrance/1",
    Detection.REGION_EXITING: "/ISAPI/Smart/regionExiting/1",
}
"""The document each smart detection of channel 1 is switched in."""


@pytest.mark.parametrize("profile", PROFILES)
async def test_the_detections_and_the_document_of_each(serve: Serve, profile: str) -> None:
    """Whether each detection of channel 1 is on, and the document each smart one is switched in.

    Tamper, scene change and video loss are not among them: these devices refuse their documents,
    as they refuse pyHik's; the door station has motion alone. Each smart detection is written in
    the document pyHik writes.
    """
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    async with connect(fake, server) as hik:
        camera = hik.camera
        assert camera is not None
        states = await camera.detections()
        assert states == DETECTIONS[profile]
        smart = [detection for detection in states if detection in SMART]
        for detection in smart:
            await camera.switch(detection, on=not states[detection])
    assert [path for path, _ in writes(fake)] == [SMART[detection] for detection in smart]


@pytest.mark.parametrize("profile", PROFILES)
async def test_motion_is_switched_in_the_devices_own_document(serve: Serve, profile: str) -> None:
    """Motion detection, on, is switched off and on again in the device's own document.

    Only its ``enabled`` changes, the rest written back as the device gave it, as pyHik writes it:
    switched on again, the device has its document back.
    """
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    async with connect(fake, server) as hik:
        camera = hik.camera
        assert camera is not None
        assert (await camera.detections())[Detection.MOTION] is True
        await camera.switch(Detection.MOTION, on=False)
        await camera.switch(Detection.MOTION, on=True)
    device = fake._index[MOTION][1]
    (off_path, off), (on_path, on) = writes(fake)
    assert (off_path, on_path) == (MOTION, MOTION)
    assert xml_differences(device, off) == ["/MotionDetection/enabled: text 'true' != 'false'"]
    assert xml_differences(device, on) == []


# ------------------------------------------------------------------------------- inputs and outputs


PORTS: Final = {
    "camera_g2": ("input 1", "output 1"),
    "camera_g3": ("input 1", "output 1"),
    "camera_noio": (),
    "nvr": (
        "input 1",
        "input 2",
        "input 3",
        "input 4",
        "output 1",
        "output 101",
        "output 102",
        "output 103",
        "output 301",
        "output 302",
        "output 303",
        "output 401",
        "output 402",
        "output 403",
        "output 601",
        "output 603",
    ),
    "door_station": ("input 1", "input 2", "input 3", "input 4", "output 1", "output 2"),
}
"""The alarm inputs and relay outputs of each device."""


@pytest.mark.parametrize("profile", PROFILES)
async def test_the_inputs_and_outputs(serve: Serve, profile: str) -> None:
    """The alarm inputs and relay outputs each device lists, as pyHik lists them.

    The recorder lists the outputs of its cameras with its own; none is reached through its
    proxy of the cameras' ports.
    """
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    async with connect(fake, server) as hik:
        ports = hik.ports
    assert tuple(str(port) for port in ports) == PORTS[profile]
    assert not any(port.proxy for port in ports)


async def test_whether_each_port_is_active(serve: Serve) -> None:
    """Each port's state, by ``ioPortID`` and type, from pyHik's own list of states.

    The list's third state names no port: it is left out, as ``test_the_states_of_the_ports``
    of ``test_pyhik.py`` finds without a device.
    """
    status = fixture("pyhik", "inline/test_io_holiday.STATUS.xml").decode()
    fake = FakeIsapiDevice("camera_g2", overrides={"/ISAPI/System/IO/status": (200, status)})
    server = await serve(fake)
    async with connect(fake, server) as hik:
        states = await hik.io_states()
    assert {(port.kind, port.id): active for port, active in states.items()} == {
        (PortKind.INPUT, 1): True,
        (PortKind.OUTPUT, 1): False,
    }


@pytest.mark.parametrize(("on", "state"), [(True, "high"), (False, "low")])
async def test_an_output_switched(serve: Serve, on: bool, state: str) -> None:
    """A relay output is driven by its trigger, with the state pyHik sends: high for on, low for off."""
    fake = FakeIsapiDevice("camera_g2")
    server = await serve(fake)
    async with connect(fake, server) as hik:
        output = next(port for port in hik.ports if port.kind is PortKind.OUTPUT)
        await hik.set_output(output, on=on)
    ((path, written),) = writes(fake)
    assert path == "/ISAPI/System/IO/outputs/1/trigger"
    expected = (
        '<IOPortData version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">'
        f"<outputState>{state}</outputState></IOPortData>"
    )
    assert xml_differences(expected, written) == []


async def test_an_input_disarmed(serve: Serve) -> None:
    """Whether each input is armed, and one disarmed in its own document: only its ``enabled`` changes.

    pyHik reads the same, and writes the same document.
    """
    fake = FakeIsapiDevice("camera_g2")
    # The port of the list on its own path, as devices serve it (the fixture holds only the list)
    port = re.search(r"<IOInputPort .*?</IOInputPort>", fake._index["/ISAPI/System/IO/inputs"][1], re.DOTALL)
    assert port is not None
    fake.documents[INPUT] = port[0]
    server = await serve(fake)
    async with connect(fake, server) as hik:
        io = hik.device.io
        assert io is not None
        assert await io.armed() == {"1": True}
        first = next(each for each in hik.ports if each.kind is PortKind.INPUT)
        await io.arm(first, on=False)
    ((path, written),) = writes(fake)
    assert path == INPUT
    assert xml_differences(port[0], written) == ["/IOInputPort/enabled: text 'true' != 'false'"]


# ----------------------------------------------------------------------------------------- picture


DOOR_STATION_IMAGE: Final = {
    "WDR/mode": ("open", None, None, ("close", "open")),
    "WDR/WDRLevelExt": ("0", 0, 15, ()),
    "BLC/enabled": ("false", None, None, ("ture", "false")),  # as the device spells it
    "BLC/BLCMode": ("CENTER", None, None, ("UP", "DOWN", "LEFT", "RIGHT", "CENTER")),
    "IrcutFilter/IrcutFilterType": ("auto", None, None, ("day", "night", "auto", "schedule")),
    "IrcutFilter/nightToDayFilterLevel": ("4", None, None, tuple(str(level) for level in range(8))),
    "Sharpness/SharpnessLevel": ("50", 0, 100, ()),
    "powerLineFrequency/powerLineFrequencyMode": ("60hz", None, None, ("50hz", "60hz")),
    "Color/brightnessLevel": ("50", 0, 100, ()),
    "Color/contrastLevel": ("50", 0, 100, ()),
    "Color/saturationLevel": ("50", 0, 100, ()),
}
"""The door station's image settings: value, minimum, maximum and options of each."""


async def test_the_image_settings_of_a_door_station(serve: Serve) -> None:
    """Each image setting with its value and range or options; a change rewrites the channel's document.

    Its capture has no resource per section: the whole document is written back, only the
    setting changed, as pyHik writes it. pyHik reads the same settings, ranges and values.
    """
    fake = FakeIsapiDevice("door_station")
    server = await serve(fake)
    async with connect(fake, server) as hik:
        camera = hik.camera
        assert camera is not None
        settings = {str(setting): setting for setting in await camera.image()}
        found = {
            path: (setting.value, setting.minimum, setting.maximum, setting.options)
            for path, setting in settings.items()
        }
        assert found == DOOR_STATION_IMAGE
        assert await camera.set_image(settings["Color/brightnessLevel"], 40) == {}
    ((path, written),) = writes(fake)
    assert path == "/ISAPI/Image/channels/1"
    differences = xml_differences(fake._index[path][1], written)
    assert differences == ["/ImageChannel/Color/brightnessLevel: text '50' != '40'"]


CONFLICT_PATHS: Final = ("WDR/mode", "BLC/enabled", "BLC/BLCMode", "HLC/enabled")
"""The elements a conflict or BLC's area changes, read on the camera after the last change."""


@pytest.mark.parametrize(
    ("rules", "changes", "answers", "end"),
    [
        pytest.param(
            MUTEX_WITH_WDR,
            [("WDR/mode", "open")],
            [{"BLC/enabled": "false", "HLC/enabled": "false"}],
            {"WDR/mode": "open", "BLC/enabled": "false", "BLC/BLCMode": "AUTO", "HLC/enabled": "false"},
            id="one-code-both-ways",
        ),
        pytest.param(
            PER_DIRECTION,
            [("WDR/mode", "open"), ("HLC/enabled", "true")],
            [{"HLC/enabled": "false"}, {"WDR/mode": "close"}],
            {"WDR/mode": "close", "BLC/enabled": "true", "BLC/BLCMode": "AUTO", "HLC/enabled": "true"},
            id="a-code-per-direction",
        ),
        pytest.param(
            MUTEX_WITH_WDR,
            [("BLC/BLCMode", "CLOSE"), ("BLC/BLCMode", "UP")],
            [{"BLC/enabled": "false"}, {"BLC/enabled": "true"}],
            {"WDR/mode": "close", "BLC/enabled": "true", "BLC/BLCMode": "UP", "HLC/enabled": "true"},
            id="linked-select",
        ),
    ],
)
async def test_conflicting_image_settings_resolved(
    serve: Serve,
    rules: dict[tuple[Feature, Feature], str],
    changes: list[tuple[str, str]],
    answers: list[dict[str, str]],
    end: dict[str, str],
) -> None:
    """Each change switches off first what the camera's refusal names, and says what else it changed.

    The camera is pyHik's DS-2CD2385G1 (BLC on, its area AUTO, HLC on, WDR off), refusing features
    on together with one code both ways or with a code per direction. BLC's area is written with
    its switch: CLOSE switches BLC off, UP on again. The settings are read again before each
    change, as to show them. pyHik's camera ends the same; what each change returns names the
    switch of BLC's area too, on purpose, where pyHik leaves it out.
    """
    double = ImageCamera(rules=rules)
    fake = FakeIsapiDevice("camera_g3")
    fake.documents[f"{IMAGE_ROOT}/capabilities"] = IMAGE_CAPABILITIES
    double.install(fake)
    server = await serve(fake)
    changed: list[dict[str, str]] = []
    async with connect(fake, server) as hik:
        camera = hik.camera
        assert camera is not None
        for path, value in changes:
            settings = {str(setting): setting for setting in await camera.image()}
            changed.append(await camera.set_image(settings[path], value))
    assert changed == answers
    assert {path: double.text(path) for path in CONFLICT_PATHS} == end


# ------------------------------------------------------------------------------ recording and storage


@pytest.mark.parametrize(
    ("profile", "disks"),
    [
        pytest.param(
            "camera_g2",
            (Disk(1, "hdde", nas=False, status="ok", capacity_mb=244016, free_mb=56277),),
            id="camera_g2",
        ),
        pytest.param(
            "camera_g3",
            (Disk(1, "SD1", nas=False, status="ok", capacity_mb=244016, free_mb=0),),
            id="camera_g3",
        ),
        pytest.param("camera_noio", (), id="camera_noio"),
        pytest.param(
            "nvr", (Disk(1, "hdd1", nas=False, status="ok", capacity_mb=13351936, free_mb=0),), id="nvr"
        ),
        pytest.param("door_station", (), id="door_station"),
    ],
)
async def test_the_disks(serve: Serve, profile: str, disks: tuple[Disk, ...]) -> None:
    """The disks each device records on, with their status, capacity and free space.

    In megabytes, where pyHik gives bytes. A device without storage has none, where pyHik raises
    an authentication error at the door station's refusal of the list.
    """
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    async with connect(fake, server) as hik:
        assert await hik.disks() == disks


async def test_a_holiday_switched_on(serve: Serve) -> None:
    """The holidays, and one switched on in the whole list written back: only its ``enabled`` changes.

    pyHik reads the same holidays, and writes the same list.
    """
    fake = FakeIsapiDevice("camera_g2")
    fake.documents[HOLIDAYS_PATH] = HOLIDAYS
    server = await serve(fake)
    async with connect(fake, server) as hik:
        system = hik.device.system
        assert await system.holidays() == (
            Holiday(1, "New Year", enabled=True, start=date(2026, 1, 1), end=date(2026, 1, 2)),
            Holiday(2, "Summer", enabled=False, start=date(2026, 8, 1), end=date(2026, 8, 15)),
        )
        await system.set_holiday(2, enabled=True)
    ((path, written),) = writes(fake)
    assert path == HOLIDAYS_PATH
    assert xml_differences(HOLIDAYS, written) == ["/HolidayList/holiday/enabled: text 'false' != 'true'"]
