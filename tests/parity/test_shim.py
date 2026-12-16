"""The stand-ins of ``aiohikvision.shim`` answer as the libraries they stand for, on the same fakes.

Each test makes the original and its stand-in with the same arguments, calls both the same way and
compares what they give and what they write. They carry no row of the feature table: the other
parity tests compare what the library itself does.
"""

from __future__ import annotations

import asyncio
import base64
import gc
import inspect
import json
from contextlib import aclosing, asynccontextmanager
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, Final

import pytest
from aiohttp import web

from aiohikvision.services.intercom.indoor import ALARM_PATH, RELAY_STATUS_PATH, SCENE_PATH
from aiohikvision.shim import hikaxpro as our_hikaxpro
from aiohikvision.shim import pyhik as our_package
from aiohikvision.shim.hikconnect import api as our_hikconnect
from aiohikvision.shim.hikconnect import exceptions as our_errors
from aiohikvision.shim.hikconnect import push as our_push
from aiohikvision.shim.hikconnect import redact as our_redact
from aiohikvision.shim.hikconnect import talk as our_talk
from aiohikvision.shim.hikvision import api as our_hikvision
from aiohikvision.shim.pyhik import constants as our_constants
from aiohikvision.shim.pyhik import hikvision as our_pyhik
from aiohikvision.shim.pyhik import isapi as our_isapi
from tests.cloud.test_app_video import CODE, encrypt, packets, pictures
from tests.fakes import FakeAppCloud, FakeIsapiDevice, FakePushServer, FakeStreamServer, FakeTalkServer, video
from tests.fakes.app_cloud import SERIAL, device_entry, encrypted_picture
from tests.fakes.app_servers import encryption_extension, media_head, public_key, rtp
from tests.fakes.isapi import event_xml, xml_part
from tests.isapi.services.test_image_conflicts import CAPABILITIES as IMAGE_CAPABILITIES
from tests.isapi.services.test_image_conflicts import MUTEX_WITH_WDR, PER_DIRECTION
from tests.isapi.services.test_image_conflicts import ROOT as IMAGE_ROOT
from tests.isapi.services.test_image_conflicts import Camera as ImageCamera
from tests.isapi.test_indoor_station import indoor_station, relay_page
from tests.parity import test_hikaxpro as hikaxpro
from tests.parity import test_hikvision as hikvision
from tests.parity import test_pyhik as pyhik
from tests.parity._harness import load, writes, xml_differences

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable

    from tests.parity.conftest import Serve

pytestmark = [
    pytest.mark.parity,
    pytest.mark.filterwarnings("ignore:Inheritance class _HikConnectClient:DeprecationWarning"),
]

PROFILES: Final = ("camera_g2", "camera_g3", "camera_noio", "nvr", "door_station")
WAIT: Final = 30.0


# ------------------------------------------------------------------- pyHik


@asynccontextmanager
async def cameras(fake: FakeIsapiDevice, port: int | None) -> AsyncIterator[tuple[Any, Any]]:
    """Give pyHik's camera and its stand-in's."""
    async with pyhik.camera(fake, port) as theirs:
        ours = await pyhik.call(our_pyhik.HikCamera, "127.0.0.1", port, fake.username, fake.password)
        yield theirs, ours
        await pyhik.call(ours.disconnect)
    del ours
    gc.collect()


def states(camera: Any) -> dict[str, list[tuple[bool, int]]]:
    """Return how each event stands, without the time."""
    return {
        name: sorted((entry[0], entry[1]) for entry in entries)
        for name, entries in camera.current_event_states.items()
    }


@pytest.mark.parametrize("profile", PROFILES)
async def test_pyhik_reads_the_same_device(serve: Serve, profile: str) -> None:
    """The same id, names, events, channels, addresses and pictures."""
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    async with cameras(fake, server.port) as both:
        for name in (
            *("get_id", "get_name", "get_type", "current_motion_detection_state", "auth_failed"),
            *("device_model", "firmware_version", "firmware_build", "serial_number", "mac_address"),
            *("stream_connected", "stream_auth_failed", "host"),
        ):
            theirs, ours = (getattr(camera, name) for camera in both)
            assert ours == theirs, name
        assert states(both[1]) == states(both[0])
        asked: tuple[Callable[[Any], Any], ...] = (
            lambda camera: camera.get_channels(),
            lambda camera: camera.get_event_triggers(),
            lambda camera: camera.get_event_triggers({"center", "HTTP", "record", "email", "beep"}),
            lambda camera: camera.get_snapshot(),
            lambda camera: camera.get_stream_url(2, stream_type=2),
            lambda camera: camera.get_stream_url(protocol="http"),
            lambda camera: camera.get_motion_detection(),
        )
        for number, ask in enumerate(asked):
            theirs, ours = [await pyhik.call(ask, camera) for camera in both]
            assert ours == theirs, number


def test_pyhik_names_the_events_the_same() -> None:
    """The entities of an application are named after them."""
    assert our_constants.SENSOR_MAP == pyhik.pyhik("constants").SENSOR_MAP
    assert our_constants.VALID_NOTIFICATION_METHODS == pyhik.pyhik("constants").VALID_NOTIFICATION_METHODS


