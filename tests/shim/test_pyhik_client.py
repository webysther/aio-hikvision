"""The stand-in for pyHik's ``ISAPIClient``: what tests/parity/test_shim.py compares, and what goes wrong."""

# ruff: noqa: FBT003  # what is on or off goes as pyHik takes it
from __future__ import annotations

import sys
from typing import TYPE_CHECKING, Final
from xml.etree.ElementTree import ParseError

import pytest
from aiohttp import web

from aiohikvision import MissingExtra
from aiohikvision.shim.pyhik import image, isapi
from aiohikvision.shim.pyhik.image import ImageSetting, ImageSettingType, ImageWriteResult
from aiohikvision.shim.pyhik.isapi import (
    ISAPIAuthError,
    ISAPIClient,
    ISAPIConnectionError,
    ISAPIError,
    ISAPINotFoundError,
    ISAPINotSupportedError,
)
from tests.fakes import FakeIsapiDevice
from tests.isapi.services.test_image_conflicts import CAPABILITIES, PER_DIRECTION, ROOT, Camera
from tests.shim.conftest import call

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from aiohttp.test_utils import TestServer

    from aiohikvision.parsers.image_conflicts import Feature

    type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]

HOLIDAYS: Final = "/ISAPI/System/Holidays"
MOTION: Final = "/ISAPI/System/Video/inputs/channels/1/motionDetection"
OUTPUTS: Final = "/ISAPI/System/IO/outputs"
INPUTS: Final = "/ISAPI/System/IO/inputs"
STREAMS: Final = "/ISAPI/Streaming/channels"
DONE: Final = "<ResponseStatus><statusCode>1</statusCode><statusString>OK</statusString></ResponseStatus>"


def refusal(code: str) -> str:
    """Return what a device says when it refuses."""
    return f"<ResponseStatus><statusCode>4</statusCode><subStatusCode>{code}</subStatusCode></ResponseStatus>"


def answering(fake: FakeIsapiDevice, path: str, status: int, text: str) -> None:
    """Have the device answer a path this way, a write too."""
    fake.responders[path] = lambda *_: web.Response(status=status, text=text)


async def client(serve: Serve, fake: FakeIsapiDevice) -> ISAPIClient:
    """Make the client of a fake device."""
    server = await serve(fake)
    return ISAPIClient("127.0.0.1", server.port or 0, fake.username, fake.password)


def bare(**answers: tuple[int, str]) -> FakeIsapiDevice:
    """Return a camera that answers these, by path."""
    return FakeIsapiDevice("camera_g2", overrides=answers)


async def test_an_answer_as_it_came(serve: Serve) -> None:
    """The status, the bytes and the headers; a refusal as any other, and a body as it is given."""
    fake = bare()
    asked = await client(serve, fake)
    answer = await call(asked.request_raw, "get", "/ISAPI/nothing")
    assert (answer.status_code, answer.ok) == (403, False)
    fake.overrides["/ISAPI/some?a=b+c"] = (200, "é")
    answer = await call(asked.request_raw, "GET", "/ISAPI/some", params={"a": "b c"})
    assert (answer.ok, answer.text) == (True, "é")
    assert "content-type" in answer.headers
    for body in ("<é/>", "<é/>".encode()):
        await call(asked.request_raw, "PUT", "/ISAPI/some?x=1", body, {"y": 2})
        assert fake.writes[-1][2] == "<é/>"
    with pytest.raises(ValueError, match="PATCH"):
        asked.request_raw("patch", "/ISAPI/some")


async def test_a_session_closed_and_opened_again(serve: Serve) -> None:
    """The next question opens another; closing what is closed does nothing."""
    fake = bare()
    with await client(serve, fake) as asked:
        assert (await call(asked.request_raw, "GET", MOTION)).ok
    asked.close()
    assert (await call(asked.request_raw, "GET", MOTION)).ok


async def test_an_account_the_device_refuses(serve: Serve) -> None:
    """A 401 each time, the account sent no more; nothing in hand when it never came."""
    fake = bare()
    server = await serve(fake)
    asked = ISAPIClient("127.0.0.1", server.port or 0, fake.username, "another")
    with pytest.raises(ISAPIAuthError, match="Invalid credentials") as refused:
        await call(asked.get_device_info)
    assert refused.value.status_code == 401
    failed = fake.failed_logins
    for read in (
        asked.get_holiday_mode_enabled,
        asked.get_image_values,
        asked.get_device_info,
        lambda: asked.get_output_state("1"),
    ):
        with pytest.raises(ISAPIAuthError):
            await call(read)
    assert fake.failed_logins == failed
    link = asked._link
    assert link is not None
    link._link.refusal = None
    assert (await call(asked.request_raw, "GET", "/ISAPI/some")).status_code == 401


