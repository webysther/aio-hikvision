"""``aiohikvision.api``: a device in a browser, as ESPHome's ``web_server`` shows one."""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import re
from typing import TYPE_CHECKING, Final
from urllib.parse import quote

import pytest
from aiohttp.test_utils import TestClient, TestServer

from aiohikvision.api import (
    Entity,
    LogStream,
    Page,
    Server,
    connect_form,
    documented_paths,
    entity_name,
    esphome_page,
    log_line,
    scan_paths,
    served_name,
)
from aiohikvision.errors import HikvisionError, MissingExtra
from aiohikvision.isapi.wire.faults import BadCredentials, Unreachable
from aiohikvision.patterns.hikvision import Connecting, Kind, connect
from aiohikvision.probe import announcements, is_capabilities, known_by, reading
from tests.fakes import FakeIsapiDevice
from tests.fakes.profiles import load
from tests.rtsp.conftest import until

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable
    from pathlib import Path

    from aiohikvision.patterns.hikvision import Hikvision

    type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]

CAMERA = "reports/DS-2CD2347G3-LIS2UY-SL_e89aef6d"
"""A camera that describes its picture, from its report: its settings are entities of the page."""


async def _client(serve: Serve, profile: str, **kwargs: object) -> tuple[FakeIsapiDevice, TestClient, Server]:
    fake = FakeIsapiDevice(profile)
    device = await serve(fake)
    kwargs.setdefault("map_on_start", False)  # a test maps when it means to: a map reads hundreds of paths
    server = Server(
        lambda host, username, password, sdk: connect(host, username, password, port=device.port, sdk=sdk),
        **kwargs,
    )
    client = TestClient(TestServer(server.app()))
    await client.start_server()
    return fake, client, server


@pytest.fixture
async def clients() -> AsyncIterator[list[TestClient]]:
    made: list[TestClient] = []
    yield made
    for client in made:
        await client.close()


async def _events(client: TestClient, count: int) -> list[tuple[str, str]]:
    """Read the first ``count`` events the page would."""
    response = await client.get("/events")
    found: list[tuple[str, str]] = []
    event = ""
    async with asyncio.timeout(5):
        async for raw in response.content:
            line = raw.decode().rstrip("\n")
            if line.startswith("event: "):
                event = line[len("event: ") :]
            elif line.startswith("data: "):
                found.append((event, line[len("data: ") :]))
                if len(found) == count:
                    break
    response.close()
    return found


async def test_the_connection_page_then_the_device(serve: Serve, clients: list[TestClient]) -> None:
    """Without a device the page asks for one; once connected, its entities come as ESPHome's do."""
    fake, client, _ = await _client(serve, "door_station")
    clients.append(client)
    assert "Connect a device" in await (await client.get("/")).text()
    assert (await client.get("/events")).status == 409
    response = await client.post(
        "/connect",
        data={"host": "127.0.0.1", "username": fake.username, "password": fake.password},
        allow_redirects=False,
    )
    assert response.status == 302
    assert "esp-app" in await (await client.get("/")).text()
    events = await _events(client, 40)
    ping = json.loads(events[0][1])
    assert events[0][0] == "ping"
    assert ping["title"] == "DS-KD8003-IME1(B) V3.7.3 build 260915"
    assert ping["ota"] is True
    states = {json.loads(data)["name_id"]: json.loads(data) for event, data in events if event == "state"}
    assert states["text_sensor/Model"]["state"] == "DS-KD8003-IME1(B)"
    assert "button/Open door 1" in states
    assert any(name.startswith(("number/", "select/", "switch/")) for name in states)


async def test_a_wrong_password_stays_on_the_connection_page(serve: Serve, clients: list[TestClient]) -> None:
    fake, client, _ = await _client(serve, "door_station")
    clients.append(client)
    response = await client.post(
        "/connect", data={"host": "127.0.0.1", "username": fake.username, "password": "wrong"}
    )
    text = await response.text()
    assert "BadCredentials" in text
    assert "Connect a device" in text


async def test_changes_are_refused_unless_allowed(serve: Serve, clients: list[TestClient]) -> None:
    """The page's controls change nothing while the server was not started to allow it."""
    fake, client, server = await _client(serve, "door_station")
    clients.append(client)
    await server.open("127.0.0.1", fake.username, fake.password, sdk=False)
    response = await client.post("/button/Open door 1/press%20")
    assert response.status == 403
    assert not fake.writes
    assert "refused: changes are off" in server.log.text()


async def test_a_door_opens_when_changes_are_allowed(serve: Serve, clients: list[TestClient]) -> None:
    fake, client, server = await _client(serve, "door_station", allow_writes=True)
    clients.append(client)
    await server.open("127.0.0.1", fake.username, fake.password, sdk=False)
    response = await client.post("/button/Open door 1/press%20")
    assert response.status == 200
    assert any("/RemoteControl/door/1" in path for _, path, _ in fake.writes)


DOOR_RESOURCES: Final = (
    "/ISAPI/AccessControl/Door/param/1/capabilities",
    "/ISAPI/VideoIntercom/keyCfg/1/capabilities",
)
"""What the tests of the door station's settings map: a door's, with a setting the library lacks, and
a call button's."""


