"""The whole picture of a camera hidden by a privacy mask somebody drew, and shown again."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

import aiohttp
import pytest
from aiohttp import web

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.services.privacy import Privacy, PrivacyState, interpret
from aiohikvision.services.write import VerifyMismatch
from tests.fakes.isapi import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

MASK = "/ISAPI/System/Video/inputs/channels/1/privacyMask"
GRID = (800, 400)
"""The grid of the documents below: 2% of its width is 16 units, of its height 8."""
WHOLE = ((0, 0), (800, 0), (800, 400), (0, 400))
WINDOW = ((300, 100), (500, 100), (500, 200), (300, 200))
BY_HAND = ((5, 396), (3, 2), (790, 6), (797, 393))
"""The whole frame, as somebody dragged its corners."""


def _points(points: tuple[tuple[int | None, int | None], ...]) -> str:
    """The points of a region; a coordinate that is None is left out."""
    written = (
        "".join(
            f"<{axis}>{place}</{axis}>"
            for axis, place in zip(("positionX", "positionY"), point, strict=True)
            if place is not None
        )
        for point in points
    )
    return "".join(f"<RegionCoordinates>{each}</RegionCoordinates>" for each in written)


def _region(points: tuple[tuple[int | None, int | None], ...] = WHOLE, enabled: str | None = "false") -> str:
    switch = "" if enabled is None else f"<enabled>{enabled}</enabled>"
    return (
        f"<PrivacyMaskRegion><id>1</id>{switch}<privacymaskName>Gate &amp; garden</privacymaskName>\n"
        f"<RegionCoordinatesList>{_points(points)}</RegionCoordinatesList></PrivacyMaskRegion>"
    )


def _mask(*regions: str, enabled: str = "<enabled>false</enabled>", grid: tuple[int, int] = GRID) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<PrivacyMask version="2.0" xmlns="http://www.hikvision.com/ver20/XMLSchema">\n'
        f"{enabled}<normalizedScreenSize><normalizedScreenWidth>{grid[0]}</normalizedScreenWidth>"
        f"<normalizedScreenHeight>{grid[1]}</normalizedScreenHeight></normalizedScreenSize>\n"
        f'<PrivacyMaskRegionList size="4">{"".join(regions)}</PrivacyMaskRegionList>\n'
        "<!-- of this firmware --><vendorExtra kept='yes'/></PrivacyMask>\n"
    )


@pytest.fixture
def camera() -> FakeIsapiDevice:
    """Return a camera whose mask covers the frame but for its first line."""
    return FakeIsapiDevice("camera_g3")


@pytest.fixture
async def privacy(
    camera: FakeIsapiDevice, serve: Callable[[FakeIsapiDevice], Awaitable[TestServer]]
) -> AsyncIterator[Privacy]:
    """Yield the service of that camera."""
    server = await serve(camera)
    async with aiohttp.ClientSession() as session:
        yield Privacy(
            IsapiLink(session, Endpoint("127.0.0.1", server.port), camera.username, camera.password)
        )


# ------------------------------------------------------------------- reading


@pytest.mark.parametrize(
    ("points", "full"),
    [
        (WHOLE, True),
        (BY_HAND, True),
        (WINDOW, False),
        # As far from each edge as it may be: 16 units across, 8 down
        (((16, 8), (784, 8), (784, 392), (16, 392)), True),
        # One unit further, an edge at a time
        (((17, 0), (800, 0), (800, 400), (17, 400)), False),
        (((0, 0), (783, 0), (783, 400), (0, 400)), False),
        (((0, 9), (800, 9), (800, 400), (0, 400)), False),
        (((0, 0), (800, 0), (800, 391), (0, 391)), False),
        # Two points enclose nothing
        (((0, 0), (800, 400)), False),
        ((), False),
        # What is missing is at 0
        (((None, None), (800, None), (800, 400), (None, 400)), True),
        (((800, 0), (800, None), (800, 400)), False),
    ],
)
def test_the_region_that_covers_the_whole_frame(
    points: tuple[tuple[int | None, int | None], ...], full: bool
) -> None:
    assert interpret(parse(_mask(_region(points)))) == PrivacyState(enabled=False, full_frame=full)


def test_the_least_tolerance_is_that_of_a_hand() -> None:
    """On a grid of 100 units 2% would be two of them: eight are let through, and no more."""
    for edge, full in ((8, True), (9, False)):
        region = _region(((edge, 0), (100, 0), (100, 100), (edge, 100)))
        assert interpret(parse(_mask(region, grid=(100, 100)))).full_frame is full


def test_any_region_may_cover_the_frame() -> None:
    assert interpret(parse(_mask(_region(WINDOW), _region(WHOLE)))).full_frame
    assert not interpret(parse(_mask())).full_frame


@pytest.mark.parametrize("grid", [(0, 400), (800, 0)])
def test_no_region_is_known_to_cover_a_grid_of_no_size(grid: tuple[int, int]) -> None:
    assert not interpret(parse(_mask(_region(), grid=grid))).full_frame


def test_no_region_is_known_to_cover_an_unknown_grid() -> None:
    document = _mask(_region())
    without_height = re.sub(r"<normalizedScreenHeight>.*?</normalizedScreenHeight>", "", document)
    without_size = re.sub(r"<normalizedScreenSize>.*?</normalizedScreenSize>", "", document)
    assert not interpret(parse(without_height)).full_frame
    assert not interpret(parse(without_size)).full_frame


@pytest.mark.parametrize(
    ("switch", "enabled"),
    [("<enabled>true</enabled>", True), ("<enabled>false</enabled>", False), ("", False)],
)
def test_whether_the_mask_is_on(switch: str, enabled: bool) -> None:
    """The regions have a switch of their own, which is not the one of the mask."""
    assert interpret(parse(_mask(_region(enabled="true"), enabled=switch))).enabled is enabled


async def test_the_mask_of_a_camera(camera: FakeIsapiDevice, privacy: Privacy) -> None:
    assert await privacy.read() == PrivacyState(enabled=False, full_frame=True)
    assert await privacy.read(2) is None
    assert camera.requests[-1] == ("GET", MASK.replace("/1/", "/2/"))


# ----------------------------------------------------------------- switching


async def test_the_picture_is_hidden_to_the_edges_and_shown_again(
    camera: FakeIsapiDevice, privacy: Privacy
) -> None:
    drawn = camera._index[MASK][1]
    assert await privacy.switch(on=True) == PrivacyState(enabled=True, full_frame=True)
    assert await privacy.switch(on=False) == PrivacyState(enabled=False, full_frame=True)
    (hidden, shown) = camera.writes
    to_the_edge = drawn.replace("<positionY>1</positionY>", "<positionY>0</positionY>")
    assert hidden == ("PUT", MASK, to_the_edge.replace("<enabled>false", "<enabled>true"))
    assert shown == ("PUT", MASK, to_the_edge)


async def test_only_the_region_that_covers_the_frame_is_touched(
    camera: FakeIsapiDevice, privacy: Privacy
) -> None:
    """The first of them, whatever the regions before it lack; all the rest goes back as it came."""
    before = _region(((None, 100), (500, None), (500, 200)), enabled=None)
    after = (_region(BY_HAND), _region(WINDOW))
    camera.documents[MASK] = _mask(before, _region(BY_HAND), *after)
    state = await privacy.switch(on=True)
    assert state == PrivacyState(enabled=True, full_frame=True)
    cornered = _region(((0, 400), (0, 0), (800, 0), (800, 400)), enabled="true")
    expected = _mask(before, cornered, *after, enabled="<enabled>true</enabled>")
    assert camera.writes == [("PUT", MASK, expected)]


async def test_showing_the_picture_leaves_the_switch_of_the_region(
    camera: FakeIsapiDevice, privacy: Privacy
) -> None:
    camera.documents[MASK] = _mask(_region(enabled="true"), enabled="<enabled>true</enabled>")
    await privacy.switch(on=False)
    assert camera.writes == [("PUT", MASK, _mask(_region(enabled="true")))]


async def test_a_region_without_a_switch_is_not_given_one(camera: FakeIsapiDevice, privacy: Privacy) -> None:
    """Nor is the switch of the next region taken for its own."""
    regions = (_region(enabled=None), _region(WINDOW))
    camera.documents[MASK] = _mask(*regions)
    await privacy.switch(on=True)
    assert camera.writes == [("PUT", MASK, _mask(*regions, enabled="<enabled>true</enabled>"))]


async def test_points_halfway_and_without_a_coordinate(camera: FakeIsapiDevice, privacy: Privacy) -> None:
    """A point in the middle goes to 0, one past it to the far edge; what is missing stays so."""
    drawn = ((None, 0), (400, 0), (401, 3), (800, 200), (790, 201), (0, 400))
    camera.documents[MASK] = _mask(_region(drawn), _region(WINDOW))
    await privacy.switch(on=False)
    moved = ((None, 0), (0, 0), (800, 0), (800, 0), (800, 400), (0, 400))
    assert camera.writes == [("PUT", MASK, _mask(_region(moved), _region(WINDOW)))]


async def test_another_channel_is_switched_by_its_own_document(
    camera: FakeIsapiDevice, privacy: Privacy
) -> None:
    second = MASK.replace("/1/", "/2/")
    camera.documents[second] = _mask(_region())
    await privacy.switch(2, on=True)
    assert [path for _, path, _ in camera.writes] == [second]


@pytest.mark.parametrize(
    ("document", "reason"),
    [
        (_mask(_region(WINDOW)), "no mask covering the whole frame"),
        (_mask(), "no mask covering the whole frame"),
        (_mask(_region(), grid=(0, 0)), "no mask covering the whole frame"),
        (_mask(_region(enabled="true"), enabled=""), "no element enabled"),
    ],
)
@pytest.mark.parametrize("on", [True, False])
async def test_a_mask_that_cannot_hide_the_picture_is_not_written(
    camera: FakeIsapiDevice, privacy: Privacy, document: str, reason: str, on: bool
) -> None:
    camera.documents[MASK] = document
    with pytest.raises(Unsupported, match=reason):
        await privacy.switch(on=on)
    assert camera.writes == []


async def test_a_camera_without_a_mask(camera: FakeIsapiDevice, privacy: Privacy) -> None:
    with pytest.raises(Unsupported):
        await privacy.switch(3, on=True)
    assert camera.writes == []


def _answers(after: tuple[int, str]) -> Callable[[str, str], web.Response]:
    """A camera that takes any write, and answers ``after`` to whoever reads the mask then.

    What a responder is asked is kept among the writes of the fake, the reads too.
    """
    answer = (200, _mask(_region()))

    def respond(method: str, body: str) -> web.Response:
        nonlocal answer
        status, text = (200, "") if method == "PUT" else answer
        if method == "PUT":
            answer = after
        return web.Response(status=status, text=text, content_type="application/xml")

    return respond


@pytest.mark.parametrize(
    "after",
    [
        (200, _mask(_region())),  # it kept the mask off
        (200, _mask(_region(), enabled="")),
        (200, "not a document"),
        (404, ""),
    ],
)
async def test_a_write_that_did_not_stick(
    camera: FakeIsapiDevice, privacy: Privacy, after: tuple[int, str]
) -> None:
    camera.responders[MASK] = _answers(after)
    with pytest.raises(VerifyMismatch, match="did not stick") as caught:
        await privacy.switch(on=True)
    assert (caught.value.status, caught.value.sub_status, caught.value.element) == (200, "verify", "enabled")
    assert [method for method, _, _ in camera.writes] == ["GET", "PUT", "GET"]
