"""hikvision_next's device dumps and ISAPI answers, read by this library from a clone of it.

hikvision_next publishes its fixtures without a license: they are never copied into this
repository, and nothing of them is written here. These tests read them where a clone of it is
(``$PARITY_SOURCES/hikvision_next``, ``/code`` by default) and are skipped without one; every
expected value comes from the fixture itself, read as plain data, against what the library makes
of the same answer. The library's code they reach is covered by the other tests.

A device dump holds, for each path hikvision_next asked, the answer (as a dictionary of
xmltodict), the HTTP status it got, or the error it raised; it is written back as XML here and
served by the fake device.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final
from xml.sax.saxutils import escape, quoteattr

import pytest
from aiohttp import web

import aiohikvision
from aiohikvision.isapi.wire.feed import frame_from_xml
from aiohikvision.isapi.wire.xmlview import XmlNode, parse
from aiohikvision.parsers.identity import parse_identity
from aiohikvision.parsers.io import parse_state
from aiohikvision.parsers.streaming import parse_rtsp_port, parse_streams
from aiohikvision.parsers.system import parse_alarm_servers, parse_disks, parse_holidays, parse_proxy_channels
from aiohikvision.patterns.hikvision import Kind
from aiohikvision.services.events import NOTIFYING
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from aiohttp.test_utils import TestServer

type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]

SOURCES: Final = Path(os.environ.get("PARITY_SOURCES", "/code")) / "hikvision_next" / "tests" / "fixtures"
if not SOURCES.is_dir():
    pytest.skip(f"no clone of hikvision_next at {SOURCES.parents[1]}", allow_module_level=True)

DUMPS: Final = sorted((SOURCES / "devices").glob("*.json"))
ALERTS: Final = sorted((SOURCES / "ISAPI" / "EventNotificationAlert").glob("*.xml"))
REFUSAL: Final = (
    "<ResponseStatus><statusCode>4</statusCode><subStatusCode>notSupport</subStatusCode></ResponseStatus>"
)
"""What the fake device answers for a path the dump has no answer for."""
FORBIDDEN: Final = 403
JPEG: Final = b"\xff\xd8\xff\xe0picture\xff\xd9"
"""A picture, as far as the library looks: its start."""
KINDS: Final = {"IPCamera": Kind.CAMERA, "IPDome": Kind.CAMERA, "NVR": Kind.RECORDER, "DVR": Kind.RECORDER}


def _xml(tag: str, value: Any) -> str:  # noqa: ANN401  # a node of xmltodict: text, dictionary or list
    """Write a node of xmltodict back as XML: ``@`` keys are attributes, ``#text`` the text."""
    if isinstance(value, list):
        return "".join(_xml(tag, item) for item in value)
    if value is None:
        return f"<{tag}/>"
    if isinstance(value, dict):
        attributes = "".join(
            f" {key[1:]}={quoteattr(str(item))}" for key, item in value.items() if key[0] == "@"
        )
        children = "".join(_xml(key, item) for key, item in value.items() if key[0] not in "@#")
        return f"<{tag}{attributes}>{escape(str(value.get('#text') or ''))}{children}</{tag}>"
    return f"<{tag}>{escape(str(value))}</{tag}>"


def _listed(value: Any) -> list[Any]:  # noqa: ANN401  # xmltodict gives one entry alone, not in a list
    """Return the entries of a node that xmltodict writes alone when there is one, none when absent."""
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


class Dump:
    """A device dump of hikvision_next: each path's answer, as data and as XML."""

    def __init__(self, path: Path) -> None:
        """Read the dump."""
        self.name = path.stem
        self.answers: dict[str, dict[str, Any]] = json.loads(path.read_text())["data"]["ISAPI"]

    def data(self, path: str) -> dict[str, Any] | None:
        """Return the root element of a path's answer, as data; None when it has no answer."""
        response = self.answers.get(path, {}).get("response")
        return None if response is None else next(iter(response.values()))

    def xml(self, path: str) -> XmlNode | None:
        """Return a path's answer as the device wrote it, parsed; None when it has no answer."""
        response = self.answers.get(path, {}).get("response")
        if response is None:
            return None
        ((root, body),) = response.items()
        return parse(_xml(root, body))

    def profile(self, folder: Path) -> str:
        """Write the dump as a profile of the fake device; return the profile's folder."""
        index = {}
        for number, (path, answer) in enumerate(self.answers.items()):
            name = f"{number}.xml"
            if "response" in answer:
                ((root, body),) = answer["response"].items()
                (folder / name).write_text(_xml(root, body))
                status = 200
            else:
                (folder / name).write_text(REFUSAL)
                status = answer.get("status_code", FORBIDDEN)
            index[f"/ISAPI/{path}"] = {"file": name, "status": status}
        (folder / "_index.json").write_text(json.dumps(index))
        return str(folder)


@pytest.fixture(params=DUMPS, ids=[dump.stem for dump in DUMPS])
def dump(request: pytest.FixtureRequest) -> Dump:
    """Each device dump of hikvision_next."""
    path: Path = request.param
    return Dump(path)


def test_who_the_device_is(dump: Dump) -> None:
    """Its serial, model, MAC, firmware and type, as its deviceInfo writes them."""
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


def test_the_streams(dump: Dump) -> None:
    """Each enabled stream with its codec and size, in order of id."""
    listing = dump.data("Streaming/channels")
    if listing is None:
        pytest.skip("the dump has no list of streams")
    expected = sorted(
        (channel["id"], channel.get("Video", {}).get("videoResolutionWidth"))
        for channel in _listed(listing.get("StreamingChannel"))
        if channel.get("enabled") != "false"
    )
    streams = parse_streams(dump.xml("Streaming/channels"))
    found = [(stream.id.isapi, str(stream.video.width) if stream.video else None) for stream in streams]
    assert found == sorted(expected, key=lambda item: int(item[0]))