@pytest.mark.parametrize(
    "said",
    [
        {"deviceID": "48"},
        {"deviceID": "48", "macAddress": "00-00-5E-00-53-AB"},
        {"deviceID": "48", "serialNumber": "N/A"},
        {"deviceID": "48", "serialNumber": "00000000"},
        {"serialNumber": "DS-TEST0123", "macAddress": "00:00:00:00:00:00"},
        {"deviceID": "0123456789a"},
    ],
)
async def test_pyhik_gives_the_same_id(serve: Serve, said: dict[str, str]) -> None:
    """A device with a short id, or none, gets pyHik's made from its serial and its MAC."""
    facts = {"deviceName": "Yard", "serialNumber": "DS-TEST0123", "macAddress": "00:00:5e:00:53:ab", **said}
    elements = "".join(f"<{name}>{value}</{name}>" for name, value in facts.items())
    fake = FakeIsapiDevice(
        "camera_g2", overrides={"/ISAPI/System/deviceInfo": (200, f"<DeviceInfo>{elements}</DeviceInfo>")}
    )
    server = await serve(fake)
    async with cameras(fake, server.port) as (theirs, ours):
        assert ours.get_id == theirs.get_id
        assert (ours.serial_number, ours.mac_address) == (theirs.serial_number, theirs.mac_address)


async def test_pyhik_tells_the_same_events(serve: Serve) -> None:
    """The same callbacks, with the same key, when the stream opens and when motion turns on and off."""

    def over() -> bytes:
        now = datetime.now(UTC).isoformat()
        return xml_part(event_xml("VMD", "inactive", when=now))

    fake = FakeIsapiDevice("camera_g2", stream_parts=[pyhik.motion, over], stream_gap=0.3, stream_hold=1)
    server = await serve(fake)
    told: list[list[tuple[str, bool, bool]]] = [[], []]
    async with cameras(fake, server.port) as both:
        for camera, heard in zip(both, told, strict=True):
            sensor = f"{camera.get_id}.Motion.1"

            def say(key: str, camera: Any = camera, heard: list[tuple[str, bool, bool]] = heard) -> None:
                heard.append((key, camera.stream_connected, camera.fetch_attributes("Motion", 1)[0]))

            camera.add_update_callback(say, sensor)
            await pyhik.call(camera.start_stream)
        async with asyncio.timeout(WAIT):
            while any(len(heard) < 3 for heard in told):  # noqa: ASYNC110  # threads fill them
                await asyncio.sleep(0.02)
        theirs, ours = (camera.fetch_attributes("Motion", 1) for camera in both)
        assert [type(each) for each in ours] == [type(each) for each in theirs]
        assert (ours[0], ours[1], ours[2], ours[4]) == (theirs[0], theirs[1], theirs[2], theirs[4])
    assert told[1][:3] == told[0][:3]


@pytest.mark.parametrize("profile", PROFILES)
async def test_pyhik_switches_the_motion_detection_the_same(serve: Serve, profile: str) -> None:
    """The same document written to the same path."""
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    async with cameras(fake, server.port) as both:
        if both[0].current_motion_detection_state is None:
            pytest.skip("no motion detection")
        written = []
        for camera in both:
            await pyhik.call(camera.disable_motion_detection)
            assert camera.current_motion_detection_state is False
            written.append(writes(fake))
    (their_path, their_body), (our_path, our_body) = written[0][0], written[1][0]
    assert our_path == their_path
    assert xml_differences(our_body, their_body) == []


@pytest.mark.parametrize("profile", PROFILES)
async def test_pyhik_lists_the_same_channels(serve: Serve, profile: str) -> None:
    """``get_video_channels`` gives the same ones."""
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    theirs, ours = [
        await pyhik.call(module.get_video_channels, "127.0.0.1", server.port, fake.username, fake.password)
        for module in (pyhik.pyhik(), our_pyhik)
    ]
    assert [(each.id, each.name, each.enabled) for each in ours] == [
        (each.id, each.name, each.enabled) for each in theirs
    ]


# --------------------------------------------------------------- hikvision


def _public(owner: Any) -> dict[str, inspect.Signature | None]:
    """Return the public names of a module or a class, the functions with what they take."""
    found: dict[str, inspect.Signature | None] = {}
    for name, value in vars(owner).items():
        function = value.__func__ if isinstance(value, staticmethod | classmethod) else value
        if not name.startswith("_"):
            found[name] = inspect.signature(function) if inspect.isfunction(function) else None
    return found


def _takes(signature: inspect.Signature | None) -> list[tuple[str, object]]:
    """Return the names and the defaults of what a function takes."""
    return [(name, each.default) for name, each in signature.parameters.items()] if signature else []


THREAD_OF_PYHIK: Final = {"alert_stream", "process_stream", "update_stale", "watchdog_handler"}
"""The steps of the thread that reads pyHik's alert stream: no one else calls them."""


def test_pyhik_leaves_no_method_out() -> None:
    """Every public name, and every method with the same arguments."""
    assert {name for name in pyhik.pyhik("__init__").__all__ if not hasattr(our_package, name)} == set()
    for theirs, ours in (
        (pyhik.pyhik("isapi").ISAPIClient, our_isapi.ISAPIClient),
        (pyhik.pyhik().HikCamera, our_pyhik.HikCamera),
    ):
        missing = []
        for name, signature in _public(theirs).items():
            if name not in THREAD_OF_PYHIK:
                mine = _public(ours).get(name, False)
                same = isinstance(mine, inspect.Signature) and [each for each, _ in _takes(mine)] == [
                    each for each, _ in _takes(signature)
                ]
                if mine is False or (signature is not None and not same):
                    missing.append(name)
        assert missing == []


@asynccontextmanager
async def clients(fake: FakeIsapiDevice, port: Any) -> AsyncIterator[tuple[Any, Any]]:
    """Make pyHik's ``ISAPIClient`` and the stand-in for it."""
    asked = ("127.0.0.1", port, fake.username, fake.password)
    with pyhik.pyhik("isapi").ISAPIClient(*asked) as theirs, our_isapi.ISAPIClient(*asked) as ours:
        yield theirs, ours