async def test_a_device_out_of_reach(serve: Serve) -> None:
    """The one error of no answer; what it has is nothing."""
    fake = bare()
    server = await serve(fake)
    port = server.port
    await server.close()
    asked = ISAPIClient(f"127.0.0.1:{port}", username="operator", ssl=True, verify_ssl=False)
    assert (asked.port, asked.base_url) == (port, f"https://127.0.0.1:{port}")
    with pytest.raises(ISAPIConnectionError, match=r"Cannot connect to 127\.0\.0\.1"):
        await call(asked.request_raw, "GET", MOTION)
    assert await call(asked.get_capabilities) == isapi.DeviceCapabilities()
    assert asked.get_rtsp_url(include_credentials=False) == "rtsps://127.0.0.1:554/Streaming/Channels/101"
    assert asked.get_rtsp_url(2, 2) == "rtsps://operator:@127.0.0.1:554/Streaming/Channels/202"


async def test_dictionaries(serve: Serve, monkeypatch: pytest.MonkeyPatch) -> None:
    """Sent and read as xmltodict has them, needed for nothing else."""
    fake = bare(**{"/ISAPI/some": (200, "<a x='1'><b>2</b><b/></a>"), "/ISAPI/text": (200, "words")})
    asked = await client(serve, fake)
    assert await call(asked.custom_request, "get", "/ISAPI/some") == {"a": {"@x": "1", "b": ["2", None]}}
    assert await call(asked.custom_request, "get", "/ISAPI/text") == {"raw": "words"}
    await call(asked.custom_request, "put", "/ISAPI/some", "<a><b>3</b></a>")
    assert "<a><b>3</b></a>" in fake.writes[-1][2]
    assert await call(asked.custom_request, "GET", f"{STREAMS}/101/picture") == {
        "raw_bytes": True,
        "length": len(await call(asked.get_snapshot, 1, 1, 640, 360)),
    }
    fake.overrides[f"{STREAMS}/101/picture"] = (200, "<no/>")
    with pytest.raises(ISAPIError, match="snapshot"):
        await call(asked.get_snapshot)
    monkeypatch.setitem(sys.modules, "xmltodict", None)
    with pytest.raises(MissingExtra, match=r"aiohikvision\[shim\]"):
        await call(asked.custom_request, "GET", "/ISAPI/some")
    assert (await call(asked.request_raw, "GET", "/ISAPI/some")).ok


@pytest.mark.parametrize(
    ("status", "error"),
    [(403, ISAPIAuthError), (404, ISAPINotFoundError), (500, ISAPIError)],
)
async def test_the_error_of_a_status(serve: Serve, status: int, error: type[ISAPIError]) -> None:
    """Of a request, and of a restart."""
    fake = bare()
    answering(fake, "/ISAPI/System/reboot", status, "")
    asked = await client(serve, fake)
    with pytest.raises(error) as raised:
        await call(asked.reboot)
    assert (type(raised.value), raised.value.status_code) == (error, status)


async def test_who_the_device_is(serve: Serve) -> None:
    """Read once, and again when the answer was not it."""
    info = "/ISAPI/System/deviceInfo"
    fake = bare()
    asked = await client(serve, fake)
    await call(asked.request_raw, "GET", MOTION)
    fake.overrides[info] = (200, "<html/>")
    assert await call(asked.get_device_type) == "Camera"
    del fake.overrides[info]
    said = await call(asked.get_device_info)
    read = len(fake.requests)
    assert (asked.get_device_serial(), asked.get_device_name(), asked.get_device_model()) == (
        said["serialNumber"],
        said["deviceName"],
        said["model"],
    )
    assert asked.get_firmware_version() == said["firmwareVersion"]
    assert len(fake.requests) == read