async def _mapped(
    serve: Serve, monkeypatch: pytest.MonkeyPatch, paths: tuple[str, ...] = DOOR_RESOURCES, **kwargs: object
) -> tuple[FakeIsapiDevice, TestClient, Page]:
    """Open the fake door station and map ``paths``, one right after the other."""
    monkeypatch.setattr("aiohikvision.api.documented_paths", lambda: dict.fromkeys(paths, ()))
    fake, client, server = await _client(serve, "door_station", **kwargs)
    await server.open("127.0.0.1", fake.username, fake.password, sdk=False)
    page = server.page
    assert page is not None
    page.scan_delay_ms = 0
    assert (await client.post("/button/Map every resource/press")).status == 200
    await until(lambda: page.entities["text_sensor/Map"].state.endswith("done"), 10)
    return fake, client, page


async def test_a_setting_is_changed_and_read_back(serve: Serve, clients: list[TestClient]) -> None:
    fake, client, server = await _client(serve, "door_station", allow_writes=True)
    clients.append(client)
    await server.open("127.0.0.1", fake.username, fake.password, sdk=False)
    assert server.page is not None
    number = next(
        entity
        for entity in server.page.entities.values()
        # A setting of the device: the scan's delay is the server's own
        if entity.domain == "number" and entity.value is not None and entity.writes
    )
    low = number.extra["min_value"] or 0
    response = await client.post(f"/number/{number.name}/set", params={"value": str(low)})
    assert response.status == 200, await response.text()
    assert number.value == low
    assert fake.writes


