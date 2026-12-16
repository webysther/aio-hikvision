# Copyright (c) 2026 yannik2480, MIT License
"""The capabilities of a video intercom, the state of its call, and the commands of its doors."""

from __future__ import annotations

import aiohttp
import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

from aiohikvision.isapi.wire import faults
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.parsers.vocabulary import Kind, canonical
from aiohikvision.services.intercom import capabilities as intercom
from tests.fakes.isapi import FakeIsapiDevice

INTERCOM_CAPS = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<VideoIntercomCap version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">'
    "<isSupportRemoteOpenDoor>true</isSupportRemoteOpenDoor>"
    "<isSupportCallStatus>true</isSupportCallStatus>"
    "</VideoIntercomCap>"
)
INTERCOM_PATH = "/ISAPI/VideoIntercom/capabilities"
DOORS_PATH = "/ISAPI/AccessControl/RemoteControl/door/capabilities"
DOOR_PATH = "/ISAPI/AccessControl/RemoteControl/door"
MISSING = (404, "")


@pytest.fixture
async def rig():
    opened = []

    async def make(device: FakeIsapiDevice) -> IsapiLink:
        server = TestServer(device.app())
        await server.start_server()
        session = aiohttp.ClientSession()
        opened.append((server, session))
        return IsapiLink(session, Endpoint(server.host, server.port), device.username, device.password)

    yield make
    for server, session in opened:
        await session.close()
        await server.close()


INTERCOM_CAPS_NO_CALL_FLAG = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<VideoIntercomCap version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">'
    "<isSupportRemoteOpenDoor>true</isSupportRemoteOpenDoor>"
    "<isSupportWorkStatus>true</isSupportWorkStatus>"
    "</VideoIntercomCap>"
)

CALL_STATUS_PATH = "/ISAPI/VideoIntercom/callStatus?format=json"
CALL_STATUS_IDLE = (200, '{"CallStatus": {"status": "idle"}}')


async def test_read_capabilities_probes_call_status_without_flag(rig):
    device = FakeIsapiDevice(
        overrides={
            "/ISAPI/VideoIntercom/capabilities": (200, INTERCOM_CAPS_NO_CALL_FLAG),
            CALL_STATUS_PATH: CALL_STATUS_IDLE,
        }
    )
    caps = await intercom.read_capabilities(await rig(device))
    assert caps is not None
    assert caps.has_call_status is True
    assert caps.doors == (1,)


async def test_read_capabilities_without_flag_or_endpoint(rig):
    device = FakeIsapiDevice(
        overrides={
            "/ISAPI/VideoIntercom/capabilities": (200, INTERCOM_CAPS_NO_CALL_FLAG),
            CALL_STATUS_PATH: (404, ""),
        }
    )
    caps = await intercom.read_capabilities(await rig(device))
    assert caps is not None
    assert caps.has_call_status is False


async def test_read_capabilities_respects_explicit_false(rig):
    device = FakeIsapiDevice(
        overrides={
            "/ISAPI/VideoIntercom/capabilities": (
                200,
                INTERCOM_CAPS.replace("<isSupportCallStatus>true", "<isSupportCallStatus>false"),
            ),
            CALL_STATUS_PATH: CALL_STATUS_IDLE,
        }
    )
    caps = await intercom.read_capabilities(await rig(device))
    assert caps is not None
    assert caps.has_call_status is False


def _door_control(door: str = '<doorNo min="1" max="2"/>', cmd: str = '<cmd opt="open,close"/>') -> str:
    """What the remote control of the doors says it takes."""
    return (
        '<RemoteControlDoor version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">'
        f"{door}{cmd}</RemoteControlDoor>"
    )


def _parse(intercom_doc: str | None, door_doc: str | None) -> intercom.IntercomCapabilities | None:
    return intercom.parse_capabilities(
        parse(intercom_doc) if intercom_doc else None, parse(door_doc) if door_doc else None
    )


def _asked(device: FakeIsapiDevice, path: str) -> bool:
    return ("GET", path) in device.requests


# -------------------------------------------------------------- capabilities


def test_a_device_with_neither_document_has_no_capabilities() -> None:
    assert _parse(None, None) is None


