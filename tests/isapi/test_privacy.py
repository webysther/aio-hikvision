"""Full-frame privacy masks preserve a camera's drawn mask document."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.services.privacy import Privacy, PrivacyState, interpret
from aiohikvision.services.write import VerifyMismatch

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink


def _mask(points: list[tuple[int, int]], *, enabled: bool = False, size: tuple[int, int] = (704, 576)) -> str:
    coordinates = "".join(
        f"<RegionCoordinates><positionX>{x}</positionX><positionY>{y}</positionY></RegionCoordinates>"
        for x, y in points
    )
    return (
        f"<PrivacyMask><enabled>{str(enabled).lower()}</enabled>"
        f"<normalizedScreenSize><normalizedScreenWidth>{size[0]}</normalizedScreenWidth>"
        f"<normalizedScreenHeight>{size[1]}</normalizedScreenHeight></normalizedScreenSize>"
        "<PrivacyMaskRegionList><PrivacyMaskRegion><enabled>false</enabled>"
        f"<RegionCoordinatesList>{coordinates}</RegionCoordinatesList>"
        "</PrivacyMaskRegion></PrivacyMaskRegionList></PrivacyMask>"
    )


FULL = [(0, 0), (704, 0), (704, 576), (0, 576)]


@pytest.mark.parametrize(
    ("points", "expected"),
    [
        (FULL, True),
        ([(0, 5), (704, 5), (704, 576), (0, 576)], True),
        ([(0, 0), (176, 0), (176, 576), (0, 576)], False),
        ([(0, 0), (704, 0)], False),
    ],
)
def test_full_frame_mask_is_recognised(points: list[tuple[int, int]], expected: bool) -> None:
    assert interpret(parse(_mask(points))) == PrivacyState(False, expected)


class _Link:
    def __init__(self, text: str) -> None:
        self.text = text

    async def call(self, method: str, path: str) -> SimpleNamespace:
        assert (method, path) == ("GET", "/ISAPI/System/Video/inputs/channels/1/privacyMask")
        return SimpleNamespace(text=self.text)

    async def write_xml(self, path: str, text: str) -> None:
        assert path == "/ISAPI/System/Video/inputs/channels/1/privacyMask"
        self.text = text

    async def read_xml(self, path: str, *, optional: bool) -> object:
        assert path == "/ISAPI/System/Video/inputs/channels/1/privacyMask"
        assert optional
        return parse(self.text)


async def test_switch_snaps_a_full_frame_mask_to_its_corners() -> None:
    link = _Link(_mask([(0, 5), (704, 5), (704, 576), (0, 576)]))
    assert await Privacy(cast("IsapiLink", link)).switch(on=True) == PrivacyState(True, True)
    assert "<positionY>0</positionY>" in link.text
    assert "<positionY>576</positionY>" in link.text


async def test_switch_refuses_a_partial_mask() -> None:
    link = _Link(_mask([(0, 0), (176, 0), (176, 576), (0, 576)]))
    with pytest.raises(Unsupported, match="no mask covering the whole frame"):
        await Privacy(cast("IsapiLink", link)).switch(on=True)


def test_a_mask_without_its_screen_covers_nothing_known() -> None:
    """Without the size of the screen it is drawn on, no region is known to cover the frame."""
    document = _mask(FULL, enabled=True).replace("normalizedScreenSize>", "otherSize>")
    assert interpret(parse(document)) == PrivacyState(True, False)


async def test_switch_off_leaves_the_region_as_it_is() -> None:
    link = _Link(_mask(FULL, enabled=True))
    assert await Privacy(cast("IsapiLink", link)).switch(on=False) == PrivacyState(False, True)
    assert "<PrivacyMaskRegion><enabled>false</enabled>" in link.text


async def test_switch_refuses_a_mask_without_its_switch() -> None:
    link = _Link(_mask(FULL).replace("<PrivacyMask><enabled>false</enabled>", "<PrivacyMask>"))
    with pytest.raises(Unsupported, match="no element enabled"):
        await Privacy(cast("IsapiLink", link)).switch(on=True)


class _Stuck(_Link):
    """A device that answers a write but keeps its document."""

    async def write_xml(self, path: str, text: str) -> None:
        assert path == "/ISAPI/System/Video/inputs/channels/1/privacyMask"


async def test_switch_that_does_not_stick() -> None:
    link = _Stuck(_mask(FULL))
    with pytest.raises(VerifyMismatch, match="did not stick"):
        await Privacy(cast("IsapiLink", link)).switch(on=True)
