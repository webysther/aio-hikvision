"""pyHik's answers (its ``test/fixtures``, and those its tests write inline) read by this library.

pyHik is what the ``hikvision`` integration of Home Assistant runs on: what it reads from these
answers, this library reads too, or the test says why it reads them otherwise.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import TYPE_CHECKING

import pytest

from aiohikvision import HikvisionClient
from aiohikvision.isapi.wire.feed import FeedFrame, MultipartSplitter, frame_from_part
from aiohikvision.models.detections import Detection, DetectionState
from aiohikvision.models.events import EventSource, Trigger
from aiohikvision.models.io import Port, PortKind
from aiohikvision.models.media import ImageSetting
from aiohikvision.models.system import Disk, Holiday
from aiohikvision.parsers.events import parse_triggers, parse_triggers_cap
from aiohikvision.parsers.identity import parse_identity
from aiohikvision.parsers.io import parse_armed, parse_ports, parse_states
from aiohikvision.parsers.media import parse_image
from aiohikvision.parsers.streaming import parse_streams
from aiohikvision.parsers.system import parse_disks, parse_holidays, parse_proxy_channels
from aiohikvision.patterns.events import EventMonitor
from aiohikvision.services.settings import image
from tests.fakes import FakeIsapiDevice
from tests.upstream import document, fixture

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from aiohttp.test_utils import TestServer

type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]

PROJECT = "pyhik"
INLINE = "inline/"
ALERT_STREAM = "alert_stream_json-VDM10.txt"
"""A VDM10's alert stream as pyHik recorded it: JSON parts, access events nested in form data."""
BOUNDARY = "MIME_boundary"
CAMERA = "DS-2CD2385G1"
"""The camera of pyHik's image fixtures."""
PLUS_ONE = timezone(timedelta(hours=1))


def test_the_device_information() -> None:
    """The identity pyHik reads from deviceInfo: name, model, serial, MAC, firmware, type."""
    identity = parse_identity(document(PROJECT, f"{INLINE}test_device_info_fields.DEVICE_INFO_XML.xml"))
    assert identity.name == "Front door"
    assert identity.model == "DS-2CD2385G1-I"
    assert identity.serial == "DS-2CD2385G1-I20200101AAWRD12345678"
    assert identity.mac == "00:00:5E:00:53:D4"
    assert str(identity.firmware) == "V5.6.3 build 200101"
    assert identity.device_type == "IPCamera"
    assert identity.device_id == "48443031-3a5d-11b5-8001-00005e0053d4"


def test_the_event_triggers() -> None:
    """Every trigger with its channel and its methods, the type in lower case.

    pyHik keeps only the triggers notified to a center or over HTTP unless asked for more;
    this library keeps the triggers and leaves the choice to ``Events.sources`` (below).
    """
    assert parse_triggers(document(PROJECT, f"{INLINE}test_hikvision.EVENT_TRIGGERS_XML.xml")) == (
        Trigger(EventSource("vmd", 1), frozenset({"record"})),
        Trigger(EventSource("linedetection", 2), frozenset({"email"})),
        Trigger(EventSource("fielddetection", 3), frozenset({"beep"})),
        Trigger(EventSource("vmd", 4), frozenset({"center"})),
        Trigger(EventSource("vmd", 5), frozenset({"http"})),
    )
    # A trigger repeated for the same event keeps its own methods; the sources name it once
    assert parse_triggers(document(PROJECT, f"{INLINE}test_hikvision.DUPLICATE_TRIGGERS_XML.xml")) == (
        Trigger(EventSource("vmd", 1), frozenset({"center", "http", "record"})),
        Trigger(EventSource("vmd", 1), frozenset({"http"})),
    )


def test_the_triggers_capabilities() -> None:
    """``triggersCap`` named as pyHik names it: MotionDetection is vmd, Illacces illaccess."""
    assert parse_triggers_cap(document(PROJECT, f"{INLINE}test_hikvision.TRIGGERS_CAP_XML.xml")) == (
        EventSource("nicbroken"),
        EventSource("ipconflict"),
        EventSource("illaccess"),
        EventSource("vmd"),
    )