async def test_what_the_device_has(serve: Serve) -> None:
    """Counted once; what it refuses, it has not."""
    fake = bare(
        **{
            HOLIDAYS: (200, "<HolidayList/>"),
            OUTPUTS: (200, "<L><IOOutputPort><id>1</id></IOOutputPort></L>"),
            INPUTS: (200, "words"),
            "/ISAPI/ContentMgmt/Storage": (404, ""),
            "/ISAPI/Event/notification/httpHosts": (404, ""),
        }
    )
    asked = await client(serve, fake)
    has = await call(asked.get_capabilities)
    assert has == isapi.DeviceCapabilities(
        support_holiday_mode=True, support_io_outputs=True, num_io_outputs=1
    )
    assert asked.get_capabilities() is has
    assert await call(asked.get_storage_devices) == []
    assert await call(asked.get_alarm_server_info) == isapi.AlarmServerInfo()


async def test_the_disks_and_where_events_go(serve: Serve) -> None:
    """The sizes in bytes; the first address."""
    fake = bare(
        **{
            "/ISAPI/ContentMgmt/Storage": (
                200,
                "<storage><hddList><hdd><id>1</id><capacity>2</capacity><freeSpace>?</freeSpace></hdd></hddList>"
                "<nasList><nas><id>9</id><nasName>N</nasName><ipAddress>192.0.2.20</ipAddress></nas></nasList></storage>",
            ),
            "/ISAPI/Event/notification/httpHosts": (
                200,
                "<L><HttpHostNotification><url>/x</url><protocolType>HTTP</protocolType>"
                "<hostName>server.example</hostName><portNo>8080</portNo></HttpHostNotification></L>",
            ),
        }
    )
    asked = await client(serve, fake)
    disk, share = await call(asked.get_storage_devices)
    assert (disk.name, disk.type, disk.capacity, disk.free_space) == ("HDD 1", "HDD", 2 * 1024**2, None)
    assert (share.name, share.type, share.ip_address, share.status) == ("N", "NAS", "192.0.2.20", "unknown")
    assert await call(asked.get_alarm_server_info) == isapi.AlarmServerInfo(
        "HTTP", "server.example", 8080, "/x"
    )


async def test_the_streams(serve: Serve) -> None:
    """Those listed, else two of each camera of a recorder, else none."""
    fake = FakeIsapiDevice("nvr")
    asked = await client(serve, fake)
    assert {stream.type_id for stream in await call(asked.get_streaming_channels)} >= {1}
    proxied = "/ISAPI/ContentMgmt/InputProxy/channels"
    fake.overrides |= {
        STREAMS: (404, ""),
        proxied: (200, "<L><InputProxyChannel><id>3</id></InputProxyChannel><InputProxyChannel/></L>"),
    }
    (found,) = await call(asked.get_cameras)
    assert (found.id, found.name, [stream.id for stream in found.streams]) == (3, "Channel 3", ["301", "302"])
    fake.overrides[proxied] = (404, "")
    assert await call(asked.get_cameras) == []


async def test_the_ports(serve: Serve) -> None:
    """The device's own, and those of a recorder's cameras with where they are."""
    status = (
        "<L><IOPortStatus><ioPortID>203</ioPortID><ioPortType>input</ioPortType><ioState>active</ioState>"
        "</IOPortStatus><IOPortStatus/></L>"
    )
    fake = bare(
        **{
            OUTPUTS: (200, "<L><IOOutputPort><id>1</id></IOOutputPort><IOOutputPort/></L>"),
            INPUTS: (200, "<L><IOInputPort><id>1</id><inputName>Gate</inputName></IOInputPort></L>"),
            "/ISAPI/ContentMgmt/IOProxy/outputs": (
                200,
                "<L><IOProxyOutputPort><id>203</id></IOProxyOutputPort>"
                "<IOProxyOutputPort><id>x</id></IOProxyOutputPort></L>",
            ),
            "/ISAPI/ContentMgmt/IOProxy/inputs": (404, ""),
            "/ISAPI/ContentMgmt/IOProxy/status": (200, status),
            "/ISAPI/System/IO/status": (200, status),
            f"{OUTPUTS}/1/status": (200, "<S><ioState>active</ioState></S>"),
            f"{INPUTS}/1/status": (200, "<S/>"),
        }
    )
    asked = await client(serve, fake)
    assert await call(asked.get_output_ports) == [isapi.OutputPort("1", "Output 1")]
    assert await call(asked.get_input_ports) == [isapi.InputPort("1", "Gate")]
    assert await call(asked.get_output_ports, proxy=True) == [
        isapi.OutputPort("203", "Output 203", 2, 3),
        isapi.OutputPort("x", "Output x"),
    ]
    assert await call(asked.get_input_ports, proxy=True) == []
    assert await call(asked.get_io_status) == [isapi.IOPortState("203", "input", active=True)]
    assert await call(asked.get_io_status, proxy=True) == [
        isapi.IOPortState("203", "input", active=True, channel=2, channel_port=3)
    ]
    assert await call(asked.get_output_state, "1")
    with pytest.raises(ISAPIError, match="No ioState"):
        await call(asked.get_input_active, "1")
    assert not await call(asked.get_output_state, "7")
    with pytest.raises(ValueError, match="Not the ID"):
        isapi.split_proxy_port_id("3")


