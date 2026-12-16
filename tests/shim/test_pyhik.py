"""The stand-in for pyHik: what tests/parity/test_shim.py compares, and what goes wrong."""

from __future__ import annotations

import asyncio
import io
import threading
import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

import pytest
from aiohttp import web
from defusedxml import ElementTree

from aiohikvision import HikvisionError
from aiohikvision.isapi.wire.faults import Unreachable
from aiohikvision.shim.pyhik import hikvision as module
from aiohikvision.shim.pyhik.constants import CAM_DEVICE, NVR_DEVICE
from aiohikvision.shim.pyhik.hikvision import HikCamera, RecordingDay, VideoChannel, get_video_channels
from tests.fakes import FakeIsapiDevice
from tests.fakes.isapi import event_xml, xml_part
from tests.shim.conftest import call, until

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from aiohttp.test_utils import TestServer

    type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]

TRIGGERS = "/ISAPI/Event/triggers"
MOTION = "/ISAPI/System/Video/inputs/channels/1/motionDetection"
INFO = "/ISAPI/System/deviceInfo"
ERROR = (500, "<ResponseStatus><statusCode>3</statusCode></ResponseStatus>")
NAMES = {"deviceName": "Yard", "serialNumber": "DS-TEST0123", "macAddress": "00:00:5e:00:53:ab"}


async def camera(serve: Serve, fake: FakeIsapiDevice) -> HikCamera:
    """Make the camera, as Home Assistant does."""
    server = await serve(fake)
    return await call(HikCamera, "127.0.0.1", server.port, fake.username, fake.password)


def called(**said: str) -> FakeIsapiDevice:
    """Return a camera that says this of itself."""
    elements = "".join(f"<{name}>{value}</{name}>" for name, value in (NAMES | said).items() if value)
    return FakeIsapiDevice("camera_g2", overrides={INFO: (200, f"<DeviceInfo>{elements}</DeviceInfo>")})


def posted(kind: str = "VMD", state: str = "active") -> Callable[[], bytes]:
    """Return an event of the alert stream, of when it is sent."""
    return lambda: xml_part(event_xml(kind, state, when=datetime.now(UTC).isoformat()))


async def test_a_recorder(serve: Serve) -> None:
    """Its channels, its addresses, and a picture of each channel."""
    cam = await camera(serve, FakeIsapiDevice("nvr"))
    assert cam.get_type == NVR_DEVICE
    assert cam.get_name
    assert cam.get_id == cam.cam_id
    assert len(cam.get_channels()) > 1
    assert cam.get_stream_url(2, stream_type=2) == (
        "rtsp://operator:s3cret-pass@127.0.0.1:554/Streaming/Channels/202"
    )
    assert cam.get_stream_url(protocol="http") is None
    assert (await call(cam.get_snapshot)) is not None
    assert await call(cam.get_snapshot, 99) is None  # no such channel


async def test_a_camera_and_its_motion_detection(serve: Serve) -> None:
    """Read as it is made, switched, and left alone by a camera that refuses."""
    fake = FakeIsapiDevice("camera_g2")
    cam = await camera(serve, fake)
    assert cam.get_type == CAM_DEVICE
    assert cam.get_stream_url() == "rtsp://operator:s3cret-pass@127.0.0.1:554/Streaming/Channels/1"
    before = cam.current_motion_detection_state
    await call(cam.disable_motion_detection if before else cam.enable_motion_detection)
    assert cam.current_motion_detection_state is (not before)
    assert await call(cam.get_motion_detection) is (not before)
    fake.overrides[MOTION] = ERROR
    await call(cam.enable_motion_detection)
    assert cam.current_motion_detection_state is (not before)
    assert await call(cam.get_motion_detection) is None
    fake.password = "changed"  # noqa: S105  # of the fake
    assert await call(cam.get_snapshot) is None


async def test_a_device_without_motion_detection(serve: Serve) -> None:
    """None, for a device that does not say."""
    cam = await camera(serve, FakeIsapiDevice("camera_g2", overrides={MOTION: (404, "")}))
    assert cam.current_motion_detection_state is None


@pytest.mark.parametrize(
    ("said", "serial", "mac"),
    [
        ({"deviceID": "48"}, "DS-TEST0123", "00:00:5e:00:53:ab"),
        ({"macAddress": "00-00-5E-00-53-AB"}, "DS-TEST0123", "00:00:5e:00:53:ab"),
        ({"serialNumber": "N/A"}, "", "00:00:5e:00:53:ab"),
        ({"macAddress": "00:00:00:00:00:00"}, "DS-TEST0123", ""),
        ({"macAddress": "not one"}, "DS-TEST0123", "not one"),
    ],
)
async def test_an_id_made_from_the_serial_and_the_mac(
    serve: Serve, said: dict[str, str], serial: str, mac: str
) -> None:
    """The same at every connection; a placeholder counts for nothing."""
    fake = called(**said)
    cam, again = await camera(serve, fake), await camera(serve, fake)
    assert isinstance(cam.get_id, uuid.UUID)
    assert cam.get_id == again.get_id
    assert (cam.serial_number, cam.mac_address) == (serial, mac)


