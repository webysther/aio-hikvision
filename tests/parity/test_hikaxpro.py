"""Parity with hikaxpro: its ``HikAxPro`` and the library, on the same fake alarm panel.

No AX PRO was measured and the library has no capture of one: the fake panel is a camera's
fixtures with a capabilities document that says it is an alarm panel, and the made-up status
answers of the library's own alarm panel tests. It logs in as the panel's web page does
(``session_login``), the way hikaxpro always logs in. hikaxpro is synchronous (requests): its
calls run in a thread; it returns the panel's JSON as it came, which the comparisons read.
"""

from __future__ import annotations

import asyncio
import json
import re
from typing import TYPE_CHECKING, Any, Final

import pytest
from aiohttp import web

from tests.fakes import FakeIsapiDevice
from tests.isapi.test_alarm_panel import CAPABILITIES, PARTITIONS, PERIPHERALS, ZONES
from tests.parity._harness import connect, load, row

if TYPE_CHECKING:
    from aiohikvision import Hikvision
    from tests.parity.conftest import Serve

pytestmark = pytest.mark.parity

PROJECT: Final = "AX PRO"
STATUS: Final = "/ISAPI/SecurityCP/status/{}?format=json"


def panel() -> FakeIsapiDevice:
    """Return a fake alarm panel that logs in as its web page does."""
    answers = {"subSystems": PARTITIONS, "zones": ZONES, "exDevStatus": PERIPHERALS}
    overrides = {STATUS.format(name): (200, json.dumps(answer)) for name, answer in answers.items()}
    fake = FakeIsapiDevice(
        "camera_noio",
        session_login=True,
        overrides={"/ISAPI/System/capabilities": (200, CAPABILITIES), **overrides},
    )
    # The fixtures were anonymized one by one: give the interface the device's MAC, as a device has
    info, interfaces = (
        fake._index[f"/ISAPI/System/{path}"][1] for path in ("deviceInfo", "Network/interfaces")
    )
    mac = re.compile(r"(<MACAddress>|<macAddress>)([^<]*)<")
    device_mac = mac.search(info)
    assert device_mac is not None
    fake.overrides["/ISAPI/System/Network/interfaces"] = (200, mac.sub(rf"\g<1>{device_mac[2]}<", interfaces))
    return fake


async def hikaxpro(fake: FakeIsapiDevice, port: int | None) -> Any:
    """Make hikaxpro's panel and log it in, as its integration does."""
    module = load(
        "hikaxpro",
        "hikaxpro",
        under="src",
        requires=("requests",),
        isolate=("consts", "models", "helpers", "errors"),
    )
    made = module.HikAxPro(f"127.0.0.1:{port}", fake.username, fake.password)
    assert await asyncio.to_thread(made.connect)
    return made


def entries(document: dict[str, Any], listing: str, key: str) -> list[dict[str, Any]]:
    """Return the entries of a list of the panel's JSON that have an id, as hikaxpro's users read them."""
    return [
        item[key]
        for item in document.get(listing, [])
        if isinstance(item, dict) and "id" in item.get(key, {})
    ]


async def read_panel(fake: FakeIsapiDevice, serve: Serve) -> tuple[Any, Hikvision]:
    """Return hikaxpro and the library, both logged in to the same fake panel."""
    server = await serve(fake)
    theirs = await hikaxpro(fake, server.port)
    hik = await connect(fake, server, session_login=True)
    return theirs, hik


@row(PROJECT, "Web session login (`sessionLogin`, SHA-256 challenge, cookie)")
async def test_web_session_login(serve: Serve) -> None:
    """Both answer the panel's challenge with the same hash, and read it with the cookie it hands out.

    Before: ``HikAxPro(host, user, password).connect()``. After: ``aiohikvision.connect(host,
    user, password, session_login=True)``. Differs: hikaxpro's ``connect()`` returns False when the
    panel refuses the account; the library raises ``BadCredentials``, or ``LockedOut``.
    """
    fake = panel()
    theirs, hik = await read_panel(fake, serve)
    try:
        assert theirs.is_logged_in()
        assert fake.failed_logins == 0
        assert len(fake.sessions) == 2
        assert hik.alarm_panel is not None
    finally:
        await hik.close()


