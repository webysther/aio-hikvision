"""A device read and changed through Hikvision's cloud, on a double of it."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest

import aiohikvision
from aiohikvision import (
    BadCredentials,
    CloudAccount,
    CloudDevice,
    CloudRegion,
    DeviceRejected,
    Forbidden,
    HikvisionClient,
    LockedOut,
    Unreachable,
    Unsupported,
)
from aiohikvision.__main__ import PASSWORD_VARIABLE, main
from aiohikvision.cloud import routes, teams
from aiohikvision.cloud.link import CloudLink
from aiohikvision.cloud.statuses import RelayRefused, device_status_of
from aiohikvision.isapi.wire.feed import stream_missing
from aiohikvision.isapi.wire.link import PROBE_PATH
from aiohikvision.services import _untried
from aiohikvision.services.intercom.pins import remove_door_passwords
from aiohikvision.services.streaming import Streaming
from tests.fakes.cloud import DEVICE_ID, SERIAL

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from tests.fakes import FakeCloud

    type MakeAccount = Callable[..., CloudAccount]

PATH = "/ISAPI/X/1"
DEVICE = CloudDevice(DEVICE_ID, SERIAL, "Entrance")
REFUSED = (
    "<ResponseStatus><statusCode>{}</statusCode><statusString>{}</statusString>"
    "<subStatusCode>{}</subStatusCode></ResponseStatus>"
)


@pytest.fixture(autouse=True)
def _nothing_said(monkeypatch: pytest.MonkeyPatch) -> None:
    """Let each test see what the log says once."""
    monkeypatch.setattr(_untried, "_SAID", set())


@pytest.fixture
def link(make_account: MakeAccount) -> CloudLink:
    """Return a link to the device."""
    return CloudLink(make_account(), DEVICE)


# ---------------------------------------------------------------- the library


async def test_a_door_station_is_the_same_as_over_http(cloud: FakeCloud, make_account: MakeAccount) -> None:
    """The same documents give the same device; closing it leaves the account open."""
    account = make_account()
    (device,) = await account.devices()
    async with aiohikvision.connect_cloud(account, device) as hik:
        assert hik.model == "DS-KD8003-IME1(B)"
        assert hik.door_station is not None
        assert hik.door_station.info.doors == (1, 2)
        assert hik.door_station.info.talk is None  # no sound goes through
        assert hik.camera is not None
        assert hik.camera.main is not None
        with pytest.raises(Unsupported):
            async with hik.camera.live():
                pass
    assert {method for method, _ in cloud.relayed} == {"GET"}  # connecting only reads
    assert not account.session.closed


async def test_connect_by_serial_number(cloud: FakeCloud, make_account: MakeAccount) -> None:
    """The client finds the device in the account, and gives its services."""
    device = await HikvisionClient().connect_cloud(make_account(), SERIAL)
    assert device.identity.model == "DS-KD8003-IME1(B)"
    assert device.link.auth_scheme == "cloud"
    cloud.devices.clear()
    with pytest.raises(DeviceRejected):
        await aiohikvision.connect_cloud(make_account(), SERIAL)


def test_a_report_through_the_cloud_needs_its_keys(capsys: pytest.CaptureFixture[str]) -> None:
    """The account of a device is no key: nothing is asked of the cloud with it."""
    with pytest.raises(SystemExit):
        main(["report", SERIAL, "--cloud", "europe"])
    assert "--username <user, or appKey>" in capsys.readouterr().err


async def test_a_report_through_the_cloud(
    cloud: FakeCloud, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``python -m aiohikvision report --cloud`` reads the device so, and shows no key."""
    monkeypatch.setenv(PASSWORD_VARIABLE, cloud.secret_key)
    monkeypatch.setitem(teams.ADDRESSES, CloudRegion.EUROPE, cloud.address)
    monkeypatch.setattr(routes, "PACE_WINDOW", 0.0)
    output = tmp_path / "report.json"
    argv = ["report", SERIAL, "--cloud", "europe", "--username", cloud.app_key, "--output", str(output)]
    assert await asyncio.to_thread(main, argv) == 0
    report = output.read_text()
    assert "DS-KD8003-IME1(B)" in report
    assert '"signed_in": "cloud"' in report
    for secret in (cloud.app_key, cloud.secret_key, SERIAL, DEVICE_ID):
        assert secret not in report
    assert await asyncio.to_thread(main, [*argv[:1], "K00000009", *argv[2:]]) == 1


