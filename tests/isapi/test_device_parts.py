"""The parts of a device beyond its cameras and events: IO, detections, system, storage."""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

import pytest
from aiohttp import web

import aiohikvision
from aiohikvision import AlarmServer, Detection, Disk, Holiday, Port, PortKind, Protocol
from aiohikvision.isapi.wire import faults
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.models.system import ProxyChannel
from aiohikvision.parsers.io import parse_state, parse_states, port_path
from aiohikvision.parsers.system import (
    alarm_server_document,
    alarm_server_list,
    parse_alarm_servers,
    parse_disks,
    parse_proxy_status,
    switched,
)
from aiohikvision.services.write import VerifyMismatch
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from aiohttp.test_utils import TestServer

type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]

HOLIDAYS = """<HolidayList version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">
<holiday><id>1</id><enabled>false</enabled><holidayName>Summer</holidayName><holidayMode>date</holidayMode>
<holidayDate><startDate>2026-12-20</startDate><endDate>2027-01-06</endDate></holidayDate></holiday>
<holiday><id>2</id><enabled>false</enabled><holidayName></holidayName><holidayMode>week</holidayMode></holiday>
</HolidayList>"""
IO_STATUS = """<IOPortStatusList>
<IOPortStatus><inputIOPortID>1</inputIOPortID><ioPortType>input</ioPortType><ioState>active</ioState></IOPortStatus>
<IOPortStatus><outputIOPortID>1</outputIOPortID><ioPortType>output</ioPortType><ioState>inactive</ioState></IOPortStatus>
<IOPortStatus><inputIOPortID>2</inputIOPortID><ioPortType>input</ioPortType><ioState>unknown</ioState></IOPortStatus>
</IOPortStatusList>"""
OK = "<ResponseStatus><statusCode>1</statusCode><subStatusCode>ok</subStatusCode></ResponseStatus>"


async def test_the_ports_of_a_recorder_their_state_and_the_outputs(
    serve: Serve,
) -> None:
    fake = FakeIsapiDevice("nvr")
    fake.overrides["/ISAPI/System/IO/status"] = (200, IO_STATUS)
    fake.documents["/ISAPI/System/IO/inputs/2"] = (
        "<IOInputPort><id>2</id><enabled>false</enabled></IOInputPort>"
    )
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        inputs = [port for port in hik.ports if port.kind is PortKind.INPUT]
        outputs = [port for port in hik.ports if port.kind is PortKind.OUTPUT]
        assert [port.id for port in inputs] == [1, 2, 3, 4]
        assert [port.id for port in outputs][:3] == [1, 101, 102]
        assert str(outputs[0]) == "output 1"
        assert await hik.io_states() == {inputs[0]: True, outputs[0]: False}
        await hik.set_output(outputs[0], on=True)
        assert fake.writes[-1][:2] == ("PUT", "/ISAPI/System/IO/outputs/1/trigger")
        assert "<outputState>high</outputState>" in fake.writes[-1][2]
        await hik.device.io.arm(inputs[1], on=True)
        assert fake.writes[-1][1] == "/ISAPI/System/IO/inputs/2"
        assert "<enabled>true</enabled>" in fake.writes[-1][2]


async def test_an_input_the_device_does_not_arm(serve: Serve) -> None:
    fake = FakeIsapiDevice("nvr")
    kept = "<IOInputPort><id>2</id><enabled>false</enabled></IOInputPort>"

    def ignores_writes(method: str, body: str) -> web.Response:
        # It answers 200 to the write, and keeps the input disarmed
        return web.Response(text=OK if method == "PUT" else kept, content_type="application/xml")

    fake.responders["/ISAPI/System/IO/inputs/2"] = ignores_writes
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        second = next(port for port in hik.ports if port.kind is PortKind.INPUT and port.id == 2)
        with pytest.raises(VerifyMismatch) as raised:
            await hik.device.io.arm(second, on=True)
        assert raised.value.element == "enabled"
        # Armed already, the same write reads back as written
        await hik.device.io.arm(second, on=False)