def test_an_intercom_alone_opens_door_1() -> None:
    assert _parse(INTERCOM_CAPS, None) == intercom.IntercomCapabilities(has_call_status=True, doors=(1,))


def test_what_an_intercom_does_not_say_it_lacks() -> None:
    silent = _parse("<VideoIntercomCap/>", None)
    assert silent == intercom.IntercomCapabilities()
    assert (silent.has_call_status, silent.doors, silent.doors_listed, silent.door_commands) == (
        False,
        (),
        False,
        (),
    )


def test_the_remote_control_of_a_ds_kd8003() -> None:
    found = _parse(INTERCOM_CAPS, _door_control(cmd='<cmd opt="open,close,alwaysOpen,resume"/>'))
    assert found == intercom.IntercomCapabilities(
        has_call_status=True,
        doors=(1, 2),
        doors_listed=True,
        door_commands=("open", "close", "alwaysOpen", "resume"),
    )


@pytest.mark.parametrize(
    ("door", "doors"),
    [
        ('<doorNo min="1" max="4"/>', (1, 2, 3, 4)),
        ('<doorNo min="2" max="2"/>', (2,)),
        ('<doorNo min=" 1 " max=" 3 "/>', (1, 2, 3)),
        ('<doorNo min="1" max="1.5"/>', (1,)),
        ('<doorNo min="-1" max="2"/>', (1,)),
        ('<doorNo min="3" max="2"/>', (1,)),
        ("<doorNo/>", (1,)),
        ("", (1,)),
    ],
)
def test_the_range_of_the_doors(door: str, doors: tuple[int, ...]) -> None:
    assert _parse(None, _door_control(door=door)).doors == doors


@pytest.mark.parametrize(
    ("cmd", "commands", "doors"),
    [
        ('<cmd opt="Open, Close"/>', ("Open", "Close"), (1, 2)),
        ('<cmd opt=""/>', (), (1, 2)),
        ("", (), (1, 2)),
        # It opens no door, though the intercom says it opens one
        ('<cmd opt="close,alwaysOpen"/>', ("close", "alwaysOpen"), ()),
    ],
)
def test_the_commands_of_the_doors(cmd: str, commands: tuple[str, ...], doors: tuple[int, ...]) -> None:
    found = _parse(INTERCOM_CAPS, _door_control(cmd=cmd))
    assert (found.door_commands, found.doors, found.doors_listed) == (commands, doors, True)


async def test_both_documents_are_read(rig) -> None:
    device = FakeIsapiDevice(
        overrides={INTERCOM_PATH: (200, INTERCOM_CAPS), DOORS_PATH: (200, _door_control())}
    )
    assert await intercom.read_capabilities(await rig(device)) == intercom.IntercomCapabilities(
        has_call_status=True, doors=(1, 2), doors_listed=True, door_commands=("open", "close")
    )
    assert not _asked(device, CALL_STATUS_PATH)  # its flag is enough


async def test_the_doors_alone_tell_nothing_of_the_call(rig) -> None:
    device = FakeIsapiDevice(
        overrides={
            INTERCOM_PATH: MISSING,
            DOORS_PATH: (200, _door_control()),
            CALL_STATUS_PATH: CALL_STATUS_IDLE,
        }
    )
    caps = await intercom.read_capabilities(await rig(device))
    assert caps is not None
    assert (caps.has_call_status, caps.doors) == (False, (1, 2))
    assert not _asked(device, CALL_STATUS_PATH)


async def test_a_device_that_is_no_door_station(rig) -> None:
    device = FakeIsapiDevice(
        overrides={INTERCOM_PATH: MISSING, DOORS_PATH: MISSING, CALL_STATUS_PATH: CALL_STATUS_IDLE}
    )
    assert await intercom.read_capabilities(await rig(device)) is None
    assert not _asked(device, CALL_STATUS_PATH)


@pytest.mark.parametrize(("flag", "asked"), [("true", False), ("false", False), ("", False), (None, True)])
async def test_the_call_status_is_asked_for_only_when_nothing_is_said_of_it(
    rig, flag: str | None, asked: bool
) -> None:
    said = "" if flag is None else f"<isSupportCallStatus>{flag}</isSupportCallStatus>"
    device = FakeIsapiDevice(
        overrides={
            INTERCOM_PATH: (200, f"<VideoIntercomCap>{said}</VideoIntercomCap>"),
            CALL_STATUS_PATH: CALL_STATUS_IDLE,
        }
    )
    caps = await intercom.read_capabilities(await rig(device))
    assert caps is not None
    assert caps.has_call_status is (asked or flag == "true")
    assert device.requests.count(("GET", CALL_STATUS_PATH)) == int(asked)