async def test_the_sources_of_events(serve: Serve) -> None:
    """The events that notify: pyHik's with every method it accepts, record, email and beep too.

    pyHik's default (a center or HTTP) would leave out the first three: the library takes any
    notification a trigger is set to as a sign that the event is wanted.
    """
    triggers = fixture(PROJECT, f"{INLINE}test_hikvision.EVENT_TRIGGERS_XML.xml").decode()
    fake = FakeIsapiDevice("camera_g2", overrides={"/ISAPI/Event/triggers": (200, triggers)})
    server = await serve(fake)
    async with HikvisionClient() as client:
        device = await client.connect("127.0.0.1", fake.username, fake.password, port=server.port)
        assert device.events is not None
        assert await device.events.sources() == (
            EventSource("vmd", 1),
            EventSource("linedetection", 2),
            EventSource("fielddetection", 3),
            EventSource("vmd", 4),
            EventSource("vmd", 5),
        )


async def test_a_full_disk_falls_back_to_the_capabilities(serve: Serve) -> None:
    """A camera whose triggers fail with a full disk (HTTP 500) says what it notifies in triggersCap."""
    fake = FakeIsapiDevice(
        "camera_g2",
        overrides={
            "/ISAPI/Event/triggers": (
                500,
                fixture(PROJECT, f"{INLINE}test_hikvision.DISKFULL_ERROR_XML.xml").decode(),
            ),
            "/ISAPI/Event/triggersCap": (
                200,
                fixture(PROJECT, f"{INLINE}test_hikvision.TRIGGERS_CAP_XML.xml").decode(),
            ),
        },
    )
    server = await serve(fake)
    async with HikvisionClient() as client:
        device = await client.connect("127.0.0.1", fake.username, fake.password, port=server.port)
        assert device.events is not None
        assert {source.type for source in await device.events.sources()} == {
            "vmd",
            "nicbroken",
            "ipconflict",
            "illaccess",
        }


def test_the_cameras_of_a_recorder() -> None:
    """The channels of a recorder's cameras, by id and name."""
    channels = parse_proxy_channels(document(PROJECT, f"{INLINE}test_hikvision.INPUT_PROXY_CHANNELS_XML.xml"))
    assert [(channel.id, channel.name) for channel in channels] == [(1, "Front Door"), (2, "Driveway")]


def test_the_streaming_channels() -> None:
    """Each stream by its id, a recorder's second channel too; none of them describes its video."""
    streams = parse_streams(document(PROJECT, f"{INLINE}test_isapi.STREAMING_CHANNELS_XML.xml"))
    assert [(stream.id.isapi, stream.name, stream.video) for stream in streams] == [
        ("101", "Camera 01", None),
        ("102", "Camera 01", None),
        ("201", "Camera 02", None),
    ]


def test_the_outputs() -> None:
    """The relay outputs and their names.

    pyHik's test names an output in ``outputName``: devices write ``name``, which is what the
    library reads, so that output has no name here.
    """
    assert parse_ports(document(PROJECT, f"{INLINE}test_isapi.IO_OUTPUTS_XML.xml"), PortKind.OUTPUT) == (
        Port(PortKind.OUTPUT, 1),
    )
    assert parse_ports(document(PROJECT, f"{INLINE}test_io_holiday.OUTPUTS.xml"), PortKind.OUTPUT) == (
        Port(PortKind.OUTPUT, 1, "Siren"),
        Port(PortKind.OUTPUT, 2),
    )
    # A recorder's camera's output: port 202 is on its channel 2
    proxied = parse_ports(
        document(PROJECT, f"{INLINE}test_io_holiday.PROXY_OUTPUTS.xml"), PortKind.OUTPUT, proxy=True
    )
    assert proxied == (Port(PortKind.OUTPUT, 202, "Light", proxy=True, channel="2"),)


def test_the_inputs() -> None:
    """The alarm inputs, and whether each is armed.

    Armed is read from the list of inputs; a single input's document (``INPUT_1``) is not a
    list, and says nothing to it.
    """
    inputs = document(PROJECT, f"{INLINE}test_io_holiday.INPUTS.xml")
    assert parse_ports(inputs, PortKind.INPUT) == (Port(PortKind.INPUT, 1, "Door"),)
    assert parse_armed(inputs) == {"1": True}
    assert parse_armed(document(PROJECT, f"{INLINE}test_io_holiday.INPUT_1.xml")) == {}