@row(PROJECT, "Raw ISAPI request")
async def test_raw_isapi_request(serve: Serve) -> None:
    """Both send a request with the session and return the panel's answer as it came.

    Before: ``panel.make_request(url, "GET")``. After: ``await hik.device.link.call("GET", path)``.
    """
    fake = panel()
    theirs, hik = await read_panel(fake, serve)
    try:
        path = STATUS.format("zones")
        response = await asyncio.to_thread(theirs.make_request, f"http://{theirs.host}{path}", "GET")
        reply = await hik.device.link.call("GET", path)
        assert (response.status_code, response.content) == (reply.status, reply.body)
    finally:
        await hik.close()


@row(PROJECT, "MAC address")
async def test_mac_address(serve: Serve) -> None:
    """Both read the panel's MAC address.

    Before: ``panel.get_interface_mac_address(1)`` (from the network interfaces). After:
    ``hik.device.identity.mac`` (from deviceInfo).
    """
    fake = panel()
    theirs, hik = await read_panel(fake, serve)
    try:
        assert hik.device.identity.mac == await asyncio.to_thread(theirs.get_interface_mac_address, 1)
    finally:
        await hik.close()


def request(fake: FakeIsapiDevice) -> tuple[str, str, Any]:
    """Return the last request written to the panel, its JSON body read (None when it has none)."""
    method, path, body = fake.writes[-1]
    fake.writes.clear()
    return method, path, json.loads(body) if body else None


@row(PROJECT, "Arm away, arm home, disarm, per subsystem and with a code")
async def test_arm_away_arm_home_disarm(serve: Serve) -> None:
    """Both arm away, arm home (stay) and disarm with the same requests.

    Each for one subsystem and for every one, without a code (no body) and with one
    (``{"Operate": {"moduleOperateCode": code}}``).

    Before: ``panel.arm_away(1, code)``, ``panel.arm_home(1, code)``, ``panel.disarm(1, code)``.
    After: ``await hik.alarm_panel.arm_away(1, code=code)``, ``await
    hik.alarm_panel.arm_stay(1, code=code)``, ``await hik.alarm_panel.disarm(1, code=code)``; no
    number is every subsystem, as in hikaxpro. Differs: the code is given by name; nothing is
    returned, where hikaxpro gives the panel's JSON.
    """
    fake = panel()
    theirs, hik = await read_panel(fake, serve)
    try:
        assert hik.alarm_panel is not None
        pairs = (
            (theirs.arm_away, hik.alarm_panel.arm_away),
            (theirs.arm_home, hik.alarm_panel.arm_stay),
            (theirs.disarm, hik.alarm_panel.disarm),
        )
        for their_call, our_call in pairs:
            for partition, code in ((1, None), (None, None), (2, "1234")):
                await asyncio.to_thread(their_call, partition, code)
                written = request(fake)
                await our_call(partition, code=code)
                assert request(fake) == written
    finally:
        await hik.close()


@row(PROJECT, "Subsystem and area status")
async def test_subsystem_and_area_status(serve: Serve) -> None:
    """Both read the same subsystems, and the library reads how each is armed.

    Before: ``panel.subsystem_status()`` (the JSON). After: ``await hik.alarm_panel.partitions()``
    (``partition.arming``: ``Arming.DISARMED``, ``STAY``, ``AWAY``, ``ARMING``). Differs: the library
    calls a subsystem a partition.
    """
    fake = panel()
    theirs, hik = await read_panel(fake, serve)
    try:
        assert hik.alarm_panel is not None
        listed = entries(await asyncio.to_thread(theirs.subsystem_status), "SubSysList", "SubSys")
        ours = await hik.alarm_panel.partitions()
        assert [int(item["id"]) for item in listed] == [partition.id for partition in ours]
        armed = [partition.arming is not None for partition in ours]
        assert armed == ["arming" in item for item in listed]
    finally:
        await hik.close()


