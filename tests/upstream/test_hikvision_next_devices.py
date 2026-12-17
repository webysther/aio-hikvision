"""The fake devices, served on a socket, read and written by this library as hikvision_next does.

hikvision_next is a Home Assistant integration with an ISAPI client of its own. Connected to the
same fake devices (three cameras, a recorder and a door station), it reads and writes what is
pinned below; where this library does otherwise on purpose, the test says so.
"""

from __future__ import annotations

import json
from datetime import date
from typing import TYPE_CHECKING, Final

import pytest
from aiohttp import web

from aiohikvision import AlarmServer, Detection, DetectionExclusion, Holiday, PortKind
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.parsers.system import parse_alarm_servers
from aiohikvision.services.detections import DetectionExcluded
from tests.fakes import FakeIsapiDevice
from tests.fakes.served import connect, writes, xml_differences

if TYPE_CHECKING:
    from tests.upstream.conftest import Serve

FIRMWARE: Final = "V1.0.0 build 260101"
"""The firmware of the fake cameras, its version and build as one."""
NOWHERE: Final = "0.0.0.0"  # noqa: S104  # an empty slot of a device's list of hosts, not an address bound
"""The host of a notification slot a camera holds unused."""
MOTION: Final = "/ISAPI/System/Video/inputs/channels/1/motionDetection"
"""Where channel 1's motion detection is switched."""
HOSTS_PATH: Final = "/ISAPI/Event/notification/httpHosts"
"""The device's list of notification hosts, written whole."""
HOLIDAYS_PATH: Final = "/ISAPI/System/Holidays"
"""The device's list of holidays, written whole."""
HOME_ASSISTANT: Final = 8123
"""The port Home Assistant listens on by default: where hikvision_next points the notifications."""
RTSP_PORT: Final = 554
"""The RTSP port the fake devices list: the protocol's own (RFC 2326)."""


# ---------------------------------------------------------------------------- cameras and streams


RECORDER_CAMERAS: Final = (
    (1, "Front Yard", "198.51.100.91", "DS-0000CAM-G3A", "TESTSERIAL201", FIRMWARE),
    (2, "Side Path", "203.0.113.10", "DS-0000CAM-G3B", "TESTSERIAL502", FIRMWARE),
    (3, "Fire Pit", "198.51.100.95", "DS-0000CAM-G3C", "TESTSERIAL503", FIRMWARE),
    (4, "Back Fence", "198.51.100.92", "DS-0000CAM-G2A", "TESTSERIAL301", FIRMWARE),
    (5, "Carport", "198.51.100.90", "DS-0000CAM-G2B", "TESTSERIAL505", FIRMWARE),
    (6, "Driveway", "198.51.100.96", "DS-0000CAM-G3D", "TESTSERIAL506", FIRMWARE),
)
"""Each IP camera the recorder reaches: its channel, the recorder's name for it, and the address,
model, serial and firmware the camera reports."""


async def test_the_ip_cameras_of_a_recorder(serve: Serve) -> None:
    """Who each camera behind the recorder is, as the recorder lists them.

    hikvision_next reads the same names, addresses, models, serials and firmwares.
    """
    fake = FakeIsapiDevice("nvr")
    server = await serve(fake)
    async with connect(fake, server) as hik:
        cameras = await hik.device.system.proxy_channels()
    found = tuple(
        (camera.id, camera.name, camera.address, camera.model, camera.serial, camera.firmware)
        for camera in cameras
    )
    assert found == RECORDER_CAMERAS


STREAMS: Final = {
    "nvr": {"101": (3840, 2160, False), "102": (1280, 720, False), "104": (704, 576, False)},
    "door_station": {"101": (1920, 1080, True), "102": (1280, 720, True)},
}
"""Each stream of channel 1: its width, its height and whether it carries sound."""


@pytest.mark.parametrize("profile", STREAMS)
async def test_the_streams_of_the_first_channel(serve: Serve, profile: str) -> None:
    """Each stream of channel 1, with its size, whether it carries sound, and its RTSP address.

    The address is on the port the device lists for RTSP, the protocol's own, the account in it.
    hikvision_next reads the same sizes and sound, and gives the same address.
    """
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    async with connect(fake, server) as hik:
        camera = hik.cameras[0]
        found = {
            stream.id.isapi: (stream.video.width, stream.video.height, stream.audio is not None)
            for stream in camera.streams
            if stream.video is not None
        }
        addresses = [await camera.stream_url(stream.id) for stream in camera.streams]
    assert found == STREAMS[profile]
    account = f"{fake.username}:{fake.password}"
    assert addresses == [
        f"rtsp://{account}@127.0.0.1:{RTSP_PORT}/Streaming/Channels/{number}" for number in STREAMS[profile]
    ]