async def test_a_device_without_the_list_of_states_is_read_port_by_port(
    serve: Serve,
) -> None:
    fake = FakeIsapiDevice("nvr")
    fake.overrides["/ISAPI/System/IO/inputs/1/status"] = (
        200,
        "<IOPortStatus><ioState>active</ioState></IOPortStatus>",
    )
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        first_input = next(port for port in hik.ports if port.kind is PortKind.INPUT)
        assert await hik.io_states() == {first_input: True}


def test_states_of_ports() -> None:
    assert parse_states(parse(IO_STATUS)) == {
        (PortKind.INPUT, 1): True,
        (PortKind.OUTPUT, 1): False,
    }
    assert parse_states(None) == {}
    assert parse_state(parse("<IOPortStatus><ioState>high</ioState></IOPortStatus>")) is True
    assert parse_state(None) is None
    proxied = Port(PortKind.OUTPUT, 2, proxy=True)
    assert port_path(proxied) == "/ISAPI/ContentMgmt/IOProxy/outputs/2"


async def test_the_detections_of_a_camera(serve: Serve) -> None:
    fake = FakeIsapiDevice("camera_g3")
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        camera = hik.camera
        assert camera is not None
        assert await camera.detections() == {
            Detection.MOTION: True,
            Detection.LINE_CROSSING: False,
            Detection.INTRUSION: False,
            Detection.REGION_ENTRANCE: True,
            Detection.REGION_EXITING: False,
        }
        await camera.switch(Detection.LINE_CROSSING, on=True)
        method, path, body = fake.writes[-1]
        assert (method, path) == ("PUT", "/ISAPI/Smart/LineDetection/1")
        assert body.count("<enabled>true</enabled>") == 1  # only the detection's own switch
        with pytest.raises(aiohikvision.Unsupported):
            await camera.switch(Detection.PIR, on=True)
        # Its capabilities have no thermometry: the camera is never asked for it
        assert not any("/ISAPI/Thermal/" in path for _, path in fake.requests)


async def test_a_camera_names_the_detections_in_the_way(serve: Serve) -> None:
    """A camera whose capabilities say it tells is asked first, and nothing is written."""
    fake = FakeIsapiDevice("camera_g3")
    capabilities = fake._index["/ISAPI/System/capabilities"][1]
    fake.documents["/ISAPI/System/capabilities"] = capabilities.replace(
        "</DeviceCap>", "<isSupportGetmutexFuncErrMsg>true</isSupportGetmutexFuncErrMsg></DeviceCap>"
    )
    answer = {"MutexFunctionList": [{"mutexFunction": "VMDHumanVehicle", "channelID": [1]}]}
    fake.responders["/ISAPI/System/mutexFunction"] = lambda _method, _body: web.json_response(answer)
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        camera = hik.camera
        assert camera is not None
        in_the_way = (aiohikvision.DetectionExclusion("VMDHumanVehicle", Detection.MOTION, (1,)),)
        assert await camera.exclusions(Detection.LINE_CROSSING) == in_the_way
        assert await camera.analysis() is None
        with pytest.raises(aiohikvision.DetectionExcluded) as caught:
            await camera.switch(Detection.LINE_CROSSING, on=True)
        assert caught.value.exclusions == in_the_way
        assert [(m, p) for m, p, _ in fake.writes] == [
            ("POST", "/ISAPI/System/mutexFunction?format=json")
        ] * 2


THERMOMETRY = "/ISAPI/Thermal/channels/2/thermometry/basicParam"


async def test_the_thermometry_of_a_thermal_camera(serve: Serve) -> None:
    """A device whose capabilities say it measures temperature switches it where a channel has it.

    The recorder's capabilities say so (``ThermalCap``); its second channel answers.
    """
    fake = FakeIsapiDevice("nvr")
    fake.documents[THERMOMETRY] = (
        "<ThermometryBasicParam><id>2</id><enabled>true</enabled><streamOverlay>true</streamOverlay>"
        "<temperatureUnit>degreeCentigrade</temperatureUnit></ThermometryBasicParam>"
    )
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        thermal = hik.cameras[1]
        assert thermal.channel == 2
        assert (await thermal.detections())[Detection.THERMOMETRY] is True
        await thermal.switch(Detection.THERMOMETRY, on=False)
        method, path, body = fake.writes[-1]
        assert (method, path) == ("PUT", THERMOMETRY)
        assert "<enabled>false</enabled><streamOverlay>true</streamOverlay>" in body
        assert Detection.THERMOMETRY not in await hik.cameras[0].detections()


