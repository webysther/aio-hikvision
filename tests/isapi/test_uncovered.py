"""What this library does not implement yet: it says so, says how to get it, and sends nothing."""

from __future__ import annotations

import inspect
import logging
import sys
from pathlib import Path
from typing import TYPE_CHECKING

import aiohttp
import pytest

from aiohikvision import Device, HikvisionError, NotImplementedYet
from aiohikvision._uncovered_table import FLAGS, RISKY, WRITES
from aiohikvision.errors import HELP_URL, ISSUE_URL
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.uncovered import NAMED, UNCOVERED, find, offered
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]
SIREN = "/ISAPI/SecurityCP/control/siren/<ID>"


@pytest.fixture
async def device(serve: Serve) -> AsyncIterator[tuple[Device, FakeIsapiDevice]]:
    """Yield a door station and the fake behind it."""
    fake = FakeIsapiDevice("door_station")
    server = await serve(fake)
    async with aiohttp.ClientSession() as session:
        link = IsapiLink(session, Endpoint("127.0.0.1", server.port), fake.username, fake.password)
        yield await Device.from_link(link), fake


def test_every_write_is_a_documented_one_with_a_description() -> None:
    """Each is a write, under /ISAPI, once, and says what it does in a sentence."""
    assert {write.method for write in UNCOVERED} == {"PUT", "POST", "DELETE"}
    assert len({(write.method, write.path.lower()) for write in UNCOVERED}) == len(UNCOVERED)
    for write in UNCOVERED:
        assert write.path.startswith("/ISAPI/"), write
        assert " " not in write.path, write
        assert write.does[0].isupper(), write
        assert write.does.endswith("."), write
    assert set(FLAGS) <= set(WRITES)
    assert set(RISKY) <= set(WRITES)


def test_the_documents_count_them_right() -> None:
    """The number ``docs/coverage.md`` gives is the table's."""
    text = (Path(__file__).parents[2] / "docs" / "coverage.md").read_text(encoding="utf-8")
    assert f"Hikvision documents {len(UNCOVERED)} writes" in text


def test_what_can_lose_a_device_is_said_to_be_risky() -> None:
    """A factory reset, a format, a firmware, a password or an address are left out on purpose."""
    for method, path in (
        ("PUT", "/ISAPI/System/factoryReset"),
        ("PUT", "/ISAPI/ContentMgmt/Storage/hdd/1/format"),
        ("PUT", "/ISAPI/System/Network/interfaces/1/ipAddress"),
        ("PUT", "/ISAPI/Security/users/1"),
    ):
        write = find(method, path)
        assert write is not None, path
        assert write.risky, path
        assert "left out on purpose" in str(write.error())


def test_finding_a_write() -> None:
    """Its ids may be written, with a query, in any case; a longer match wins over an id."""
    write = find("put", "/isapi/SecurityCP/control/siren/3?format=json")
    assert write is not None
    assert (write.method, write.path) == ("PUT", SIREN)
    batch = find("PUT", "/ISAPI/Publish/TerminalMgr/terminals/adbDebug/batch")
    assert batch is not None
    assert batch.path.endswith("/batch")
    assert find("DELETE", SIREN) is None  # another method
    assert find("PUT", "/ISAPI/System/reboot") is None  # Device.system restarts it


async def test_asking_for_one_raises_and_sends_nothing(
    device: tuple[Device, FakeIsapiDevice], caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The error says what is missing and how to get it; the log says it once; no request leaves."""
    door, fake = device
    monkeypatch.setattr("aiohikvision.uncovered._SAID", set())
    sent = list(fake.requests)
    caplog.set_level(logging.WARNING, logger="aiohikvision")
    for _ in range(2):
        with pytest.raises(NotImplementedYet) as raised:
            door.not_yet("PUT", "/ISAPI/SecurityCP/control/siren/1")
    error = raised.value
    assert isinstance(error, HikvisionError)
    assert isinstance(error, NotImplementedError)
    assert (error.method, error.path, error.risky) == ("PUT", SIREN, False)
    assert error.translation_key == "not_implemented_yet"
    for said in (
        error.does.rstrip("."),
        "python -m aiohikvision report",
        ISSUE_URL,
        "lend or donate",
        HELP_URL,
    ):
        assert said in str(error)
    assert [record.getMessage() for record in caplog.records] == [str(error)]
    assert fake.requests == sent


async def test_what_is_not_in_the_table_is_a_mistake(device: tuple[Device, FakeIsapiDevice]) -> None:
    """A write a service implements is not said to be missing."""
    with pytest.raises(ValueError, match="not one of the writes"):
        device[0].not_yet("PUT", "/ISAPI/System/reboot")


def test_what_a_device_offers() -> None:
    """A flag that says true announces its writes, in XML or JSON; false, or no flag, none."""
    xml = '<Cap><isSupportCardVerificationRule opt="true,false">true</isSupportCardVerificationRule></Cap>'
    json_text = '{"Cap": {"isSupportTTSText": true, "isSupportWiegandRuleCfg": false}}'
    refused = "<Cap><isSupportLogModeCfg>false</isSupportLogModeCfg></Cap>"
    assert [write.path for write in offered([xml, json_text, refused])] == [
        "/ISAPI/AccessControl/CardVerificationRule",
        "/ISAPI/AccessControl/Verification/ttsText",
    ]
    assert offered([]) == ()
    # Left out on purpose: nobody is asked to try it
    assert offered(["<isSupportFactoryReset>true</isSupportFactoryReset>"]) == ()


async def test_the_report_lists_what_the_device_offers(device: tuple[Device, FakeIsapiDevice]) -> None:
    """Its report has the writes its capabilities announce, as data too."""
    report = await device[0].report()
    assert report.not_covered
    assert report.as_dict()["not_covered"][0] == {
        "method": report.not_covered[0].method,
        "path": report.not_covered[0].path,
        "does": report.not_covered[0].does,
    }


async def test_the_likeliest_have_a_method_that_raises(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each stands for a write of the table, says so in its docstring, and asks the device nothing."""
    monkeypatch.setattr("aiohikvision.uncovered._SAID", set())
    caplog.set_level(logging.WARNING, logger="aiohikvision")
    services = {
        name: kind
        for module in list(sys.modules.values())
        if module.__name__.startswith("aiohikvision.services")
        for name, kind in vars(module).items()
        if inspect.isclass(kind)
    }
    assert NAMED
    for named, (method, path) in NAMED.items():
        owner, _, name = named.partition(".")
        stub = getattr(services[owner], name)
        assert stub.__doc__.startswith("Not implemented yet: "), named
        needed = [
            each
            for each in inspect.signature(stub).parameters.values()
            if each.default is each.empty and each.kind is not each.VAR_POSITIONAL
        ]
        positional = [None for each in needed if each.kind is not each.KEYWORD_ONLY]  # the service too
        keywords = {each.name: None for each in needed if each.kind is each.KEYWORD_ONLY}
        for _ in range(2):
            with pytest.raises(NotImplementedYet) as raised:
                await stub(*positional, **keywords)
        assert (raised.value.method, raised.value.path) == (method, path), named
    assert len(caplog.records) == len(NAMED)


def test_the_documents_list_those_methods() -> None:
    """``docs/coverage.md`` names each, and how many they are."""
    text = (Path(__file__).parents[2] / "docs" / "coverage.md").read_text(encoding="utf-8")
    assert f"The {len(NAMED)} most likely" in text
    for named in NAMED:
        assert f"`{named.partition('.')[2]}()`" in text, named
