"""A device that says it is busy (HTTP 503) is asked again, and is not taken for one that lacks things.

Which answers may work later, and which never will, are the cases the tests of pyHik and of Home
Assistant's ``hikvision`` try on their own clients, asked here of this library.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import aiohttp
import pytest

import aiohikvision
from aiohikvision.isapi.wire import faults
from aiohikvision.isapi.wire.link import BUSY_WAITS, Endpoint, IsapiLink
from aiohikvision.services.system import System
from tests.fakes import FakeIsapiDevice
from tests.fakes.isapi import BUSY

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

    from aiohikvision.patterns.hikvision import Hikvision

type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]
type Connect = Callable[[FakeIsapiDevice], Awaitable[Hikvision]]

INFO = "/ISAPI/System/deviceInfo"
CAPABILITIES = "/ISAPI/System/capabilities"
STREAMS = "/ISAPI/Streaming/channels"
TRIGGERS = "/ISAPI/Event/triggers"
TRIGGERS_CAP = "/ISAPI/Event/triggersCap"
CHANNEL_EVENTS = "/ISAPI/Event/channels/capabilities"
DOORS = "/ISAPI/AccessControl/RemoteControl/door/capabilities"
PICTURE = "/ISAPI/Streaming/channels/101/picture"
RELAYED_PICTURE = "/ISAPI/ContentMgmt/StreamingProxy/channels/101/picture"
FOR_GOOD = 1_000
TRIES = len(BUSY_WAITS) + 1
NOT_SUPPORTED = (
    "<ResponseStatus><statusCode>4</statusCode><subStatusCode>notSupport</subStatusCode></ResponseStatus>"
)
DEVICE_BUSY = BUSY.replace("serviceUnavailable", "deviceBusy")


@pytest.fixture
async def session() -> AsyncIterator[aiohttp.ClientSession]:
    """Yield a session for the links of a test."""
    async with aiohttp.ClientSession() as client:
        yield client


@pytest.fixture
async def link_to(serve: Serve, session: aiohttp.ClientSession) -> Callable[..., Awaitable[IsapiLink]]:
    """Return what makes a link to a fake device."""

    async def make(fake: FakeIsapiDevice) -> IsapiLink:
        server = await serve(fake)
        return IsapiLink(session, Endpoint("127.0.0.1", server.port), fake.username, fake.password)

    return make


@pytest.fixture
async def connect(serve: Serve, session: aiohttp.ClientSession) -> Connect:
    """Return what connects to a fake device, as an application does."""

    async def make(fake: FakeIsapiDevice) -> Hikvision:
        server = await serve(fake)
        return await aiohikvision.connect(
            "127.0.0.1", fake.username, fake.password, port=server.port, session=session
        )

    return make


def asked(fake: FakeIsapiDevice, path: str) -> int:
    """Return how many times a path was asked for, the probe without a login left out."""
    return sum(each == path for _, each in fake.requests) - (path == INFO)


@pytest.mark.parametrize(
    ("status", "body", "later"),
    [
        (503, BUSY, True),
        (503, "", True),
        (503, DEVICE_BUSY, True),
        (503, NOT_SUPPORTED, False),
        (501, "", False),
        (404, "", False),
        (403, NOT_SUPPORTED, False),
        (403, "", False),
        (500, "", False),
    ],
)
def test_which_refusals_may_work_later(status: int, body: str, later: bool) -> None:
    """Only a busy device: what it lacks, or does not allow, stays so."""
    fault = faults.classify(status, body)
    assert fault is not None
    assert faults.may_work_later(fault) is later


@pytest.mark.parametrize("times", [1, len(BUSY_WAITS)])
@pytest.mark.parametrize("path", [INFO, CAPABILITIES, STREAMS, TRIGGERS])
async def test_a_recorder_busy_as_it_connects_keeps_its_cameras_and_events(
    connect: Connect, path: str, times: int
) -> None:
    """One 503 used to leave it with one camera of six, or with no event, until it connected again."""
    calm = await connect(FakeIsapiDevice("nvr"))
    fake = FakeIsapiDevice("nvr", busy={path: times})
    hik = await connect(fake)
    assert asked(fake, path) == times + 1
    assert len(hik.cameras) == len(calm.cameras) == 6
    assert hik.supports == calm.supports
    assert hik.events is not None
    assert calm.events is not None
    assert hik.events.sources == calm.events.sources


@pytest.mark.parametrize("path", [INFO, CAPABILITIES, STREAMS])
async def test_a_device_that_stays_busy_does_not_connect(connect: Connect, path: str) -> None:
    """It says why, in an error to try again after, rather than connect without its cameras."""
    fake = FakeIsapiDevice("nvr", busy={path: FOR_GOOD})
    with pytest.raises(faults.DeviceRejected, match="busy") as raised:
        await connect(fake)
    assert raised.value.retryable
    assert not isinstance(raised.value, faults.Unsupported)
    assert asked(fake, path) == TRIES


async def test_a_busy_list_of_triggers_falls_back_to_their_capabilities(connect: Connect) -> None:
    """A camera without storage fails on the list for good, and still says what it notifies."""
    notifies = (
        "<EventTriggersCap><MotionDetectionTriggerCap><EventTriggerNotificationList><EventTriggerNotification>"
        "<notificationMethod>center</notificationMethod>"
        "</EventTriggerNotification></EventTriggerNotificationList></MotionDetectionTriggerCap></EventTriggersCap>"
    )
    fake = FakeIsapiDevice("nvr", busy={TRIGGERS: FOR_GOOD}, overrides={TRIGGERS_CAP: (200, notifies)})
    hik = await connect(fake)
    assert asked(fake, TRIGGERS) == TRIES
    assert asked(fake, TRIGGERS_CAP) == 1
    assert len(hik.cameras) == 6


async def test_a_device_with_events_busy_for_both_lists_does_not_connect(connect: Connect) -> None:
    fake = FakeIsapiDevice("nvr", busy={TRIGGERS: FOR_GOOD, TRIGGERS_CAP: FOR_GOOD})
    with pytest.raises(faults.DeviceRejected) as raised:
        await connect(fake)
    assert raised.value.retryable


async def test_a_device_that_shows_no_video_nor_events_connects_without_them(connect: Connect) -> None:
    """Its 503 may be for good: nothing it says of itself is missed."""
    fake = FakeIsapiDevice(
        "nvr",
        overrides={CAPABILITIES: (404, "")},
        busy={STREAMS: FOR_GOOD, TRIGGERS: FOR_GOOD, TRIGGERS_CAP: FOR_GOOD, CHANNEL_EVENTS: FOR_GOOD},
    )
    hik = await connect(fake)
    assert [len(camera.streams) for camera in hik.cameras] == [0]
    assert hik.events is not None
    assert hik.events.sources == ()


@pytest.mark.parametrize("path", [STREAMS, TRIGGERS_CAP])
async def test_another_refusal_of_a_device_that_shows_nothing_is_raised(connect: Connect, path: str) -> None:
    refusal = BUSY.replace("serviceUnavailable", "badParameters")
    fake = FakeIsapiDevice("nvr", overrides={CAPABILITIES: (404, ""), path: (503, refusal)})
    if path == TRIGGERS_CAP:
        fake.overrides[TRIGGERS] = (500, "")
    with pytest.raises(faults.DeviceRejected) as raised:
        await connect(fake)
    assert not raised.value.retryable


async def test_a_busy_door_station_keeps_its_doors(connect: Connect) -> None:
    """What a device may lack is asked for once more too."""
    calm = await connect(FakeIsapiDevice("door_station"))
    hik = await connect(FakeIsapiDevice("door_station", busy={DOORS: 1}))
    assert calm.door_station is not None
    assert hik.door_station is not None
    assert hik.door_station.info == calm.door_station.info


async def test_what_is_busy_for_good_is_missing_and_costs_one_request_from_then_on(
    link_to: Callable[..., Awaitable[IsapiLink]],
) -> None:
    """A recorder answers 503 of where it posts its events, always; it may still answer one day."""
    path = "/ISAPI/Event/notification/httpHosts/capabilities"
    fake = FakeIsapiDevice("nvr")
    link = await link_to(fake)
    assert await link.read_xml(path, optional=True) is None
    assert asked(fake, path) == 2
    assert await link.read_text(path, optional=True) is None
    assert asked(fake, path) == 3
    assert path not in link.unsupported
    fake.overrides[path] = (200, "<HttpHostNotificationCap/>")
    assert await link.read_xml(path, optional=True) is not None


async def test_a_busy_device_that_then_lacks_it_is_not_asked_again(
    link_to: Callable[..., Awaitable[IsapiLink]],
) -> None:
    fake = FakeIsapiDevice("nvr", busy={STREAMS: 1}, overrides={STREAMS: (404, "")})
    link = await link_to(fake)
    assert await link.read_xml(STREAMS, optional=True, needed=True) is None
    assert asked(fake, STREAMS) == 2
    assert await link.read_xml(STREAMS, optional=True, needed=True) is None
    assert asked(fake, STREAMS) == 2


async def test_a_busy_camera_is_not_taken_for_one_of_before_isapi(connect: Connect) -> None:
    """Cameras answer by CGI too: a 503 of ISAPI left the link there, without events."""
    fake = FakeIsapiDevice("camera_g2", busy={INFO: 1})
    fake.documents["/System/deviceInfo"] = fake._index[INFO][1]
    hik = await connect(fake)
    assert not hik.device.link.cgi
    assert ("GET", "/System/deviceInfo") not in fake.requests
    assert hik.events is not None
    assert hik.events.sources


@pytest.mark.parametrize(
    "answer", [(404, ""), (403, ""), (503, ""), (200, "<html><body>Loading</body></html>")]
)
async def test_a_device_that_starts_is_known_once_it_answers(
    link_to: Callable[..., Awaitable[IsapiLink]], answer: tuple[int, str]
) -> None:
    """A web server that starts answers anything of who the device is: none of it is kept."""
    fake = FakeIsapiDevice("camera_g2")
    system = System(await link_to(fake))
    known = (await system.identity()).serial
    starting = System(await link_to(fake))
    fake.overrides[INFO] = answer
    with pytest.raises(aiohikvision.HikvisionError):
        await starting.identity()
    del fake.overrides[INFO]
    assert (await starting.identity()).serial == known


@pytest.mark.parametrize("answer", [BUSY, DEVICE_BUSY, ""], ids=["unavailable", "busy", "empty"])
async def test_a_picture_refused_by_a_busy_device_is_asked_again_once(connect: Connect, answer: str) -> None:
    fake = FakeIsapiDevice("camera_g2", overrides={PICTURE: (503, answer), RELAYED_PICTURE: (404, "")})
    hik = await connect(fake)
    assert hik.camera is not None
    with pytest.raises((faults.Unavailable, faults.DeviceRejected)):
        await hik.camera.snapshot()
    assert asked(fake, PICTURE) == 2
    del fake.overrides[PICTURE]
    fake.busy[PICTURE] = 1
    assert (await hik.camera.snapshot()).startswith(b"\xff\xd8")
    assert asked(fake, PICTURE) == 4


async def test_a_picture_the_device_lacks_is_asked_for_once(connect: Connect) -> None:
    fake = FakeIsapiDevice("camera_g2", overrides={PICTURE: (404, ""), RELAYED_PICTURE: (404, "")})
    hik = await connect(fake)
    assert hik.camera is not None
    with pytest.raises(faults.Unsupported):
        await hik.camera.snapshot()
    assert asked(fake, PICTURE) == 1
