"""scripts/profile_from_report.py: a stored device report made, once, a profile of the fake device."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

import aiohttp
import pytest
from aiohttp.test_utils import TestServer

from aiohikvision import Device
from aiohikvision.__main__ import file_safe
from aiohikvision.isapi.wire import link as wire
from aiohikvision.isapi.wire.faults import DeviceRejected, Forbidden, Unavailable, Unsupported
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from tests.fakes import FakeIsapiDevice
from tests.scripts import load_script

if TYPE_CHECKING:
    from pathlib import Path

    from aiohikvision.errors import HikvisionError

INFO = (
    '<?xml version="1.0" encoding="UTF-8"?>\r\n'
    '<DeviceInfo version="2.0" xmlns="http://www.hikvision.com/ver20/XMLSchema">\r\n'
    "<deviceName>**REDACTED**</deviceName>\r\n<deviceID>**REDACTED**</deviceID>\r\n"
    "<model>DS-0000CAM-T1/X</model>\r\n<serialNumber>**REDACTED**</serialNumber>\r\n"
    "<macAddress>**REDACTED**</macAddress>\r\n<firmwareVersion>V1.0.0</firmwareVersion>\r\n"
    "<firmwareReleasedDate>build 260101</firmwareReleasedDate>\r\n<deviceType>IPCamera</deviceType>\r\n"
    "</DeviceInfo>\r\n"
)
"""A made-up camera's device information, as a report keeps it: anonymized, its CRLF kept."""
NETWORK = (
    "<NetworkInterfaceList><NetworkInterface><Link><MACAddress>**REDACTED**</MACAddress></Link>"
    "<ipAddress>**REDACTED**</ipAddress><url>rtsp://**REDACTED**@192.0.2.2/</url></NetworkInterface>"
    "</NetworkInterfaceList>"
)
STATUS = '{"name": "**REDACTED**", "uuid": "**REDACTED**", "statusCode": 1}'
REPORT: dict[str, Any] = {
    # The schema of 0.2.11: no signed_in nor not_covered
    "library": "0.2.11",
    "device": {
        "model": "DS-0000CAM-T1/X",
        "firmware": "V1.0.0 build 260101",
        "device_type": "IPCamera",
        "hardware": "0x0",
    },
    "domains": {"streaming": "present"},
    "coverage": {"streaming": "service"},
    "behaviours": {"talk_packet": {"value": "20ms", "decided_by": "default", "rule": None}},
    "unknown": [],
    "failed": [
        "/ISAPI/Event/triggers",
        "/ISAPI/Image/channels",
        "/ISAPI/System/Video/inputs",
        "/ISAPI/System/status",
        "/ISAPI/Streaming/status",
    ],
    "documents": [
        {"path": "/ISAPI/System/deviceInfo", "outcome": "answered", "body": INFO, "error": None},
        {"path": "/ISAPI/System/Network/capabilities", "outcome": "answered", "body": NETWORK},
        {"path": "/ISAPI/System/workingstatus?format=json", "outcome": "answered", "body": STATUS},
        {"path": "/ISAPI/Thermal/capabilities", "outcome": "unsupported", "body": None, "error": None},
        {"path": "/ISAPI/Security/adminAccesses", "outcome": "forbidden", "body": None, "error": None},
        {
            "path": "/ISAPI/Event/triggers",
            "outcome": "failed",
            "body": None,
            "error": "DeviceRejected (HTTP 500: Device Error deviceError)",
        },
        {
            # A firmware's 200 that says a failure
            "path": "/ISAPI/Image/channels",
            "outcome": "failed",
            "body": None,
            "error": "DeviceRejected (HTTP 200: Device Error deviceError)",
        },
        {
            "path": "/ISAPI/System/Video/inputs",
            "outcome": "failed",
            "body": None,
            "error": "DeviceRejected (HTTP 500: Device Busy deviceBusy)",
        },
        {
            "path": "/ISAPI/System/status",
            "outcome": "failed",
            "body": None,
            "error": "Unavailable (serviceUnavailable)",
        },
        {"path": "/ISAPI/Streaming/status", "outcome": "failed", "body": None, "error": "DeviceTimeout"},
    ],
}
NAME = "DS-0000CAM-T1-X_V1.0.0-build-260101"


