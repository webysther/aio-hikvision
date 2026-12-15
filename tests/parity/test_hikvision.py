"""Parity with hikvision (fbradyirl): its ``CreateDevice`` and the library, on the same fake device.

Two releases: 2.0.4, the last (its clone, ``hikvision``), with the ISAPI paths or, with
``strict_isapi=False``, the paths of before ISAPI; and 0.4, the release Home Assistant core's
``hikvisioncam`` pins (``hikvision-0.4``: the tag 0.4 of the same repository), which knows only
the paths of before ISAPI and Basic authentication. Each is synchronous (requests): it runs in a
thread, against the fake device on a real socket.

hikvision 2.0.4 spells ``/ISAPI/System/Video/Inputs/...`` with a capital, which the cameras it
was written for answer as the usual path: the fake device finds paths whatever their case.
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any, Final

import pytest

from aiohikvision import Detection
from aiohikvision.isapi.wire.faults import InsecureAuth
from tests.fakes import FakeIsapiDevice
from tests.parity._harness import connect, load, row, writes, xml_differences

if TYPE_CHECKING:
    from tests.parity.conftest import Certificate, Serve

pytestmark = pytest.mark.parity

PROJECT: Final = "hikvision"
PROFILES: Final = ("camera_g2", "camera_g3", "camera_noio", "nvr", "door_station")
"""The fake devices, each with a deviceInfo and a motion detection of channel 1."""
MOTION: Final = "/ISAPI/System/Video/inputs/channels/1/motionDetection"
LEGACY: Final = {"/System/deviceInfo": "/ISAPI/System/deviceInfo", "/MotionDetection/1": MOTION}
"""The paths of before ISAPI that hikvision uses, and the ISAPI path each answers as."""
LEGACY_04: Final = {**LEGACY, "/MotionDetection/1/": MOTION}
"""0.4 asks for the motion detection with a trailing slash."""


def api(release: str = "2.0.4") -> Any:
    """Return hikvision's ``api`` module of a release, from its clone."""
    folder = "hikvision" if release == "2.0.4" else "hikvision-0.4"
    return load(folder, "hikvision.api", requires=("requests",))


async def create(release: str, port: int | None, fake: FakeIsapiDevice, **options: object) -> Any:
    """Make hikvision's device, as Home Assistant does: it reads the firmware and the motion at once."""
    if release == "0.4":
        options.setdefault("is_https", False)  # 0.4 defaults to HTTPS
    return await asyncio.to_thread(
        api(release).CreateDevice, "127.0.0.1", port, fake.username, fake.password, **options
    )


def variants() -> list[Any]:
    """Return hikvision's ways of reaching a device: the release, its options and the fake's paths."""
    return [
        pytest.param("2.0.4", {}, {}, id="2.0.4"),
        pytest.param("2.0.4", {"strict_isapi": False}, LEGACY, id="2.0.4-legacy-paths"),
        pytest.param("0.4", {}, LEGACY_04, id="0.4"),
    ]


@row(PROJECT, "Digest authentication")
@pytest.mark.parametrize("profile", PROFILES)
async def test_digest_authentication(serve: Serve, profile: str) -> None:
    """Both log in to a device that offers digest only, without a refused login.

    Before: ``CreateDevice(host, port, user, password)`` (digest is its default).
    After: ``aiohikvision.connect(host, user, password, port=port)``.
    """
    fake = FakeIsapiDevice(profile, ignore_case=True)
    server = await serve(fake)
    device = await create("2.0.4", server.port, fake)
    firmware = await asyncio.to_thread(device.get_version)
    async with connect(fake, server) as hik:
        assert str(hik.firmware).startswith(firmware)
    assert fake.failed_logins == 0


