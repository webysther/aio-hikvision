"""Device status read over the link, armable inputs, a JSON write without its root, event names."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

import aiohttp
import pytest
from aiohttp import web

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.models.events import EventSource
from aiohikvision.parsers.events import parse_triggers_cap
from aiohikvision.parsers.io import parse_armed
from aiohikvision.parsers.vocabulary import Kind, canonical, kinds_of
from aiohikvision.services import health
from aiohikvision.services.io import IO
from aiohikvision.services.write import patch_json_and_verify
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

NS = 'version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema"'


@pytest.fixture
async def session() -> AsyncIterator[aiohttp.ClientSession]:
    async with aiohttp.ClientSession() as client:
        yield client


async def _link(
    serve: Callable[[FakeIsapiDevice], Awaitable[TestServer]],
    session: aiohttp.ClientSession,
    device: FakeIsapiDevice,
) -> IsapiLink:
    server = await serve(device)
    return IsapiLink(session, Endpoint("127.0.0.1", server.port), device.username, device.password)


def test_a_status_that_is_not_in_numbers() -> None:
    document = parse(
        f"<DeviceStatus {NS}><deviceUpTime>soon</deviceUpTime>"
        "<CPUList><CPU><cpuUtilization>7</cpuUtilization></CPU></CPUList></DeviceStatus>"
    )
    assert health.parse_status(document, memory_in_mb=False) == health.DeviceHealth(cpu_percent=7)


async def test_whether_a_recorder_records(serve, session) -> None:
    recorder = await _link(serve, session, FakeIsapiDevice("nvr"))
    assert await health.read_recording(recorder) == {str(channel): True for channel in range(1, 7)}
    # A camera has no working status: it is no recorder
    camera = await _link(serve, session, FakeIsapiDevice("camera_g3"))
    assert await health.read_recording(camera) is None


async def test_which_alarm_inputs_are_armed(serve, session) -> None:
    recorder = IO(await _link(serve, session, FakeIsapiDevice("nvr")))
    assert await recorder.armed() == {"1": False, "2": False, "3": False, "4": False}
    camera = IO(await _link(serve, session, FakeIsapiDevice("camera_g3")))
    assert await camera.armed() == {"1": True}
    # A camera without inputs refuses the list
    without = IO(await _link(serve, session, FakeIsapiDevice("camera_noio")))
    assert await without.armed() is None


def test_armed_inputs_need_an_id_and_a_flag() -> None:
    document = parse(
        f"<IOInputPortList {NS}>"
        "<IOInputPort><id>1</id><enabled>true</enabled></IOInputPort>"
        "<IOInputPort><id>2</id></IOInputPort>"
        "<IOInputPort><enabled>true</enabled></IOInputPort>"
        "</IOInputPortList>"
    )
    assert parse_armed(document) == {"1": True}
    assert parse_armed(None) == {}


async def test_a_json_write_to_a_document_without_its_root(serve, session) -> None:
    device = FakeIsapiDevice("door_station")
    path = "/ISAPI/VideoIntercom/SubModules/1/Configurations"
    device.responders[path] = lambda method, body: web.Response(
        text=json.dumps({"Other": {"brightness": 10}}), content_type="application/json"
    )
    link = await _link(serve, session, device)
    with pytest.raises(Unsupported, match="has no SubModulesCfg"):
        await patch_json_and_verify(link, f"{path}?format=json", "SubModulesCfg", {"brightness": 3})
    assert [write[0] for write in device.writes] == ["GET"]  # nothing written


async def test_a_flag_kept_as_text_in_json_is_written_as_text(serve, session) -> None:
    """Some firmwares write a flag of a JSON document as ``"true"``: it is written back that way."""
    device = FakeIsapiDevice("door_station")
    path = "/ISAPI/Example/settings"
    held = {"Settings": {"enabled": "false", "silent": False, "volume": "3"}}

    def keeps(method: str, body: str) -> web.Response:
        if method == "PUT":
            held.update(json.loads(body))
        return web.Response(text=json.dumps(held), content_type="application/json")

    device.responders[path] = keeps
    link = await _link(serve, session, device)
    await patch_json_and_verify(link, path, "Settings", {"enabled": True, "silent": True, "volume": 5})
    assert held == {"Settings": {"enabled": "true", "silent": True, "volume": "5"}}


def test_capabilities_named_unlike_their_events() -> None:
    document = parse("<EventTriggersCap><LineDetectTriggerCap/><FiledDetectTriggerCap/></EventTriggersCap>")
    assert parse_triggers_cap(document) == (EventSource("linedetection"), EventSource("fielddetection"))


def test_event_names_a_device_leaves_out_or_does_not_know() -> None:
    assert canonical(None) is Kind.OTHER
    assert canonical("") is Kind.OTHER
    assert kinds_of(["VMD", "linedetection", "somethingNew"]) == {Kind.MOTION, Kind.LINE_CROSSING}
    assert kinds_of(set()) == set()