async def _told(client: Any, method: str, *asked: object) -> str:
    """Return what a method gives, or the error it raises with what the device said, in words."""
    try:
        return repr(await asyncio.to_thread(getattr(client, method), *asked))
    except Exception as err:  # noqa: BLE001  # whatever it raises is compared
        said = getattr(err, "status_code", None), getattr(err, "sub_status", None)
        return f"{type(err).__name__} {said} {getattr(err, 'also_changed', None)}"


READS: Final[tuple[tuple[Any, ...], ...]] = (
    ("get_device_info",),
    ("get_device_serial",),
    ("get_device_name",),
    ("get_device_model",),
    ("get_device_type",),
    ("get_firmware_version",),
    ("get_capabilities",),
    ("get_storage_devices",),
    ("get_alarm_server_info",),
    ("get_streaming_channels",),
    ("get_cameras",),
    ("get_output_ports",),
    ("get_output_ports", True),
    ("get_input_ports",),
    ("get_input_ports", True),
    ("get_io_status",),
    ("get_io_status", True),
    ("get_output_active", "1"),
    ("get_input_active", "1"),
    ("get_output_state", "1"),
    ("get_input_enabled", "1"),
    ("get_holidays",),
    ("get_holiday_mode_enabled",),
    ("get_event_states",),
    ("get_detection_enabled", "motionDetection"),
    ("get_detection_enabled", "nothing"),
    ("get_snapshot",),
    ("get_snapshot", 2, 1, 640, 360),
    ("get_rtsp_url",),
    ("get_rtsp_url", 2, 2, False),
    ("get_image_channels",),
    ("get_image_channels", True),
    ("get_image_settings",),
    ("get_image_settings", 1, True),
    ("get_image_values",),
    ("custom_request", "get", "/ISAPI/System/time"),
    ("custom_request", "GET", "/ISAPI/nothing"),
)


@pytest.mark.parametrize("profile", PROFILES)
async def test_pyhik_client_reads_the_same(serve: Serve, profile: str) -> None:
    """Every read of ``ISAPIClient``, on each kind of device."""
    fake = FakeIsapiDevice(
        profile,
        ignore_case=True,
        overrides={
            "/ISAPI/System/IO/status": (200, pyhik.IO_STATUS),
            "/ISAPI/System/Holidays": (200, pyhik.HOLIDAYS),
        },
    )
    server = await serve(fake)
    async with clients(fake, server.port) as both:
        for method, *asked in READS:
            theirs, ours = [await _told(client, method, *asked) for client in both]
            assert ours == theirs, (method, asked)


ANSWERS: Final = (
    (404, ""),
    (403, ""),
    (403, "<ResponseStatus><subStatusCode>notSupport</subStatusCode></ResponseStatus>"),
    (403, "<ResponseStatus><subStatusCode>invalidOperation</subStatusCode></ResponseStatus>"),
    (500, "<ResponseStatus><subStatusCode>deviceError</subStatusCode></ResponseStatus>"),
    (501, "<html></html>"),
    (200, "not XML"),
    (200, "<Nothing/>"),
)


@pytest.mark.parametrize("answer", ANSWERS)
async def test_pyhik_client_takes_a_refusal_the_same(serve: Serve, answer: tuple[int, str]) -> None:
    """The same error, or the same answer without one, for each read a device refuses."""
    fake = FakeIsapiDevice("camera_g2", ignore_case=True)
    server = await serve(fake)
    async with clients(fake, server.port) as both:
        for client in both:
            await asyncio.to_thread(client.get_device_info)
        unlisted = (
            "/ISAPI/System/Holidays",
            "/ISAPI/System/IO/status",
            "/ISAPI/System/IO/outputs/1/status",
            "/ISAPI/Image/channels",
        )
        fake.overrides = dict.fromkeys([*fake._index, *unlisted], answer)
        for method, *asked in READS:
            theirs, ours = [await _told(client, method, *asked) for client in both]
            assert ours == theirs, (method, asked)


WRITES: Final[tuple[tuple[Any, ...], ...]] = (
    ("set_output_active", "1", True),
    ("set_output_active", "1", False),
    ("set_output_state", "1", True),
    ("set_input_enabled", "1", False),
    ("set_input_enabled", "1", True),
    ("set_holiday_enabled", 2, True),
    ("set_holiday_enabled", "1", False),
    ("set_holiday_enabled", 1, True),
    ("set_holiday_enabled", 9, True),
    ("set_holiday_mode_enabled", False),
    ("set_holiday_mode_enabled", True),
    ("set_detection_enabled", "motionDetection", True),
    ("set_detection_enabled", "motionDetection", False),
    ("set_detection_enabled", "tamperDetection", True),
    ("set_event_enabled", "motionDetection", 1, True),
    ("set_event_enabled", "motionDetection", 1, False),
    ("set_event_enabled", "nothing", 1, True),
    ("reboot",),
)


@pytest.mark.parametrize("answer", [None, *ANSWERS])
async def test_pyhik_client_writes_the_same(serve: Serve, answer: tuple[int, str] | None) -> None:
    """The same documents, and the same answer, of each write a device takes or refuses."""
    fake = FakeIsapiDevice("door_station", ignore_case=True)
    fake.overrides["/ISAPI/System/Holidays"] = (200, pyhik.HOLIDAYS)
    server = await serve(fake)
    if answer is not None:
        status, text = answer

        def refuse(method: str) -> web.Response | None:
            return web.Response(status=status, text=text) if method == "PUT" else None

        _before(fake, refuse)
    async with clients(fake, server.port) as both:
        for method, *asked in WRITES:
            told, written = [], []
            for client in both:
                fake.documents.clear()
                told.append(await _told(client, method, *asked))
                written.append([(path, "".join(body.split())) for _, path, body in fake.writes])
                fake.writes.clear()
            assert told[1] == told[0], (method, asked)
            assert written[1] == written[0], (method, asked)