# ------------------------------------------------------------------------------------------ events


HOSTS_KEPT: Final = {
    "camera_g2": (AlarmServer(2, NOWHERE, 80, "/", "http"), AlarmServer(3, NOWHERE, 80, "/", "http")),
    "nvr": (),
    "door_station": (),
}
"""The notification hosts each device lists after its first: the camera's two unused slots."""


@pytest.mark.parametrize(
    ("address", "addressing"), [("192.0.2.50", "ipaddress"), ("ha.example.org", "hostname")]
)
@pytest.mark.parametrize("profile", HOSTS_KEPT)
async def test_the_first_notification_host_set(
    serve: Serve, profile: str, address: str, addressing: str
) -> None:
    """The first host pointed at a server, by address or by name, in the whole list written back.

    The other hosts stay as they were; the first is addressed as given, its alerts posted as XML,
    without authentication. hikvision_next writes the same list.
    """
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    async with connect(fake, server) as hik:
        events = hik.device.events
        assert events is not None
        await events.set_alarm_server(AlarmServer(1, address, HOME_ASSISTANT, "/api/hikvision"))
    ((path, written),) = writes(fake)
    assert path == HOSTS_PATH
    document = parse(written)
    assert parse_alarm_servers(document) == (
        AlarmServer(1, address, HOME_ASSISTANT, "/api/hikvision", "http"),
        *HOSTS_KEPT[profile],
    )
    first = document.all("HttpHostNotification")[0]
    how = ("addressingFormatType", "parameterFormatType", "httpAuthenticationMethod")
    assert tuple(first.text(element) for element in how) == (addressing, "XML", "none")


# -------------------------------------------------------------------------------------- detections


SMART: Final = {
    "camera_g2": {
        Detection.LINE_CROSSING: False,
        Detection.INTRUSION: False,
        Detection.REGION_ENTRANCE: True,
        Detection.REGION_EXITING: False,
    },
    "camera_g3": {
        Detection.LINE_CROSSING: False,
        Detection.INTRUSION: False,
        Detection.REGION_ENTRANCE: True,
        Detection.REGION_EXITING: False,
    },
    "camera_noio": {
        Detection.LINE_CROSSING: False,
        Detection.INTRUSION: False,
        Detection.REGION_ENTRANCE: False,
        Detection.REGION_EXITING: False,
    },
    "nvr": {Detection.LINE_CROSSING: False, Detection.INTRUSION: False, Detection.REGION_ENTRANCE: True},
}
"""Whether each smart detection of channel 1 is on."""
DOCUMENTS: Final = {
    Detection.LINE_CROSSING: ("/ISAPI/Smart/LineDetection/1", "LineDetection"),
    Detection.INTRUSION: ("/ISAPI/Smart/FieldDetection/1", "FieldDetection"),
    Detection.REGION_ENTRANCE: ("/ISAPI/Smart/regionEntrance/1", "RegionEntrance"),
    Detection.REGION_EXITING: ("/ISAPI/Smart/regionExiting/1", "RegionExiting"),
}
"""Where each smart detection of channel 1 is switched, and the root of its document."""


@pytest.mark.parametrize("profile", SMART)
async def test_each_smart_detection_switched_in_its_own_document(serve: Serve, profile: str) -> None:
    """Each smart detection of channel 1, switched over: only its document's ``enabled`` changes.

    The rest is written back as the device gave it, as hikvision_next writes it.
    """
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    async with connect(fake, server) as hik:
        camera = hik.camera
        assert camera is not None
        states = await camera.detections()
        assert {detection: states[detection] for detection in SMART[profile]} == SMART[profile]
        for detection, on in SMART[profile].items():
            path, root = DOCUMENTS[detection]
            await camera.switch(detection, on=not on)
            ((written_path, written),) = writes(fake)
            assert written_path == path
            change = f"text '{str(on).lower()}' != '{str(not on).lower()}'"
            assert xml_differences(fake._index[path][1], written) == [f"/{root}/enabled: {change}"]