async def test_an_output_switched(serve: Serve) -> None:
    """Done unless the device says otherwise, whatever the status."""
    trigger = f"{OUTPUTS}/1/trigger"
    fake = bare()
    answering(fake, trigger, 200, DONE)
    asked = await client(serve, fake)
    assert (await call(asked.set_output_active, "1", True)).success
    assert "<outputState>high</outputState>" in fake.writes[-1][2]
    answering(fake, trigger, 200, "")
    assert (await call(asked.set_output_active, "1", False)).success
    for status in (200, 403):
        answering(fake, trigger, status, refusal("notSupport"))
        with pytest.raises(ISAPIError, match="Cannot set output 1: notSupport"):
            await call(asked.set_output_state, "1", True)
    answering(fake, trigger, 403, refusal("lowPrivilege"))
    with pytest.raises(ISAPIAuthError, match="Insufficient permissions"):
        await call(asked.set_output_active, "1", True)


async def test_a_detection_switched(serve: Serve) -> None:
    """Its switch alone; nothing sent when it is already so, or has none."""
    document = "<M><enabled>TRUE</enabled><Region><enabled>false</enabled></Region></M>"
    fake = bare(**{MOTION: (200, document)})
    asked = await client(serve, fake)
    assert await call(asked.get_detection_enabled, "motionDetection")
    assert (await call(asked.set_detection_enabled, "motionDetection", True)).success
    assert fake.writes == []
    await call(asked.set_detection_enabled, "motionDetection", False)
    assert fake.writes[-1][2] == document.replace("TRUE", "false")
    fake.overrides[MOTION] = (200, "<M/>")
    with pytest.raises(ISAPIError, match="No enabled"):
        await call(asked.get_detection_enabled, "motionDetection")
    with pytest.raises(ISAPIError, match="Cannot set motionDetection: pathNotFound"):
        await call(asked.set_event_enabled, "motionDetection", 1, True)
    with pytest.raises(ISAPIError, match="Unknown event type"):
        asked.set_event_enabled("nothing", 1, True)
    with pytest.raises(ValueError, match="Unknown detection"):
        asked.get_detection_enabled("nothing")


async def test_an_input_armed(serve: Serve) -> None:
    """Read and written by its own document."""
    fake = bare(**{f"{INPUTS}/1": (200, "<P><enabled>false</enabled></P>")})
    asked = await client(serve, fake)
    assert not await call(asked.get_input_enabled, "1")
    assert (await call(asked.set_input_enabled, "1", True)).success
    assert fake.writes[-1][2] == "<P><enabled>true</enabled></P>"


async def test_the_detections_of_every_channel(serve: Serve) -> None:
    """Those it cannot read are left out; a refused account ends it."""
    fake = bare(**{STREAMS: (200, "<L><StreamingChannel><id>101</id></StreamingChannel></L>")})
    asked = await client(serve, fake)
    states = await call(asked.get_event_states)
    assert ("motionDetection_1", 1) in {(state.id, state.channel) for state in states}
    fake.password = "changed"  # noqa: S105  # of the fake
    again = ISAPIClient("127.0.0.1", asked.port, fake.username, "another")
    again.get_cameras = lambda: [isapi.CameraInfo(1, "Yard")]  # type: ignore[method-assign]
    with pytest.raises(ISAPIAuthError):
        await call(again.get_event_states)


async def test_an_account_refused_once(serve: Serve) -> None:
    """One that worked is tried again later: no answer for now, not a wrong password."""
    fake = bare()
    asked = await client(serve, fake)
    assert (await call(asked.request_raw, "GET", MOTION)).ok
    fake.password = "changed"  # noqa: S105  # of the fake
    with pytest.raises(ISAPIConnectionError):
        await call(asked.request_raw, "GET", MOTION)