def _before(fake: FakeIsapiDevice, answer: Callable[[str], web.Response | None]) -> None:
    """Have a device answer a request this way first, once it let the account in."""
    handle = fake.handle

    async def handled(request: web.Request) -> web.StreamResponse:
        given = await handle(request)
        return (answer(request.method) if given.status != 401 else None) or given

    fake.handle = handled  # type: ignore[method-assign]


IMAGE_CHANGES: Final[tuple[tuple[Any, ...], ...]] = (
    ("set_image_setting", "WDR/mode", "open"),
    ("set_image_setting", "HLC/enabled", "true"),
    ("set_image_setting", "BLC/enabled", "true"),
    ("set_image_setting", "Color/brightnessLevel", "40"),
    ("set_image_setting", "Nothing/here", "1"),
    ("put_image_settings", {"Color/brightnessLevel": "41", "Nothing/here": "1"}),
    ("put_image_settings", {"Color/brightnessLevel": "42", "Color/contrastLevel": "43"}),
    ("put_image_setting_with_enable", "BLC/enabled", "BLC/BLCMode", "UP"),
    ("put_image_setting_with_enable", "Nothing/enabled", "Nothing/mode", "UP"),
)


@pytest.mark.parametrize("rules", [MUTEX_WITH_WDR, PER_DIRECTION])
@pytest.mark.parametrize("change", IMAGE_CHANGES)
async def test_pyhik_client_changes_the_picture_the_same(
    serve: Serve, change: tuple[Any, ...], rules: Any
) -> None:
    """The same answer, and the same document kept, with what is in the way switched off."""
    method, *asked = change
    told, kept = [], []
    for which in (0, 1):
        fake = FakeIsapiDevice("camera_g2")
        fake.overrides[f"{IMAGE_ROOT}/capabilities"] = (200, IMAGE_CAPABILITIES)
        image = ImageCamera(rules=rules)
        image.install(fake)
        server = await serve(fake)
        async with clients(fake, server.port) as both:
            told.append(await _told(both[which], method, *asked))
            settings = await _told(both[which], "get_image_settings")
        kept.append(("".join(image.document.split()), settings))
    assert told[1] == told[0]
    assert kept[1] == kept[0]


async def test_pyhik_client_sets_a_linked_choice_the_same(serve: Serve) -> None:
    """A choice with its switch: turned off, and on again with another mode."""
    kept = []
    for which in (0, 1):
        fake = FakeIsapiDevice("camera_g2")
        fake.overrides[f"{IMAGE_ROOT}/capabilities"] = (200, IMAGE_CAPABILITIES)
        image = ImageCamera()
        image.install(fake)
        server = await serve(fake)
        async with clients(fake, server.port) as both:
            client = both[which]
            settings = await asyncio.to_thread(client.get_image_settings)
            linked = [each for each in settings if each.linked_enabled_path]
            assert linked
            for setting in linked:
                for value in (setting.off_value, setting.options[-1]):
                    said = await _told(client, "set_image_linked_setting", setting, value)
                    kept.append((which, setting.path, said, "".join(image.document.split())))
    half = len(kept) // 2
    assert [each[1:] for each in kept[half:]] == [each[1:] for each in kept[:half]]


async def test_pyhik_client_hands_on_a_raw_answer_the_same(serve: Serve) -> None:
    """The bytes, the status and the headers, of an answer and of a refusal, wrong account included."""
    fake = FakeIsapiDevice("camera_g2")
    server = await serve(fake)
    async with clients(fake, server.port) as both:
        for path in ("/ISAPI/System/deviceInfo", "/ISAPI/nothing"):
            theirs, ours = [await asyncio.to_thread(client.request_raw, "get", path) for client in both]
            assert (ours.status_code, ours.content, ours.ok, ours.text) == (
                theirs.status_code,
                theirs.content,
                theirs.ok,
                theirs.text,
            )
            assert ours.headers["content-type"] == theirs.headers["content-type"]
    fake.password = "changed"  # noqa: S105  # of the fake
    async with clients(FakeIsapiDevice("camera_g2"), server.port) as both:
        assert [(await asyncio.to_thread(each.request_raw, "GET", "/x")).status_code for each in both] == [
            401,
            401,
        ]
        assert await _told(both[1], "get_image_values") == await _told(both[0], "get_image_values")


def _whole(camera: Any) -> bytes:
    """Return a recording, downloaded a piece at a time."""
    return b"".join(camera.download_recording("x"))


RECORDED: Final = """<CMSearchResult version="2.0" xmlns="http://www.hikvision.com/ver20/XMLSchema">
<responseStatus>true</responseStatus><numOfMatches>3</numOfMatches><matchList>
<searchMatchItem><sourceID>{0A}</sourceID><trackID>201</trackID>
<timeSpan><startTime>2026-12-14T08:00:00Z</startTime><endTime>2026-12-14T08:10:00Z</endTime></timeSpan>
<mediaSegmentDescriptor><contentType>video</contentType>
<playbackURI>rtsp://192.0.2.10/Streaming/tracks/201?starttime=20261214T080000Z&amp;size=12</playbackURI>
</mediaSegmentDescriptor></searchMatchItem>
<searchMatchItem><timeSpan><startTime>2026-12-15T09:00:00Z</startTime><endTime>2026-12-15T09:10:00Z</endTime>
</timeSpan></searchMatchItem>
<searchMatchItem><timeSpan><startTime>soon</startTime></timeSpan></searchMatchItem>
</matchList></CMSearchResult>"""


