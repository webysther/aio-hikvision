"""Parity with homeassistant_hikvision (corvis): its ISAPI client and the library, on the same fake device.

corvis's client (``hikvision_isapi.isapi.client``) is asynchronous (aiohttp) and needs no Home
Assistant: it is imported without its package's ``__init__``, which does. What corvis does in
its integration (when an alert turns off, the callbacks) is Home Assistant code the harness does
not load; those rows compare what corvis declares (``const.py``) or are skipped. corvis sends
Basic authentication, at once: the fake device takes it besides digest.
"""

from __future__ import annotations

import asyncio
import contextlib
import datetime
from typing import TYPE_CHECKING, Any, Final

import pytest

from aiohikvision import Kind
from aiohikvision.isapi.wire.faults import InsecureAuth
from aiohikvision.models.events import EventSource
from tests.fakes import FakeIsapiDevice
from tests.fakes.isapi import event_xml, xml_part
from tests.parity._harness import connect, first_change, load, row

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from tests.parity.conftest import Certificate, Serve

pytestmark = [
    pytest.mark.parity,
    # corvis was written for aiohttp 3.7: its BasicAuth, auth= and verify_ssl= are deprecated now, not gone
    pytest.mark.filterwarnings("ignore::DeprecationWarning"),
]

PROJECT: Final = "corvis"
CLONE: Final = "homeassistant_hikvision"
PROFILES: Final = ("camera_g2", "camera_g3", "camera_noio", "nvr", "door_station")


def corvis(module: str) -> Any:
    """Return a module of corvis's integration that needs no Home Assistant, from its clone."""
    return load(
        CLONE, f"hikvision_isapi.{module}", under="src", requires=("xmltodict",), bare=("hikvision_isapi",)
    )


@contextlib.asynccontextmanager
async def client(base_url: str, fake: FakeIsapiDevice, **options: object) -> AsyncIterator[Any]:
    """Make corvis's client, and close it."""
    made = corvis("isapi.client").ISAPIClient(base_url, fake.username, fake.password, **options)
    try:
        yield made
    finally:
        await made.close()


@row(PROJECT, "Asynchronous (asyncio)")
async def test_asynchronous(serve: Serve) -> None:
    """Both read the device in the event loop, without a thread.

    Before: ``await client.get_device_info()``. After: ``async with aiohikvision.connect(...) as hik``.
    """
    fake = FakeIsapiDevice("camera_g2", basic=True)
    server = await serve(fake)
    async with client(str(server.make_url("")).rstrip("/"), fake) as theirs:
        info, hik = await asyncio.gather(theirs.get_device_info(), connect(fake, server))
    try:
        assert hik.name == info.device_name
    finally:
        await hik.close()


@row(PROJECT, "Basic authentication")
async def test_basic_authentication(serve: Serve) -> None:
    """Both log in to a device that offers Basic only, over plain HTTP.

    Before: ``ISAPIClient(base_url, user, password)``, Basic always. After: ``connect(...,
    allow_basic_over_http=True)``.
    """
    fake = FakeIsapiDevice("camera_g2", basic=True, digest=False)
    server = await serve(fake)
    base_url = str(server.make_url("")).rstrip("/")
    async with client(base_url, fake) as theirs, connect(fake, server, allow_basic_over_http=True) as hik:
        assert hik.name == (await theirs.get_device_info()).device_name
    assert fake.failed_logins == 0


@row(PROJECT, "Basic authentication")
async def test_basic_over_http_needs_the_option(serve: Serve) -> None:
    """The library sends Basic over plain HTTP only when asked to.

    Differs: by design: a device that offers only Basic over plain HTTP raises ``InsecureAuth`` and
    is sent no password, which would cross the network in clear text, unless
    ``allow_basic_over_http=True``.
    """
    corvis("const")  # measured only where corvis is cloned, as the rest of the row
    fake = FakeIsapiDevice("camera_g2", basic=True, digest=False)
    server = await serve(fake)
    with pytest.raises(InsecureAuth):
        async with connect(fake, server):
            pass


