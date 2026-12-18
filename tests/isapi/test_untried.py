"""A write nobody is known to have tried on a device says so in the log, once, and is sent."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

import pytest

from aiohikvision.errors import CONFIRM_URL, HELP_URL
from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.services import settings
from aiohikvision.services._untried import UNTRIED, untried
from aiohikvision.services.alarm_panel import AlarmPanel
from aiohikvision.services.ptz import Ptz
from aiohikvision.services.settings import image, temperature_range
from aiohikvision.services.system import System

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink


class Link:
    """A link that keeps what it is asked to write; it has no document to read."""

    def __init__(self) -> None:
        self.written: list[str] = []

    async def write_xml(self, path: str, _document: str) -> None:
        self.written.append(path)

    async def read_text(self, path: str, **_: object) -> str:
        msg = f"{path} is not there"
        raise Unsupported(msg)


@pytest.fixture
def said(caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch) -> pytest.LogCaptureFixture:
    """Return the log, as if nothing had been said yet."""
    monkeypatch.setattr("aiohikvision.services._untried._SAID", set())
    caplog.set_level(logging.WARNING, logger="aiohikvision")
    return caplog


def _names(log: pytest.LogCaptureFixture) -> list[str]:
    return [record.getMessage().partition(" was never tried")[0] for record in log.records]


async def test_it_is_said_once_and_sent_every_time(said: pytest.LogCaptureFixture) -> None:
    """The log names the method, what to check and where to tell; both writes leave."""
    link = Link()
    ptz = Ptz(link)
    for _ in range(2):
        await ptz.lock(5)
    assert len(link.written) == 2
    assert _names(said) == ["Ptz.lock"]
    for part in ("check on the device", "python -m aiohikvision report", CONFIRM_URL, HELP_URL):
        assert part in said.text


async def test_what_another_project_does_is_not_said(said: pytest.LogCaptureFixture) -> None:
    """Moving a camera is what Hikvision Bridge does."""
    link = Link()
    await Ptz(link).stop()
    assert link.written
    assert not said.records


def test_the_marks() -> None:
    """A method is named with its class and a function with its module; it keeps its docstring."""
    # A mark is made as its module is imported: the modules of these are, whatever ran before.
    marked = {
        "Ptz.move_to": Ptz.move_to,
        "AlarmPanel.clear_alarm": AlarmPanel.clear_alarm,
        "temperature_range.write": temperature_range.write,
    }
    tried = {"Ptz.move": Ptz.move, "AlarmPanel.disarm": AlarmPanel.disarm, "System.reboot": System.reboot}
    assert set(marked) <= UNTRIED
    assert not set(tried) & UNTRIED
    assert all(write.__doc__ for write in (*marked.values(), *tried.values()))


async def test_it_gives_back_what_the_write_returns(said: pytest.LogCaptureFixture) -> None:
    """The mark changes nothing else."""

    @untried
    async def double(number: int) -> int:
        return number * 2

    try:
        assert await double(2) == 4
    finally:
        UNTRIED.discard(next(name for name in UNTRIED if name.endswith("double")))
    assert len(said.records) == 1


async def test_a_setting_never_tried(said: pytest.LogCaptureFixture) -> None:
    """Said from the settings and from the picture alike, and not for those known to work."""
    link: IsapiLink = Link()  # type: ignore[assignment]  # a double without documents
    assert settings.BY_KEY["brightness"].tried
    assert not settings.BY_KEY["hue"].tried
    assert sum(not setting.tried for setting in image.SETTINGS) == 83
    for key in ("brightness", "hue", "eptz_mode"):
        with pytest.raises((Unsupported, AttributeError)):
            await settings.write(link, "1", key, settings.BY_KEY[key].fields[0], "1")
    assert _names(said) == ["The setting hue", "The setting eptz_mode"]
    for path in ("Color/hueLevel", "GrayRange/grayValueType"):
        with pytest.raises(Unsupported):
            await image.change(link, ("/ISAPI/Image/channels/1",), path, "1")
    assert _names(said) == ["The setting hue", "The setting eptz_mode", "The setting gray_range"]