@pytest.mark.filterwarnings("ignore:(BasicAuth|The 'auth' parameter) is deprecated:DeprecationWarning")
async def test_pyhik_finds_and_downloads_the_same_recordings(serve: Serve) -> None:
    """The days, the recordings of a span, and a file."""
    fake = FakeIsapiDevice("nvr", basic=True)
    fake.overrides["/ISAPI/Security/videoEncryption"] = (200, pyhik.VIDEO_ENCRYPTION)

    def search(_method: str, _body: str) -> web.Response:
        return web.Response(text=RECORDED, content_type="application/xml")

    def download(method: str, body: str) -> web.Response:
        return web.Response(text=f"{method} {'playbackURI' in body}" * 100)

    fake.responders |= {"/ISAPI/ContentMgmt/search": search, "/ISAPI/ContentMgmt/download": download}
    server = await serve(fake)
    start, end = datetime(2026, 12, 14, tzinfo=UTC), datetime(2026, 12, 15, 12, tzinfo=UTC)
    async with cameras(fake, server.port) as both:
        for method, asked in (
            ("get_recording_days", (201, start, end)),
            ("search_recordings", (201, start, end, 10)),
            ("get_video_encryption", ()),
            ("get_device_info", ()),
            ("get_event_triggers_from_capabilities", ()),
        ):
            theirs, ours = [await _told(camera, method, *asked) for camera in both]
            assert ours == theirs, method
        files = [await asyncio.to_thread(_whole, each) for each in both]
        assert files[0] == files[1] != b""
        assert [await each.async_download_recording("x") for each in both] == files


@pytest.mark.parametrize("release", ["2.0.4", "0.4"])
@pytest.mark.parametrize("profile", PROFILES)
async def test_hikvision_does_the_same(serve: Serve, profile: str, release: str) -> None:
    """The same firmware, name and motion detection, switched with the same document."""
    aliases = hikvision.CGI_04 if release == "0.4" else {}
    fake = FakeIsapiDevice(profile, basic=True, aliases=aliases, ignore_case=True)
    server = await serve(fake)
    theirs = await hikvision.create(release, server.port, fake)
    ours = await asyncio.to_thread(
        our_hikvision.CreateDevice, "127.0.0.1", server.port, fake.username, fake.password
    )
    written = []
    for device in (theirs, ours):
        assert await asyncio.to_thread(device.get_version)
        before = await asyncio.to_thread(device.is_motion_detection_enabled)
        await asyncio.to_thread(device.disable_motion_detection if before else device.enable_motion_detection)
        written.append(writes(fake))
    for name in ("deviceName", "model", "nothing"):
        assert await asyncio.to_thread(ours.get_about, name) == await asyncio.to_thread(
            theirs.get_about, name
        )
    (_, their_body), (_, our_body) = written[0][-1], written[1][-1]
    # hikvision takes the namespace out of what it writes
    assert [
        each for each in xml_differences(our_body, their_body, namespaces=False) if "enabled" in each
    ] == []


async def test_hikvision_writes_a_document_the_same(serve: Serve) -> None:
    """The document given goes as it is."""
    fake = FakeIsapiDevice("camera_g2", basic=True, ignore_case=True)
    server = await serve(fake)
    theirs = await hikvision.create("2.0.4", server.port, fake)
    ours = await asyncio.to_thread(
        our_hikvision.CreateDevice, "127.0.0.1", server.port, fake.username, fake.password
    )
    document = "<MotionDetection><enabled>true</enabled></MotionDetection>"
    written = []
    for device in (theirs, ours):
        await asyncio.to_thread(device.put_motion_detection_xml, document)
        written.append(writes(fake))
    assert written[0] == written[1] != []


# ---------------------------------------------------------------- hikaxpro


async def test_hikaxpro_does_the_same(serve: Serve) -> None:
    """The same answers of the panel, and the same requests to arm it."""
    fake = hikaxpro.panel()
    command = {"statusCode": 1, "statusString": "OK"}
    for path in (
        *("arm/0xffffffff?ways=away&format=json", "arm/1?ways=stay&format=json"),
        *("disarm/1?format=json", "bypass/3?format=json", "Recoverbypass/3?format=json"),
    ):
        fake.overrides[f"/ISAPI/SecurityCP/control/{path}"] = (200, json.dumps(command))
    server = await serve(fake)
    theirs = await hikaxpro.hikaxpro(fake, server.port)
    ours = our_hikaxpro.HikAxPro(theirs.host, fake.username, fake.password)
    assert await asyncio.to_thread(ours.connect) is True
    asked: tuple[Callable[[Any], Any], ...] = (
        lambda panel: panel.subsystem_status(),
        lambda panel: panel.zone_status(),
        lambda panel: panel.peripherals_status(),
        lambda panel: panel.get_interface_mac_address(1),
        lambda panel: panel.get_interface_mac_address(9),
        lambda panel: panel.arm_away(),
        lambda panel: panel.arm_home(1, "1234"),
        lambda panel: panel.disarm(1),
        lambda panel: panel.bypass_zone(3),
        lambda panel: panel.recover_bypass_zone(3),
        lambda panel: panel.is_logged_in(),
    )
    fake.writes.clear()
    for number, ask in enumerate(asked):
        answers, requests = [], []
        for panel in (theirs, ours):
            answers.append(await asyncio.to_thread(ask, panel))
            requests.append([(verb, path, json.loads(body or "null")) for verb, path, body in fake.writes])
            fake.writes.clear()
        assert answers[1] == answers[0], number
        assert requests[1] == requests[0], number