async def test_a_recorder_switches_the_motion_of_a_camera_it_relays(
    serve: Serve,
) -> None:
    fake = FakeIsapiDevice("nvr")
    state = "false"

    def motion(method: str, body: str) -> web.StreamResponse:
        nonlocal state
        if method == "PUT":
            state = "true" if "<enabled>true</enabled>" in body else "false"
        return web.Response(text=f"<MotionDetection><enabled>{state}</enabled></MotionDetection>")

    fake.responders["/ISAPI/ContentMgmt/InputProxy/channels/2/video/motionDetection"] = motion
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert (await hik.cameras[1].detections())[Detection.MOTION] is False
        await hik.cameras[1].switch(Detection.MOTION, on=True)
        assert fake.writes[-1][1] == "/ISAPI/ContentMgmt/InputProxy/channels/2/video/motionDetection"


async def test_system_storage_and_alarm_servers(serve: Serve) -> None:
    fake = FakeIsapiDevice("camera_g3")
    fake.documents["/ISAPI/System/Holidays"] = HOLIDAYS
    fake.overrides["/ISAPI/System/reboot"] = (200, OK)
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        system = hik.device.system
        protocols = await system.protocols()
        assert protocols[:2] == (
            Protocol("http", 80, enabled=True),
            Protocol("https", 443, enabled=True),
        )
        assert [protocol.name for protocol in protocols][3] == "rtsp"
        assert await system.holidays() == (
            Holiday(
                1,
                "Summer",
                enabled=False,
                start=date(2026, 12, 20),
                end=date(2027, 1, 6),
            ),
            Holiday(2, None, enabled=False),
        )
        await system.set_holiday(2, enabled=True)
        assert (await system.holidays())[1].enabled
        assert not (await system.holidays())[0].enabled
        assert await hik.disks() == (Disk(1, "SD1", nas=False, status="ok", capacity_mb=244016, free_mb=0),)
        servers = await hik.device.events.alarm_servers()
        assert servers[0] == AlarmServer(1, "198.51.100.4", 8123, "/api/hikvision", "http")
        await hik.device.events.set_alarm_server(AlarmServer(2, "ha.example", 8123, "/api/webhook/x"))
        method, path, written = fake.writes[-1]
        assert (method, path) == ("PUT", "/ISAPI/Event/notification/httpHosts")  # the whole list
        assert "<hostName>ha.example</hostName>" in written
        assert written.count("<httpBroken>true</httpBroken>") == 2  # slots 1 and 3 as they were
        assert (await hik.device.events.alarm_servers())[:2] == (
            AlarmServer(1, "198.51.100.4", 8123, "/api/hikvision", "http"),
            AlarmServer(2, "ha.example", 8123, "/api/webhook/x", "http"),
        )
        await hik.reboot()
        assert fake.writes[-1][:2] == ("PUT", "/ISAPI/System/reboot")


async def test_a_recorder_lists_camera_proxy_channels(serve: Serve) -> None:
    fake = FakeIsapiDevice("nvr")
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        channels = await hik.device.system.proxy_channels()
    assert channels[0] == ProxyChannel(
        1,
        "Front Yard",
        "198.51.100.91",
        "DS-0000CAM-G3A",
        "TESTSERIAL201",
        "V1.0.0 build 260101",
        online=True,
        channel=1,
    )


STATUS = "/ISAPI/ContentMgmt/InputProxy/channels/status"
NOT_SUPPORTED = (
    403,
    "<ResponseStatus><statusCode>4</statusCode><subStatusCode>notSupport</subStatusCode></ResponseStatus>",
)