def test_the_rtsp_port(dump: Dump) -> None:
    """The RTSP port of its protocols, 554 when it lists none."""
    accesses = dump.data("Security/adminAccesses")
    assert accesses is not None
    ports = [
        int(entry["portNo"])
        for entry in _listed(accesses.get("AdminAccessProtocol"))
        if entry.get("protocol", "").upper() == "RTSP" and entry.get("enabled", "true") != "false"
    ]
    assert parse_rtsp_port(dump.xml("Security/adminAccesses")) == (ports[0] if ports else 554)


def test_the_storage(dump: Dump) -> None:
    """Its disks and network storage, by id, with their capacity and free space."""
    storage = dump.data("ContentMgmt/Storage")
    assert storage is not None
    expected = [
        (int(disk["id"]), int(disk["capacity"]), int(disk["freeSpace"]))
        for section, entry in (("hddList", "hdd"), ("nasList", "nas"))
        for disk in _listed((storage.get(section) or {}).get(entry))
    ]
    disks = parse_disks(dump.xml("ContentMgmt/Storage"))
    assert [(disk.id, disk.capacity_mb, disk.free_mb) for disk in disks] == expected


def test_the_alarm_servers(dump: Dump) -> None:
    """The notification hosts it posts its events to, by id."""
    hosts = dump.data("Event/notification/httpHosts")
    assert hosts is not None
    expected = [int(host["id"]) for host in _listed(hosts.get("HttpHostNotification"))]
    servers = parse_alarm_servers(dump.xml("Event/notification/httpHosts"))
    assert [server.id for server in servers] == expected


def test_the_holidays(dump: Dump) -> None:
    """A recorder's holidays, each one."""
    holidays = dump.data("System/Holidays")
    if holidays is None:
        pytest.skip("the device has no holidays")
    assert len(parse_holidays(dump.xml("System/Holidays"))) == len(_listed(holidays.get("holiday")))


def test_the_cameras_of_a_recorder(dump: Dump) -> None:
    """A recorder's cameras, by channel, with the model each one reports."""
    channels = dump.data("ContentMgmt/InputProxy/channels")
    if channels is None:
        pytest.skip("the device relays no camera")
    expected = [
        (int(channel["id"]), (channel.get("sourceInputPortDescriptor") or {}).get("model"))
        for channel in _listed(channels.get("InputProxyChannel"))
    ]
    proxies = parse_proxy_channels(dump.xml("ContentMgmt/InputProxy/channels"))
    assert [(proxy.id, proxy.model) for proxy in proxies] == expected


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
    """Connected to, the device says who it is, its cameras, the events it notifies and its disks."""
    fake = FakeIsapiDevice(dump.profile(tmp_path))
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        info = dump.data("System/deviceInfo")
        assert info is not None
        assert (hik.serial, hik.model) == (info["serialNumber"], info["model"])
        assert hik.kind is KINDS[info["deviceType"]]
        listing = dump.data("Streaming/channels")
        if listing is not None:
            channels = {
                int(channel["id"]) // 100
                for channel in _listed(listing.get("StreamingChannel"))
                if channel.get("enabled") != "false"
            }
            assert [camera.channel for camera in hik.cameras] == sorted(channels)
        triggers = dump.data("Event/triggers")
        assert triggers is not None
        # Some cameras wrap the list in an EventNotification (a DS-2CD2532F-IWS, the DS-2TD1228-2)
        triggers = triggers.get("EventTriggerList", triggers)
        # The DS-2TD1228-2 (V5.5.338) writes each type twice, the second like its id: the first counts
        notified = {
            _listed(trigger["eventType"])[0].lower()
            for trigger in _listed(triggers.get("EventTrigger"))
            if {
                written.lower()
                for notification in _listed(
                    (trigger.get("EventTriggerNotificationList") or {}).get("EventTriggerNotification")
                )
                # A notification may name several methods (the DS-2TD1228-2, V5.5.338)
                for written in _listed(notification.get("notificationMethod"))
            }
            & NOTIFYING
        }
        assert hik.events is not None
        assert {source.type for source in hik.events.sources} == notified
        storage = dump.data("ContentMgmt/Storage")
        assert storage is not None
        assert {disk.id for disk in await hik.disks()} == {
            int(disk["id"])
            for section, entry in (("hddList", "hdd"), ("nasList", "nas"))
            for disk in _listed((storage.get(section) or {}).get(entry))
        }


@pytest.mark.parametrize("path", ALERTS, ids=[alert.stem for alert in ALERTS])
def test_an_event_notification(path: Path) -> None:
    """An event of the alert stream: its type, state, channel, targets and when it happened.

    A duration alert takes the type of the event it relates to (hikvision_next does the same).
    """
    node = parse(path.read_bytes())
    frame = frame_from_xml(node)
    assert frame is not None
    if node.text("eventType") == "duration":
        assert frame.raw_type == node.text("DurationList/Duration/relationEvent")
        assert frame.extra["via"] == "duration"
    else:
        assert frame.raw_type == node.text("eventType")
    assert frame.state == (node.text("eventState") or "active").lower()
    channel = node.text("channelID") or node.text("dynChannelID")
    assert frame.channel_id == channel
    port = node.text("inputIOPortID") or node.text("dynInputIOPortID")
    assert frame.port_id == port
    target = node.text("targetType") or node.text("DetectionRegionList/DetectionRegionEntry/detectionTarget")
    assert frame.targets == ((target.lower(),) if target else ())
    assert frame.device_time is not None
    assert frame.mac == node.text("macAddress")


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