# ----------------------------------------------------------------- requests


async def test_a_request_is_relayed_as_documented(cloud: FakeCloud, link: CloudLink) -> None:
    """The path, the device and the type of the document travel; the type is guessed for a read."""
    cloud.answers |= {PATH: "<X/>", f"{PATH}?format=json": '{"x": 1}', "/ISAPI/Y": {"y": 2}, "/ISAPI/Z": None}
    assert (await link.call("GET", PATH)).content_type == "application/xml"
    assert await link.read_json(f"{PATH}?format=json") == {"x": 1}
    assert await link.read_json("/ISAPI/Y") == {"y": 2}  # given as JSON, not as its text
    assert (await link.call("GET", "/ISAPI/Z")).body == b""
    await link.write_xml(PATH, "<X>é</X>")
    sent = [document for _, document in cloud.requests[1:]]
    assert sent[0] == {
        "method": "GET",
        "url": PATH,
        "id": DEVICE_ID,
        "contentType": "application/xml",
        "body": "",
    }
    assert sent[1]["contentType"] == "application/json"
    assert sent[-1] == {
        "method": "PUT",
        "url": PATH,
        "id": DEVICE_ID,
        "contentType": "application/xml",
        "body": "<X>é</X>",
    }


async def test_a_change_reaches_the_device(
    cloud: FakeCloud, link: CloudLink, caplog: pytest.LogCaptureFixture
) -> None:
    """A PUT carries its document; the log says once that nobody used the cloud with a real account."""
    for _ in range(2):
        await link.write_xml(PATH, "<X><y>1</y></X>")
    assert cloud.isapi.writes == [("PUT", PATH, "<X><y>1</y></X>")] * 2
    assert caplog.text.count("never tried on a real device") == 1


async def test_a_refusal_of_the_device(cloud: FakeCloud, link: CloudLink) -> None:
    """Its status block alone says it, and means what it means over HTTP."""
    assert await link.read_xml("/ISAPI/Nothing", optional=True) is None
    asked = len(cloud.requests)
    assert await link.read_xml("/ISAPI/Nothing", optional=True) is None
    assert len(cloud.requests) == asked  # known by now
    cloud.answers[PATH] = REFUSED.format(4, "Invalid Operation", "lowPrivilege")
    with pytest.raises(Forbidden):
        await link.call("GET", PATH)
    cloud.answers[PATH] = REFUSED.format(6, "Invalid Content", "badParameters")
    with pytest.raises(DeviceRejected) as caught:
        await link.write_xml(PATH, "<X/>")
    assert (caught.value.status, caught.value.sub_status) == (400, "badParameters")
    cloud.answers[PATH] = (
        "<ResponseStatus><statusCode>3</statusCode><statusString>Device Error</statusString></ResponseStatus>"
    )
    with pytest.raises(DeviceRejected, match="Device Error"):
        await link.call("GET", PATH)
    cloud.answers[PATH] = REFUSED.format(7, "Reboot Required", "rebootRequired")
    assert (await link.call("GET", PATH)).status == 200
    cloud.answers[PATH] = "<X><statusCode>5</statusCode></X>"  # a document with a field of that name
    assert (await link.call("GET", PATH)).status == 200


async def test_a_device_that_locked_the_cloud_out(cloud: FakeCloud, link: CloudLink) -> None:
    """The link to it waits; the account goes on."""
    cloud.answers[PATH] = REFUSED.format(4, "Invalid Operation", "userLocked")
    with pytest.raises(LockedOut):
        await link.call("GET", PATH)
    assert isinstance(link.blocked, LockedOut)
    with pytest.raises(LockedOut):
        await link.call("GET", PATH)
    assert link.account.refused is None