async def test_a_mapped_setting_is_changed_and_read_back(
    serve: Serve, clients: list[TestClient], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A setting the library shows is named by it, and changes with the device's changes alone."""
    fake, client, page = await _mapped(serve, monkeypatch, allow_writes=True)
    clients.append(client)
    open_time = page.entities["number/Open time 1"]
    assert (open_time.value, open_time.extra["min_value"], open_time.extra["max_value"]) == (1, 1, 255)
    response = await client.post("/number/Open time 1/set", params={"value": "5"})
    assert response.status == 200, await response.text()
    assert open_time.value == 5
    assert fake.writes[-1][:2] == ("PUT", "/ISAPI/AccessControl/Door/param/1")
    # What the library does not show changes only with the map's changes too
    writes = len(fake.writes)
    relay = quote("AccessControl/Door/param/1#relayReverseEnabled", safe="")
    response = await client.post(f"/switch/{relay}/turn_on")
    assert response.status == 400
    assert "--allow-generic-writes" in await response.text()
    assert len(fake.writes) == writes


async def test_an_unknown_entity(serve: Serve, clients: list[TestClient]) -> None:
    fake, client, server = await _client(serve, "door_station", allow_writes=True)
    clients.append(client)
    assert (await client.post("/button/Nothing/press")).status == 409
    await server.open("127.0.0.1", fake.username, fake.password, sdk=False)
    assert (await client.post("/button/Nothing/press")).status == 404
    assert (await client.post("/text_sensor/Model/set")).status == 404


async def test_the_report_and_the_log(serve: Serve, clients: list[TestClient]) -> None:
    fake, client, server = await _client(serve, "door_station")
    clients.append(client)
    assert (await client.get("/report")).status == 409
    assert (await client.get("/logo.png")).status == 404  # the page of ESPHome's own site has its logo
    await server.open("127.0.0.1", fake.username, fake.password, sdk=False)
    response = await client.get("/report")
    assert 'filename="aiohikvision-report-DS-KD8003-IME1-B-.json"' in response.headers["Content-Disposition"]
    assert json.loads(await response.text())["device"]["model"] == "DS-KD8003-IME1(B)"
    log = await (await client.get("/log")).text()
    assert "showing DS-KD8003-IME1(B)" in log
    assert fake.password not in log
    assert "127.0.0.1" not in log  # the device's address, masked as in the report


async def test_a_camera_and_its_page_built_here(
    serve: Serve, clients: list[TestClient], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A camera's picture settings are its entities, its resources mapped as it opens; the page built here."""
    (tmp_path / "index.html").write_text("<esp-app></esp-app>")
    (tmp_path / "www.js").write_text("// the page")
    (tmp_path / "logo.png").write_bytes(b"\x89PNG")
    monkeypatch.setattr(
        "aiohikvision.api.documented_paths", lambda: dict.fromkeys(("/ISAPI/System/status",), ())
    )
    fake, client, server = await _client(serve, CAMERA, www=str(tmp_path), map_on_start=True)
    clients.append(client)
    assert (await client.get("/www.js")).status == 200
    assert (await client.get("/logo.png")).status == 200
    await server.open("127.0.0.1", fake.username, fake.password, sdk=False)
    assert await (await client.get("/")).text() == "<esp-app></esp-app>"
    page = server.page
    assert page is not None
    assert "number/Brightness" in page.entities  # a camera's picture: the library's settings
    await until(lambda: page.entities["text_sensor/Map"].state.endswith("done"), 10)
    assert page.entities["sensor/System/status#deviceUpTime"].state.isdigit()


def test_the_pieces_of_the_page() -> None:
    assert entity_name("door_open_duration 1/2") == "Door open duration 1-2"
    assert "oi.esphome.io/v2/www.js" in esphome_page()
    assert "&lt;b&gt;" in connect_form(error="<b>")
    record = logging.LogRecord(
        "aiohikvision.isapi.wire.link", logging.WARNING, "x", 12, "busy %s", ("now",), None
    )
    assert log_line(record) == "\033[0;33m[W][link:12]: busy now\033[0m"
    entity = Entity("sensor", "CPU", "5")
    assert entity.payload()["name_id"] == "sensor/CPU"
    stream = LogStream()
    stream.emit(record)
    assert stream.text() == "[W][link:12]: busy now\n"


async def test_another_site_changes_nothing(serve: Serve, clients: list[TestClient]) -> None:
    """A site open in the same browser cannot make it post here, even with changes allowed."""
    fake, client, server = await _client(serve, "door_station", allow_writes=True)
    clients.append(client)
    await server.open("127.0.0.1", fake.username, fake.password, sdk=False)
    press = "/button/Open door 1/press"
    assert (await client.post(press, headers={"Sec-Fetch-Site": "cross-site"})).status == 403
    assert (await client.post(press, headers={"Origin": "https://evil.example"})).status == 403
    assert (await client.post("/connect", headers={"Sec-Fetch-Site": "same-site"})).status == 403
    assert not fake.writes
    assert "refused: it came from another site" in server.log.text()
    page = f"http://{client.server.host}:{client.server.port}"
    assert (await client.post(press, headers={"Origin": page})).status == 200
    assert (await client.post(press, headers={"Sec-Fetch-Site": "same-origin"})).status == 200


@pytest.mark.parametrize(
    ("host", "answered"),
    [("localhost:8080", True), ("[::1]:8080", True), ("192.0.2.10", True), ("rebound.example:8080", False)],
)
async def test_only_under_an_address(
    serve: Serve, clients: list[TestClient], host: str, *, answered: bool
) -> None:
    """A name another site controls, pointed at this server, gets nothing (DNS rebinding)."""
    _, client, _ = await _client(serve, "door_station")
    clients.append(client)
    assert ((await client.get("/", headers={"Host": host})).status == 200) is answered


def test_a_host_that_is_no_host() -> None:
    assert not served_name("a b")


def test_the_name_of_a_proxy() -> None:
    assert served_name("code.example:443", frozenset({"code.example"}))
    assert not served_name("other.example", frozenset({"code.example"}))


async def test_a_scan_reads_every_path_without_acting(
    serve: Serve, clients: list[TestClient], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A scan reads with GET only, skips the paths whose GET acts, and keeps no personal data."""
    paths = (
        "/ISAPI/System/deviceInfo",
        "/ISAPI/System/reboot",
        "/ISAPI/AccessControl/UserInfo/capabilities",
        "/ISAPI/Nothing/here",
    )
    monkeypatch.setattr("aiohikvision.api.documented_paths", lambda: dict.fromkeys(paths, ()))
    fake, client, server = await _client(serve, "door_station")
    clients.append(client)
    await server.open("127.0.0.1", fake.username, fake.password, sdk=False)
    assert server.page is not None
    # Allowed with changes off, as its delay: it only reads
    assert (await client.post("/number/Scan delay (ms)/set?value=100")).status == 200
    assert server.page.entities["number/Scan delay (ms)"].value == 100
    assert (await client.post("/button/Scan every documented GET/press")).status == 200
    await until(lambda: server.page.entities["text_sensor/Scan"].state.endswith("done"), 5)
    found = json.loads(await (await client.get("/scan")).text())["paths"]
    assert found["/ISAPI/System/reboot"] == {"outcome": "skipped: its GET acts"}
    assert found["/ISAPI/System/deviceInfo"]["outcome"] == "answered"
    assert server.page.hik.serial not in found["/ISAPI/System/deviceInfo"]["document"]
    assert found["/ISAPI/Nothing/here"]["outcome"] in {"unsupported", "failed"}
    private = found["/ISAPI/AccessControl/UserInfo/capabilities"]
    assert private.get("document", "withheld: personal data") == "withheld: personal data"
    assert not fake.writes
    assert not any("reboot" in path for _, path in fake.requests)
    assert {method for method, path in fake.requests if path.startswith("/ISAPI/AccessControl")} == {"GET"}


async def test_a_scan_is_stopped(serve: Serve, clients: list[TestClient]) -> None:
    fake, client, server = await _client(serve, "door_station")
    clients.append(client)
    await server.open("127.0.0.1", fake.username, fake.password, sdk=False)
    assert server.page is not None
    await client.post("/button/Scan every documented GET/press")
    await until(lambda: server.page.entities["text_sensor/Scan"].state != "not run", 5)
    await client.post("/button/Stop the scan/press")
    await until(lambda: server.page.entities["text_sensor/Scan"].state.endswith("stopped"), 5)


@pytest.mark.parametrize("milliseconds", ["90", "510"])
async def test_the_delay_of_a_scan_stays_in_its_range(
    serve: Serve, clients: list[TestClient], milliseconds: str
) -> None:
    fake, client, server = await _client(serve, "door_station")
    clients.append(client)
    await server.open("127.0.0.1", fake.username, fake.password, sdk=False)
    assert server.page is not None
    assert (await client.post(f"/number/Scan delay (ms)/set?value={milliseconds}")).status == 400
    assert server.page.scan_delay_ms == 500


async def test_a_scan_of_a_category(
    serve: Serve, clients: list[TestClient], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The category comes chosen as the device's kind; another is chosen, and only its paths are read."""
    paths = {
        "/ISAPI/System/deviceInfo": ("General",),
        "/ISAPI/Thermal/channels/1": ("Thermal",),
        "/ISAPI/AccessControl/AcsCfg": ("Person-Based Access Control",),
    }
    monkeypatch.setattr("aiohikvision.api.documented_paths", lambda: paths)
    fake, client, server = await _client(serve, "door_station")
    clients.append(client)
    await server.open("127.0.0.1", fake.username, fake.password, sdk=False)
    assert server.page is not None
    category = server.page.entities["select/Scan category"]
    assert category.state == "door station"
    assert "camera" in category.extra["option"]
    assert (await client.post("/select/Scan category/set?option=nothing")).status == 400
    assert (await client.post("/select/Scan category/set?option=camera")).status == 200
    assert server.page.scan_kind is Kind.CAMERA
    await client.post("/number/Scan delay (ms)/set?value=100")
    assert (await client.post("/button/Scan the category's GETs/press")).status == 200
    await until(lambda: server.page.entities["text_sensor/Scan"].state.endswith("done"), 5)
    assert set(server.page.scan) == {"/ISAPI/System/deviceInfo", "/ISAPI/Thermal/channels/1"}


def test_the_paths_of_a_category() -> None:
    every = scan_paths()
    door = scan_paths(Kind.DOOR_STATION)
    assert set(door) < set(every)
    assert "/ISAPI/VideoIntercom/capabilities" in door
    # A door station's lines: no road traffic, but its access control
    lines = documented_paths()
    assert not any(lines[path] == ("Traffic",) for path in door)
    assert "/ISAPI/AccessControl/AcsEvent/StorageCfg" in door
    assert scan_paths(Kind.OTHER) == every


def test_the_paths_of_a_scan() -> None:
    paths = scan_paths()
    assert "/ISAPI/System/deviceInfo" in paths
    assert not any("<" in path for path in paths)
    assert len(paths) == len(set(paths))


async def test_the_report_of_each_protocol(
    serve: Serve, clients: list[TestClient], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The report is ISAPI's unless another protocol is chosen, on the page or in the address."""
    fake = FakeIsapiDevice("door_station")
    device = await serve(fake)
    opened: list[bool] = []

    def through_http(host: str, username: str, password: str, sdk: bool) -> Connecting:
        opened.append(sdk)  # port 8000 is HTTP here: the fake answers no other
        return connect(host, username, password, port=device.port)

    server = Server(through_http)
    client = TestClient(TestServer(server.app()))
    await client.start_server()
    clients.append(client)
    await server.open("127.0.0.1", fake.username, fake.password, sdk=False)
    assert server.page is not None
    assert server.page.entities["select/Protocol"].state == "ISAPI"
    assert (await client.post("/select/Protocol/set?option=CGI")).status == 200
    response = await client.get("/report")
    assert response.headers["Content-Disposition"].endswith('-cgi.json"')
    cgi = json.loads(await response.text())
    assert cgi["protocol"] == "CGI"
    assert "/System/deviceInfo" in cgi["paths"]
    assert not any(path.startswith("/ISAPI/") for path in cgi["paths"])
    # Through port 8000, a connection of its own; through the page's way, none
    sdk = await client.get("/report", params={"protocol": "ISAPI through SDK"})
    assert json.loads(await sdk.text())["device"]["model"] == "DS-KD8003-IME1(B)"
    assert opened == [False, True]
    assert (await client.get("/report", params={"protocol": "ISAPI"})).status == 200
    assert opened == [False, True]
    assert (await client.get("/report", params={"protocol": "nothing"})).status == 400

    async def read_stream(url: str) -> dict[str, object]:
        assert url.startswith("rtsp://")
        return {"outcome": "answered", "video_codec": "h264"}

    monkeypatch.setattr("aiohikvision.probe.read_stream", read_stream)
    rtsp = json.loads(await (await client.get("/report", params={"protocol": "RTSP"})).text())
    assert rtsp["protocol"] == "RTSP"
    assert {each["video_codec"] for each in rtsp["streams"].values()} == {"h264"}
    assert all("described" in each for each in rtsp["streams"].values())

    async def refused(url: str) -> dict[str, object]:
        raise Unreachable("127.0.0.1 did not answer")

    monkeypatch.setattr("aiohikvision.probe.read_stream", refused)
    failed = json.loads(await (await client.get("/report", params={"protocol": "RTSP"})).text())
    assert all(each["outcome"] == "failed" for each in failed["streams"].values())
    assert "127.0.0.1" not in json.dumps(failed)

    async def locked(url: str) -> dict[str, object]:
        raise BadCredentials

    monkeypatch.setattr("aiohikvision.probe.read_stream", locked)
    assert (await client.get("/report", params={"protocol": "RTSP"})).status == 502

    async def missing(_: object) -> str:
        raise MissingExtra("rtsp", "av")

    monkeypatch.setattr(server.page, "report", missing)
    assert (await client.get("/report")).status == 409


async def test_a_scan_logs_only_what_answered(
    serve: Serve, clients: list[TestClient], monkeypatch: pytest.MonkeyPatch
) -> None:
    """On at first, the switch keeps the library's line of each request of a scan out of the log."""
    fake, client, server = await _client(serve, "door_station")
    clients.append(client)
    await server.open("127.0.0.1", fake.username, fake.password, sdk=False)
    assert server.page is not None
    await client.post("/number/Scan delay (ms)/set?value=100")
    progress = server.page.entities["text_sensor/Scan"]

    async def scan(path: str) -> str:
        monkeypatch.setattr(
            "aiohikvision.api.documented_paths", lambda: {"/ISAPI/System/deviceInfo": (), path: ()}
        )
        await client.post("/button/Scan every documented GET/press")
        await until(lambda: progress.state.startswith("2/2") and progress.state.endswith("done"), 5)
        return await (await client.get("/log")).text()

    quiet = await scan("/ISAPI/Nothing/here")
    assert "scan: /ISAPI/System/deviceInfo answered" in quiet
    assert "/ISAPI/Nothing/here" not in quiet
    assert server.page.entities["switch/Only log answered"].state == "ON"
    assert (await client.post("/switch/Only log answered/toggle")).status == 200
    assert server.page.entities["switch/Only log answered"].state == "OFF"
    progress.state = "not run"
    assert "/ISAPI/Nothing/else" in await scan("/ISAPI/Nothing/else")
    await client.post("/switch/Only log answered/turn_on")
    assert server.page.only_log_answered


async def test_the_profile_serves_the_device_again(
    serve: Serve, clients: list[TestClient], tmp_path: Path
) -> None:
    """The profile downloaded is one the fake device serves, and the library reads it as the device."""
    fake, client, server = await _client(serve, "door_station")
    clients.append(client)
    assert (await client.get("/profile")).status == 409
    await server.open("127.0.0.1", fake.username, fake.password, sdk=False)
    response = await client.get("/profile")
    name = response.headers["Content-Disposition"].split('filename="')[1].rstrip('"')
    assert name.startswith("DS-KD8003-IME1-B_"), name
    (tmp_path / name).write_text(await response.text())
    again = FakeIsapiDevice(tmp_path / name)
    device = await serve(again)
    async with connect("127.0.0.1", again.username, again.password, port=device.port) as hik:
        assert hik.model == "DS-KD8003-IME1(B)"
        assert hik.kind is Kind.DOOR_STATION


class _Unanswered:
    """Settings whose values fail with a fault, or come without the one asked for."""

    def __init__(self, fault: HikvisionError | None) -> None:
        self.fault = fault

    async def values(self, _: object) -> dict[object, object]:
        if self.fault is not None:
            raise self.fault
        return {}


async def test_the_check_paints_what_fails(
    serve: Serve, clients: list[TestClient], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each setting and port is read again; one that fails is marked, with why, until it answers."""
    fake, client, server = await _client(serve, "door_station")
    clients.append(client)
    await server.open("127.0.0.1", fake.username, fake.password, sdk=False)
    page = server.page
    assert page is not None
    await client.post("/number/Scan delay (ms)/set?value=100")
    faulty, silent, *_ = page._settings
    for path, fault in ((faulty, HikvisionError("127.0.0.1 broke")), (silent, None)):
        _, setting, current = page._settings[path]
        page._settings[path] = (_Unanswered(fault), setting, current)  # type: ignore[assignment]

    async def no_states() -> dict[object, bool]:
        raise HikvisionError("no answer")

    monkeypatch.setattr(page.hik, "io_states", no_states)
    assert (await client.post("/button/Check the mapped entities/press")).status == 200
    await until(lambda: page.entities["text_sensor/Check"].state.endswith("done"), 10)
    assert page.entities[faulty].extra == {**page.entities[faulty].extra, "failed": True}
    assert "127.0.0.1" not in page.entities[faulty].extra["error"]
    assert page.entities[silent].extra["error"] == "the device did not answer its value"
    failed = {path for path, entity in page.entities.items() if entity.extra.get("failed")}
    outputs = {path for path, entity in page.entities.items() if entity.name in {"COM1", "COM2"}}
    assert outputs
    assert failed == {faulty, silent, *outputs}
    page.mark(page.entities[silent], None)
    assert page.entities[silent].extra["error"] == ""


async def test_the_check_reads_the_map_again(
    serve: Serve, clients: list[TestClient], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each resource mapped and each port is read again; what fails is marked, with why, until it answers."""
    fake, client, page = await _mapped(serve, monkeypatch)
    clients.append(client)
    door = "/ISAPI/AccessControl/Door/param/1"
    fake.documents["/ISAPI/VideoIntercom/keyCfg/1"] = re.sub(
        r"<templateNo>.*?</templateNo>", "", load("door_station").served["/ISAPI/VideoIntercom/keyCfg/1"][1]
    )
    link = page.hik.device.link
    read_text = link.read_text

    async def faulty(path: str, **kwargs: bool) -> str | None:
        if path == door:
            raise HikvisionError("127.0.0.1 broke")
        return await read_text(path, **kwargs)

    async def no_states() -> dict[object, bool]:
        raise HikvisionError("no answer")

    monkeypatch.setattr(link, "read_text", faulty)
    monkeypatch.setattr(page.hik, "io_states", no_states)
    assert (await client.post("/button/Check the mapped entities/press")).status == 200
    await until(lambda: page.entities["text_sensor/Check"].state.endswith("done"), 10)
    failed = {path for path, entity in page.entities.items() if entity.extra.get("failed")}
    doors = {path for path, element in page._mapped.items() if element.resource == door}
    outputs = {path for path, entity in page.entities.items() if entity.name in {"COM1", "COM2"}}
    gone = "number/VideoIntercom/keyCfg/1#templateNo"
    assert outputs
    assert failed - {*doors, gone, *outputs} <= set(page._settings)  # the library's reads them its own way
    assert {*doors, gone, *outputs} <= failed
    assert all("127.0.0.1" not in page.entities[path].extra["error"] for path in doors)
    assert page.entities[gone].extra["error"] == "the device no longer shows it"
    page.mark(page.entities[gone], None)
    assert page.entities[gone].extra["error"] == ""


async def test_the_library_maps_the_settings_the_table_lacks(serve: Serve, clients: list[TestClient]) -> None:
    """A setting the library knows, missing from the table, is asked for and added."""
    fake, client, server = await _client(serve, "door_station")
    clients.append(client)
    await server.open("127.0.0.1", fake.username, fake.password, sdk=False)
    page = server.page
    assert page is not None
    await client.post("/number/Scan delay (ms)/set?value=100")
    path, (_, setting, _) = next(iter(page._settings.items()))
    del page._settings[path], page.entities[path]
    assert (await client.post("/button/Map the library's other settings/press")).status == 200
    await until(lambda: page.entities["text_sensor/Check"].state.endswith("done"), 30)
    again = f"{path.split('/')[0]}/{entity_name(f'{setting.key} {setting.channel}')}"
    assert again in page.entities
    assert page.entities[again].state != ""


async def test_a_scan_goes_through_the_protocol_chosen(
    serve: Serve, clients: list[TestClient], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The protocol chosen says what a scan reads, and how much before it starts."""
    paths = ("/ISAPI/System/deviceInfo", "/ISAPI/Streaming/channels", "/ISAPI/VideoIntercom/capabilities")
    monkeypatch.setattr("aiohikvision.api.documented_paths", lambda: dict.fromkeys(paths, ()))
    fake, client, server = await _client(serve, "door_station")
    clients.append(client)
    await server.open("127.0.0.1", fake.username, fake.password, sdk=False)
    page = server.page
    assert page is not None
    await client.post("/number/Scan delay (ms)/set?value=100")
    progress = page.entities["text_sensor/Scan"]
    assert (
        progress.state == "not run: 3 for the door station (1 capabilities), 3 for every GET, through ISAPI"
    )
    await client.post("/select/Protocol/set?option=CGI")
    assert progress.state.startswith("not run: 2 for the door station")
    await client.post("/button/Scan the category's GETs/press")
    await until(lambda: progress.state.endswith("done"), 5)
    found = json.loads(await (await client.get("/scan")).text())
    assert found["protocol"] == "CGI"
    assert set(found["paths"]) == {"/System/deviceInfo", "/Streaming/channels"}

    async def read_stream(url: str, seconds: float) -> dict[str, object]:
        assert seconds < 2
        if url.endswith("101"):
            return {"outcome": "answered", "video_codec": "h264"}
        return {"outcome": "failed", "error": "RtspError: 127.0.0.1 said 404"}

    monkeypatch.setattr("aiohikvision.api.read_stream", read_stream)
    await client.post("/select/Protocol/set?option=RTSP")
    assert progress.state.startswith("not run: 4 for the door station")
    await client.post("/button/Scan every documented GET/press")
    await until(lambda: progress.state.endswith("done"), 5)
    streams = page.scan
    assert list(streams) == ["101", "102", "103", "104"]
    assert streams["101"]["outcome"] == "answered"
    assert "127.0.0.1" not in streams["102"]["error"]


async def test_the_cloud_needs_an_account(serve: Serve, clients: list[TestClient]) -> None:
    """Without an account of the Hik-Connect app the cloud is refused; with one, it is gone through."""
    fake, client, server = await _client(serve, "door_station")
    clients.append(client)
    await server.open("127.0.0.1", fake.username, fake.password, sdk=False)
    page = server.page
    assert page is not None
    await client.post("/number/Scan delay (ms)/set?value=100")
    await client.post("/select/Protocol/set?option=Cloud (Hik-Connect)")
    assert (await client.get("/report")).status == 502
    await client.post("/button/Scan the category's GETs/press")
    progress = page.entities["text_sensor/Scan"]
    await until(lambda: "stopped" in progress.state, 5)
    assert "Hik-Connect" in progress.state
    # An account given: the cloud is another way to the same device, here the page's own
    reached: list[str] = []

    @contextlib.asynccontextmanager
    async def cloud(serial: str) -> AsyncIterator[Hikvision]:
        reached.append(serial)
        yield page.hik

    page.cloud = cloud
    report = json.loads(await (await client.get("/report")).text())
    assert report["device"]["model"] == "DS-KD8003-IME1(B)"
    assert reached == [page.hik.serial]
    assert server._cloud() is None
    server.cloud_username, server.cloud_password = "me@example.com", "secret"
    assert server._cloud() is not None


async def test_the_log_is_cleared(serve: Serve, clients: list[TestClient]) -> None:
    fake, client, server = await _client(serve, "door_station")
    clients.append(client)
    await server.open("127.0.0.1", fake.username, fake.password, sdk=False)
    assert "showing" in await (await client.get("/log")).text()
    told: list[str] = []
    assert server.page is not None
    server.page.listeners.add(lambda event, _: told.append(event))
    assert (await client.post("/log/clear")).status == 200
    assert "button/Clear log" not in server.page.entities
    assert "showing" not in await (await client.get("/log")).text()
    assert "clear_log" in told


def test_what_the_capabilities_announce() -> None:
    said = announcements(
        (
            "<A><isSupportDeviceId>true</isSupportDeviceId><isSupportWireshark opt='a'>false</isSupportWireshark>",
            '{"isSupportWireshark": true, "isSupportBond": false}',
        )
    )
    # One document that says true is enough
    assert said == {"issupportdeviceid": True, "issupportwireshark": True, "issupportbond": False}
    assert is_capabilities("/ISAPI/VideoIntercom/callCfg/capabilities?format=json")
    assert not is_capabilities("/ISAPI/VideoIntercom/callCfg")


ANNOUNCING = {
    "/ISAPI/VideoIntercom/capabilities": (),
    "/ISAPI/VCS/capabilities": (),
    "/ISAPI/VideoIntercom/deviceId": (),
    "/ISAPI/Nothing/signal": (),
    "/ISAPI/System/deviceInfo": (),
    "/ISAPI/Streaming/channels": (),
}
"""The paths of the scans of the capabilities: two capability documents of the fake door station, and
the paths :data:`ANNOUNCED_BY` gives flags."""
ANNOUNCED_BY = {
    "/ISAPI/VideoIntercom/deviceId": ("isSupportDeviceId",),  # announced (VideoIntercom), answers
    "/ISAPI/Nothing/signal": ("isSupportCallSignal",),  # announced (VideoIntercom), silent
    "/ISAPI/System/deviceInfo": ("isSupportWireshark",),  # not announced (VCS), answers
}


@pytest.mark.parametrize(
    ("button", "read", "divergences"),
    [
        (
            "Scan the category's capabilities",
            {"/ISAPI/VideoIntercom/capabilities", "/ISAPI/VCS/capabilities"},
            {"announced, not answering": [], "answering, not announced": []},
        ),
        (
            "Scan what the capabilities announce",
            {*ANNOUNCING} - {"/ISAPI/System/deviceInfo"},
            {"announced, not answering": ["/ISAPI/Nothing/signal"], "answering, not announced": []},
        ),
        (
            "Scan the category's GETs",
            {*ANNOUNCING},
            {
                "announced, not answering": ["/ISAPI/Nothing/signal"],
                "answering, not announced": ["/ISAPI/System/deviceInfo"],
            },
        ),
    ],
)
async def test_a_scan_of_the_capabilities(
    serve: Serve,
    clients: list[TestClient],
    monkeypatch: pytest.MonkeyPatch,
    button: str,
    read: set[str],
    divergences: dict[str, list[str]],
) -> None:
    """The capabilities alone, then what they announce; where the device says one thing and does another."""
    monkeypatch.setattr("aiohikvision.api.documented_paths", lambda: ANNOUNCING)
    monkeypatch.setattr("aiohikvision.api.FLAGS", ANNOUNCED_BY)
    monkeypatch.setattr("aiohikvision.probe.FLAGS", ANNOUNCED_BY)
    fake, client, server = await _client(serve, "door_station")
    clients.append(client)
    await server.open("127.0.0.1", fake.username, fake.password, sdk=False)
    assert server.page is not None
    await client.post("/number/Scan delay (ms)/set?value=100")
    assert (await client.post(f"/button/{button}/press")).status == 200
    progress = server.page.entities["text_sensor/Scan"]
    await until(lambda: "done" in progress.state, 10)
    found = json.loads(await (await client.get("/scan")).text())
    assert {
        path for path, each in found["paths"].items() if not each["outcome"].startswith("skipped")
    } == read
    assert found["divergences"] == divergences
    if button == "Scan what the capabilities announce":
        assert found["paths"]["/ISAPI/System/deviceInfo"] == {
            "outcome": "skipped: not announced",
            "announced": False,
        }
        assert found["paths"]["/ISAPI/VideoIntercom/deviceId"]["announced"] is True
        assert progress.state.endswith("1 announced but silent, 0 not announced but answering")
    if button == "Scan the category's capabilities":
        assert progress.state.endswith("done")


async def test_the_capabilities_are_no_stream(serve: Serve, clients: list[TestClient]) -> None:
    fake, client, server = await _client(serve, "door_station")
    clients.append(client)
    await server.open("127.0.0.1", fake.username, fake.password, sdk=False)
    assert server.page is not None
    await client.post("/select/Protocol/set?option=RTSP")
    await client.post("/button/Scan what the capabilities announce/press")
    progress = server.page.entities["text_sensor/Scan"]
    await until(lambda: "ISAPI, CGI or the cloud" in progress.state, 5)


async def test_the_mapping_comes_apart(serve: Serve, clients: list[TestClient]) -> None:
    """The protocol, the scans and the checks are tools, drawn above the device's entities."""
    fake, client, server = await _client(serve, "door_station")
    clients.append(client)
    await server.open("127.0.0.1", fake.username, fake.password, sdk=False)
    assert server.page is not None
    entities = server.page.entities
    assert entities["select/Protocol"].payload()["group"] == "tool"
    assert entities["text_sensor/Check"].group == "tool"
    assert "group" not in entities["text_sensor/Model"].payload()


def test_how_a_document_reads() -> None:
    xml = '<A version="2.0" xmlns="urn:x"><B opt="1,2" min="0">1</B><C><D>x</D><D>y</D></C><E/></A>'
    assert reading(xml) == ["A/B = 1  [opt 1,2] [min 0]", "A/C/D[1] = x", "A/C/D[2] = y", "A/E ="]
    assert reading('{"A": {"b": {"@min": 0}, "l": [1, {"x": true}]}}') == [
        "A/b/@min = 0",
        "A/l[1] = 1",
        "A/l[2]/x = true",
    ]
    assert reading("nothing") == ["not read: not an XML document"]
    many = "<A>" + "<B>1</B>" * 400 + "</A>"
    assert reading(many)[-1] == "... 100 more"


def test_the_modules_that_read_a_path() -> None:
    # A path built from a constant and a helper, any id, its query left out
    assert "aiohikvision.services.settings.streams" in known_by("/ISAPI/Streaming/channels/102/capabilities")
    assert known_by("/ISAPI/System/deviceInfo?format=json")[0] == "aiohikvision.parsers.identity"
    assert known_by("/ISAPI/Nothing/here") == ()


async def test_a_scan_logs_each_document_and_how_it_reads(
    serve: Serve, clients: list[TestClient], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Off at first; on, the log holds each document anonymized, and how it reads, line by line."""
    monkeypatch.setattr("aiohikvision.api.documented_paths", lambda: {"/ISAPI/System/deviceInfo": ()})
    fake, client, server = await _client(serve, "door_station")
    clients.append(client)
    await server.open("127.0.0.1", fake.username, fake.password, sdk=False)
    page = server.page
    assert page is not None
    assert page.entities["switch/Log each document"].state == "OFF"
    assert page.entities["switch/Log how it is read"].group == "tool"
    await client.post("/number/Scan delay (ms)/set?value=100")
    await client.post("/switch/Log each document/turn_on")
    await client.post("/switch/Log how it is read/toggle")
    await client.post("/button/Scan every documented GET/press")
    await until(lambda: page.entities["text_sensor/Scan"].state.endswith("done"), 10)
    log = await (await client.get("/log")).text()
    assert "scan: the document of /ISAPI/System/deviceInfo:\n" in log
    assert "<DeviceInfo" in log
    assert "how /ISAPI/System/deviceInfo reads (read by parsers.identity" in log
    assert "\nDeviceInfo/model = " in log
    assert page.hik.serial not in log
    assert page.scan["/ISAPI/System/deviceInfo"]["read_by"][0] == "parsers.identity"


async def test_a_line_of_many_lines_reaches_the_page(serve: Serve, clients: list[TestClient]) -> None:
    """Each line of an event goes as a ``data:`` line of its own: the browser joins them back."""
    fake, client, server = await _client(serve, "door_station")
    clients.append(client)
    await server.open("127.0.0.1", fake.username, fake.password, sdk=False)
    async with client.get("/events") as response:
        logging.getLogger("aiohikvision.api").info("first\nsecond")
        seen = ""
        while "second" not in seen:
            seen += (await response.content.readline()).decode()
    assert "]: first\n" in seen
    assert "data: second" in seen


async def test_the_map_makes_the_settings(
    serve: Serve, clients: list[TestClient], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each resource with its capabilities, and each status, read; each element an entity, in a table below."""
    paths = (
        "/ISAPI/VideoIntercom/workMode/capabilities",
        "/ISAPI/Image/channels/1/capabilities",
        "/ISAPI/System/status",
        "/ISAPI/Security/users/capabilities",  # personal: not read
        "/ISAPI/Nothing/capabilities",  # no such resource
    )
    fake, client, page = await _mapped(serve, monkeypatch, paths)
    clients.append(client)
    entities = page.entities
    # Named by the library's setting that shows it, with the channel; else by the element
    assert entities["number/Brightness 1"].extra == {"min_value": 0, "max_value": 100, "step": 1}
    assert entities["select/Day night 1"].extra["option"] == ["day", "night", "auto", "schedule"]
    assert entities["switch/Blc 1"].state == "OFF"
    assert entities["text_sensor/VideoIntercom/workMode#deviceWorkMode"].state == "intercomMode"
    # The fake's capabilities do not describe it: shown only, with its value
    assert entities["sensor/Image/channels/1#WDR/WDRLevel1"].state == "0"
    assert entities["sensor/Image/channels/1#WDR/WDRLevel1"].action is None
    assert any(name.startswith("sensor/System/status#") for name in entities)
    assert "number/Brightness" in entities  # the library's, in the table above
    assert {entity.group for path, entity in entities.items() if path in page._mapped} == {"map"}
    assert entities["text_sensor/Map"].state == "4/4: 23 entities, 10 the library's, 3 read, done"
    assert not any("Security/users" in path for _, path in fake.requests)
    assert not fake.writes


async def test_the_map_changes_what_it_found_when_allowed_twice(
    serve: Serve, clients: list[TestClient], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A control for each element that may be changed; one element written, read back, or painted red."""
    fake, client, page = await _mapped(serve, monkeypatch, allow_writes=True, allow_generic_writes=True)
    clients.append(client)
    assert page.config["comment"].endswith("all the map's (an experiment)")
    relay = page.entities["switch/AccessControl/Door/param/1#relayReverseEnabled"]
    assert relay.state == "OFF"
    # The page names an entity in its URL as encodeURIComponent writes it: its "/" and "#" escaped
    relay_url = f"/switch/{quote('AccessControl/Door/param/1#relayReverseEnabled', safe='')}"
    assert (await client.post(f"{relay_url}/turn_on")).status == 200
    assert relay.state == "ON"
    method, path, body = fake.writes[-1]
    assert (method, path) == ("PUT", "/ISAPI/AccessControl/Door/param/1")
    original = fake.documents.get(path) or ""
    assert "<relayReverseEnabled>true</relayReverseEnabled>" in body
    assert body == original  # what the fake keeps: the one element changed, all else as read
    template = "number/VideoIntercom/keyCfg/1#templateNo"
    template_url = f"/number/{quote('VideoIntercom/keyCfg/1#templateNo', safe='')}"
    assert page.entities[template].extra == {"min_value": 0, "max_value": 4, "step": 1}
    writes = len(fake.writes)
    assert (await client.post(f"{template_url}/set?value=9")).status == 400
    assert len(fake.writes) == writes  # refused before any request
    assert page.entities[template].extra["failed"]
    assert (await client.post(f"{template_url}/set?value=2")).status == 200
    assert not page.entities[template].extra["failed"]
    assert page.entities["text_sensor/VideoIntercom/keyCfg/1#module"].action is None  # shown only


def test_the_map_changes_only_with_the_device_changes() -> None:
    with pytest.raises(ValueError, match="allow_writes"):
        Server(lambda *_: None, allow_generic_writes=True)  # never connects