@row(PROJECT, "HTTPS with the device's own certificate")
async def test_https_with_the_devices_own_certificate(serve: Serve, device_certificate: Certificate) -> None:
    """Both read a device over HTTPS whose certificate is its own, with Basic (as the library does on HTTPS).

    Before: ``ISAPIClient("https://host", ..., ignore_ssl_errors=True)``, which does not check it.
    After: ``connect(..., https=True, ssl_context=context)``, the context trusting that certificate.
    """
    fake = FakeIsapiDevice("camera_g2", basic=True, digest=False)
    server = await serve(fake, ssl=device_certificate.server)
    url = f"https://127.0.0.1:{server.port}"
    async with client(url, fake, ignore_ssl_errors=True) as theirs:
        info = await theirs.get_device_info()
    async with connect(fake, server, ssl_context=device_certificate.client()) as hik:
        assert hik.name == info.device_name


@row(PROJECT, "Name, model, serial, firmware")
@pytest.mark.parametrize("profile", PROFILES)
async def test_name_model_serial_firmware(serve: Serve, profile: str) -> None:
    """Both read the same name, model and serial; corvis keeps the firmware in the document only.

    Before: ``info.device_name``, ``info.model``, ``info.serial_number`` (``firmwareVersion`` is in
    the parsed document, with no property). After: ``hik.name``, ``hik.model``, ``hik.serial``,
    ``hik.firmware``.
    """
    fake = FakeIsapiDevice(profile, basic=True)
    server = await serve(fake)
    async with client(str(server.make_url("")).rstrip("/"), fake) as theirs:
        info = await theirs.get_device_info()
    async with connect(fake, server) as hik:
        assert [hik.name, hik.model, hik.serial] == [info.device_name, info.model, info.serial_number]
        assert str(hik.firmware).split(" build")[0] == info._from_field("firmwareVersion")


@row(PROJECT, "Camera or recorder")
@pytest.mark.parametrize("profile", PROFILES)
async def test_camera_or_recorder(serve: Serve, profile: str) -> None:
    """Both tell a recorder from a camera.

    Before: ``info.is_nvr()`` (``deviceType`` is ``NVR``). After: ``hik.kind is Kind.RECORDER``,
    which a DVR is too.
    """
    fake = FakeIsapiDevice(profile, basic=True)
    server = await serve(fake)
    async with client(str(server.make_url("")).rstrip("/"), fake) as theirs:
        info = await theirs.get_device_info()
    async with connect(fake, server) as hik:
        assert info.is_nvr() is (hik.kind is Kind.RECORDER)


@row(PROJECT, "The channels of a camera or recorder")
@pytest.mark.parametrize("profile", PROFILES)
async def test_the_channels_of_a_camera_or_recorder(serve: Serve, profile: str) -> None:
    """Both list the same video channels.

    Before: ``await client.get_available_inputs()`` for a recorder (``input_id``), channel "1"
    for anything else. After: ``hik.cameras`` (``camera.channel``). Differs: a channel is a number
    (1), where corvis's is a text ("1").
    """
    fake = FakeIsapiDevice(profile, basic=True)
    server = await serve(fake)
    const = corvis("const")
    async with client(str(server.make_url("")).rstrip("/"), fake) as theirs:
        info = await theirs.get_device_info()
        if info.is_nvr():
            inputs = await theirs.get_available_inputs()
            channels = [int(each.input_id) for each in (inputs if isinstance(inputs, list) else [inputs])]
        else:
            channels = [int(const.NON_NVR_CHANNEL_NUMBER)]
    async with connect(fake, server) as hik:
        assert [camera.channel for camera in hik.cameras] == channels


@row(PROJECT, "The alert stream")
async def test_the_alert_stream(serve: Serve) -> None:
    """Both read motion turning on from the alert stream.

    Before: ``await client.listen_hikvision_event_stream(queue)``, alerts from the queue
    (``alert.type``, ``alert.channel_id``, ``alert.state``). After: ``async for source, state in
    hik.events.watch()``.
    """

    def motion() -> bytes:
        return xml_part(event_xml("VMD", when=datetime.datetime.now(datetime.UTC).isoformat()))

    fake = FakeIsapiDevice("camera_g2", basic=True, stream_parts=[motion], stream_hold=0.5)
    server = await serve(fake)
    queue: asyncio.Queue[Any] = asyncio.Queue()
    async with client(str(server.make_url("")).rstrip("/"), fake) as theirs:
        listener = asyncio.create_task(theirs.listen_hikvision_event_stream(queue))
        try:
            alert = await asyncio.wait_for(queue.get(), 30)
        finally:
            listener.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await listener
    async with connect(fake, server) as hik:
        source, state = await first_change(hik)
    assert (alert.type.lower(), int(alert.channel_id), alert.state == "active") == (
        source.type,
        source.channel,
        state.active,
    )


