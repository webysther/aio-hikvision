"""What homeassistant_hikvision (corvis's integration) asks of a device, answered by this library.

Its client reads who a device is (``deviceInfo``), the channels of a recorder and the alert
stream, with aiohttp in Home Assistant's event loop, and sends Basic authentication to every
device; the integration turns an alert off once the device has stopped posting it for a while.
The library answers the same from the fake devices, served on localhost; where it does otherwise
on purpose (Basic over plain HTTP), the test says why.

What pyHik reads too is pinned once, in ``test_pyhik_devices.py``: who each device is (``WHO``),
the channels of each (``STREAMS``: a channel is a number, ``1`` where homeassistant_hikvision has
the text ``"1"``), motion on the alert stream (``test_motion_on_the_alert_stream``) and the kind
of each alert type homeassistant_hikvision names (``KINDS``). A recorder's channels are listed
in ``tests/isapi/test_patterns.py`` as well (``test_a_recorder_has_a_camera_per_channel``), and
the alert stream is read in ``tests/isapi/test_events.py``
(``test_watch_runs_the_stream_and_yields_each_change``).
"""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import TYPE_CHECKING, Final

import pytest
from aiohttp import web

from aiohikvision import EventSource, InsecureAuth
from tests.fakes import FakeIsapiDevice
from tests.fakes.isapi import INFO, event_xml
from tests.fakes.served import connect

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from tests.fakes.served import Certificate
    from tests.upstream.conftest import Serve

WAIT: Final = 30
"""Seconds a test waits for what should come at once: only a test that hangs reaches them."""
RECOVERY_PERIOD: Final = timedelta(minutes=1)
"""homeassistant_hikvision's default recovery period: an alert turns off a minute after its last post."""
OWN_RECOVERY_PERIOD: Final = timedelta(seconds=20)
"""Made up: an alert's own recovery period, as homeassistant_hikvision sets one for a type on a channel."""
EARLY: Final = timedelta(seconds=1)
"""How long before its time an event is checked to be still on."""
MOTION: Final = EventSource("vmd", 1)
"""Motion on channel 1."""
LINE_CROSSING: Final = EventSource("linedetection", 1)
"""A line crossing on channel 1."""


def basic_only() -> FakeIsapiDevice:
    """Return a camera that offers Basic authentication alone, as the firmware of old cameras does."""
    return FakeIsapiDevice("camera_g2", basic=True, digest=False)


def answer_once_asked(
    fake: FakeIsapiDevice, mine: asyncio.Event, other: asyncio.Event
) -> Callable[[str, str], Awaitable[web.Response]]:
    """Return an answer to ``deviceInfo`` that sets ``mine``, then waits for ``other``."""
    document = fake._index[INFO][1]

    async def answer(_method: str, _body: str) -> web.Response:
        mine.set()
        await other.wait()
        return web.Response(text=document, content_type="application/xml")

    return answer


async def test_two_devices_connect_at_once(serve: Serve) -> None:
    """``connect()`` waits on the network in the event loop: asyncio connects two devices at once.

    Each device says who it is only once the other was asked, so neither connection ends unless
    both are under way together. An integration reads its devices in Home Assistant's own loop,
    as homeassistant_hikvision's client does.
    """
    camera, recorder = FakeIsapiDevice("camera_g2"), FakeIsapiDevice("nvr")
    camera_asked, recorder_asked = asyncio.Event(), asyncio.Event()
    camera.responders[INFO] = answer_once_asked(camera, camera_asked, recorder_asked)
    recorder.responders[INFO] = answer_once_asked(recorder, recorder_asked, camera_asked)
    camera_server, recorder_server = await serve(camera), await serve(recorder)
    async with asyncio.timeout(WAIT):
        first, second = await asyncio.gather(
            connect(camera, camera_server), connect(recorder, recorder_server)
        )
    try:
        assert (first.name, second.name) == ("Back Fence", "NVR")
    finally:
        await first.close()
        await second.close()


async def test_basic_over_plain_http_is_refused(serve: Serve) -> None:
    """A device that offers only Basic over plain HTTP raises ``InsecureAuth``, on purpose.

    Basic would carry the password readable to anyone on the network: the library sends it over
    plain HTTP only when asked to (``allow_basic_over_http``), where homeassistant_hikvision
    sends Basic to every device.
    """
    fake = basic_only()
    server = await serve(fake)
    with pytest.raises(InsecureAuth):
        async with connect(fake, server):
            pass


async def test_basic_over_plain_http_when_allowed(serve: Serve) -> None:
    """Allowed, Basic over plain HTTP reads a device that offers nothing else, at the first try."""
    fake = basic_only()
    server = await serve(fake)
    async with connect(fake, server, allow_basic_over_http=True) as hik:
        assert (hik.name, hik.device.link.auth_scheme) == ("Back Fence", "basic")
    assert fake.failed_logins == 0


async def test_basic_over_https_with_the_devices_own_certificate(
    serve: Serve, device_certificate: Certificate
) -> None:
    """Over HTTPS, Basic needs no option; the device's own certificate is trusted through ``ssl_context``.

    homeassistant_hikvision reaches such a device with ``ignore_ssl_errors``, which checks no
    certificate at all.
    """
    fake = basic_only()
    server = await serve(fake, ssl=device_certificate.server)
    async with connect(fake, server, ssl_context=device_certificate.client()) as hik:
        assert (hik.name, hik.device.link.auth_scheme) == ("Back Fence", "basic")
    assert fake.failed_logins == 0


async def test_an_event_turns_off_after_the_time_set_for_it(serve: Serve) -> None:
    """An event the device stops posting turns off once the time set for it has passed, not a second before.

    ``events.off_after`` is one time for every event (5 seconds unless set), or a time by event:
    an ``EventSource`` key is one event on one channel. homeassistant_hikvision turns an alert off
    after its recovery period: a minute by default, or the alert's own (an alert type on a channel).
    Each event comes as a bare XML post, as to a notification host, dated before the connection: a
    post is taken whatever its date.
    """
    fake = FakeIsapiDevice("camera_g2")
    server = await serve(fake)
    async with connect(fake, server) as hik:
        events = hik.events
        assert events is not None
        events.off_after = RECOVERY_PERIOD
        assert events.off_after == RECOVERY_PERIOD
        by_event: dict[EventSource | str, timedelta] = {
            MOTION: OWN_RECOVERY_PERIOD,
            LINE_CROSSING: RECOVERY_PERIOD,
        }
        events.off_after = by_event
        assert events.off_after == by_event
        for source in (MOTION, LINE_CROSSING):
            assert events.push(event_xml(source.type).encode(), "application/xml") == 1
            changed = events.state(source).changed
            assert events.state(source).active
            assert changed is not None
            assert events._states.expire(changed + by_event[source] - EARLY) == []
            assert events._states.expire(changed + by_event[source]) == [source]
            assert not events.state(source).active