async def test_an_id_made_of_nothing(serve: Serve) -> None:
    """A device with neither gets another each time; a long ``deviceID`` is the id."""
    fake = called(serialNumber="0000", macAddress="00:00:00:00:00:00", deviceType="NVR")
    cam, again = await camera(serve, fake), await camera(serve, fake)
    assert cam.get_id != again.get_id
    assert (await camera(serve, called(deviceID="0123456789a"))).get_id == "0123456789a"


def test_no_host() -> None:
    """Nothing is read, nothing is raised."""
    cam = HikCamera()
    assert cam.current_event_states == {}
    assert cam.get_channels() == [1]
    assert cam.get_snapshot() is None
    assert cam.get_motion_detection() is None
    cam.enable_motion_detection()
    assert cam.current_motion_detection_state is None
    assert cam.get_event_triggers() is None
    assert not cam.stream_auth_failed
    cam.start_stream()
    cam.disconnect()
    assert cam.get_video_encryption() is None
    assert cam.get_event_triggers_from_capabilities() is None
    assert cam.get_device_info() is None
    now = datetime.now(UTC)
    assert cam.search_recordings(101, now, now) == []
    with pytest.raises(Unreachable):
        cam.download_recording("rtsp://192.0.2.10/1", io.BytesIO())


async def test_a_refused_account_and_a_device_out_of_reach(serve: Serve) -> None:
    """No id, and ``auth_failed`` tells one from the other."""
    server = await serve(FakeIsapiDevice("camera_g2"))
    refused = await call(HikCamera, "127.0.0.1", server.port, "operator", "another")
    assert (refused.get_id, refused.get_name, refused.current_event_states) == (None, None, None)
    assert refused.auth_failed
    assert refused.fetch_attributes("Motion", 1) is None
    port = server.port
    await server.close()
    away = await call(HikCamera, "127.0.0.1", port, "operator", "another")
    assert away.get_id is None
    assert not away.auth_failed
    away.inject_events({"Motion": [1]})  # nothing to follow
    assert away.current_event_states is None
    assert await call(get_video_channels, "127.0.0.1", port, "operator", "another") == []


async def test_the_events_a_device_notifies(serve: Serve) -> None:
    """By the methods asked for, named as the device writes them; more may be followed."""
    trigger = (
        "<EventTrigger><id>{0}</id><eventType>{0}</eventType><videoInputChannelID>1</videoInputChannelID>"
        "<EventTriggerNotificationList><EventTriggerNotification><notificationMethod>{1}</notificationMethod>"
        "</EventTriggerNotification></EventTriggerNotificationList></EventTrigger>"
    )
    listed = (
        ("VMD", "center"),
        ("videoloss", "center"),
        ("someOther", "center"),
        ("PIR", "record"),
        ("io", "none"),
    )
    document = "".join(trigger.format(*each) for each in listed)
    fake = FakeIsapiDevice(
        "camera_g2",
        overrides={
            TRIGGERS: (
                200,
                f"<EventNotification><EventTriggerList>{document}</EventTriggerList></EventNotification>",
            )
        },
    )
    cam = await camera(serve, fake)
    states = cam.current_event_states
    assert states is not None
    assert set(states) == {"Motion", "PIR Alarm"}
    assert await call(cam.get_event_triggers) == {"VMD": [1], "videoloss": [1], "someOther": [1]}
    assert await call(cam.get_event_triggers, {"RECORD"}) == {"PIR": [1]}
    module.inject_events_into_camera(cam, {"Motion": [1, 2]})
    assert [entry[1] for entry in states["Motion"]] == [1, 2]
    assert cam.fetch_attributes("Motion", 2) == states["Motion"][1]
    assert cam.fetch_attributes("Motion", 3) is None