def unknown(types: list[str]) -> list[str]:
    """Return the event types the library does not know (kind ``other``)."""
    return [name for name in types if EventSource(name).kind == "other"]


RARE: Final = {"videomismatch", "badvideo", "attendedbaggage", "unattendedbaggage", "recordingfailure"}


@row(
    PROJECT,
    "Event types: motion, tamper, video loss, scene change, intrusion, line crossing, region entrance "
    "and exiting, PIR, inputs, disks, network, illegal access, face, defocus, thermometry",
)
def test_event_types_motion_tamper_and_more() -> None:
    """The library knows every alert type corvis names, but those of the next row.

    Before: ``const.AlertType(alert.type)``. After: ``source.kind`` ("motion"); ``source.type`` is
    the device's type ("vmd"), the value of ``AlertType``.
    """
    alert_types = [alert.value for alert in corvis("const").AlertType]
    assert unknown([name for name in alert_types if name not in RARE]) == []


@row(PROJECT, "Event types: video mismatch, bad video, attended or unattended baggage, recording failure")
def test_event_types_video_mismatch_and_more() -> None:
    """The library knows the rarer alert types corvis names.

    Before: ``const.AlertType(alert.type)``. After: ``source.kind`` ("video_mismatch", "bad_video",
    "attended_baggage", "unattended_baggage", "recording_failure").
    """
    alert_types = {alert.value for alert in corvis("const").AlertType}
    assert alert_types >= RARE
    assert unknown(sorted(RARE)) == []


def recovery_period(text: str) -> datetime.timedelta:
    """Read a period as corvis's options write it (``HH:MM:SS``)."""
    hours, minutes, seconds = (int(part) for part in text.split(":"))
    return datetime.timedelta(hours=hours, minutes=minutes, seconds=seconds)


@row(PROJECT, "An event turns off when the device stops posting it")
async def test_an_event_turns_off_when_the_device_stops_posting_it(serve: Serve) -> None:
    """Both turn an alert off after the time it is given: corvis's minute by default, or an alert's own.

    Before: the integration's option ``default_recovery_period`` ("00:01:00"), and the
    ``recovery_period`` of each alert (``AlertDef``: an alert type on a channel). After:
    ``hik.events.off_after``, a ``timedelta`` for every event, or a mapping whose keys are an
    ``EventSource(type, channel)`` for an alert's own time (a type or a kind for all of them).
    Differs: the library's default is 5 seconds, corvis's a minute.
    """
    const = corvis("const")
    default = recovery_period(const.DEFAULTS_COMMON_DEFAULT_RECOVERY_PERIOD)
    own = datetime.timedelta(seconds=20)  # an alert whose recovery_period is not the default
    motion, line = const.AlertType.Motion.value, const.AlertType.LineCrossing.value
    fake = FakeIsapiDevice("camera_g2")
    server = await serve(fake)
    async with connect(fake, server) as hik:
        assert hik.events is not None
        events = hik.events
        events.off_after = default
        assert events.off_after == default
        events.off_after = {
            **{EventSource(alert.value, 1): default for alert in const.AlertType},
            EventSource(motion, 1): own,
        }
        for event_type, period in ((motion, own), (line, default)):
            events.push(event_xml(event_type).encode(), "application/xml")
            source = EventSource(event_type, 1)
            posted = events.state(source).changed
            assert events.state(source).active
            assert posted is not None
            tick = datetime.timedelta(seconds=1)
            assert source not in events._states.expire(posted + period - tick)
            assert source in events._states.expire(posted + period)
            assert not events.state(source).active


@row(PROJECT, "A callback when an event changes")
def test_a_callback_when_an_event_changes() -> None:
    """Both call back when an alert changes: corvis through Home Assistant's dispatcher, not loaded here.

    Before: ``async_dispatcher_connect(hass, const.SIGNAL_ALERT_NAME, callback)``, called with the
    data of every post of every configured alert. After: ``hik.events.subscribe(callback, source)``,
    called with nothing when that event turns on or off (``hik.events.state(source)`` says which) and
    when the alert stream connects or drops; it returns the function that stops it.
    """
    corvis("const")
    pytest.skip(
        "corvis's callbacks are Home Assistant's dispatcher (binary_sensor.py), not loaded by the harness"
    )