async def test_hikaxpro_has_the_same_names(serve: Serve) -> None:
    """The paths, the methods, the levels and the errors, where its integration reads them."""
    fake = hikaxpro.panel()
    server = await serve(fake)
    theirs = type(await hikaxpro.hikaxpro(fake, server.port)).connect.__globals__
    for name in ("Endpoints", "Method"):
        asked, ours = (
            {key: value for key, value in vars(getattr(consts, name)).items() if not key.startswith("__")}
            for consts in (theirs["consts"], our_hikaxpro.consts)
        )
        assert ours == asked, name
    for name in ("USER_LEVEL_INSTALLER", "USER_LEVEL_ADMIN_OPERATOR"):
        assert getattr(our_hikaxpro, name) == theirs[name]
    for name, told in (("IncorrectResponseContentError", ()), ("UnexpectedResponseCodeError", (403, "no"))):
        said = [str(getattr(errors, name)(*told)) for errors in (theirs["errors"], our_hikaxpro.errors)]
        assert said[1] == said[0]


# -------------------------------------------------------------- hikconnect


def original(module: str) -> Any:
    """Import a module of hikconnect."""
    return load("hikconnect", f"hikconnect.{module}", requires=("cryptography",), bare=("hikconnect",))


@asynccontextmanager
async def accounts(cloud: FakeAppCloud) -> AsyncIterator[tuple[Any, Any]]:
    """Give hikconnect's client and its stand-in's, each logged in."""
    module = original("api")
    async with module.HikConnect() as theirs, our_hikconnect.HikConnect() as ours:
        for client in (theirs, ours):
            client.BASE_URL = cloud.address
            await client.login(cloud.username, cloud.password)
        # The cloud of the double knows one session at a time
        theirs.client.set_session_id((await ours._route.session()).value)
        yield theirs, ours


@pytest.mark.parametrize("isapi", [True, False])
async def test_hikconnect_does_the_same(isapi: bool) -> None:
    """The same devices, cameras, calls and pictures, and the same requests."""
    caller = {"buildingNo": 1, "floorNo": 2, "unitNo": 4, "devType": 6}
    fake = FakeIsapiDevice(
        "door_station",
        overrides={
            "/ISAPI/VideoIntercom/callerInfo?format=json": (
                200,
                json.dumps({"CallerInfo": {"status": "ring", **caller}}),
            ),
            "/ISAPI/VideoIntercom/callSignal?format=json": (200, '{"statusCode": 1}'),
        },
    )
    call = json.dumps({"callStatus": 2, "callerInfo": caller})
    entry = device_entry(isapi=isapi)
    async with FakeAppCloud(fake, devices=[entry], call=call) as cloud:
        cloud.status["optionals"] = {"lockNum": '{"1": 2}'}
        cloud.status["isEncrypt"] = 1
        cloud.picture = encrypted_picture(CODE)
        async with accounts(cloud) as both:
            theirs, ours = [[each async for each in client.get_devices()] for client in both]
            assert ours == theirs
            theirs, ours = [[each async for each in client.get_cameras(SERIAL)] for client in both]
            assert ours == theirs
            asked: tuple[Callable[[Any], Any], ...] = (
                lambda client: client.unlock(SERIAL, 1, 1, isapi=isapi),
                lambda client: client.get_call_status(SERIAL, isapi=isapi),
                lambda client: client.answer_call(SERIAL, isapi=isapi),
                lambda client: client.cancel_call(SERIAL, isapi=isapi),
                lambda client: client.hangup_call(SERIAL, isapi=isapi),
                lambda client: client.get_snapshot(SERIAL, 1, True, CODE),
            )
            for number, ask in enumerate(asked):
                cloud.requests.clear()
                cloud.relayed.clear()
                answers, requests = [], []
                for client in both:
                    answers.append(await ask(client))
                    requests.append(_requests_of(cloud))
                assert answers[1] == answers[0], number
                assert requests[1] == requests[0], number


def _requests_of(cloud: FakeAppCloud) -> list[Any]:
    """Return the requests the cloud got, and forget them."""
    taken: list[Any] = [
        (method, path, {key: value for key, value in content.items() if key != "sessionId"})
        for method, path, content in cloud.requests
        if "isapi" not in path
    ]
    taken += [(key, line, "".join(body.split())) for key, line, body in cloud.relayed]
    cloud.requests.clear()
    cloud.relayed.clear()
    return taken


def test_hikconnect_leaves_no_method_out() -> None:
    """Every public method is there and takes the same arguments; so is every error."""
    theirs = original("api").HikConnect
    for name, method in inspect.getmembers(theirs, callable):
        if name.startswith("_"):
            continue
        asked = inspect.signature(method).parameters
        taken = inspect.signature(getattr(our_hikconnect.HikConnect, name)).parameters
        assert [(each.name, each.kind, each.default) for each in taken.values()] == [
            (each.name, each.kind, each.default) for each in asked.values()
        ], name
    errors = inspect.getmembers(original("exceptions"), inspect.isclass)
    for name, error in errors:
        ours = getattr(our_errors, name)
        assert {base.__name__ for base in error.__mro__} <= {base.__name__ for base in ours.__mro__}, name
    for module, ours in (("redact", our_redact), ("push", our_push), ("talk", our_talk)):
        for name in {
            "redact": ("mask_serial", "mask_serials", "redact", "redact_error", "SECRET_KEYS"),
            "push": ("Push", "parse_message"),
            "talk": ("Talk", "CODECS", "CODEC_NAMES", "DEFAULT_CODEC"),
        }[module]:
            assert hasattr(original(module), name)
            assert hasattr(ours, name)
    assert our_redact.SECRET_KEYS == original("redact").SECRET_KEYS
    assert dict(our_talk.CODECS) == dict(original("talk").CODECS)
    assert original("talk").DEFAULT_CODEC == our_talk.DEFAULT_CODEC