async def test_a_device_that_fails_to_list_its_events(serve: Serve) -> None:
    """What it says it can notify stands for them; a device without that has none."""
    can = "<EventTriggerCapType><VMDTriggerCap/><tamperDetectionTriggerCap/></EventTriggerCapType>"
    fake = FakeIsapiDevice("camera_g2", overrides={TRIGGERS: ERROR, "/ISAPI/Event/triggersCap": (200, can)})
    cam = await camera(serve, fake)
    assert cam.get_type == CAM_DEVICE
    assert set(cam.current_event_states or {}) == {"Motion", "Tamper Detection"}
    fake.overrides["/ISAPI/Event/triggersCap"] = (404, "")
    none = await camera(serve, fake)
    assert none.current_event_states == {}
    assert await call(none.get_event_triggers) is None


async def test_the_alert_stream(serve: Serve, caplog: pytest.LogCaptureFixture) -> None:
    """Each callback hears of its event, in a thread that may ask the device; one that fails stops none."""
    fake = FakeIsapiDevice(
        "camera_g2",
        stream_parts=[posted(), posted(state="inactive")],
        stream_gap=0.3,
        stream_hold=0.5,
    )
    cam = await camera(serve, fake)
    heard: list[tuple[str, bool, object]] = []
    others: list[str] = []
    threads = set()

    def say(sensor: str) -> None:
        threads.add(threading.current_thread().name)
        attributes: list[Any] = cam.fetch_attributes("Motion", 1) or []
        heard.append((sensor, attributes[0], cam.get_motion_detection()))

    def fail(_sensor: str) -> None:
        msg = "a bug of the application"
        raise RuntimeError(msg)

    motion, other = f"{cam.get_id}.Motion.1", f"{cam.get_id}.Motion.9"
    cam.add_update_callback(fail, motion)
    cam.add_update_callback(say, motion)
    cam.add_update_callback(others.append, other)
    cam.remove_update_callback(others.append, "never added")
    await call(cam.start_stream)
    await until(lambda: len(heard) >= 3)
    assert [active for _, active, _ in heard[:3]] == [False, True, False]  # it opens, motion on, motion off
    assert {sensor for sensor, _, _ in heard} == {motion}
    assert all(detection is not None for _, _, detection in heard)
    assert threads == {"aiohikvision-shim-events"}
    assert set(others) == {other}  # only told of the stream itself
    attributes = cam.fetch_attributes("Motion", 1)
    assert attributes is not None
    assert attributes[2] == 1
    assert abs((datetime.now() - attributes[3]).total_seconds()) < 30  # noqa: DTZ005  # as pyHik's
    cam.remove_update_callback(fail, motion)
    await call(cam.disconnect)
    assert not cam.stream_connected
    assert "a bug of the application" in caplog.text
    await call(cam.disconnect)  # nothing more to stop


async def test_the_attributes_a_callback_keeps(serve: Serve) -> None:
    """They stay as they were: one read late, once the event is over, still says it turned on."""
    fake = FakeIsapiDevice(
        "camera_g2", stream_parts=[posted(), posted(state="inactive")], stream_gap=0.3, stream_hold=30
    )
    cam = await camera(serve, fake)
    kept: list[list[Any] | None] = []
    cam.add_update_callback(
        lambda _: kept.append(cam.fetch_attributes("Motion", 1)), f"{cam.get_id}.Motion.1"
    )
    await call(cam.start_stream)
    await until(lambda: len(kept) >= 3)
    assert [attributes and attributes[0] for attributes in kept] == [False, True, False]  # it opens, on, off
    await call(cam.disconnect)


async def test_a_stream_said_open_twice(serve: Serve) -> None:
    """Two changes found before the first is told: the callbacks hear of it once."""
    cam = await camera(serve, FakeIsapiDevice("camera_g2"))
    heard: list[str] = []
    cam.add_update_callback(heard.append, "any")
    cam._set_stream_connected(connected=True)
    cam._set_stream_connected(connected=True)
    assert cam.stream_connected
    assert heard == ["any"]


async def test_a_callback_that_disconnects(serve: Serve) -> None:
    """It does not wait for the thread it runs in."""
    cam = await camera(serve, FakeIsapiDevice("camera_g2", stream_parts=[posted()], stream_hold=30))
    done = threading.Event()

    def leave(_sensor: str) -> None:
        cam.disconnect()
        done.set()

    cam.add_update_callback(leave, "any")
    await call(cam.start_stream)
    await until(done.is_set)


async def test_an_account_refused_later(serve: Serve, monkeypatch: pytest.MonkeyPatch) -> None:
    """The stream is asked for again after a while, and comes back once the device takes the account."""
    monkeypatch.setattr(module, "STREAM_AUTH_RETRY_INTERVAL", 0.5)
    fake = FakeIsapiDevice("camera_g2", stream_parts=[posted()], stream_hold=0.5)
    cam = await camera(serve, fake)
    assert cam._hik is not None
    cam._hik.device.link.refuse_credentials("a wrong password")
    await call(cam.start_stream)
    await until(lambda: cam.stream_auth_failed)
    await until(lambda: cam.stream_connected)
    assert not cam.stream_auth_failed
    await call(cam.disconnect)