async def test_motion_kept_off_by_line_crossing(serve: Serve) -> None:
    """Motion is not switched on while line crossing runs in its way, and nothing is written.

    The camera, whose capabilities say it tells, is asked first, for motion by the name of its
    human and vehicle filter; ``DetectionExcluded`` names line crossing on channel 1.
    hikvision_next asks the same question, and refuses alike.
    """
    asked: list[object] = []

    def excluding(_method: str, body: str) -> web.Response:
        asked.append(json.loads(body))
        return web.json_response(
            {"MutexFunctionList": [{"mutexFunction": "linedetection", "channelID": [1]}]}
        )

    fake = FakeIsapiDevice("camera_g2")
    capabilities = fake._index["/ISAPI/System/capabilities"][1]
    fake.documents["/ISAPI/System/capabilities"] = capabilities.replace(
        "</DeviceCap>", "<isSupportGetmutexFuncErrMsg>true</isSupportGetmutexFuncErrMsg></DeviceCap>"
    )
    fake.documents[MOTION] = fake._index[MOTION][1].replace(
        "<enabled>true</enabled>", "<enabled>false</enabled>", 1
    )
    fake.responders["/ISAPI/System/mutexFunction"] = excluding
    server = await serve(fake)
    async with connect(fake, server) as hik:
        camera = hik.camera
        assert camera is not None
        with pytest.raises(DetectionExcluded) as refused:
            await camera.switch(Detection.MOTION, on=True)
    assert refused.value.exclusions == (DetectionExclusion("linedetection", Detection.LINE_CROSSING, (1,)),)
    assert asked == [{"function": "VMDHumanVehicle", "channelID": 1}]
    assert writes(fake) == []


# ------------------------------------------------------------------------------- inputs and outputs


@pytest.mark.parametrize("active", [True, False])
async def test_whether_an_input_and_an_output_are_active(serve: Serve, active: bool) -> None:
    """The state of each port, asked port by port of a camera that lists no states.

    hikvision_next asks each port alike.
    """
    fake = FakeIsapiDevice("camera_g2")
    for kind, on in (("input", active), ("output", not active)):
        state = "active" if on else "inactive"
        fake.documents[f"/ISAPI/System/IO/{kind}s/1/status"] = (
            '<IOPortStatus version="2.0" xmlns="http://www.hikvision.com/ver20/XMLSchema"><ioPortID>1</ioPortID>'
            f"<ioPortType>{kind}</ioPortType><ioState>{state}</ioState></IOPortStatus>"
        )
    server = await serve(fake)
    async with connect(fake, server) as hik:
        states = {(port.kind, port.id): on for port, on in (await hik.io_states()).items()}
    assert states == {(PortKind.INPUT, 1): active, (PortKind.OUTPUT, 1): not active}


# ------------------------------------------------------------------------------ recording and storage


# Made up, in the documented form, as recorders write it: each element's choices in an attribute
HOLIDAYS: Final = """<HolidayList version="2.0" xmlns="http://www.hikvision.com/ver20/XMLSchema">
<holiday><id>1</id><enabled opt="true,false">true</enabled><holidayName>New Year</holidayName>
<holidayMode opt="date,month,week">date</holidayMode>
<holidayDate><startDate>2026-01-01</startDate><endDate>2026-01-02</endDate></holidayDate></holiday>
<holiday><id>2</id><enabled opt="true,false">false</enabled><holidayName>Summer</holidayName>
<holidayMode opt="date,month,week">date</holidayMode>
<holidayDate><startDate>2026-08-01</startDate><endDate>2026-08-15</endDate></holidayDate></holiday>
</HolidayList>"""


async def test_a_holiday_switched_off(serve: Serve) -> None:
    """The first holiday, on, switched off in the whole list written back: only its ``enabled`` changes.

    Its dates stay, and so do the choices the recorder writes in attributes. hikvision_next writes
    the same list; switching a holiday on, it also moves it to a year from today, where the library
    leaves its dates.
    """
    fake = FakeIsapiDevice("nvr")
    fake.documents[HOLIDAYS_PATH] = HOLIDAYS
    server = await serve(fake)
    async with connect(fake, server) as hik:
        system = hik.device.system
        new_year = Holiday(1, "New Year", enabled=True, start=date(2026, 1, 1), end=date(2026, 1, 2))
        assert (await system.holidays())[0] == new_year
        await system.set_holiday(1, enabled=False)
    ((path, written),) = writes(fake)
    assert path == HOLIDAYS_PATH
    assert xml_differences(HOLIDAYS, written) == ["/HolidayList/holiday/enabled: text 'true' != 'false'"]