async def _same(both: tuple[Any, Any], cloud: FakeAppCloud, *asked: Callable[[Any], Any]) -> None:
    """Ask both the same, and compare the answers and the requests."""
    for number, ask in enumerate(asked):
        _requests_of(cloud)
        answers, requests = [], []
        for client in both:
            answers.append(await ask(client))
            requests.append(_requests_of(cloud))
        assert answers[1] == answers[0], number
        assert requests[1] == requests[0], number


async def _areas(client: Any) -> list[Any]:
    return [area async for area in client.get_areas(SERIAL)]


async def test_hikconnect_keeps_the_alarm_areas_the_same() -> None:
    """The same areas, made, armed, changed and removed by the same requests."""
    async with FakeAppCloud(FakeIsapiDevice("door_station")) as cloud, accounts(cloud) as both:

        def start() -> None:
            cloud.areas = {1: {"groupId": 1, "groupName": "Yard", "groupDevSerial": SERIAL, "groupType": 1}}
            cloud.areas[1] |= {"createTime": 1_700_000_000_000, "modifyTime": 1_700_000_000_000, "mode": 0}
            cloud.members = {1: ["camera-1"]}

        start()
        await _same(
            both,
            cloud,
            _areas,
            lambda client: client.get_area(SERIAL, 1),
            lambda client: client.arm_area(SERIAL, 1),
            lambda client: client.arm_area_silent(SERIAL, 1),
            lambda client: client.disarm_area(SERIAL, 1),
        )
        changes: tuple[Callable[[Any], Any], ...] = (
            lambda client: client.create_area(SERIAL, "Door", ["camera-1", "camera-2"]),
            lambda client: client.update_area(SERIAL, 1, "Gate", ["camera-2"]),
            lambda client: client.edit_area_members(SERIAL, 1, add_ids=["camera-2", "camera-1"]),
            lambda client: client.edit_area_members(SERIAL, 1, remove_ids=["camera-1"]),
            lambda client: client.delete_area(SERIAL, 1),
        )
        for change in changes:
            outcomes = []
            for client in both:
                start()
                _requests_of(cloud)
                outcomes.append((await change(client), _requests_of(cloud), cloud.areas, cloud.members))
            assert outcomes[1] == outcomes[0]


async def test_hikconnect_controls_an_indoor_station_the_same() -> None:
    """The same relays, alarm and scene, by the same requests."""
    fake = indoor_station()
    relays = relay_page(
        {"id": 0, "name": "Gate", "status": "off", "duration": 3},
        {"id": 1, "status": "on", "duration": 3, "durationConstOutputEnable": True},
        {"id": 2, "status": "offline"},
    )
    fake.responders[RELAY_STATUS_PATH.partition("?")[0]] = lambda *_: web.json_response(relays)
    done = {"statusCode": 1, "statusString": "OK"}
    fake.responders["/ISAPI/SecurityCP/control/outputs/1"] = lambda *_: web.json_response(done)
    async with FakeAppCloud(fake) as cloud, accounts(cloud) as both:
        answers = [await client.get_relays(SERIAL, 3) for client in both]
        assert answers[1] == answers[0]
        ((their_key, their_line, their_body), (our_key, our_line, our_body)) = cloud.relayed
        assert (our_key, our_line) == (their_key, their_line)
        their_search, our_search = (json.loads(body)["OutputCond"] for body in (their_body, our_body))
        assert our_search == their_search | {"searchID": our_search["searchID"]}
        await _same(
            both,
            cloud,
            lambda client: client.set_relay(SERIAL, 1, True),
            lambda client: client.set_relay(SERIAL, 1, False),
            lambda client: client.get_intercom_capabilities(SERIAL),
            lambda client: client.set_alarm_armed(SERIAL, True),
            lambda client: client.is_alarm_armed(SERIAL),
            lambda client: client.set_alarm_armed(SERIAL, False),
            lambda client: client.is_alarm_armed(SERIAL),
        )
        for said in ({"nowMode": "goOut"}, {"SceneNowMode": {"sceneId": 4}}):
            fake.responders[SCENE_PATH] = lambda *_, said=said: web.json_response(said)
            await _same(both, cloud, lambda client: client.get_scene(SERIAL))
        fake.responders[SCENE_PATH] = lambda *_: web.json_response(done)
        await _same(both, cloud, lambda client: client.set_scene(SERIAL, 3))
        refused = {
            "statusCode": 6,
            "statusString": "Invalid",
            "subStatusCode": "x",
            "errorMsg": "noSetAlarmPassword",
        }
        fake.responders[ALARM_PATH] = lambda *_: web.json_response(refused)
        said_by = []
        for client in both:
            with pytest.raises(type(client).set_scene.__globals__["IsapiError"]) as caught:
                await client.set_alarm_armed(SERIAL, True)
            said_by.append(str(caught.value))
        assert said_by[1] == said_by[0]


