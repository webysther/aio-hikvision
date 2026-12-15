"""Image settings that exclude each other: the table, the switch of a choice, and the writes.

The camera of these tests is a DS-2CD2385G1 as pyHik's fixtures have it (BLC and HLC on, WDR
off, no defog), behind a double that refuses features on together the way the measured firmware
do: one code both ways (``MutexWithWDR``), or one per direction (``HLCMutexWDROrDehaze`` and
``WDROrDehazeMutexHLC``).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import TYPE_CHECKING

import aiohttp
import pytest
from aiohttp import web

import aiohikvision
from aiohikvision.isapi.wire.faults import DeviceRejected, Forbidden, Unsupported
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import RawDocument, parse
from aiohikvision.parsers.image_conflicts import (
    CONFLICTS,
    FEATURES,
    Feature,
    blockers,
    feature_of,
    flag_of,
    is_off,
    linked_edits,
)
from aiohikvision.parsers.media import image_resource
from aiohikvision.services.settings import image
from aiohikvision.services.settings.image import ImageConflict
from aiohikvision.services.write import VerifyMismatch
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

    from aiohikvision.models.media import ImageSetting

    type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]

UPSTREAM = Path(__file__).parents[2] / "fixtures" / "upstream" / "pyhik"
VALUES = (UPSTREAM / "image_values_fixed_basic-DS-2CD2385G1.xml").read_text()
CAPABILITIES = (UPSTREAM / "image_capabilities_fixed_basic-DS-2CD2385G1.xml").read_text()
ROOT = "/ISAPI/Image/channels/1"
RELAYED = "/ISAPI/ContentMgmt/ImageProxy/channels/1"

MUTEX_WITH_WDR = {
    (Feature.WDR, Feature.BLC): "MutexWithWDR",
    (Feature.WDR, Feature.HLC): "MutexWithWDR",
    (Feature.BLC, Feature.WDR): "MutexWithWDR",
    (Feature.HLC, Feature.WDR): "MutexWithWDR",
}
"""Firmware that answers one code both ways: (turned on, already on) -> refusal."""
PER_DIRECTION = {
    (Feature.WDR, Feature.HLC): "HLCMutexWDROrDehaze",
    (Feature.DEFOG, Feature.HLC): "HLCMutexWDROrDehaze",
    (Feature.HLC, Feature.WDR): "WDROrDehazeMutexHLC",
    (Feature.HLC, Feature.DEFOG): "WDROrDehazeMutexHLC",
}
"""DS-2CD2385G1: a code per direction."""


def _refusal(status: int, code: str) -> web.Response:
    return web.Response(
        status=status,
        text=f"<ResponseStatus><statusCode>6</statusCode><subStatusCode>{code}</subStatusCode></ResponseStatus>",
        content_type="application/xml",
    )


def _on(document: str) -> set[Feature]:
    """The features on in a whole image document."""
    node = parse(document)
    on = set()
    if (node.text("WDR/mode") or "close").lower() != "close":
        on.add(Feature.WDR)
    if (node.text("Dehaze/DehazeMode") or "close").lower() != "close":
        on.add(Feature.DEFOG)
    for feature, section in ((Feature.HLC, "HLC"), (Feature.BLC, "BLC")):
        if node.flag(f"{section}/enabled"):
            on.add(feature)
    return on


class Camera:
    """The image settings of a camera, its whole document and the resource of each section.

    It checks a change against what is on now, as the measured firmware do, and keeps it
    unless ``rules`` refuse it. ``refusals`` of a section (or of the whole document, by its
    path) come first, one per write of it; ``kept`` is an edit of the document it ignores;
    ``sections=False`` serves no section resource, ``refuse_sections`` refuses their writes as
    unsupported.
    """

    def __init__(
        self,
        document: str = VALUES,
        rules: dict[tuple[Feature, Feature], str] | None = None,
        *,
        root: str = ROOT,
        sections: bool = True,
        refuse_sections: bool = False,
        stubborn: str | None = None,
    ) -> None:
        self.document = document
        self.rules = MUTEX_WITH_WDR if rules is None else rules
        self.root = root
        self.sections = sections
        self.refuse_sections = refuse_sections
        self.stubborn = stubborn
        self.refusals: dict[str, list[tuple[int, str]]] = {}
        """Refusals of the next writes of a section, (HTTP status, subStatusCode), one per write."""
        self.kept: tuple[str, str] | None = None
        """A text the camera ignores in what it is sent: it keeps the second instead."""
        self.puts: list[tuple[str, str]] = []

    def section_names(self) -> list[str]:
        return [child.name for child in parse(self.document).children() if list(child.children())]

    def install(self, fake: FakeIsapiDevice) -> None:
        fake.responders[self.root] = self._whole
        if self.sections:
            for name in self.section_names():
                fake.responders[f"{self.root}/{image_resource(name)}"] = self._section(name)

    def _span(self, name: str) -> re.Match[str]:
        found = re.search(rf"<{name}\b[^>]*>.*?</{name}>", self.document, flags=re.DOTALL)
        assert found is not None
        return found

    def _whole(self, method: str, body: str) -> web.Response:
        if method == "GET":
            return web.Response(text=self.document, content_type="application/xml")
        return self._put(self.root, body)

    def _section(self, name: str) -> Callable[[str, str], web.Response]:
        def handle(method: str, body: str) -> web.Response:
            if method == "GET":
                return web.Response(text=self._span(name).group(0), content_type="application/xml")
            if self.refuse_sections:
                self.puts.append((name, body))
                return _refusal(403, "notSupport")
            span = self._span(name)
            return self._put(name, self.document[: span.start()] + body + self.document[span.end() :])

        return handle

    def _put(self, where: str, candidate: str) -> web.Response:
        self.puts.append((where, candidate))
        if self.refusals.get(where):
            return _refusal(*self.refusals[where].pop(0))
        if self.kept is not None:
            candidate = candidate.replace(*self.kept)
        before, after = _on(self.document), _on(candidate)
        if self.stubborn is not None and Feature.WDR in after - before:
            return _refusal(400, self.stubborn)
        for turned in after - before:
            for already in before - {turned}:
                code = self.rules.get((turned, already))
                if code is not None:
                    return _refusal(400 if code == "MutexWithWDR" else 403, code)
        self.document = candidate
        return web.Response(text="<ResponseStatus><statusCode>1</statusCode></ResponseStatus>")

    def text(self, path: str) -> str | None:
        return parse(self.document).text(path)


@pytest.fixture
async def session() -> AsyncIterator[aiohttp.ClientSession]:
    async with aiohttp.ClientSession() as client:
        yield client


async def _camera(serve: Serve, camera: Camera) -> tuple[FakeIsapiDevice, int]:
    fake = FakeIsapiDevice("camera_g3")
    fake.documents[f"{ROOT}/capabilities"] = CAPABILITIES
    camera.install(fake)
    server = await serve(fake)
    assert server.port is not None
    return fake, server.port


async def _link(serve: Serve, session: aiohttp.ClientSession, camera: Camera) -> IsapiLink:
    fake = FakeIsapiDevice("camera_g3")
    camera.install(fake)
    server = await serve(fake)
    return IsapiLink(session, Endpoint("127.0.0.1", server.port), fake.username, fake.password)


async def _settings(hik: aiohikvision.Hikvision) -> dict[str, ImageSetting]:
    camera = hik.camera
    assert camera is not None
    return {str(setting): setting for setting in await camera.image()}


# The table, pure


def test_each_refusal_names_what_to_switch_off() -> None:
    assert blockers("MutexWithWDR", "WDR/mode") == (Feature.BLC, Feature.HLC)
    assert blockers("mutexwithwdr", "wdr/MODE") == (Feature.BLC, Feature.HLC)  # any case
    assert blockers("MutexWithWDR", "BLC/enabled") == (Feature.WDR,)
    assert blockers("WDRNotDisable", "Color/brightnessLevel") == (Feature.WDR,)
    assert blockers("HLCNotDisable", "Gain/GainLevel") == (Feature.HLC,)
    assert blockers("BLCNotDisable", "Gain/GainLevel") == (Feature.BLC,)
    for code in ("HLCMutexWDROrDehaze", "WDROrDehazeMutexHLC"):
        assert blockers(code, "HLC/enabled") == (Feature.WDR, Feature.DEFOG)
        assert blockers(code, "HLC/HLCMode") == (Feature.WDR, Feature.DEFOG)  # its linked choice
        assert blockers(code, "WDR/mode") == (Feature.HLC,)
        assert blockers(code, "Dehaze/DehazeMode") == (Feature.HLC,)
        assert blockers(code, "Shutter/ShutterLevel") is None  # a state the caller did not make
    assert blockers("WDRNotDisable", "WDR/mode") is None  # it would undo the change
    assert blockers("badXmlContent", "WDR/mode") is None
    assert blockers("", "WDR/mode") is None


def test_the_table_names_only_features_it_knows() -> None:
    for row in CONFLICTS:
        assert set(row.blockers) <= set(FEATURES)
        assert row.changing not in row.blockers
    for feature, toggle in FEATURES.items():
        assert feature_of(toggle.path) is feature
    assert feature_of("Color/brightnessLevel") is None


def test_a_choice_and_its_switch_are_written_together() -> None:
    # The choice left out while its switch is off: switched on, added.
    assert linked_edits("BLC/BLCMode", "UP", None, "false") == {"BLC/BLCMode": "UP", "BLC/enabled": "true"}
    # Off: its switch off; the choice written too when the device holds it.
    assert linked_edits("BLC/BLCMode", "CLOSE", "AUTO", "true") == {
        "BLC/BLCMode": "CLOSE",
        "BLC/enabled": "false",
    }
    assert linked_edits("BLC/BLCMode", "CLOSE", None, "true") == {"BLC/enabled": "false"}
    assert linked_edits("BLC/BLCMode", "CLOSE", None, "false") == {}  # off already
    # From its off option to another: switched on.
    assert linked_edits("HLC/HLCMode", "auto", "close", "false") == {
        "HLC/HLCMode": "auto",
        "HLC/enabled": "true",
    }
    # On already: only the choice.
    assert linked_edits("BLC/BLCMode", "UP", "AUTO", "true") == {"BLC/BLCMode": "UP"}
    # A choice the device holds while its switch is off (a door station's BLC area) is its own.
    assert linked_edits("BLC/BLCMode", "UP", "CENTER", "false") == {"BLC/BLCMode": "UP"}
    # The image flip: a direction switches it on.
    assert linked_edits("ImageFlip/ImageFlipStyle", "UPDOWN", None, "false") == {
        "ImageFlip/ImageFlipStyle": "UPDOWN",
        "ImageFlip/enabled": "true",
    }
    # Without a switch: the element alone, or nothing to write it in.
    assert linked_edits("BLC/BLCMode", "UP", "AUTO", None) == {"BLC/BLCMode": "UP"}
    assert linked_edits("Color/brightnessLevel", "60", "50", None) == {"Color/brightnessLevel": "60"}
    assert linked_edits("Color/brightnessLevel", "60", None, None) is None
    assert flag_of("blc/blcmode") == "BLC/enabled"
    assert flag_of("WDR/mode") is None
    assert is_off(" CLOSE ")
    assert not is_off("open")


def test_an_element_goes_after_its_sibling() -> None:
    document = RawDocument("<BLC><enabled>false</enabled><BLCRegionList/></BLC>")
    assert document.insert_after("enabled", "BLCMode", "UP & DOWN")
    assert (
        document.text == "<BLC><enabled>false</enabled><BLCMode>UP &amp; DOWN</BLCMode><BLCRegionList/></BLC>"
    )
    assert not document.insert_after("missing", "BLCMode", "UP")


def test_each_setting_s_section_has_its_resource() -> None:
    for setting in image.SETTINGS:
        assert image_resource(setting.section) == setting.resource, setting.key
    assert image.keys_of(["HLC/enabled", "wdr/MODE", "HLC/HLCMode", "HLC/enabled"]) == ("hlc", "wdr")


# The writes: level 3 (camera.set_image), level 2 (image.change, and image.write of the settings)


async def test_turning_wdr_on_switches_off_blc_and_hlc_first(serve: Serve) -> None:
    camera = Camera()
    fake, port = await _camera(serve, camera)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=port) as hik:
        settings = await _settings(hik)
        assert hik.camera is not None
        changed = await hik.camera.set_image(settings["WDR/mode"], "open")
    assert changed == {"BLC/enabled": "false", "HLC/enabled": "false"}
    assert (camera.text("WDR/mode"), camera.text("BLC/enabled"), camera.text("HLC/enabled")) == (
        "open",
        "false",
        "false",
    )
    # Refused, BLC off, HLC off, again: each in the resource of its section.
    assert [where for where, _ in camera.puts] == ["WDR", "BLC", "HLC", "WDR"]


async def test_a_code_per_direction(serve: Serve, session: aiohttp.ClientSession) -> None:
    camera = Camera(rules=PER_DIRECTION)  # BLC on is no conflict on this firmware
    link = await _link(serve, session, camera)
    assert await image.change(link, (ROOT,), "WDR/mode", "open") == {"HLC/enabled": "false"}
    assert camera.text("WDR/mode") == "open"
    # HLC back on: WDR off (the camera has no defog: nothing to switch off there).
    assert await image.change(link, (ROOT,), "HLC/enabled", "true") == {"WDR/mode": "close"}
    assert (camera.text("WDR/mode"), camera.text("HLC/enabled")) == ("close", "true")


async def test_through_the_settings_the_keys_of_the_others_come_back(
    serve: Serve, session: aiohttp.ClientSession
) -> None:
    camera = Camera()
    link = await _link(serve, session, camera)
    # Read back after each write.
    assert await image.write(link, "1", "wdr", "mode", "open") == ("blc", "hlc")
    assert await image.write(link, "1", "brightness", "brightnessLevel", "60") == ()


async def test_a_refusal_that_is_no_conflict_is_raised_as_it_is(
    serve: Serve, session: aiohttp.ClientSession
) -> None:
    camera = Camera()
    camera.refusals["Color"] = [(400, "badXmlContent")]
    link = await _link(serve, session, camera)
    with pytest.raises(DeviceRejected) as raised:
        await image.change(link, (ROOT,), "Color/brightnessLevel", "60")
    assert raised.value.sub_status == "badXmlContent"
    assert not isinstance(raised.value, ImageConflict)
    assert not hasattr(raised.value, "__notes__")  # nothing was switched off
    assert len(camera.puts) == 1


async def test_nothing_left_to_switch_off(serve: Serve, session: aiohttp.ClientSession) -> None:
    camera = Camera(stubborn="MutexWithWDR")
    link = await _link(serve, session, camera)
    with pytest.raises(ImageConflict) as raised:
        await image.change(link, (ROOT,), "WDR/mode", "open")
    # BLC and HLC were switched off, the camera still refused, and nothing else was on.
    assert raised.value.changed == {"BLC/enabled": "false", "HLC/enabled": "false"}
    assert raised.value.sub_status == "MutexWithWDR"
    assert raised.value.translation_key == "image_conflict"
    assert [where for where, _ in camera.puts] == ["WDR", "BLC", "HLC", "WDR"]


async def test_the_rounds_run_out(serve: Serve, session: aiohttp.ClientSession) -> None:
    camera = Camera()
    link = await _link(serve, session, camera)
    # Refused for BLC, then for HLC, then once more: no round is left.
    camera.refusals["Color"] = [(400, "BLCNotDisable"), (400, "HLCNotDisable"), (400, "MutexWithWDR")]
    with pytest.raises(ImageConflict) as raised:
        await image.change(link, (ROOT,), "Color/brightnessLevel", "60")
    assert raised.value.changed == {"BLC/enabled": "false", "HLC/enabled": "false"}
    assert raised.value.sub_status == "MutexWithWDR"
    assert [where for where, _ in camera.puts] == ["Color", "BLC", "Color", "HLC", "Color"]


async def test_an_error_after_a_switch_off_names_it(serve: Serve, session: aiohttp.ClientSession) -> None:
    camera = Camera()
    link = await _link(serve, session, camera)
    camera.refusals["Color"] = [(400, "HLCNotDisable"), (403, "lowPrivilege")]  # for HLC, then the account
    with pytest.raises(Forbidden) as raised:
        await image.change(link, (ROOT,), "Color/brightnessLevel", "60")
    assert raised.value.__notes__ == ["switched off to make room, and left so: {'HLC/enabled': 'false'}"]
    assert camera.text("HLC/enabled") == "false"


async def test_a_choice_switches_its_feature_on_and_off(serve: Serve, session: aiohttp.ClientSession) -> None:
    # BLC off, its area left out, as the camera writes it while BLC is off.
    camera = Camera(
        VALUES.replace("<enabled>true</enabled>\n<BLCMode>AUTO</BLCMode>", "<enabled>false</enabled>"),
        rules={},
    )
    link = await _link(serve, session, camera)
    assert await image.change(link, (ROOT,), "BLC/BLCMode", "CLOSE") == {}  # off already: nothing sent
    assert camera.puts == []
    assert await image.change(link, (ROOT,), "BLC/BLCMode", "UP") == {"BLC/enabled": "true"}
    assert (camera.text("BLC/enabled"), camera.text("BLC/BLCMode")) == ("true", "UP")
    assert "<enabled>true</enabled><BLCMode>UP</BLCMode>" in camera.puts[-1][1]
    assert await image.change(link, (ROOT,), "BLC/BLCMode", "CLOSE") == {"BLC/enabled": "false"}
    assert (camera.text("BLC/enabled"), camera.text("BLC/BLCMode")) == ("false", "CLOSE")


async def test_the_whole_document_when_a_section_is_refused(
    serve: Serve, session: aiohttp.ClientSession
) -> None:
    camera = Camera(refuse_sections=True)
    link = await _link(serve, session, camera)
    assert await image.change(link, (ROOT,), "Sharpness/SharpnessLevel", "40", verify=True) == {}
    assert [where for where, _ in camera.puts] == ["Sharpness", ROOT]
    assert camera.text("Sharpness/SharpnessLevel") == "40"


async def test_the_whole_document_when_a_section_is_not_served(
    serve: Serve, session: aiohttp.ClientSession
) -> None:
    camera = Camera(sections=False)
    link = await _link(serve, session, camera)
    assert await image.change(link, (ROOT,), "WDR/mode", "open", verify=True) == {
        "BLC/enabled": "false",
        "HLC/enabled": "false",
    }
    assert [where for where, _ in camera.puts] == [ROOT] * 4
    assert camera.text("WDR/mode") == "open"


async def test_the_picture_a_recorder_relays(serve: Serve, session: aiohttp.ClientSession) -> None:
    camera = Camera(root=RELAYED, sections=False)
    link = await _link(serve, session, camera)
    assert await image.change(link, (ROOT, RELAYED), "Color/brightnessLevel", "10") == {}
    assert camera.text("Color/brightnessLevel") == "10"
    with pytest.raises(Unsupported):
        await image.change(link, (ROOT, RELAYED), "Dehaze/DehazeMode", "open")  # it has no defog


async def test_a_value_that_does_not_stick(serve: Serve, session: aiohttp.ClientSession) -> None:
    camera = Camera()
    camera.kept = ("<SharpnessLevel>40<", "<SharpnessLevel>70<")
    link = await _link(serve, session, camera)
    with pytest.raises(VerifyMismatch):
        await image.change(link, (ROOT,), "Sharpness/SharpnessLevel", "40", verify=True)