# ------------------------------------------------------------------ the call


@pytest.mark.parametrize(
    ("raw", "status"),
    [
        ("ring", "ringing"),
        (" Ringing ", "ringing"),
        ("onCall", "on_call"),
        ("ON_CALL", "on_call"),
        ("oncall\n", "on_call"),
        ("idle", "idle"),
        ("hanging up", "idle"),
        ("", "idle"),
        (None, "idle"),
    ],
)
def test_the_states_of_a_call_have_one_spelling(raw: str | None, status: str) -> None:
    assert intercom.canonical_call_status(raw) == status


@pytest.mark.parametrize(
    ("answer", "status"),
    [
        (CALL_STATUS_IDLE, "idle"),
        ((200, '{"CallStatus": {"status": "ring"}}'), "ringing"),
        ((200, '{"CallStatus": {"status": "onCall"}}'), "on_call"),
        ((200, '{"CallStatus": {}}'), "idle"),
        ((200, '{"CallStatus": {"status": 1}}'), "idle"),
        ((200, '{"CallStatus": ["ring"]}'), None),
        ((200, '{"status": "ring"}'), None),
        ((200, '["ring"]'), None),
        ((200, "<CallStatus><status>ring</status></CallStatus>"), None),
        (MISSING, None),
    ],
)
async def test_the_call_status_of_a_device(rig, answer: tuple[int, str], status: str | None) -> None:
    device = FakeIsapiDevice(overrides={CALL_STATUS_PATH: answer})
    assert await intercom.read_call_status(await rig(device)) == status


# ----------------------------------------------------------------- the doors


async def test_a_door_is_opened_by_its_number(rig) -> None:
    device = FakeIsapiDevice()
    link = await rig(device)
    await intercom.remote_open_door(link)
    await intercom.remote_open_door(link, 2)
    document = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<RemoteControlDoor version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">'
        "<cmd>open</cmd></RemoteControlDoor>"
    )
    assert device.writes == [("PUT", f"{DOOR_PATH}/1", document), ("PUT", f"{DOOR_PATH}/2", document)]


@pytest.mark.parametrize("cmd", ["alwaysOpen", "resume", "a<b&c"])
async def test_a_command_is_sent_as_it_is_given(rig, cmd: str) -> None:
    device = FakeIsapiDevice()
    await intercom.remote_door_command(await rig(device), 1, cmd)
    ((method, path, body),) = device.writes
    assert (method, path) == ("PUT", f"{DOOR_PATH}/1")
    sent = parse(body)
    assert (sent.name, [(child.name, child.value) for child in sent.children()]) == (
        "RemoteControlDoor",
        [("cmd", cmd)],
    )


@pytest.mark.parametrize(
    ("refusal", "fault"),
    [
        (404, faults.Unsupported),
        (403, faults.Forbidden),
        (400, faults.DeviceRejected),
    ],
)
async def test_a_door_that_is_refused_raises(rig, refusal: int, fault: type[Exception]) -> None:
    device = FakeIsapiDevice(responders={f"{DOOR_PATH}/1": lambda method, body: web.Response(status=refusal)})
    link = await rig(device)
    with pytest.raises(fault):
        await intercom.remote_open_door(link)
    with pytest.raises(fault):
        await intercom.remote_door_command(link, 1, "resume")


# ------------------------------------------------------------- the event type


@pytest.mark.parametrize("raw", ["doorbell", "ring", "bell", "ringcall", "DoorBell", "ringCall"])
def test_the_spellings_of_a_doorbell(raw: str) -> None:
    assert canonical(raw) is Kind.DOORBELL


@pytest.mark.parametrize("raw", ["callStatus", "videoIntercom", "intercom"])
def test_what_is_about_the_intercom_is_no_doorbell(raw: str) -> None:
    assert canonical(raw) is not Kind.DOORBELL