async def test_the_holidays(serve: Serve) -> None:
    """The one asked for, or the first; the others as they were."""
    listed = (
        "<L><holiday/><holiday><id>1</id><enabled>false</enabled><holidayMode>date</holidayMode><holidayDate>"
        "<startDate>2026-01-01</startDate><endDate>2026-01-02</endDate></holidayDate></holiday>"
        "<holiday><id>2</id><enabled>false</enabled><holidayName>N</holidayName><holidayMode>week</holidayMode>"
        "</holiday></L>"
    )
    fake = bare(**{HOLIDAYS: (200, listed)})
    asked = await client(serve, fake)
    assert await call(asked.get_holidays) == [
        isapi.Holiday("1", "Holiday 1", enabled=False, mode="date", start="2026-01-01", end="2026-01-02"),
        isapi.Holiday("2", "N", enabled=False, mode="week"),
    ]
    assert not await call(asked.get_holiday_mode_enabled)
    assert (await call(asked.set_holiday_enabled, 2, True)).success
    assert fake.writes[-1][2].count("<id>2</id><enabled>true</enabled>") == 1
    assert (await call(asked.set_holiday_enabled, 1, False)).success
    assert len(fake.writes) == 1
    assert (await call(asked.set_holiday_enabled, 9, True)).sub_status == "pathNotFound"
    await call(asked.set_holiday_mode_enabled, True)  # the first has no switch
    assert len(fake.writes) == 1
    fake.overrides[HOLIDAYS] = (200, listed.replace("<holiday/>", ""))
    fake.documents.clear()
    await call(asked.set_holiday_mode_enabled, True)
    assert "<id>1</id><enabled>true</enabled>" in fake.writes[-1][2]
    fake.overrides[HOLIDAYS] = (403, refusal("invalidOperation"))
    assert await call(asked.get_holidays) == []
    await call(asked.set_holiday_mode_enabled, True)
    with pytest.raises(ISAPINotSupportedError):
        await call(asked.set_holiday_enabled, 1, True)


@pytest.mark.parametrize(
    ("answer", "error", "words"),
    [
        ((403, refusal("lowPrivilege")), ISAPIAuthError, "Insufficient"),
        ((500, refusal("deviceError")), ISAPIError, "status 500"),
        ((200, "words"), ISAPIError, "Invalid XML"),
    ],
)
async def test_a_document_that_cannot_be_read(
    serve: Serve, answer: tuple[int, str], error: type[ISAPIError], words: str
) -> None:
    """The error says why."""
    asked = await client(serve, bare(**{MOTION: answer}))
    with pytest.raises(error, match=words):
        await call(asked.get_detection_enabled, "motionDetection")


async def test_a_document_in_another_encoding(serve: Serve) -> None:
    """It could not be sent back as it was: an error."""
    fake = bare()
    fake.responders[MOTION] = lambda *_: web.Response(body=b"<a>\xff</a>")
    asked = await client(serve, fake)
    with pytest.raises(ISAPIError, match="Invalid XML"):
        await call(asked.get_detection_enabled, "motionDetection")


# --------------------------------------------------------------- the picture


async def pictured(
    serve: Serve, rules: dict[tuple[Feature, Feature], str] | None = None
) -> tuple[ISAPIClient, Camera, FakeIsapiDevice]:
    """Make the client of a camera with image settings."""
    fake = bare(**{f"{ROOT}/capabilities": (200, CAPABILITIES)})
    camera = Camera(rules=rules)
    camera.install(fake)
    return await client(serve, fake), camera, fake


async def test_the_settings_of_the_picture(serve: Serve) -> None:
    """With their values, or the defaults of a device that does not give them."""
    asked, _, fake = await pictured(serve)
    settings = {setting.path: setting for setting in await call(asked.get_image_settings)}
    values = await call(asked.get_image_values)
    assert settings["Color/brightnessLevel"].value == values["Color/brightnessLevel"]
    assert settings["BLC/BLCMode"].linked_enabled_path == "BLC/enabled"
    assert "BLC/enabled" not in settings
    del fake.responders[ROOT]
    fake.overrides[ROOT] = (404, "")
    assert await call(asked.get_image_settings)
    fake.overrides |= {
        "/ISAPI/Image/channels": (200, "<L><ImageChannel><id>1</id></ImageChannel></L>"),
        "/ISAPI/ContentMgmt/ImageProxy/channels": (404, ""),
    }
    assert await call(asked.get_image_channels) == [image.ImageChannelInfo(1)]
    with pytest.raises(ISAPINotSupportedError):
        await call(asked.get_image_channels, proxy=True)