def load() -> Any:  # noqa: ANN401 (a script loaded by path)
    """Import the script, which is not part of the package."""
    return load_script("profile_from_report")


def make(tmp_path: Path, report: dict[str, Any] = REPORT) -> Path:
    """Store a report and make its profile with the script; return the profile's folder."""
    stored = tmp_path / "report.json"
    stored.write_text(json.dumps(report, indent=2), encoding="utf-8")
    assert load().main([str(stored), "--into", str(tmp_path / "profiles")]) == 0
    return tmp_path / "profiles" / NAME


def test_a_report_is_named_by_its_model_and_firmware() -> None:
    """As the report command names its file: what is not a letter, digit, dot or dash becomes a dash."""
    script = load()
    assert script.name_of(REPORT) == NAME
    assert script.name_of({"device": {"model": None, "firmware": None}}) == "device_firmware"
    # Nothing unsafe at either end, as the report command writes its file
    unsafe = {"device": {"model": "/DS-X (B)/", "firmware": " V1.0 build 1 "}}
    assert script.name_of(unsafe) == "DS-X-B_V1.0-build-1"
    assert script.name_of(unsafe).split("_")[0] == file_safe("/DS-X (B)/", "device")


def test_the_profile_holds_what_the_fake_serves(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Answered documents byte for byte with the masks valued; refusals by status; the rest left out."""
    folder = make(tmp_path)
    index = json.loads((folder / "_index.json").read_text())
    assert index == {
        "/ISAPI/System/deviceInfo": {"file": "ISAPI_System_deviceInfo.xml", "status": 200},
        "/ISAPI/System/Network/capabilities": {
            "file": "ISAPI_System_Network_capabilities.xml",
            "status": 200,
        },
        "/ISAPI/System/workingstatus?format=json": {
            "file": "ISAPI_System_workingstatus_format_json.json",
            "status": 200,
        },
        "/ISAPI/Security/adminAccesses": {"file": "ISAPI_Security_adminAccesses.xml", "status": 403},
        "/ISAPI/Event/triggers": {"file": "ISAPI_Event_triggers.xml", "status": 500},
        "/ISAPI/Image/channels": {"file": "ISAPI_Image_channels.xml", "status": 200},
        "/ISAPI/System/Video/inputs": {"file": "ISAPI_System_Video_inputs.xml", "status": 500},
        "/ISAPI/System/status": {"file": "ISAPI_System_status.xml", "status": 503},
    }
    info = (folder / "ISAPI_System_deviceInfo.xml").read_bytes()
    assert info == (
        INFO.replace("<deviceName>**REDACTED**", "<deviceName>REDACTED")
        .replace("<deviceID>**REDACTED**", "<deviceID>TESTDEVICEID")
        .replace("<serialNumber>**REDACTED**", "<serialNumber>TESTSERIAL001")
        .replace("<macAddress>**REDACTED**", "<macAddress>00:00:5e:00:53:01")
        .encode()
    )
    # A second MAC address is another one; an address of documentation; any other mask a name
    assert (folder / "ISAPI_System_Network_capabilities.xml").read_text() == (
        "<NetworkInterfaceList><NetworkInterface><Link><MACAddress>00:00:5e:00:53:02</MACAddress></Link>"
        "<ipAddress>203.0.113.1</ipAddress><url>rtsp://REDACTED@192.0.2.2/</url></NetworkInterface>"
        "</NetworkInterfaceList>"
    )
    assert json.loads((folder / "ISAPI_System_workingstatus_format_json.json").read_text()) == {
        "name": "REDACTED",
        "uuid": "00000000-0000-4000-8000-000000000001",
        "statusCode": 1,
    }
    # A failure is served as the device said it, its sub status kept
    assert (folder / "ISAPI_Event_triggers.xml").read_text() == (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<ResponseStatus version="2.0" xmlns="http://www.hikvision.com/ver20/XMLSchema">\n'
        "<requestURL>/ISAPI/Event/triggers</requestURL>\n<statusCode>3</statusCode>\n"
        "<statusString>Device Error</statusString>\n<subStatusCode>deviceError</subStatusCode>\n"
        "</ResponseStatus>\n"
    )
    assert "<statusCode>2</statusCode>" in (folder / "ISAPI_System_Video_inputs.xml").read_text()
    assert (folder / "ISAPI_Security_adminAccesses.xml").read_bytes() == b""
    said = capsys.readouterr().out
    assert f"report.json: 8 documents in {folder}" in said
    assert "left out, failed without an HTTP status: /ISAPI/Streaming/status: DeviceTimeout" in said


def test_a_profile_made_again_replaces_the_one_before(tmp_path: Path) -> None:
    """A file of the profile before, which the report no longer gives, goes."""
    folder = make(tmp_path)
    (folder / "ISAPI_Old.xml").write_text("<Old/>")
    assert make(tmp_path) == folder
    assert not (folder / "ISAPI_Old.xml").exists()


@pytest.mark.parametrize(
    ("path", "fault"),
    [
        ("/ISAPI/Thermal/capabilities", Unsupported),
        ("/ISAPI/Security/adminAccesses", Forbidden),
        ("/ISAPI/Event/triggers", DeviceRejected),
        ("/ISAPI/Image/channels", DeviceRejected),
        ("/ISAPI/System/Video/inputs", DeviceRejected),
        ("/ISAPI/System/status", Unavailable),
    ],
)
async def test_the_library_reads_the_profile_as_the_device_answered(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, path: str, fault: type[HikvisionError]
) -> None:
    """The device it serves is the reported one; each refusal is the fault the report saw."""
    # A busy device asked again at once
    monkeypatch.setattr(wire, "BUSY_WAITS", (0.0,) * len(wire.BUSY_WAITS))
    fake = FakeIsapiDevice(str(make(tmp_path)))
    server = TestServer(fake.app())
    await server.start_server()
    assert server.port is not None
    try:
        async with aiohttp.ClientSession() as session:
            link = IsapiLink(session, Endpoint("127.0.0.1", server.port), fake.username, fake.password)
            device = await Device.from_link(link)
            assert (device.identity.model, str(device.identity.firmware)) == (
                "DS-0000CAM-T1/X",
                "V1.0.0 build 260101",
            )
            assert device.identity.serial == "TESTSERIAL001"
            with pytest.raises(fault):
                await link.read_text(path)
    finally:
        await server.close()


def documented(*documents: dict[str, Any]) -> dict[str, Any]:
    """Return the made-up report with other documents."""
    return {**REPORT, "documents": [*REPORT["documents"][:1], *documents]}


@pytest.mark.parametrize(
    ("document", "said"),
    [
        pytest.param(
            {"path": "/ISAPI/A", "outcome": "busy", "body": None},
            "/ISAPI/A: an outcome",
            id="unknown-outcome",
        ),
        pytest.param(
            {"path": "/ISAPI/B", "outcome": "Answered", "body": "<B/>"}, "/ISAPI/B: an outcome", id="misspelt"
        ),
        pytest.param(
            {"path": "/ISAPI/E", "outcome": "answered", "body": None}, "/ISAPI/E: answered", id="no-body"
        ),
        pytest.param(
            {"path": "/ISAPI/C", "outcome": "failed", "error": "DeviceRejected (HTTP 200)"},
            "/ISAPI/C: failed with HTTP 200 but names no sub status",
            id="a-success-that-failed",
        ),
    ],
)
def test_what_it_cannot_read_stops_it(tmp_path: Path, document: dict[str, Any], said: str) -> None:
    """Nothing is dropped without a word: the document and what is wrong with it are named."""
    with pytest.raises(SystemExit, match=said):
        make(tmp_path, documented(document))
    assert not (tmp_path / "profiles" / NAME).exists()