@row(PROJECT, "Basic authentication")
@pytest.mark.parametrize(
    ("release", "options"),
    [pytest.param("2.0.4", {"digest_auth": False}, id="2.0.4"), pytest.param("0.4", {}, id="0.4")],
)
async def test_basic_authentication(serve: Serve, release: str, options: dict[str, object]) -> None:
    """Both log in to a device that offers Basic only, over plain HTTP.

    Before: ``CreateDevice(..., digest_auth=False)``; 0.4 knows only Basic. After: ``connect(...,
    allow_basic_over_http=True)``.
    """
    fake = FakeIsapiDevice("camera_g2", basic=True, digest=False, aliases=LEGACY_04)
    server = await serve(fake)
    device = await create(release, server.port, fake, **options)
    name = await asyncio.to_thread(device.get_about, "deviceName")
    async with connect(fake, server, allow_basic_over_http=True) as hik:
        assert hik.name == name
    assert fake.failed_logins == 0


@row(PROJECT, "Basic authentication")
async def test_basic_over_http_needs_the_option(serve: Serve) -> None:
    """The library sends Basic over plain HTTP only when asked to.

    Differs: by design: a device that offers only Basic over plain HTTP raises ``InsecureAuth`` and
    is sent no password, which would cross the network in clear text, unless
    ``allow_basic_over_http=True``.
    """
    api()  # measured only where hikvision is cloned, as the rest of the row
    fake = FakeIsapiDevice("camera_g2", basic=True, digest=False)
    server = await serve(fake)
    with pytest.raises(InsecureAuth):
        async with connect(fake, server):
            pass


