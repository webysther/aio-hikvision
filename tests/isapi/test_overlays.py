"""The date and channel name over the picture: a door station's answer, and made-up ones."""

from __future__ import annotations

from typing import TYPE_CHECKING

import aiohttp
import pytest

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.models.overlays import DateOverlay, NameOverlay, PictureOverlays
from aiohikvision.parsers.overlays import parse_overlays
from aiohikvision.services.overlays import Overlays
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]

PATH = "/ISAPI/System/Video/inputs/channels/1/overlays"


@pytest.fixture
async def fake() -> FakeIsapiDevice:
    return FakeIsapiDevice("door_station")


@pytest.fixture
async def overlays(fake: FakeIsapiDevice, serve: Serve) -> AsyncIterator[Overlays]:
    server = await serve(fake)
    async with aiohttp.ClientSession() as session:
        yield Overlays(IsapiLink(session, Endpoint("127.0.0.1", server.port), fake.username, fake.password))


async def test_the_overlays_of_a_door_station(overlays: Overlays) -> None:
    found = await overlays.read()
    assert found is not None
    assert found.screen == (704, 480)
    assert found.date == DateOverlay(
        enabled=True, position=(0, 470), style="YYYY-MM-DD", twelve_hours=False, weekday=False
    )
    assert found.name is not None
    assert (found.name.enabled, found.name.position) == (True, (610, 474))
    styles = await overlays.date_styles()
    assert "DD-MM-YYYY" in styles


async def test_a_channel_without_overlays(overlays: Overlays) -> None:
    assert await overlays.read(7) is None
    assert await overlays.date_styles(7) == ()


def test_overlays_with_little_in_them() -> None:
    assert parse_overlays(parse("<VideoOverlay/>")) == PictureOverlays()
    sparse = (
        "<VideoOverlay><DateTimeOverlay/><channelNameOverlay><positionX>1</positionX></channelNameOverlay>"
    )
    assert parse_overlays(parse(f"{sparse}</VideoOverlay>")) == PictureOverlays(DateOverlay(), NameOverlay())


async def test_the_date_and_the_name_are_changed(fake: FakeIsapiDevice, overlays: Overlays) -> None:
    await overlays.change_date(style="DD-MM-YYYY", twelve_hours=True, weekday=True, position=(10, 20))
    await overlays.change_name(name="Gate & garden", position=(30, 40))
    assert [path for _, path, _ in fake.writes] == [PATH, PATH]
    found = await overlays.read()
    assert found is not None
    assert found.date == DateOverlay(
        enabled=True, position=(10, 20), style="DD-MM-YYYY", twelve_hours=True, weekday=True
    )
    assert found.name == NameOverlay(enabled=True, position=(30, 40), name="Gate & garden")
    await overlays.change_date(twelve_hours=False, weekday=False)
    again = await overlays.read()
    assert again is not None
    assert again.date is not None
    assert (again.date.twelve_hours, again.date.weekday, again.date.style) == (False, False, "DD-MM-YYYY")


async def test_nothing_to_change_is_not_written(fake: FakeIsapiDevice, overlays: Overlays) -> None:
    await overlays.change_date()
    await overlays.change_name()
    assert fake.writes == []


async def test_a_date_without_the_day_of_the_week(fake: FakeIsapiDevice, overlays: Overlays) -> None:
    fake.documents[PATH] = "<VideoOverlay><DateTimeOverlay/></VideoOverlay>"
    with pytest.raises(Unsupported, match="displayWeek"):
        await overlays.change_date(weekday=True)
    assert fake.writes == []