async def test_a_recorders_channels_say_where_each_camera_comes_from(serve: Serve) -> None:
    fake = FakeIsapiDevice("nvr")
    # Its second camera is unreachable now
    status = fake._index[STATUS][1]
    second = status.index("<id>2</id>")
    fake.overrides[STATUS] = (
        200,
        status[:second] + status[second:].replace("<online>true</online>", "<online>false</online>", 1),
    )
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        channels = await hik.channels()
    assert [(c.camera.channel, c.name, c.online, c.local) for c in channels[:3]] == [
        (1, "Front Yard", True, False),
        (2, "Side Path", False, False),
        (3, "Fire Pit", True, False),
    ]


async def test_without_their_status_the_proxies_match_by_id(serve: Serve) -> None:
    fake = FakeIsapiDevice("nvr")
    fake.overrides[STATUS] = NOT_SUPPORTED
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        first, *_ = await hik.channels()
    assert (first.camera.channel, first.name, first.online) == (1, "Front Yard", None)


async def test_a_camera_has_only_its_own_channel(serve: Serve) -> None:
    fake = FakeIsapiDevice("camera_g3")
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        (channel,) = await hik.channels()
    assert (channel.local, channel.online, channel.name, channel.source) == (True, None, None, None)


def test_the_status_of_proxy_channels() -> None:
    assert parse_proxy_status(None) == {}
    status = parse(
        "<InputProxyChannelStatusList><InputProxyChannelStatus><online>true</online>"
        "</InputProxyChannelStatus><InputProxyChannelStatus><id>7</id>"
        "<streamingProxyChannelIdList><streamingProxyChannelId>x</streamingProxyChannelId>"
        "</streamingProxyChannelIdList></InputProxyChannelStatus>"
        "<InputProxyChannelStatus><id>8</id><online>false</online><streamingProxyChannelIdList>"
        "<streamingProxyChannelId>3301</streamingProxyChannelId></streamingProxyChannelIdList>"
        "</InputProxyChannelStatus></InputProxyChannelStatusList>"
    )
    # One without id is left out; one without streams has no channel
    assert parse_proxy_status(status) == {7: (None, None), 8: (False, 33)}


async def test_events_report_channel_capabilities(serve: Serve) -> None:
    fake = FakeIsapiDevice("nvr")
    path = "/ISAPI/Event/channels/capabilities"
    fake.overrides[path] = (
        200,
        fake._index[path][1].replace('<eventType opt="', '<eventType opt="ANPR,', 1),
    )
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.device.events is not None
        channels = await hik.device.events.channel_capabilities()
    assert "ANPR" in channels[1]


HOSTS = "/ISAPI/Event/notification/httpHosts"
HOST_1 = (
    "<HttpHostNotification><id>1</id><url>/api/hikvision</url><protocolType>{protocol}</protocolType>"
    "<addressingFormatType>ipaddress</addressingFormatType><ipAddress>198.51.100.4</ipAddress>"
    "<portNo>8123</portNo></HttpHostNotification>"
)


async def test_a_notification_host_that_does_not_read_back_as_written(serve: Serve) -> None:
    """A device that keeps its own protocol, refuses the list or loses the slot: VerifyMismatch."""
    fake = FakeIsapiDevice("camera_g3")
    protocol = ["HTTPS"]

    def hosts(method: str, _body: str) -> web.Response:
        if method == "PUT" and protocol[0] == "refused":
            return web.Response(
                status=NOT_SUPPORTED[0], text=NOT_SUPPORTED[1], content_type="application/xml"
            )
        shown = "HTTP" if protocol[0] == "refused" else protocol[0]
        listed = f"<HttpHostNotificationList>{HOST_1.format(protocol=shown)}</HttpHostNotificationList>"
        return web.Response(text=listed, content_type="application/xml")

    fake.responders[HOSTS] = hosts
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        events = hik.device.events
        with pytest.raises(VerifyMismatch) as turned:  # a DS-KD8003 given one slot
            await events.set_alarm_server(AlarmServer(1, "198.51.100.4", 8123, "/api/hikvision"))
        assert (turned.value.element, turned.value.actual) == ("protocolType", "https")
        protocol[0] = "refused"  # the list refused: the slot alone, which the device ignores
        with pytest.raises(VerifyMismatch) as kept:
            await events.set_alarm_server(AlarmServer(1, "ha.example", 8123, "/api/hikvision"))
        assert (kept.value.element, kept.value.actual) == ("host", None)  # an address is never shown
        assert ("PUT", f"{HOSTS}/1") in fake.requests
        with pytest.raises(VerifyMismatch) as lost:
            await events.set_alarm_server(AlarmServer(2, "ha.example", 8123, "/api/webhook/x"))
        assert lost.value.element == "id"