async def test_a_refusal_the_cloud_gives_by_number(cloud: FakeCloud, link: CloudLink) -> None:
    """A code of ISAPI is read as the device's own refusal; an unknown one keeps its number."""
    cloud.refusals[PATH] = "THD_ISAPI_0x40000001"
    with pytest.raises(Unsupported):
        await link.call("GET", PATH)
    cloud.refusals[PATH] = "THD_ISAPI_0x7FFFFFFF"
    with pytest.raises(DeviceRejected) as caught:
        await link.call("GET", PATH)
    assert caught.value.error_code == 0x7FFFFFFF
    assert device_status_of("THD_ISAPI_nothing") is None


async def test_a_refusal_of_the_cloud_is_not_an_absence(cloud: FakeCloud, link: CloudLink) -> None:
    """An optional read says so, and asks again the next time."""
    cloud.refusals[PATH] = "OPEN000552"
    for _ in range(2):
        with pytest.raises(RelayRefused):
            await link.read_xml(PATH, optional=True)
    cloud.refusals[PATH] = "OPEN000554"
    with pytest.raises(Unreachable):
        await link.read_xml(PATH, optional=True)
    assert len(cloud.relayed) == 3


async def test_refused_keys_stop_every_link_of_the_account(
    cloud: FakeCloud, make_account: MakeAccount
) -> None:
    """New keys given to one start them all again."""
    account = make_account(secret_key="not-the-right-one")  # noqa: S106
    links = [CloudLink(account, DEVICE), CloudLink(account, DEVICE)]
    assert links[0].auth_scheme is None
    for link in links:
        with pytest.raises(BadCredentials):
            await link.call("GET", PROBE_PATH)
        assert isinstance(link.blocked, BadCredentials)
    assert len(cloud.requests) == 1
    links[0].replace_credentials(cloud.app_key, cloud.secret_key)
    for link in links:
        assert link.blocked is None
        assert (await link.call("GET", PROBE_PATH)).status == 200


# ------------------------------------------------------- what does not go through


async def test_the_keys_never_stand_for_the_account_of_the_device(cloud: FakeCloud, link: CloudLink) -> None:
    """No RTSP address, and no change that asks for the device's password: the keys are the cloud's."""
    for credentials in (True, False):
        with pytest.raises(Unsupported, match="the address or the password"):
            await Streaming(link).rtsp_url(credentials=credentials)
    with pytest.raises(Unsupported):
        await remove_door_passwords(link, ["public1"])
    assert cloud.requests == []
    assert set(link.secrets) >= {cloud.app_key, cloud.secret_key, SERIAL, DEVICE_ID}


async def test_what_the_cloud_does_not_carry(cloud: FakeCloud, link: CloudLink) -> None:
    """Streams, uploads, files and other methods are refused before anything is sent."""
    assert await stream_missing(link)
    with pytest.raises(Unsupported, match="the cloud does not carry the stream"):
        async with link.open_stream("/ISAPI/Event/notification/alertStream"):
            pass
    with pytest.raises(Unsupported):
        await link.open_upload("/ISAPI/System/TwoWayAudio/channels/1/audioData")
    with pytest.raises(Unsupported):
        await link.call("PUT", PATH, body=b"\xff\xd8", content_type="image/jpeg")
    with pytest.raises(Unsupported):
        await link.call("PATCH", PATH)
    assert not cloud.relayed


async def test_a_picture_is_no_document(cloud: FakeCloud, link: CloudLink) -> None:
    """One is not asked for, and what comes of another file is not handed on as a document."""
    with pytest.raises(Unsupported, match="Hik-Connect for Teams has no pictures"):
        await link.read_bytes("/ISAPI/Streaming/channels/101/picture")
    assert not cloud.relayed
    cloud.answers[PATH] = "\x00\x01 no document"
    with pytest.raises(Unsupported, match="no document"):
        await link.read_bytes(PATH)