async def test_a_device_without_an_alert_stream(serve: Serve, monkeypatch: pytest.MonkeyPatch) -> None:
    """There is nothing to follow."""
    cam = await camera(serve, FakeIsapiDevice("camera_g2"))
    assert cam._hik is not None
    assert cam._hik.events is not None
    monkeypatch.setattr(cam._hik.events.events, "feed", lambda *_: None)
    await call(cam.start_stream)
    await asyncio.sleep(0.05)
    assert not cam.stream_connected
    await call(cam.disconnect)


async def test_the_channels(serve: Serve) -> None:
    """The device's own inputs, else a recorder's cameras, else the channels that stream."""
    inputs, proxied, streams = (
        "/ISAPI/System/Video/inputs/channels",
        "/ISAPI/ContentMgmt/InputProxy/channels",
        "/ISAPI/Streaming/channels",
    )
    listed = (
        "<L><VideoInputChannel><id>1</id><name>Yard</name></VideoInputChannel>"
        "<VideoInputChannel><id>2</id><enabled>false</enabled></VideoInputChannel>"
        "<VideoInputChannel><id>x</id></VideoInputChannel></L>"
    )
    fake = FakeIsapiDevice("nvr", overrides={inputs: (200, listed)})
    server = await serve(fake)
    asked = ("127.0.0.1", server.port, fake.username, fake.password)
    assert await call(get_video_channels, *asked) == [
        VideoChannel(1, "Yard"),
        VideoChannel(2, "Channel 2", enabled=False),
    ]
    fake.overrides[inputs] = (404, "")
    proxy = "<L><InputProxyChannel><id>4</id><name>Gate</name><online>false</online></InputProxyChannel></L>"
    fake.overrides[proxied] = (200, proxy)
    assert await call(get_video_channels, *asked) == [VideoChannel(4, "Gate", enabled=False)]
    fake.overrides[proxied] = (200, "<L/>")
    streaming = await call(get_video_channels, *asked)
    assert streaming
    assert fake.overrides.get(streams) is None


SEARCH = "/ISAPI/ContentMgmt/search"
DOWNLOAD = "/ISAPI/ContentMgmt/download"
FOUND = """<CMSearchResult><matchList>
<searchMatchItem><sourceID>a</sourceID><trackID>201</trackID>
<timeSpan><startTime>2026-12-14T08:00:00Z</startTime><endTime>2026-12-14T08:10:00Z</endTime></timeSpan>
<mediaSegmentDescriptor><contentType>video</contentType><playbackURI>rtsp://192.0.2.10/1</playbackURI>
</mediaSegmentDescriptor></searchMatchItem>
<searchMatchItem><timeSpan><startTime>2026-12-14T09:00:00Z</startTime><endTime>2026-12-14T09:10:00Z</endTime>
</timeSpan></searchMatchItem>
<searchMatchItem><timeSpan><startTime>soon</startTime></timeSpan></searchMatchItem>
</matchList></CMSearchResult>"""


async def test_the_recordings(serve: Serve) -> None:
    """Those of a span and their days, the last first; none when the device cannot tell."""
    asked = []

    def search(_method: str, body: str) -> web.Response:
        asked.append(body)
        return web.Response(text=FOUND, content_type="application/xml")

    fake = FakeIsapiDevice("nvr", responders={SEARCH: search})
    cam = await camera(serve, fake)
    start, end = datetime(2026, 12, 14, tzinfo=UTC), datetime(2026, 12, 15, 12, tzinfo=UTC)
    last, first = await call(cam.search_recordings, 201, start, end, 7)
    assert (first.track_id, first.source_id, first.playback_uri) == (201, "a", "rtsp://192.0.2.10/1")
    assert (last.track_id, last.content_type, last.start_time.hour) == (101, "video", 9)
    assert "<maxResults>7</maxResults>" in asked[0]
    assert "<startTime>2026-12-14T00:00:00Z</startTime>" in asked[0]
    days = await call(cam.get_recording_days, 201, start, end)
    assert days == [RecordingDay(start, has_recordings=True)]
    assert len(asked) == 3  # a search, then one per day of the span
    for status in (404, 200):
        fake.responders[SEARCH] = lambda *_, status=status: web.Response(status=status, text="words")
        assert await call(cam.search_recordings, 201, start, end) == []