@pytest.mark.parametrize("way", ["h264", "hevc", "encrypted"])
async def test_hikconnect_plays_the_same_frames(way: str) -> None:
    """The same codec, pictures, key pictures and times."""
    code = CODE if way == "encrypted" else None
    if code is None:
        media = [
            packet
            for number, data in enumerate(pictures(way))
            for packet in packets(data, 3601 * number, way, size=1000)
        ]
        head = media_head(4, {"h264": 1, "hevc": 5}[way])
    else:
        extension = encryption_extension(kind=2)
        media = [
            rtp(encrypt(unit, 2), 3600 * number, extension=extension)
            for number, picture in enumerate(pictures())
            for unit in video.nal_units(picture)
        ]
        head = media_head()
    async with (
        FakeStreamServer(media, head) as server,
        FakeAppCloud(FakeIsapiDevice("door_station")) as cloud,
    ):
        cloud.servers = {
            "VTM": {SERIAL: {"domain": "127.0.0.1", "port": server.port}},
            "TTS": {SERIAL: {"publicKey": {"key": base64.b64encode(public_key()).decode(), "version": 1}}},
        }
        async with accounts(cloud) as both, asyncio.timeout(WAIT):
            seen: list[list[Any]] = [[], []]
            for client, frames in zip(both, seen, strict=True):
                async with aclosing(client.live_stream(SERIAL, 1, verification_code=code)) as playing:
                    async for frame in playing:
                        frames.append(frame)
                        if len(frames) == 3:
                            break
    assert [tuple(frame) for frame in seen[1]] == [tuple(frame) for frame in seen[0]]
    assert seen[1][0]._fields == seen[0][0]._fields


async def test_hikconnect_talks_the_same() -> None:
    """The same codec and the same sound, both ways."""
    sound = b"\xd5" * 160
    async with FakeTalkServer() as server, FakeAppCloud(FakeIsapiDevice("door_station")) as cloud:
        cloud.servers = {"TTS": {SERIAL: {"domain": "127.0.0.1", "port": server.port}}}
        async with accounts(cloud) as both, asyncio.timeout(WAIT):
            heard = []
            for client in both:
                async with client.talk(SERIAL, 1) as talk:
                    await talk.send(sound)
                    async with aclosing(talk.received()) as received:
                        heard.append((talk.codec, talk.codec_name, await anext(received)))
    assert heard[1] == heard[0]


MESSAGES: Final[tuple[dict[str, Any], ...]] = (
    *({"ext": f"3,{event},0,{SERIAL},1,x"} for event in ("3", "4", "20", "21", "100", "999")),
    *({"ext": f"14,0,{SERIAL},2,0,0,{state}"} for state in "1239"),
    {"ext": f"1,2026-12-15 10:00:00,{SERIAL},2,10002,x", "alert": "Motion"},
    {"ext": f"1,0,{SERIAL},x,13371"},
    {"ext": f"1,0,{SERIAL},2,x"},
    {"ext": f'99,0,deviceOffline,{{"deviceSerial":"{SERIAL}"}}'},
    {"ext": "99,0,deviceOffline,{"},
    {"ext": json.dumps({"x-type": "zoneStatus", "deviceSerial": f"{SERIAL}-1", "zone": 1})},
    {"ext": '{"x-type": "zoneStatus"}'},
    {"ext": "{"},
    {"ext": "3,3"},
    {"ext": ""},
    {"ext": 3},
    {},
)


def test_hikconnect_reads_the_same_messages() -> None:
    """Each kind of message, and those that are none, hidden in the same way in a log."""
    theirs, hides = original("push"), original("redact")
    for message in MESSAGES:
        assert our_push.parse_message(message) == theirs.parse_message(message)
        assert our_redact.redact(message) == hides.redact(message)
    ext = base64.b64encode(json.dumps({"deviceSerial": SERIAL, "phone": "0123456789"}).encode()).decode()
    for said in (
        {"ext": f"3,3,0,{SERIAL},1,{ext}", "deviceSerial": SERIAL, "note": f"{SERIAL} from 8.8.8.8"},
        {"sessionId": "0123456789", "netIp": "8.8.8.8", "localIp": "192.0.2.1", "email": "", "userId": 7},
        [f'{{"deviceSerial":"{SERIAL}","password":"abc"}}', "https://example.com/a?b=c, 999.1.1.1", None],
        f"<serialNumber>{SERIAL}</serialNumber><isSupportSerial>true</isSupportSerial>",
        {"ext": f'{{"deviceSerial":"{SERIAL}'},
    ):
        assert our_redact.redact(said) == hides.redact(said)
        error = ValueError(str(said))
        assert our_redact.redact_error(error) == hides.redact_error(error)


async def test_hikconnect_goes_on_with_the_same_client_of_the_messages() -> None:
    """The same messages; the state either keeps, the other goes on with."""
    ring = {"ext": f"3,3,0,{SERIAL},1,x"}
    async with (
        FakeAppCloud(FakeIsapiDevice("door_station")) as cloud,
        FakePushServer(lambda: cloud._valid or "") as server,
    ):
        cloud.push_server = ("127.0.0.1", server.port)
        server.to_send = [server.message(ring)]
        async with accounts(cloud) as both, asyncio.timeout(WAIT):
            kept = []
            for client, other in (both, both[::-1]):
                states: list[dict[str, Any]] = []
                await _first_message(client, None, states.append)
                kept.append(states[-1])
                server.requests.clear()
                await _first_message(other, states[-1], None)
                # It renews the key of the client (7), and makes no other (4)
                assert server.requests == [7, 10]
    assert [(name, type(value)) for name, value in kept[1].items()] == [
        (name, type(value)) for name, value in kept[0].items()
    ]


async def _first_message(
    client: Any, state: dict[str, Any] | None, on_state: Callable[[dict[str, Any]], None] | None
) -> dict[str, Any]:
    """Follow the messages until one comes."""
    taken: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
    running = asyncio.create_task(client.push(taken.put_nowait, state, on_state).run())
    try:
        return await taken.get()
    finally:
        running.cancel()