async def test_room_made_for_a_setting(serve: Serve) -> None:
    """What is in its way goes off first, and is told."""
    asked, camera, _ = await pictured(serve, rules=PER_DIRECTION)
    done = await call(asked.set_image_setting, "WDR/mode", "open")
    assert (done.success, done.also_changed) == (True, {"HLC/enabled": "false"})
    assert len(camera.puts) >= 2


async def test_no_room_to_make(serve: Serve) -> None:
    """A refusal without a cure, one whose cause is off already, and a cause that stays on."""
    asked, camera, _ = await pictured(serve)
    for code in ("badParameters", "WDRNotDisable"):
        camera.refusals[ROOT] = [(403, code)]
        failed = await call(asked.set_image_setting, "Color/brightnessLevel", "40")
        assert (failed.success, failed.sub_status, failed.also_changed) == (False, code, {})
    camera.refusals[ROOT] = [(403, "HLCNotDisable"), (500, "deviceError")]
    failed = await call(asked.set_image_setting, "Color/brightnessLevel", "40")
    assert (failed.sub_status, failed.also_changed) == ("deviceError", {})
    camera.refusals[ROOT] = [(403, "HLCNotDisable")]
    asked.put_image_settings, kept = (  # type: ignore[method-assign]
        lambda changes, *where: _lost() if "HLC/enabled" in changes else kept(changes, *where),
        asked.put_image_settings,
    )
    with pytest.raises(ISAPIConnectionError) as lost:
        await call(asked.set_image_setting, "Color/brightnessLevel", "40")
    assert lost.value.also_changed == {"HLC/enabled": "false"}


def _lost() -> ImageWriteResult:
    raise ISAPIConnectionError


async def test_room_made_twice_at_most(serve: Serve) -> None:
    """A device that goes on refusing is believed."""
    asked, camera, _ = await pictured(serve)
    camera.refusals[ROOT] = [(403, "HLCNotDisable")]
    attempts = iter(["HLCNotDisable", "BLCNotDisable", "WDRNotDisable"])
    camera.refusals[ROOT] = []
    failed = await call(
        lambda: asked._making_room(
            lambda: ImageWriteResult(success=False, status_code=403, sub_status=next(attempts)),
            "Color/brightnessLevel",
            1,
            proxy=False,
        )
    )
    assert failed.sub_status == "WDRNotDisable"
    assert failed.also_changed == {"HLC/enabled": "false", "BLC/enabled": "false"}


async def test_a_choice_with_its_switch(serve: Serve) -> None:
    """Off by its off option, the device's own or not; on with any other; alone without a switch."""
    asked, camera, _ = await pictured(serve)
    settings = {setting.path: setting for setting in await call(asked.get_image_settings)}
    blc = settings["BLC/BLCMode"]
    assert (await call(asked.set_image_linked_setting, blc, "close")).success
    assert "<enabled>false</enabled>" in camera._span("BLC").group()
    assert (await call(asked.set_image_linked_setting, blc, "UP")).success
    assert "<BLCMode>UP</BLCMode>" in camera._span("BLC").group()
    added = ImageSetting(
        "BLC/BLCMode", ImageSettingType.SELECT, linked_enabled_path="BLC/enabled", off_value="OFF"
    )
    assert (await call(asked.set_image_linked_setting, added, "off")).success
    assert "OFF" not in camera._span("BLC").group()
    plain = settings["Color/brightnessLevel"]
    assert (await call(asked.set_image_linked_setting, plain, "40")).success