def test_a_list_of_notification_hosts_written_back() -> None:
    server = AlarmServer(2, "198.51.100.4", None, "/api/webhook/x")
    added = alarm_server_list(None, server)
    assert parse_alarm_servers(parse(added)) == (
        AlarmServer(2, "198.51.100.4", 80, "/api/webhook/x", "http"),
    )
    replaced = alarm_server_list(
        f"<HttpHostNotificationList>{HOST_1.format(protocol='HTTP')}"
        "<HttpHostNotification version='2.0'><id>2</id><url>/old</url></HttpHostNotification>"
        "</HttpHostNotificationList>",
        server,
    )
    assert "/old" not in replaced
    assert [each.id for each in parse_alarm_servers(parse(replaced))] == [1, 2]


def test_documents_written_back() -> None:
    server = AlarmServer(2, "198.51.100.4", 8123, "/a&b", "https")
    document = alarm_server_document(server)
    assert "<ipAddress>198.51.100.4</ipAddress>" in document
    assert "<url>/a&amp;b</url>" in document
    assert parse_alarm_servers(parse(document)) == (AlarmServer(2, "198.51.100.4", 8123, "/a&b", "https"),)
    assert switched("<a><enabled> false </enabled><enabled>false</enabled></a>", on=True) == (
        "<a><enabled>true</enabled><enabled>false</enabled></a>"
    )
    # Its own switch in another word: that of a region inside is not the one to turn
    worded = "<a><enabled>disable</enabled><region><enabled>false</enabled></region></a>"
    assert switched(worded, on=True) == worded


async def test_a_holiday_whose_elements_have_attributes_is_switched(serve: Serve) -> None:
    """As recorders write it, its choices in an attribute; a holiday it has not is not written."""
    fake = FakeIsapiDevice("nvr")
    document = HOLIDAYS.replace("<enabled>", '<enabled opt="true,false">')
    fake.documents["/ISAPI/System/Holidays"] = document
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        await hik.device.system.set_holiday(2, enabled=True)
        first, second = await hik.device.system.holidays()
        assert (first.enabled, second.enabled) == (False, True)
        with pytest.raises(faults.Unsupported, match="holiday 3 of /ISAPI/System/Holidays has no element"):
            await hik.device.system.set_holiday(3, enabled=True)
    assert [body.count("opt=") for _, _, body in fake.writes] == [2]


def test_a_nas_has_the_folder_it_shares() -> None:
    document = parse("""<storage><hddList><hdd><id>1</id><hddName>SD1</hddName></hdd></hddList>
    <nasList><nas><id>9</id><path>/volume1/cameras</path><ipAddress>192.0.2.9</ipAddress></nas></nasList>
    </storage>""")
    assert [(disk.name, disk.nas, disk.path) for disk in parse_disks(document)] == [
        ("SD1", False, None),
        ("192.0.2.9", True, "/volume1/cameras"),
    ]


async def test_a_device_without_io_or_disks(serve: Serve) -> None:
    fake = FakeIsapiDevice("door_station")
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        camera = hik.camera
        assert camera is not None
        assert await hik.disks() == ()
        # Of the detections, a DS-KD8003 has only motion (on)
        assert await camera.detections() == {Detection.MOTION: True}
        hik.device.io = None  # as a device whose capabilities rule out IO
        assert await hik.io_states() == {}
        await hik.set_output(Port(PortKind.OUTPUT, 1), on=True)  # nothing to drive