def test_the_states_of_the_ports() -> None:
    """Each port's state by its ``ioPortID``; a state without an id is left out."""
    assert parse_states(document(PROJECT, f"{INLINE}test_io_holiday.STATUS.xml")) == {
        (PortKind.INPUT, 1): True,
        (PortKind.OUTPUT, 1): False,
    }


def test_the_holidays() -> None:
    """Each holiday, on or off, with its dates when it has them; a single holiday is no list."""
    assert parse_holidays(document(PROJECT, f"{INLINE}test_io_holiday.HOLIDAYS.xml")) == (
        Holiday(1, "Holiday1", enabled=False, start=date(2026, 12, 24), end=date(2026, 12, 26)),
        Holiday(2, "Holiday2", enabled=True),
    )
    assert parse_holidays(document(PROJECT, f"{INLINE}test_io_holiday.ONE_HOLIDAY.xml")) == ()


def test_the_storage() -> None:
    """A recorder's disk with its capacity and free space, in megabytes."""
    assert parse_disks(document(PROJECT, f"{INLINE}test_isapi.STORAGE_XML.xml")) == (
        Disk(1, "HDD1", nas=False, status="ok", capacity_mb=500000, free_mb=250000),
    )


@pytest.mark.parametrize(
    ("detection", "path", "name", "state"),
    [
        (
            Detection.LINE_CROSSING,
            "/ISAPI/Smart/LineDetection/1",
            "detection_line_detection.xml",
            DetectionState(enabled=True, area_defined=True),
        ),
        (
            Detection.INTRUSION,
            "/ISAPI/Smart/FieldDetection/1",
            "detection_field_detection.xml",
            DetectionState(enabled=True, area_defined=True),
        ),
        (
            Detection.SCENE_CHANGE,
            "/ISAPI/Smart/SceneChangeDetection/1",
            "detection_scene_change_detection.xml",
            DetectionState(enabled=False),
        ),
        (
            Detection.TAMPER,
            "/ISAPI/System/Video/inputs/channels/1/tamperDetection",
            "detection_tamper_detection.xml",
            DetectionState(enabled=False),
        ),
    ],
)
async def test_the_detections(
    serve: Serve, detection: Detection, path: str, name: str, state: DetectionState
) -> None:
    """Whether each detection is on (its own ``enabled``, not its region's) and has its area drawn."""
    fake = FakeIsapiDevice("camera_g2", overrides={path: (200, fixture(PROJECT, name).decode())})
    server = await serve(fake)
    async with HikvisionClient() as client:
        device = await client.connect("127.0.0.1", fake.username, fake.password, port=server.port)
        assert await device.detections.read(detection) == state


async def test_a_detection_the_camera_does_not_support(serve: Serve) -> None:
    """A camera that answers ``notSupport`` has no such detection."""
    refusal = fixture(PROJECT, "detection_region_entrance_not_supported.xml").decode()
    fake = FakeIsapiDevice("camera_g2", overrides={"/ISAPI/Smart/regionEntrance/1": (403, refusal)})
    server = await serve(fake)
    async with HikvisionClient() as client:
        device = await client.connect("127.0.0.1", fake.username, fake.password, port=server.port)
        assert await device.detections.read(Detection.REGION_ENTRANCE) is None


def test_the_settings_of_the_picture() -> None:
    """Every level and choice the capabilities describe, with the value the camera has now.

    The noise reduction's advanced levels are not in the values (the general mode is on): they
    come with the value the capabilities give them. A choice of one option (``ExposureType``) is
    no setting.
    """
    settings = parse_image(
        document(PROJECT, f"image_capabilities_fixed_basic-{CAMERA}.xml"),
        document(PROJECT, f"image_values_fixed_basic-{CAMERA}.xml"),
    )
    found = {f"{setting.section}/{setting.name}": setting for setting in settings}
    assert found["Color/brightnessLevel"] == ImageSetting("Color", "brightnessLevel", "80", 0, 100)
    assert found["Shutter/ShutterLevel"].value == "1/1000"
    assert found["Shutter/ShutterLevel"].options[-1] == "1/100000"
    assert found["IrcutFilter/nightToDayFilterLevel"].options == tuple(str(level) for level in range(8))
    assert found["NoiseReduce/AdvancedMode/FrameNoiseReduceLevel"].value == "19"
    assert "Exposure/ExposureType" not in found
    assert "ImageFlip/ImageFlipStyle" not in found  # offered, but without a value
    assert len(settings) == 29