async def test_a_camera_that_takes_sections_alone(serve: Serve) -> None:
    """The section of the changes is written instead, when they have one, and it is there."""
    asked, camera, fake = await pictured(serve)
    section = f"{ROOT}/BLC"
    change = {"BLC/enabled": "false"}

    def refuse() -> None:
        camera.refusals[ROOT] = [(403, "notSupport")]

    refuse()
    assert (await call(asked.put_image_settings, change)).success
    refuse()
    assert (await call(asked.put_image_setting_with_enable, "BLC/enabled", "BLC/BLCMode", "UP")).success
    for mixed in ({**change, "Color/brightnessLevel": "40"}, {"enabled": "true", **change}):
        refuse()
        assert (await call(asked.put_image_settings, mixed)).sub_status == "notSupport"
    del fake.responders[section]
    for answer, said in (
        ((404, ""), "subEndpointGetFailed"),
        ((200, "words"), "invalidResponse"),
        ((200, "<BLC/>"), "pathNotFoundInSubEndpoint"),
    ):
        fake.overrides[section] = answer
        refuse()
        assert (await call(asked.put_image_settings, change)).sub_status == said
    assert (await call(asked.put_image_settings, {"No/where": "1"})).sub_status == "pathNotFound"


def test_the_settings_of_a_document() -> None:
    """What each element allows; the first of a list, and what says nothing left out."""
    document = (
        '<C><id opt="1,2">1</id><S><enabled opt="true,false">true</enabled><mode opt="a,CLOSE">a</mode>'
        '<other opt="b,close"/></S><N><n min="0" max="9.5">3</n><n min="0" max="1"/><w min="a" max="b"/>'
        '<e opt=""/></N><ImageFlip><enabled opt="true,false"/><ImageFlipStyle opt="LEFTRIGHT"/></ImageFlip>'
        '<T><enabled opt="true,false"/></T></C>'
    )
    settings = {each.path: each for each in image.parse_image_capabilities(document)}
    assert list(settings) == ["S/mode", "S/other", "N/n", "ImageFlip/ImageFlipStyle", "T/enabled"]
    assert (settings["S/mode"].value, settings["S/mode"].off_value_written) == ("a", True)
    assert (settings["N/n"].min_value, settings["N/n"].max_value, settings["N/n"].value) == (0, 9.5, "3")
    flip = settings["ImageFlip/ImageFlipStyle"]
    assert (flip.options, flip.off_value, flip.off_value_written) == (["OFF", "LEFTRIGHT"], "OFF", False)
    off = image.parse_image_capabilities(document, "<C><S><enabled>false</enabled></S></C>")
    assert off[0].value == "CLOSE"
    on = image.parse_image_capabilities(
        document, "<C><S><enabled>true</enabled><mode>a</mode><mode>b</mode></S></C>"
    )
    assert on[0].value == "a"
    with pytest.raises(ParseError):
        image.parse_image_values(b"words")


def test_a_switch_and_its_mode() -> None:
    """The mode added after the switch when the document lacks it; nothing without the switch."""
    set_both = image.apply_enable_and_mode
    off = "<B><enabled>false</enabled></B>"
    assert set_both(off, "enabled", "BLCMode", "UP") == "<B><enabled>true</enabled><BLCMode>UP</BLCMode></B>"
    assert set_both("<B/>", "enabled", "BLCMode", "UP") is None


def test_the_channels_of_a_document() -> None:
    """A list, or one; without a number, left out."""
    one = "<ImageChannel><id>2</id><enabled>false</enabled><videoInputID>4</videoInputID></ImageChannel>"
    assert image.parse_image_channels(one) == [image.ImageChannelInfo(2, enabled=False, input_port=4)]
    assert len(image.parse_image_channels(f"<L>{one}{one}<ImageChannel/></L>")) == 1


def test_how_a_write_went() -> None:
    """In the device's words, else in pyHik's."""
    read = image.parse_response_status
    assert read(b" ", 200) == ImageWriteResult(success=True, status_code=200, sub_status="ok")
    assert read(b"words", 200).sub_status == "invalidResponse"
    assert read(DONE.encode(), 200).success
    assert not read(DONE.encode(), 500).success
    restart = read(b"<R><statusCode>7</statusCode><subStatusCode>rebootRequired</subStatusCode></R>", 200)
    assert (restart.success, restart.sub_status) == (True, "rebootRequired")
    assert read(b"<html/>", 500).error_description == "HTTP 500"
    assert "permission denied" in read(b"<html/>", 403).error_description
    assert read(refusal("HLCMutexWDROrDehaze").encode(), 403).error_description.startswith("WDR or defog")
    assert isapi.parse_sub_status(refusal("busy")) == "busy"
    assert isapi.parse_sub_status(b"<html/>") == isapi.parse_sub_status("words") == ""
