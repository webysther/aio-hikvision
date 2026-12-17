"""hikvision_next's device dumps and ISAPI answers, read by this library from a clone of it.

hikvision_next publishes its fixtures without a license: they are never copied into this
repository, and nothing of them is written here. These tests read them from its clone at the
commit of ``tests/clones.py`` (``scripts/clone_projects.py`` puts it in ``PARITY_SOURCES``): they
are skipped without the clone, and fail with one at another commit. Every expected value comes
from the fixture itself, read as plain data, against what the library makes
of the same answer. The library's code they reach is covered by the other tests.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any, Final

import pytest
from aiohttp import web

import aiohikvision
from aiohikvision.isapi.wire.feed import frame_from_xml
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.models.detections import Detection
from aiohikvision.models.events import EventSource
from aiohikvision.parsers.capabilities import parse_capabilities
from aiohikvision.parsers.identity import parse_identity
from aiohikvision.parsers.io import parse_state
from aiohikvision.parsers.streaming import parse_rtsp_port, parse_streams
from aiohikvision.parsers.system import parse_alarm_servers, parse_disks, parse_holidays, parse_proxy_channels
from aiohikvision.patterns.hikvision import Kind, Supports
from aiohikvision.services.events import NOTIFYING, source_of
from tests.fakes import FakeIsapiDevice
from tests.fakes.served import writes, xml_differences
from tests.upstream._hikvision_next import DUMPS, SOURCES, Dump, listed, require_clone, require_commit, text

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Iterable
    from pathlib import Path

    from aiohttp.test_utils import TestServer

    from aiohikvision.models.system import AlarmServer, Disk, ProxyChannel

type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]
type IpCamera = tuple[int, str | None, str | None, str | None, str | None, str | None]
"""A camera a recorder relays: its channel, the recorder's name for it, and the model, serial,
firmware and address the camera reports."""
type StoredOn = tuple[int, bool, str | None, str | None, int | None, int | None]
"""A disk: its id, whether it is a share, its name (a share's folder), status, capacity and free space."""
type PostedTo = tuple[int, str | None, int | None, str, str]
"""An alarm server: its id, address, port, path and protocol."""
type InShort = tuple[int | None, int | None, bool | None]
"""What a device can do in short: its alarm inputs and relay outputs, and whether it keeps holidays."""

require_clone()


@pytest.fixture(autouse=True)
def at_its_commit() -> None:
    """Fail each test, not the collection, with a clone of hikvision_next at another commit."""
    require_commit()


ALERTS: Final = sorted((SOURCES / "ISAPI" / "EventNotificationAlert").glob("*.xml"))
JPEG: Final = b"\xff\xd8\xff\xe0picture\xff\xd9"
"""A picture, as far as the library looks: its start."""
KINDS: Final = {"IPCamera": Kind.CAMERA, "IPDome": Kind.CAMERA, "NVR": Kind.RECORDER, "DVR": Kind.RECORDER}
RTSP_PORT: Final = 554
"""The RTSP port of a device that lists none: the protocol's own (RFC 2326)."""
STREAM_CHANNELS: Final = 100
"""A stream's id is its channel's number times this, plus the stream's own: 102 is channel 1's second."""
TRIGGER_ALONE: Final = "Event/triggers/"
"""Where a trigger the list leaves out is asked for alone, by its id: ``fielddetection-2``."""
_OWN: Final = r"System/Video/inputs/channels/(\d+)"
_RELAYED: Final = r"ContentMgmt/InputProxy/channels/(\d+)/video"
DETECTION_DOCUMENTS: Final = (
    (rf"{_OWN}/motionDetection", Detection.MOTION),
    (rf"{_OWN}/tamperDetection", Detection.TAMPER),
    (rf"{_OWN}/videoLoss", Detection.VIDEO_LOSS),
    (rf"{_RELAYED}/motionDetection", Detection.MOTION),
    (rf"{_RELAYED}/tamperDetection", Detection.TAMPER),
    (rf"{_RELAYED}/videoLoss", Detection.VIDEO_LOSS),
    (r"Smart/LineDetection/(\d+)", Detection.LINE_CROSSING),
    (r"Smart/FieldDetection/(\d+)", Detection.INTRUSION),
    (r"Smart/regionEntrance/(\d+)", Detection.REGION_ENTRANCE),
    (r"Smart/regionExiting/(\d+)", Detection.REGION_EXITING),
    (r"Smart/SceneChangeDetection/(\d+)", Detection.SCENE_CHANGE),
    (r"Smart/FaceDetect/(\d+)", Detection.FACE),
    (r"WLAlarm/PIR", Detection.PIR),
    (r"Thermal/channels/(\d+)/thermometry/basicParam", Detection.THERMOMETRY),
)
"""The ISAPI documents of the detections, matched in any case, each with the channel in its path
(none: the device's own, PIR). A channel's own documents come before those a recorder relays from
the camera on it, the order the device is asked in."""
DEVICE_WIDE_CHANNEL: Final = 1
"""The channel a detection of the whole device (PIR) is asked on: any would do."""


@pytest.fixture(params=DUMPS, ids=[dump.stem for dump in DUMPS])
def dump(request: pytest.FixtureRequest) -> Dump:
    """Each device dump of hikvision_next."""
    path: Path = request.param
    return Dump(path)


def rtsp_port(dump: Dump) -> int:
    """Return the port of the first RTSP protocol the device lists on, the protocol's own without one."""
    accesses = dump.data("Security/adminAccesses")
    assert accesses is not None
    ports = [
        int(entry["portNo"])
        for entry in listed(accesses.get("AdminAccessProtocol"))
        if entry.get("protocol", "").upper() == "RTSP" and entry.get("enabled", "true") != "false"
    ]
    return ports[0] if ports else RTSP_PORT


def detection_documents(dump: Dump) -> dict[tuple[Detection, int | None], str]:
    """Return, for each detection and channel the dump has a document of, the path of the first.

    A document counts when its root has an ``enabled``: the dump's answer, read as plain data.
    """
    documents: dict[tuple[Detection, int | None], str] = {}
    for pattern, detection in DETECTION_DOCUMENTS:
        for path in dump.answers:
            match = re.fullmatch(pattern, path, re.IGNORECASE)
            if match and text((dump.data(path) or {}).get("enabled")) is not None:
                channel = int(match[1]) if match.groups() else None
                documents.setdefault((detection, channel), path)
    return documents


def detection_on(dump: Dump, path: str) -> bool:
    """Return whether the detection of a document the dump answers is on."""
    enabled = text((dump.data(path) or {}).get("enabled"))
    assert enabled is not None, path
    return enabled.lower() == "true"


def enabled_streams(dump: Dump) -> dict[str, dict[str, Any]]:
    """Return each stream the dump holds one by one and switched on, by its id."""
    streams = {
        path.rpartition("/")[2]: dump.data(path)
        for path in dump.answers
        if path.startswith("Streaming/channels/")
    }
    return {
        number: stream for number, stream in streams.items() if stream and stream.get("enabled") == "true"
    }


def streaming_channels(dump: Dump) -> list[int]:
    """Return the channels of the streams the dump holds switched on, in order."""
    return sorted({int(number) // STREAM_CHANNELS for number in enabled_streams(dump)})


def event_type(trigger: dict[str, Any]) -> str:
    """Return the type of the event of a trigger, in lower case.

    The DS-2TD1228-2 (V5.5.338) writes it twice, the second like the trigger's id: the first counts.
    """
    return str(listed(trigger["eventType"])[0]).lower()


def notifies(trigger: dict[str, Any]) -> bool:
    """Return whether a trigger brings its events to the alert stream: by a method of NOTIFYING."""
    methods = {
        written.lower()
        for notification in listed(
            (trigger.get("EventTriggerNotificationList") or {}).get("EventTriggerNotification")
        )
        # A notification may name several methods (the DS-2TD1228-2, V5.5.338)
        for written in listed(notification.get("notificationMethod"))
    }
    return bool(methods & NOTIFYING)


def trigger_channel(trigger: dict[str, Any]) -> int:
    """Return the channel of an event trigger, as the device numbers it.

    An input's is its port; another's, the video channel it names, else the number its id ends
    with (``VMD-2``), else 1: the device's own events (a full disk) have none.
    """
    port = trigger.get("dynInputIOPortID") or trigger.get("inputIOPortID")
    video = trigger.get("dynVideoInputChannelID") or trigger.get("videoInputChannelID")
    named = port if event_type(trigger) == "io" else video
    if named is not None:
        return int(named)
    ending = re.search(r"\d+$", (listed(trigger.get("id")) or [""])[0])
    return int(ending[0]) if ending else 1


def advertised_events(dump: Dump) -> dict[int, set[str]]:
    """Return the kinds of the events each video channel advertises in its event capabilities."""
    capabilities = dump.data("Event/channels/capabilities") or {}
    return {
        int(channel["channelID"]): {
            EventSource(name.lower()).kind for name in channel["eventType"]["@opt"].split(",")
        }
        for channel in listed(capabilities.get("ChannelEventCap"))
    }


def served_alone(dump: Dump, *, by_channel: bool) -> set[tuple[str, int]]:
    """Return the events, by kind and channel, that the triggers out of the list notify.

    Such a trigger is asked for alone: served, it notifies by a method of NOTIFYING, or not. A
    camera of several channels (``by_channel``) may refuse the trigger of an event a channel
    advertises, and still notify it. Not an input's trigger, whose number is its port's, not a
    channel's (``IO-2``).
    """
    advertised = advertised_events(dump) if by_channel else {}
    events = set()
    for path in dump.answers:
        if not path.startswith(TRIGGER_ALONE):
            continue
        trigger = dump.data(path)
        if trigger is not None:
            if notifies(trigger):
                events.add((EventSource(event_type(trigger)).kind, trigger_channel(trigger)))
        elif by_channel:
            name, _, number = path.removeprefix(TRIGGER_ALONE).rpartition("-")
            kind = EventSource(name.lower()).kind
            if kind != "io" and kind in advertised.get(int(number), set()):
                events.add((kind, int(number)))
    return events


def relayed_cameras(dump: Dump) -> list[IpCamera] | None:
    """Return the cameras a recorder relays, as its dump lists them; None when it lists none."""
    channels = dump.data("ContentMgmt/InputProxy/channels")
    if channels is None:
        return None
    return [
        (
            int(channel["id"]),
            channel.get("name"),
            source.get("model"),
            source.get("serialNumber"),
            source.get("firmwareVersion"),
            source.get("ipAddress"),
        )
        for channel in listed(channels.get("InputProxyChannel"))
        for source in [channel.get("sourceInputPortDescriptor") or {}]
    ]


def as_relayed(proxies: Iterable[ProxyChannel]) -> list[IpCamera]:
    """Return the library's proxy channels as :func:`relayed_cameras` writes the cameras."""
    return [
        (proxy.id, proxy.name, proxy.model, proxy.serial, proxy.firmware, proxy.address) for proxy in proxies
    ]


def stored_on(dump: Dump) -> list[StoredOn]:
    """Return the disks and network storage of the dump, in its order.

    A share is named by its folder, as hikvision_next names it.
    """
    storage = dump.data("ContentMgmt/Storage")
    assert storage is not None
    return [
        (
            int(disk["id"]),
            nas,
            disk.get("path") if nas else disk.get("hddName"),
            (disk.get("status") or "").lower() or None,
            int(disk["capacity"]),
            int(disk["freeSpace"]),
        )
        for section, entry, nas in (("hddList", "hdd", False), ("nasList", "nas", True))
        for disk in listed((storage.get(section) or {}).get(entry))
    ]


def as_stored_on(disks: Iterable[Disk]) -> list[StoredOn]:
    """Return the library's disks as :func:`stored_on` writes them."""
    return [
        (disk.id, disk.nas, disk.path if disk.nas else disk.name, disk.status, disk.capacity_mb, disk.free_mb)
        for disk in disks
    ]


def posted_to(dump: Dump) -> list[PostedTo]:
    """Return the notification hosts of the dump, in its order.

    The address is the host's IP address, else its name; the path "/" when it gives none, and the
    protocol HTTP when it says none, in lower case.
    """
    hosts = dump.data("Event/notification/httpHosts")
    assert hosts is not None
    return [
        (
            int(host["id"]),
            host.get("ipAddress") or host.get("hostName"),
            int(host["portNo"]),
            host.get("url") or "/",
            (host.get("protocolType") or "http").lower(),
        )
        for host in listed(hosts.get("HttpHostNotification"))
    ]


def as_posted_to(servers: Iterable[AlarmServer]) -> list[PostedTo]:
    """Return the library's alarm servers as :func:`posted_to` writes them."""
    return [(server.id, server.host, server.port, server.path, server.protocol) for server in servers]


def in_short(dump: Dump) -> InShort:
    """Return how many alarm inputs and relay outputs the dump's capabilities count, and the holidays.

    A count the capabilities do not give is None, unknown, where hikvision_next says 0.
    """
    capabilities = dump.data("System/capabilities")
    assert capabilities is not None
    system = capabilities.get("SysCap") or {}
    io = system.get("IOCap") or {}
    inputs, outputs = (
        None if (count := io.get(name)) is None else int(count)
        for name in ("IOInputPortNums", "IOOutputPortNums")
    )
    return inputs, outputs, system.get("isSupportHolidy") == "true"


def as_in_short(supports: Supports) -> InShort:
    """Return the library's :class:`Supports` as :func:`in_short` writes it."""
    return supports.inputs, supports.outputs, supports.holidays


def test_who_the_device_is(dump: Dump) -> None:
    """Its serial, model, MAC, firmware and type, as its deviceInfo writes them, and its id.

    The id, for unique IDs, is the serial in lower case, letters and digits only: hikvision_next
    knows the device by its serial too.
    """
    info = dump.data("System/deviceInfo")
    assert info is not None
    identity = parse_identity(dump.xml("System/deviceInfo"))
    assert identity.serial == info["serialNumber"]
    assert identity.model == info["model"]
    assert identity.name == (info.get("deviceName") or info["model"])
    assert identity.mac == info.get("macAddress")
    assert identity.device_type == info.get("deviceType")
    assert identity.firmware.raw == f"{info['firmwareVersion']} {info['firmwareReleasedDate']}"
    assert identity.firmware.parts, "the firmware's version is read as numbers"
    assert identity.stable_id == re.sub(r"[\W_]", "", info["serialNumber"]).lower()


def test_what_the_device_can_do_in_short(dump: Dump) -> None:
    """How many alarm inputs and relay outputs its capabilities count, and whether it keeps holidays.

    A count the capabilities do not give is None, unknown, where hikvision_next says 0; it reads
    the other counts and the flag alike.
    """
    assert as_in_short(Supports.of(parse_capabilities(dump.xml("System/capabilities")))) == in_short(dump)


def test_the_streams(dump: Dump) -> None:
    """Each enabled stream with its codec and size, in order of id."""
    listing = dump.data("Streaming/channels")
    if listing is None:
        pytest.skip("the dump has no list of streams")
    expected = sorted(
        (channel["id"], channel.get("Video", {}).get("videoResolutionWidth"))
        for channel in listed(listing.get("StreamingChannel"))
        if channel.get("enabled") != "false"
    )
    streams = parse_streams(dump.xml("Streaming/channels"))
    found = [(stream.id.isapi, str(stream.video.width) if stream.video else None) for stream in streams]
    assert found == sorted(expected, key=lambda item: int(item[0]))


def test_the_rtsp_port(dump: Dump) -> None:
    """The RTSP port of its protocols, 554 when it lists none."""
    assert parse_rtsp_port(dump.xml("Security/adminAccesses")) == rtsp_port(dump)


async def test_each_channels_streams(dump: Dump, serve: Serve, tmp_path: Path) -> None:
    """A camera for each channel, with each of its streams switched on: size, sound and RTSP address.

    The address is on the RTSP port the device lists, the account in it. hikvision_next finds the
    same channels and streams, asking for each stream by its id.
    """
    expected = {}
    for number, described in enabled_streams(dump).items():
        video = described["Video"]
        sound = (described.get("Audio") or {}).get("enabled") == "true"
        expected[number] = (int(video["videoResolutionWidth"]), int(video["videoResolutionHeight"]), sound)
    fake = FakeIsapiDevice(dump.profile(tmp_path))
    server = await serve(fake)
    where = f"rtsp://{fake.username}:{fake.password}@127.0.0.1:{rtsp_port(dump)}/Streaming/Channels"
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        channels = {
            camera.channel: sorted(stream.id.isapi for stream in camera.streams) for camera in hik.cameras
        }
        assert channels == {
            channel: sorted(number for number in expected if int(number) // STREAM_CHANNELS == channel)
            for channel in sorted({int(number) // STREAM_CHANNELS for number in expected})
        }
        found = {
            stream.id.isapi: (stream.video.width, stream.video.height, stream.audio is not None)
            for camera in hik.cameras
            for stream in camera.streams
            if stream.video is not None
        }
        assert found == expected
        for camera in hik.cameras:
            for stream in camera.streams:
                assert await camera.stream_url(stream.id) == f"{where}/{stream.id.isapi}"


def test_the_storage(dump: Dump) -> None:
    """Its disks and network storage, by id: name (a share's folder), status, capacity and free space.

    hikvision_next names a share by its folder too.
    """
    assert as_stored_on(parse_disks(dump.xml("ContentMgmt/Storage"))) == stored_on(dump)


def test_the_alarm_servers(dump: Dump) -> None:
    """The notification hosts it posts its events to: id, address, port, path and protocol.

    The address is the host's IP address, else its name; the path "/" when it gives none, and the
    protocol HTTP when it says none, in lower case. hikvision_next reads the first host alike.
    """
    assert as_posted_to(parse_alarm_servers(dump.xml("Event/notification/httpHosts"))) == posted_to(dump)


def test_the_holidays(dump: Dump) -> None:
    """A recorder's holidays, each one."""
    holidays = dump.data("System/Holidays")
    if holidays is None:
        pytest.skip("the device has no holidays")
    assert len(parse_holidays(dump.xml("System/Holidays"))) == len(listed(holidays.get("holiday")))


def test_the_cameras_of_a_recorder(dump: Dump) -> None:
    """A recorder's cameras, by channel, with its name for each, and who each camera says it is.

    The model, serial, firmware and address each camera reports. hikvision_next reads the same;
    where the recorder gives no serial, it makes one up, and the library gives None.
    """
    expected = relayed_cameras(dump)
    if expected is None:
        pytest.skip("the device relays no camera")
    assert as_relayed(parse_proxy_channels(dump.xml("ContentMgmt/InputProxy/channels"))) == expected


async def test_the_channels_of_a_recorder(dump: Dump, serve: Serve, tmp_path: Path) -> None:
    """A recorder has a channel for each that streams: its own video inputs, local, and its IP cameras.

    Each IP camera's channel is the recorder's proxy channel of the same number. Asked for its IP
    cameras, the recorder says who each one it relays is, streaming or not: a DVR relays none.
    hikvision_next lists the same channels, the local ones as analog cameras, and the same IP
    cameras.
    """
    info = dump.data("System/deviceInfo")
    assert info is not None
    if KINDS[info["deviceType"]] is not Kind.RECORDER:
        pytest.skip("the device is no recorder")
    inputs = dump.data("System/Video/inputs/channels") or {}
    local = {int(channel["id"]) for channel in listed(inputs.get("VideoInputChannel"))}
    relayed = relayed_cameras(dump) or []
    fake = FakeIsapiDevice(dump.profile(tmp_path))
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        channels = await hik.channels()
        proxies = await hik.device.system.proxy_channels()
    found = [
        (channel.camera.channel, None if channel.source is None else channel.source.id)
        for channel in channels
    ]
    assert found == [(number, None if number in local else number) for number in streaming_channels(dump)]
    assert {number for number, source in found if source is not None} <= {camera[0] for camera in relayed}
    assert as_relayed(proxies) == relayed


def test_the_state_of_a_port(dump: Dump) -> None:
    """The state of its first input and output, active or not."""
    paths = [path for path in ("System/IO/inputs/1/status", "System/IO/outputs/1/status") if dump.data(path)]
    if not paths:
        pytest.skip("the device has no alarm input or output")
    for path in paths:
        status = dump.data(path)
        assert status is not None
        assert parse_state(dump.xml(path)) is (status["ioState"].lower() == "active")


async def test_connecting(dump: Dump, serve: Serve, tmp_path: Path) -> None:
    """Connected to, the device says who it is, what it can do, its cameras, disks and alarm servers.

    Each as its parser reads it from the same answer, in the tests above.
    """
    fake = FakeIsapiDevice(dump.profile(tmp_path))
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        info = dump.data("System/deviceInfo")
        assert info is not None
        assert (hik.serial, hik.model) == (info["serialNumber"], info["model"])
        assert hik.kind is KINDS[info["deviceType"]]
        assert as_in_short(hik.supports) == in_short(dump)
        listing = dump.data("Streaming/channels")
        if listing is not None:
            channels = {
                int(channel["id"]) // STREAM_CHANNELS
                for channel in listed(listing.get("StreamingChannel"))
                if channel.get("enabled") != "false"
            }
            assert [camera.channel for camera in hik.cameras] == sorted(channels)
        assert as_stored_on(await hik.disks()) == stored_on(dump)
        assert hik.device.events is not None
        assert as_posted_to(await hik.device.events.alarm_servers()) == posted_to(dump)


async def test_the_events_it_notifies(dump: Dump, serve: Serve, tmp_path: Path) -> None:
    """The events it notifies, by type and channel: those of its list of triggers, and those out of it.

    A trigger of the list notifies by a method of NOTIFYING; one it leaves out is asked for alone
    (:func:`served_alone`). Beyond the list, the library lists only the types of these. Those
    hikvision_next finds notified to the center are among them.
    """
    info = dump.data("System/deviceInfo")
    triggers = dump.data("Event/triggers")
    assert info is not None
    assert triggers is not None
    # Some cameras wrap the list in an EventNotification (a DS-2CD2532F-IWS, the DS-2TD1228-2)
    triggers = triggers.get("EventTriggerList", triggers)
    notified = {
        (event_type(trigger), trigger_channel(trigger))
        for trigger in listed(triggers.get("EventTrigger"))
        if notifies(trigger)
    }
    by_channel = KINDS[info["deviceType"]] is Kind.CAMERA and len(streaming_channels(dump)) > 1
    alone = served_alone(dump, by_channel=by_channel)
    alone_types = {
        path.removeprefix(TRIGGER_ALONE).rpartition("-")[0].lower()
        for path in dump.answers
        if path.startswith(TRIGGER_ALONE)
    }
    fake = FakeIsapiDevice(dump.profile(tmp_path))
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.events is not None
        sources = hik.events.sources
    assert notified <= {(source.type, source.channel) for source in sources}
    assert alone <= {(source.kind, source.channel) for source in sources}
    assert {source.type for source in sources} - {name for name, _ in notified} <= alone_types


async def test_the_detections(dump: Dump, serve: Serve, tmp_path: Path) -> None:
    """Each detection of each channel, on or off as its document says, and switched in that document.

    Which detections, of which channels, come from the dump alone: every document of a detection
    it answers with an ``enabled`` (:func:`detection_documents`). The document is the channel's
    own, else the one a recorder relays from its camera. Switched, only its ``enabled`` changes,
    the rest written back as the device gave it: hikvision_next writes the same documents.
    """
    documents = detection_documents(dump)
    if not documents:
        pytest.skip("the device has no detection to switch")
    fake = FakeIsapiDevice(dump.profile(tmp_path))
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        detections = hik.device.detections
        for (detection, channel), path in documents.items():
            on = detection_on(dump, path)
            asked = DEVICE_WIDE_CHANNEL if channel is None else channel
            state = await detections.read(detection, asked)
            assert state is not None, path
            assert state.enabled is on, path
            await detections.switch(detection, asked, on=not on)
            ((written_path, written),) = writes(fake)
            assert written_path == f"/ISAPI/{path}"
            expected = dump.document(path, enabled=str(not on).lower())
            assert expected is not None
            assert xml_differences(expected, written) == [], path


@pytest.mark.parametrize("path", ALERTS, ids=[alert.stem for alert in ALERTS])
def test_an_event_notification(path: Path) -> None:
    """An event of the alert stream: its type, state, channel, targets and when it happened.

    A duration alert takes the type of the event it relates to (hikvision_next does the same).
    Each is the event the alert names, of a kind the library knows, on the channel the alert names
    (an input's port for an input's), else 1, as hikvision_next reads them.
    """
    node = parse(path.read_bytes())
    frame = frame_from_xml(node)
    assert frame is not None
    event = node.text("eventType")
    if event == "duration":
        event = node.text("DurationList/Duration/relationEvent")
        assert frame.extra["via"] == "duration"
    assert event is not None
    assert frame.raw_type == event
    assert frame.state == (node.text("eventState") or "active").lower()
    channel = node.text("channelID") or node.text("dynChannelID")
    assert frame.channel_id == channel
    port = node.text("inputIOPortID") or node.text("dynInputIOPortID")
    assert frame.port_id == port
    target = node.text("targetType") or node.text("DetectionRegionList/DetectionRegionEntry/detectionTarget")
    assert frame.targets == ((target.lower(),) if target else ())
    assert frame.device_time is not None
    assert frame.mac == node.text("macAddress")
    expected = EventSource(event.lower(), int((port if event.lower() == "io" else channel) or 1))
    assert source_of(frame) == expected
    assert expected.kind != "other"


def test_the_device_information() -> None:
    """A camera's deviceInfo, with the fields that say who it is."""
    node = parse((SOURCES / "ISAPI" / "System.deviceInfo" / "ipc1.xml").read_bytes())
    identity = parse_identity(node)
    assert (identity.serial, identity.model) == (node.text("serialNumber"), node.text("model"))
    assert identity.device_type == "IPCamera"


@pytest.mark.parametrize("name", ["ipc_list", "nvr_single_item"])
def test_a_list_of_alarm_servers(name: str) -> None:
    """The notification hosts, by id, with the address and port each one posts to."""
    node = parse((SOURCES / "ISAPI" / "Event.notification.httpHosts" / f"{name}.xml").read_bytes())
    servers = parse_alarm_servers(node)
    hosts = node.all("HttpHostNotification")
    assert [server.id for server in servers] == [host.numeric("id") for host in hosts]
    assert [server.port for server in servers] == [host.numeric("portNo") for host in hosts]


@pytest.mark.parametrize("name", ["hdd1", "hdd1_nas1"])
def test_a_storage(name: str) -> None:
    """A recorder's disks and network storage."""
    node = parse((SOURCES / "ISAPI" / "ContentMgmt.Storage" / f"{name}.xml").read_bytes())
    disks = parse_disks(node)
    assert [disk.nas for disk in disks] == [False] * len(node.all("hddList/hdd")) + [True] * len(
        node.all("nasList/nas")
    )


async def test_a_picture_after_a_device_error(
    serve: Serve, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A snapshot answered once with a device error (HTTP 200) is asked for again, and comes."""
    monkeypatch.setattr("aiohikvision.services.streaming.SNAPSHOT_RETRY_DELAY", 0)
    error = (SOURCES / "ISAPI" / "Streaming.channels.x0y.picture" / "deviceError.xml").read_text()
    fake = FakeIsapiDevice(Dump(SOURCES / "devices" / "DS-7608NXI-I2.json").profile(tmp_path))
    answers = [error]

    def picture(method: str, body: str) -> web.Response:
        del method, body
        if answers:
            return web.Response(text=answers.pop(), content_type="application/xml")
        return web.Response(body=JPEG, content_type="image/jpeg")

    fake.responders["/ISAPI/Streaming/channels/101/picture"] = picture
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.camera is not None
        assert await hik.camera.snapshot() == JPEG


async def test_a_picture_relayed_by_the_recorder(serve: Serve, tmp_path: Path) -> None:
    """A recorder's channel that refuses its own picture (``badXmlContent``) gives its camera's."""
    refusal = (SOURCES / "ISAPI" / "Streaming.channels.x0y.picture" / "badXmlContent.xml").read_text()
    fake = FakeIsapiDevice(Dump(SOURCES / "devices" / "DS-7616NI-Q2.json").profile(tmp_path))
    fake.overrides["/ISAPI/Streaming/channels/101/picture"] = (200, refusal)
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.camera is not None
        assert (await hik.camera.snapshot()).startswith(b"\xff\xd8")
        assert ("GET", "/ISAPI/ContentMgmt/StreamingProxy/channels/101/picture") in fake.requests