@row(PROJECT, "Zones: status, bypass, end a bypass")
async def test_zones_status(serve: Serve) -> None:
    """Both read the same zones, and whether each is bypassed.

    Before: ``panel.zone_status()`` (the JSON). After: ``await hik.alarm_panel.zones()``
    (``zone.presence``, ``zone.alarm``, ``zone.armed``, ``zone.bypassed``, ``zone.battery``…).
    """
    fake = panel()
    theirs, hik = await read_panel(fake, serve)
    try:
        assert hik.alarm_panel is not None
        listed = entries(await asyncio.to_thread(theirs.zone_status), "ZoneList", "Zone")
        ours = await hik.alarm_panel.zones()
        assert [int(item["id"]) for item in listed] == [zone.id for zone in ours]
        bypassed = [str(item.get("bypassed", "")).lower() == "true" for item in listed]
        assert [bool(zone.bypassed) for zone in ours] == bypassed
    finally:
        await hik.close()


@row(PROJECT, "Zones: status, bypass, end a bypass")
async def test_zones_bypass(serve: Serve) -> None:
    """Both bypass a zone with the same request, and end the bypass at hikaxpro's path in the end.

    Before: ``panel.bypass_zone(1)``, ``panel.recover_bypass_zone(1)``. After: ``await
    hik.alarm_panel.bypass(1)``, ``await hik.alarm_panel.end_bypass(1)``. Differs: to end a bypass
    the library asks ``bypassRecover`` first, and hikaxpro's ``Recoverbypass`` only when the panel
    says it does not know the first; a refusal raises, where ``recover_bypass_zone()`` returns
    False.

    The fake panel knows only hikaxpro's path, so both end the bypass with the same request.
    """
    fake = panel()
    fake.responders["/ISAPI/SecurityCP/control/bypassRecover/1"] = not_supported
    theirs, hik = await read_panel(fake, serve)
    try:
        assert hik.alarm_panel is not None
        await asyncio.to_thread(theirs.bypass_zone, 1)
        written = request(fake)
        await hik.alarm_panel.bypass(1)
        assert request(fake) == written
        assert await asyncio.to_thread(theirs.recover_bypass_zone, 1)
        written = request(fake)
        await hik.alarm_panel.end_bypass(1)
        assert request(fake) == written
    finally:
        await hik.close()


def not_supported(method: str, body: str) -> web.StreamResponse:
    """Refuse a request as a panel refuses a path it does not know, with a JSON ResponseStatus."""
    del method, body
    return web.json_response({"statusCode": 4, "subStatusCode": "notSupport"}, status=404)


@row(PROJECT, "Panel, sirens, keypads, repeaters, outputs, batteries")
async def test_panel_sirens_keypads_and_more(serve: Serve) -> None:
    """Both read the same peripherals.

    Before: ``panel.peripherals_status()``, ``panel.siren_status()``, ``panel.keypad_status()``… (the
    JSON). After: ``await hik.alarm_panel.peripherals()`` (``peripheral.kind``), or the whole panel
    at once in ``await hik.alarm_panel.status()``.
    """
    fake = panel()
    theirs, hik = await read_panel(fake, serve)
    try:
        assert hik.alarm_panel is not None
        document = (await asyncio.to_thread(theirs.peripherals_status))["ExDevStatus"]
        listed = sorted(
            int(entry["id"])
            for items in document.values()
            for item in items
            for entry in item.values()
            if "id" in entry
        )
        ours = await hik.alarm_panel.peripherals()
        assert sorted(peripheral.id for peripheral in ours) == listed
    finally:
        await hik.close()