@row(PROJECT, "HTTPS with the device's own certificate")
async def test_https_with_the_devices_own_certificate(
    serve: Serve, device_certificate: Certificate, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Both read a device over HTTPS whose certificate is its own, not signed by an authority.

    Before: ``CreateDevice(..., is_https=True)``, the certificate trusted through requests'
    ``REQUESTS_CA_BUNDLE`` (hikvision has no option for it).
    After: ``connect(..., https=True, ssl_context=context)``, the context trusting that certificate.
    """
    fake = FakeIsapiDevice("camera_g2", ignore_case=True)
    server = await serve(fake, ssl=device_certificate.server)
    monkeypatch.setenv("REQUESTS_CA_BUNDLE", str(device_certificate.authority))
    device = await create("2.0.4", server.port, fake, is_https=True)
    name = await asyncio.to_thread(device.get_about, "deviceName")
    async with connect(fake, server, ssl_context=device_certificate.client()) as hik:
        assert hik.name == name


@row(PROJECT, "Name, model, serial, firmware")
@pytest.mark.parametrize(("release", "options", "aliases"), variants())
@pytest.mark.parametrize("profile", PROFILES)
async def test_name_model_serial_firmware(
    serve: Serve, profile: str, release: str, options: dict[str, object], aliases: dict[str, str]
) -> None:
    """Both read the same name, model, serial and firmware version.

    Before: ``device.get_about("deviceName")``, ``"model"``, ``"serialNumber"``, ``get_version()``.
    After: ``hik.name``, ``hik.model``, ``hik.serial``, ``hik.firmware``. Differs:
    ``str(hik.firmware)`` is the version and its build ("V5.7.3 build 220112"), where
    ``get_version()`` gives the version alone.
    """
    fake = FakeIsapiDevice(profile, basic=release == "0.4", aliases=aliases, ignore_case=True)
    server = await serve(fake)
    device = await create(release, server.port, fake, **options)
    theirs = [
        await asyncio.to_thread(device.get_about, field) for field in ("deviceName", "model", "serialNumber")
    ]
    firmware = await asyncio.to_thread(device.get_version)
    async with connect(fake, server) as hik:
        assert [hik.name, hik.model, hik.serial] == theirs
        assert str(hik.firmware).split(" build")[0] == firmware


@row(PROJECT, "The paths of before ISAPI (`/System/deviceInfo`, `/MotionDetection/1/`)")
@pytest.mark.parametrize("release", ["2.0.4", "0.4"])
async def test_the_paths_of_before_isapi(serve: Serve, release: str) -> None:
    """A camera that serves only the paths of before ISAPI: both read who it is and switch its motion.

    Before: ``CreateDevice(..., strict_isapi=False)``, or 0.4.
    After: ``aiohikvision.connect(...)`` as for any camera, then ``hik.camera.detections()`` and
    ``hik.camera.switch(Detection.MOTION, on=...)``. Differs: the library finds those paths by
    itself (``hik.device.link.legacy_paths`` is then True), and gives only who the camera is and
    its motion detection.
    """
    fake = FakeIsapiDevice("camera_g2", basic=release == "0.4")
    info = fake._index["/ISAPI/System/deviceInfo"][1]
    fake.documents = {"/System/deviceInfo": info, "/MotionDetection/1": fake._index[MOTION][1]}
    fake.aliases = {"/MotionDetection/1/": "/MotionDetection/1"}  # 0.4's trailing slash
    fake.overrides = {path: (404, "") for path in fake._index if path.startswith("/ISAPI/")}
    server = await serve(fake)
    device = await create(release, server.port, fake, **({} if release == "0.4" else {"strict_isapi": False}))
    name = await asyncio.to_thread(device.get_about, "deviceName")
    enabled = await asyncio.to_thread(device.is_motion_detection_enabled)
    async with connect(fake, server) as hik:
        assert hik.device.link.legacy_paths
        assert hik.device.summary()[1].startswith("Paths: those of before ISAPI")
        assert hik.name == name == "Back Fence"
        assert hik.camera is not None
        assert await hik.camera.detections() == {Detection.MOTION: enabled}
        for on in (not enabled, enabled):
            # The documents stay: the switch reads back what it wrote
            start = len(fake.writes)
            await asyncio.to_thread(device.enable_motion_detection if on else device.disable_motion_detection)
            middle = len(fake.writes)
            await hik.camera.switch(Detection.MOTION, on=on)
            theirs, ours = fake.writes[start:middle], fake.writes[middle:]
            assert [(method, path) for method, path, _ in theirs] == [("PUT", "/MotionDetection/1")]
            assert [(method, path) for method, path, _ in ours] == [("PUT", "/MotionDetection/1")]
            assert xml_differences(theirs[0][2], ours[0][2], namespaces=False) == []


@row(PROJECT, "Motion detection on and off")
@pytest.mark.parametrize(("release", "options", "aliases"), variants())
@pytest.mark.parametrize("profile", PROFILES)
async def test_motion_detection_on_and_off(
    serve: Serve, profile: str, release: str, options: dict[str, object], aliases: dict[str, str]
) -> None:
    """Both read whether motion detection is on, and switch it with the same document.

    The document is compared as XML, by local names.

    Before: ``device.is_motion_detection_enabled()``, ``enable_motion_detection()``,
    ``disable_motion_detection()`` (the first read keeps the documents of both).
    After: ``(await hik.camera.detections())[Detection.MOTION]``,
    ``await hik.camera.switch(Detection.MOTION, on=...)``. Differs: hikvision takes the namespace
    out of the document before writing it back, the library keeps it.
    """
    fake = FakeIsapiDevice(profile, basic=release == "0.4", aliases=aliases, ignore_case=True)
    server = await serve(fake)
    device = await create(release, server.port, fake, **options)
    enabled = await asyncio.to_thread(device.is_motion_detection_enabled)
    async with connect(fake, server) as hik:
        assert hik.camera is not None
        assert (await hik.camera.detections())[Detection.MOTION] is enabled
        for on in (not enabled, enabled):
            writes(fake)
            await asyncio.to_thread(device.enable_motion_detection if on else device.disable_motion_detection)
            theirs = writes(fake)
            await hik.camera.switch(Detection.MOTION, on=on)
            ours = writes(fake)
            assert len(theirs) == len(ours) == 1
            assert theirs[0][0] == ours[0][0]
            assert xml_differences(theirs[0][1], ours[0][1], namespaces=False) == []
