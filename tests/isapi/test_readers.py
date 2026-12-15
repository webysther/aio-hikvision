"""The readers of an access-control device: what they read, their settings, and what they take.

The reader, the NFC switch and the terminal of a DS-KD8003 (V3.7.3) are its own answers. The
others are made up, with the documented fields and the loose types devices use (flags and
numbers as text, fields left out): no terminal nor access controller was measured.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

import aiohttp
import pytest
from aiohttp import web

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.models.readers import (
    CardKind,
    CardRecognition,
    FaceMode,
    MaskDetection,
    NoMask,
    Reader,
    ReaderFunction,
    SecurityModule,
    Wiegand,
    WiegandDirection,
)
from aiohikvision.parsers import readers as parsers
from aiohikvision.services import settings as all_settings
from aiohikvision.services.intercom.readers import Readers
from aiohikvision.services.settings import readers as reader_settings
from aiohikvision.services.write import VerifyMismatch
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]

READER = "/ISAPI/AccessControl/CardReaderCfg/1?format=json"
CARDS = "/ISAPI/AccessControl/Configuration/RFCardCfg?format=json"
MASK = "/ISAPI/AccessControl/maskDetection?format=json"
WIEGAND = "/ISAPI/AccessControl/WiegandCfg/wiegandNo/2"
TERMINAL_READER = {
    "enable": "true",
    "enableTamperCheck": True,
    "swipeInterval": "3",
    "fingerPrintCheckLevel": 4,
    "envirMode": "indoor",
    "cardReaderFunction": ["fingerPrint", "face", "iris"],
    "cardReaderDescription": "Wiegand",
    "cardReaderVersion": "V1.2",
    "defaultVerifyMode": "cardOrFace",
    "fingerPrintNum": "12",
    "fingerPrintCapacity": 5000,
    "supportDelFPByID": "true",
    "faceMatchThresholdN": None,
}
CAPABILITIES = {
    "CardReaderCfg": {
        "enable": "true,false",
        "enableTamperCheck": {"@opt": [True, False]},
        "livingBodyDetect": "true,false",  # the reader does not hold it
        "enableFailAlarm": "true",
        "swipeInterval": {"@min": 1, "@max": "255"},
        "pressTimeout": {"@min": 5, "@max": 5},
        "maxReadCardFailNum": "many",
        "fingerPrintCheckLevel": {"@opt": "1,2, 3,4"},
        "envirMode": {"@opt": ["indoor", "other", None]},
        "liveDetLevelSet": {"@opt": "low"},
        "faceRecogizeEnable": {"@opt": 7},
    }
}
CARD_KINDS = {
    "RFCardCfg": [
        {"cardType": "EMCard", "enabled": True},
        {"cardType": "M1Card", "enabled": "false"},
        {"cardType": "QuantumCard", "enabled": True},
        {"cardType": "CPUCard"},
        {"enabled": True},
        "not a card",
    ]
}
WIEGAND_SENDS = (
    '<WiegandCfg version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">'
    "<communicateDirection>send</communicateDirection><wiegandMode>wiegand26</wiegandMode>"
    "<signalInterval>2</signalInterval><enable>false</enable></WiegandCfg>"
)


@pytest.fixture
async def session() -> AsyncIterator[aiohttp.ClientSession]:
    async with aiohttp.ClientSession() as client:
        yield client


async def link_to(serve: Serve, session: aiohttp.ClientSession, device: FakeIsapiDevice) -> IsapiLink:
    server = await serve(device)
    return IsapiLink(session, Endpoint("127.0.0.1", server.port or 0), device.username, device.password)


@pytest.fixture
def device() -> FakeIsapiDevice:
    """A terminal that has everything."""
    fake = FakeIsapiDevice("camera_g2")
    fake.documents |= {
        READER: json.dumps({"CardReaderCfg": TERMINAL_READER}),
        parsers.READER_CAPABILITIES_PATH: json.dumps(CAPABILITIES),
        CARDS: json.dumps(CARD_KINDS),
        MASK: '{"MaskDetection": {"enable": "false", "noMaskStrategy": "tipsAndOpenDoor"}}',
        WIEGAND: WIEGAND_SENDS,
        parsers.FACE_MODE_PATH: '{"FaceRecognizeMode": {"mode": "deepMode"}}',
        "/ISAPI/AccessControl/OSDPStatus/3?format=json": '{"OSDPStatus": {"status": "online"}}',
        parsers.MODULES_PATH: (
            "<ModuleStatus><onlineStatus>101</onlineStatus><desmantelStatus>01</desmantelStatus></ModuleStatus>"
        ),
    }
    return fake


@pytest.fixture
async def readers(serve: Serve, session: aiohttp.ClientSession, device: FakeIsapiDevice) -> Readers:
    return Readers(await link_to(serve, session, device))


def last_write(device: FakeIsapiDevice) -> Any:
    return json.loads(device.writes[-1][2])


def keeps(device: FakeIsapiDevice, path: str) -> None:
    """Have the device answer OK to a write of a document, and keep the old one."""
    kept = device.documents[path]
    device.responders[path.split("?", maxsplit=1)[0]] = lambda method, body: web.Response(
        text=kept if method == "GET" else '{"statusCode": 1, "subStatusCode": "ok"}'
    )


# ------------------------------------------------------------------ reading


async def test_the_reader_of_a_door_station(serve, session) -> None:
    link = await link_to(serve, session, FakeIsapiDevice("door_station"))
    readers = Readers(link)
    assert await readers.reader() == Reader(
        1,
        enabled=True,
        functions=(ReaderFunction.FINGERPRINT, ReaderFunction.CARD),
        fingerprints=0,
        fingerprint_capacity=1000,
    )
    assert await readers.nfc() is False
    assert await readers.qr_codes() is False
    # It does not answer the capabilities of its reader: nothing is offered
    assert await reader_settings.read_capabilities(link, "1") == {}
    values = await reader_settings.read_values(link, "1", {"reader_face_threshold", "reader_liveness_level"})
    assert {key: value.value for key, value in (values or {}).items()} == {
        "reader_face_threshold": "87",
        "reader_liveness_level": "general",
    }


async def test_the_readers_of_a_terminal(readers) -> None:
    assert await readers.reader(1) == Reader(
        1,
        enabled=True,
        functions=(ReaderFunction.FINGERPRINT, ReaderFunction.FACE, ReaderFunction.OTHER),
        description="Wiegand",
        version="V1.2",
        default_mode="cardOrFace",
        fingerprints=12,
        fingerprint_capacity=5000,
        removes_one_fingerprint=True,
    )
    assert await readers.cards() == (
        CardRecognition(CardKind.EM, enabled=True, raw="EMCard"),
        CardRecognition(CardKind.M1, enabled=False, raw="M1Card"),
        CardRecognition(CardKind.OTHER, enabled=True, raw="QuantumCard"),
    )
    assert await readers.face_mode() is FaceMode.DEEP
    assert await readers.mask_detection() == MaskDetection(enabled=False, without_mask=NoMask.REMIND_AND_OPEN)
    assert await readers.wiegand(2) == Wiegand(
        2, enabled=False, direction=WiegandDirection.SEND, bits=26, interval=2
    )
    assert await readers.osdp_online(3) is True
    assert await readers.security_modules() == (
        SecurityModule(1, online=True, tampered=False),
        SecurityModule(2, online=False, tampered=True),
        SecurityModule(3, online=True, tampered=None),
    )


async def test_a_device_without_readers(serve, session) -> None:
    camera = FakeIsapiDevice("camera_g2")
    camera.responders["/ISAPI/AccessControl/RemoteControl/buzzer/1"] = lambda *_: web.json_response(
        {"statusCode": 4, "subStatusCode": "notSupport"}, status=403
    )
    link = await link_to(serve, session, camera)
    readers = Readers(link)
    assert await readers.reader() is None
    assert await readers.nfc() is None
    assert await readers.cards() == ()
    assert await readers.qr_codes() is None
    assert await readers.face_mode() is None
    assert await readers.mask_detection() is None
    assert await readers.wiegand() is None
    assert await readers.osdp_online(0) is None
    assert await readers.security_modules() == ()
    assert await reader_settings.read_capabilities(link, "1") == {}
    assert await reader_settings.read_values(link, "1") is None
    for write in (
        readers.set_nfc(on=True),
        readers.set_card(CardKind.EM, on=True),
        readers.set_qr_codes(on=True),
        readers.set_mask_detection(enabled=True),
        readers.set_wiegand(enabled=True),
        readers.set_buzzer(on=True),
    ):
        with pytest.raises(Unsupported):
            await write


def test_odd_documents() -> None:
    assert parsers.parse_reader([], 1) is None
    assert parsers.parse_reader({"CardReaderCfg": {"cardReaderFunction": "face"}}, 1) == Reader(
        1, functions=(ReaderFunction.FACE,)
    )
    assert parsers.parse_reader({"CardReaderCfg": {"enable": 1}}, 1) == Reader(1)
    assert parsers.parse_cards({"RFCardCfg": {"cardType": "IDCard", "enabled": "TRUE"}}) == (
        CardRecognition(CardKind.ID, enabled=True, raw="IDCard"),
    )
    assert parsers.parse_cards("nothing") == ()
    assert parsers.parse_face_mode({"FaceRecognizeMode": {"mode": "nightMode"}}) is FaceMode.OTHER
    assert parsers.parse_osdp_online({"OSDPStatus": {"status": "asleep"}}) is None
    wiegand = parse("<WiegandCfg><communicateDirection>both</communicateDirection></WiegandCfg>")
    assert parsers.parse_wiegand(wiegand, 1) == Wiegand(1, direction=WiegandDirection.OTHER)
    assert parsers.parse_security_modules(parse("<ModuleStatus/>")) == ()
    assert parsers.card_kind(7) is CardKind.OTHER
    assert parsers.number(value=True) is None
    assert parsers.as_written(1, "general") == "general"


# ------------------------------------------------------------------ writing


async def test_a_kind_of_card_is_switched_alone(readers, device) -> None:
    await readers.set_card(CardKind.M1, on=True)
    # In the type the device writes it, and the rest as it was
    assert last_write(device)["RFCardCfg"][:3] == [
        {"cardType": "EMCard", "enabled": True},
        {"cardType": "M1Card", "enabled": "true"},
        {"cardType": "QuantumCard", "enabled": True},
    ]
    assert (await readers.cards())[1].enabled is True
    with pytest.raises(Unsupported, match="felica"):
        await readers.set_card(CardKind.FELICA, on=True)
    with pytest.raises(ValueError, match="name a kind"):
        await readers.set_card(CardKind.OTHER, on=False)


async def test_a_kind_of_card_that_does_not_stick(readers, device) -> None:
    keeps(device, CARDS)
    with pytest.raises(VerifyMismatch):
        await readers.set_card(CardKind.EM, on=False)


async def test_mask_detection(readers, device) -> None:
    await readers.set_mask_detection(enabled=True)
    assert last_write(device) == {"MaskDetection": {"enable": "true", "noMaskStrategy": "tipsAndOpenDoor"}}
    await readers.set_mask_detection(without_mask=NoMask.REMIND_AND_REFUSE)
    assert await readers.mask_detection() == MaskDetection(
        enabled=True, without_mask=NoMask.REMIND_AND_REFUSE
    )
    with pytest.raises(ValueError, match="nothing to change"):
        await readers.set_mask_detection()
    with pytest.raises(ValueError, match="without a mask"):
        await readers.set_mask_detection(without_mask=NoMask.OTHER)


async def test_wiegand(readers, device) -> None:
    await readers.set_wiegand(2, enabled=True, bits=34, interval=20)
    assert await readers.wiegand(2) == Wiegand(
        2, enabled=True, direction=WiegandDirection.SEND, bits=34, interval=20
    )
    await readers.set_wiegand(2, enabled=False)
    assert "<enable>false</enable>" in device.writes[-1][2]
    writes = len(device.writes)
    for refused in ({}, {"bits": 30}, {"interval": 0}, {"interval": 21}):
        with pytest.raises(ValueError, match=r"nothing|bits|interval"):
            await readers.set_wiegand(2, **refused)
    assert len(device.writes) == writes


async def test_nfc_and_qr_codes_of_a_door_station(serve, session) -> None:
    device = FakeIsapiDevice("door_station")
    readers = Readers(await link_to(serve, session, device))
    await readers.set_nfc(on=True)
    assert last_write(device) == {"NFCCfg": {"enable": True}}
    assert await readers.nfc() is True
    await readers.set_qr_codes(on=True)
    assert await readers.qr_codes() is True
    assert "<showMode>advertising</showMode>" in device.writes[-1][2]
    await readers.set_qr_codes(on=False)
    assert await readers.qr_codes() is False


async def test_the_buzzer(readers, device) -> None:
    device.responders["/ISAPI/AccessControl/RemoteControl/buzzer/1"] = lambda *_: web.json_response({})
    await readers.set_buzzer(on=True)
    assert last_write(device) == {"RemoteControlBuzzer": {"cmd": "start"}}
    await readers.set_buzzer(on=False)
    assert last_write(device) == {"RemoteControlBuzzer": {"cmd": "stop"}}
    with pytest.raises(ValueError, match="reader"):
        await readers.set_buzzer(65535, on=True)  # every buzzer
    with pytest.raises(ValueError, match="address"):
        await readers.osdp_online(127)  # every reader


# ----------------------------------------------------------------- settings


@pytest.fixture
def offered(monkeypatch: pytest.MonkeyPatch) -> None:
    """The readers among the sources of settings."""
    source = all_settings.Source(
        reader_settings.SETTINGS,
        direct_only=True,
        read_capabilities=reader_settings.read_capabilities,
        read_values=reader_settings.read_values,
        write=reader_settings.write,
    )
    monkeypatch.setitem(all_settings._ALL_SOURCES, "reader", source)
    for key, setting in reader_settings.BY_KEY.items():
        monkeypatch.setitem(all_settings.BY_KEY, key, setting)


@pytest.mark.usefixtures("offered")
async def test_the_settings_of_a_reader(readers, device) -> None:
    settings = all_settings.Settings(readers.link)
    found = {setting.key: setting for setting in await settings.offered({"reader": ("1",)})}
    values = await settings.values(tuple(found.values()))
    assert {key: setting.read(values[setting.ref]) for key, setting in found.items()} == {
        "reader_enabled": True,
        "reader_tamper_detection": True,
        "reader_read_interval": 3,
        "reader_fingerprint_level": "4",
        "reader_face_environment": "indoor",
    }
    assert found["reader_fingerprint_level"].capability.options == ("1", "2", "3", "4")
    assert found["reader_read_interval"].capability.maximum == 255

    # Each one is sent in the type the device keeps it in
    await settings.write(found["reader_enabled"], value=False)
    await settings.write(found["reader_tamper_detection"], value=False)
    await settings.write(found["reader_read_interval"], 5)
    await settings.write(found["reader_fingerprint_level"], "2")
    await settings.write(found["reader_face_environment"], "other")
    assert last_write(device)["CardReaderCfg"] == TERMINAL_READER | {
        "enable": "false",
        "enableTamperCheck": False,
        "swipeInterval": "5",
        "fingerPrintCheckLevel": 2,
        "envirMode": "other",
    }
    keeps(device, READER)
    with pytest.raises(VerifyMismatch):
        await settings.write(found["reader_read_interval"], 9)


def test_the_keys_of_the_settings_are_their_own() -> None:
    others = {
        setting.key
        for name, source in all_settings._ALL_SOURCES.items()
        if name != "reader"
        for setting in source.settings
    }
    assert not set(reader_settings.BY_KEY) & others
    assert len(reader_settings.BY_KEY) == len(reader_settings.SETTINGS)