class _Slow:
    """A file written by a coroutine."""

    def __init__(self) -> None:
        self.held = b""

    async def write(self, data: bytes) -> None:
        await asyncio.sleep(0)
        self.held += data


async def test_a_download(serve: Serve) -> None:
    """To a file, a piece at a time, or whole from a coroutine; an error when there is none."""
    content = b"IMKH" * 5000
    fake = FakeIsapiDevice("nvr", responders={DOWNLOAD: lambda *_: web.Response(body=content)})
    cam = await camera(serve, fake)
    pieces = await call(lambda: list(cam.download_recording("rtsp://192.0.2.10/1", chunk_size=1000)))
    assert (b"".join(pieces), max(map(len, pieces)) <= 1000) == (content, True)
    file = io.BytesIO()
    assert await call(lambda: cam.download_recording("rtsp://192.0.2.10/1", file)) == len(content)
    assert file.getvalue() == content
    assert await cam.async_download_recording("rtsp://192.0.2.10/1") == content
    file, slow = io.BytesIO(), _Slow()
    assert await cam.async_download_recording("rtsp://192.0.2.10/1", file) == len(content)
    assert await cam.async_download_recording("rtsp://192.0.2.10/1", slow) == len(content)
    assert file.getvalue() == slow.held == content
    fake.responders[DOWNLOAD] = lambda *_: web.Response(status=404)
    with pytest.raises(HikvisionError):
        await cam.async_download_recording("rtsp://192.0.2.10/1")


async def test_the_encryption_of_the_video(serve: Serve) -> None:
    """Whether it is on; None for a device that does not say, or fails to."""
    path = "/ISAPI/Security/videoEncryption"
    fake = FakeIsapiDevice("nvr", overrides={path: (200, "<V><enabled>true</enabled></V>")})
    cam = await camera(serve, fake)
    assert await call(cam.get_video_encryption) is True
    fake.password = "changed"  # noqa: S105  # of the fake
    assert await call(cam.get_video_encryption) is None


async def test_the_events_a_device_can_notify(serve: Serve) -> None:
    """Named as its triggers are, on channel 1; None when it names none, or fails to."""
    path = "/ISAPI/Event/triggersCap"
    names = "<motiondetectionTriggerCap/><fielddetectionTriggerCap/><newTriggerCap/><isSupport/>"
    fake = called()
    fake.overrides |= {path: (200, f"<T>{names}</T>"), TRIGGERS: (404, "")}
    cam = await camera(serve, fake)
    assert cam.get_type is None
    assert await call(cam.get_event_triggers_from_capabilities) == {"VMD": [1], "fielddetection": [1]}
    assert cam.get_type == CAM_DEVICE
    fake.overrides[path] = (200, "<T/>")
    assert await call(cam.get_event_triggers_from_capabilities) is None
    fake.password = "changed"  # noqa: S105  # of the fake
    assert await call(cam.get_event_triggers_from_capabilities) is None


async def test_a_device_read_again(serve: Serve) -> None:
    """One that refused the account is there once it takes it; one read keeps its events."""
    fake = called()
    server = await serve(fake)
    cam = await call(HikCamera, "127.0.0.1", server.port, fake.username, "another")
    assert (cam.get_id, cam.auth_failed) == (None, True)
    assert await call(cam.get_device_info) is None
    fake.password = "another"  # noqa: S105  # of the fake
    await call(cam.initialize)
    assert (cam.get_name, cam.auth_failed) == ("Yard", False)
    assert await call(cam.get_device_info) == NAMES


def test_attributes_set_by_hand() -> None:
    """Who follows an event is called; one not followed is left alone."""
    cam = HikCamera()
    cam.inject_events({"Motion": [1, 2]})
    heard: list[str] = []
    cam.add_update_callback(heard.append, f"{cam.cam_id}.Motion.1")
    attributes = [True, 1, 3, datetime(2026, 12, 16, tzinfo=UTC), "human"]
    cam.update_attributes("Motion", 1, attributes)
    cam.update_attributes("PIR Alarm", 1, attributes)
    cam.publish_changes("Motion", 1)
    cam.publish_changes("Motion", 2)
    assert cam.fetch_attributes("Motion", 1) == attributes
    assert cam.current_event_states is not None
    assert "PIR Alarm" not in cam.current_event_states
    assert heard == [f"{cam.cam_id}.Motion.1"]


def test_an_element_in_any_namespace() -> None:
    """Its text, None without any."""
    cam = HikCamera()
    tree = ElementTree.fromstring('<a xmlns="http://www.isapi.org/ver20/XMLSchema"><b> 1 </b><c/></a>')
    assert [cam.element_text(tree, name) for name in ("b", "c", "d")] == ["1", None, None]
