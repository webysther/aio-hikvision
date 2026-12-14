"""A real device, read-only: who it is, its cameras, its live video, its events, its doors.

Run with ``pytest -m device -s`` after filling ``.env``: ``-s`` shows what each test measured.
"""

from __future__ import annotations

import asyncio
import time
from typing import TYPE_CHECKING

import pytest

from aiohikvision import AudioChunk, AudioConfig, DecoderConfig, StreamKind, VideoChunk
from aiohikvision.services.intercom import overview

if TYPE_CHECKING:
    import aiohikvision
    from tests.device.conftest import Account

pytestmark = pytest.mark.device

LIVE_SECONDS = 4.0
JPEG_START = b"\xff\xd8"


async def test_who_it_is(hik: aiohikvision.Hikvision) -> None:
    """Its model, firmware and kind, read once when it connects."""
    assert hik.model
    assert hik.firmware
    print(f"\n{hik.kind} {hik.model} {hik.firmware}; supports {hik.supports}")


async def test_its_cameras(hik: aiohikvision.Hikvision) -> None:
    """Each camera lists its streams, and takes a picture."""
    if hik.camera is None:
        pytest.skip("no camera")
    for camera in hik.cameras:
        assert camera.streams, f"camera {camera.channel} lists no stream"
        print(f"\ncamera {camera.channel}: {', '.join(map(str, camera.streams))}")
    picture = await hik.camera.snapshot()
    assert picture.startswith(JPEG_START)


@pytest.mark.parametrize("stream", [StreamKind.MAIN, StreamKind.SUB])
async def test_live_video(hik: aiohikvision.Hikvision, stream: StreamKind) -> None:
    """The stream plays as WebCodecs takes it: a configuration, then a key picture, then more."""
    camera = hik.camera
    if camera is None:
        pytest.skip("no camera")
    started = time.monotonic()
    first: float | None = None
    pictures = keys = sound = 0
    codec = sound_codec = None
    async with camera.live(stream, audio=True) as view:
        try:
            async with asyncio.timeout(LIVE_SECONDS):
                async for item in view:
                    if isinstance(item, DecoderConfig):
                        codec = item.codec
                    elif isinstance(item, AudioConfig):
                        sound_codec = item.codec
                    elif isinstance(item, VideoChunk):
                        first = first or time.monotonic() - started
                        pictures += 1
                        keys += item.keyframe
                    elif isinstance(item, AudioChunk):
                        sound += 1
        except TimeoutError:
            pass
    print(
        f"\n{stream}: {codec}, first picture after {first}, {pictures} pictures, {keys} key, "
        f"sound {sound_codec} x{sound}"
    )
    assert codec is not None
    assert pictures > 0
    assert keys > 0


async def test_its_events(hik: aiohikvision.Hikvision) -> None:
    """The events it notifies, read from its triggers."""
    if hik.events is None:
        pytest.skip("no events")
    print(f"\nevents: {', '.join(map(str, hik.events.sources)) or 'none'}")


async def test_its_door_station(hik: aiohikvision.Hikvision) -> None:
    """A door station's doors, load, settings and call status, read without changing them."""
    door = hik.door_station
    if door is None:
        pytest.skip("not a door station")
    assert door.info.doors
    health = await door.read_health()
    settings = await door.read_settings()
    values = await door.read_setting_values(settings)
    status = await door.call_status()
    print(
        f"\ndoors {door.info.doors}, {health}, {len(settings)} settings ({len(values)} read), call {status}"
    )
    assert values


async def test_who_its_door_station_lets_in(hik: aiohikvision.Hikvision) -> None:
    """Its persons, their cards, which door passwords are set and the caller, only counted.

    Names, card numbers and passwords are personal data: nothing of them is printed.
    """
    door = hik.door_station
    if door is None:
        pytest.skip("not a door station")
    persons = await door.people.persons()
    cards = await door.people.cards()
    passwords = await door.read_door_passwords()
    caller = await door.read_caller()
    counted_persons = overview.parse_persons(await door.link.read_json(overview.PERSONS_PATH, optional=True))
    counted_cards = overview.parse_cards(await door.link.read_json(overview.CARDS_PATH, optional=True))
    print(
        f"\n{len(persons)} persons, {len(cards)} cards, "
        f"{sum(p.configured for p in passwords)} of {len(passwords)} door passwords set, "
        f"caller {caller.status if caller else None}"
    )
    # The searches find what the door station counts
    assert counted_persons in (None, len(persons))
    assert counted_cards in (None, len(cards))
    assert {card.employee_no for card in cards} <= {person.employee_no for person in persons}


async def test_the_report_is_anonymous(hik: aiohikvision.Hikvision, account: Account) -> None:
    """The report keeps no address nor password of the device."""
    report = (await hik.report()).to_json()
    assert account.host not in report
    assert account.password not in report


async def test_whether_its_video_is_encrypted(hik: aiohikvision.Hikvision) -> None:
    """Read in JSON, else in XML; a device that answers neither says nothing."""
    encrypted = await hik.video_encryption()
    print(f"\nvideo encryption: {encrypted}")
    assert encrypted in (None, True, False)