def test_the_curated_settings_of_the_picture() -> None:
    """The named settings: each one the capabilities offer, and its value now."""
    capabilities = image.parse_capabilities(document(PROJECT, f"image_capabilities_fixed_basic-{CAMERA}.xml"))
    assert capabilities["day_night"].options == ("day", "night", "auto", "schedule")
    assert (capabilities["day_night_delay"].minimum, capabilities["day_night_delay"].maximum) == (5, 120)
    values = image.parse_values(
        document(PROJECT, f"image_values_fixed_basic-{CAMERA}.xml"), set(capabilities)
    )
    # Without a value now: the flip's direction (the picture is not flipped), and the levels of
    # the advanced noise reduction (the general one is on)
    assert set(capabilities) - set(values) == {
        "flip_direction",
        "noise_reduction_spatial_level",
        "noise_reduction_temporal_level",
    }
    assert values["noise_reduction_level"].value == "40"
    assert values["white_balance"].value == "auto1"


def test_the_list_of_the_channels_pictures() -> None:
    """The list of every channel's picture is not what the library reads (it reads one channel's).

    Its channel read alone gives the settings, but the white balance: this firmware spells it
    ``WhiteBlance`` in the list.
    """
    listing = document(PROJECT, f"image_channels_list_fixed_basic-{CAMERA}.xml")
    assert image.parse_values(listing) == {}
    channel = listing.first("ImageChannel")
    assert channel is not None
    values = image.parse_values(channel)
    assert values["day_night"].value == "night"
    assert values["shutter"].value == "1/120"
    assert "white_balance" not in values


def _frames(chunk: int) -> list[FeedFrame]:
    """Return the events of pyHik's alert stream, fed to the splitter ``chunk`` bytes at a time."""
    data = fixture(PROJECT, ALERT_STREAM)
    splitter = MultipartSplitter(BOUNDARY)
    frames = []
    for start in range(0, len(data), chunk):
        for part in splitter.push(data[start : start + chunk]):
            frame = frame_from_part(part)
            if isinstance(frame, FeedFrame):
                frames.append(frame)
    return frames


@pytest.mark.parametrize("chunk", [1, 7, 4096, 1 << 20])
def test_the_alert_stream_of_a_vdm10(chunk: int) -> None:
    """Every event of the stream, however it arrives.

    Its access events come in a form nested in the stream, with a ``Content-Length`` four bytes
    too long: the part takes the start of the next boundary with it, and the stream is read on
    from the boundary.
    """
    frames = _frames(chunk)
    assert len(frames) == fixture(PROJECT, ALERT_STREAM).count(b'"eventType"')
    assert frames[0].raw_type == "videoloss"
    assert frames[0].state == "inactive"
    assert frames[0].channel_id == "1"
    assert frames[0].device_time == datetime(2026, 11, 12, 17, 24, 3, tzinfo=PLUS_ONE)
    # An access controller's event of major 1, minor 3 is a motion detection
    assert (frames[1].raw_type, frames[1].state) == ("VMD", "active")
    assert {frame.raw_type for frame in frames} == {"videoloss", "VMD", "AccessControllerEvent"}
    # The pictures announced by the door's events come empty: no picture is attached
    assert all(frame.picture is None and frame.pictures_expected == 0 for frame in frames)


async def test_the_alert_stream_posted_to_a_notification_host(serve: Serve) -> None:
    """The same stream posted to a notification host: each of its events taken."""
    fake = FakeIsapiDevice("camera_g2")
    server = await serve(fake)
    async with HikvisionClient() as client:
        device = await client.connect("127.0.0.1", fake.username, fake.password, port=server.port)
        assert device.events is not None
        monitor = EventMonitor(device.events, (EventSource("videoloss"), EventSource("vmd")))
        data = fixture(PROJECT, ALERT_STREAM)
        assert monitor.push(data, f"multipart/mixed; boundary={BOUNDARY}") == data.count(b'"eventType"')
        assert monitor.state(EventSource("vmd")).active
