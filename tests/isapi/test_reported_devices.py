"""What the library makes of each device a report came from, compared with its snapshot.

Each profile of ``tests/fakes/fixtures/reports`` was made once from a device report (attached to an issue
of the library, or made from what another project's issue recorded), stored outside the repository with
that issue: the profile's ``uid`` is the sha256 of the report, one profile per model and firmware. A change of the library that changes
what it makes of a real device shows here, device by device: ``pytest --snapshot-update`` writes the
snapshots again, and their diff is read before committing.
"""

from __future__ import annotations

import dataclasses
import json
from typing import TYPE_CHECKING, Any

import aiohttp
import pytest

from aiohikvision import Device
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.patterns.hikvision import Hikvision
from aiohikvision.services.intercom.indoor import RELAY_STATUS_PATH
from aiohikvision.services.settings import PICTURE_SOURCES, SOURCES, Settings
from tests.fakes import FakeIsapiDevice
from tests.fakes.profiles import report_profiles

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer
    from syrupy.assertion import SnapshotAssertion

type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]


@pytest.fixture
async def session() -> AsyncIterator[aiohttp.ClientSession]:
    """Yield a session for the links of a test."""
    async with aiohttp.ClientSession() as client:
        yield client


async def settings_of(hik: Hikvision) -> dict[str, dict[str, dict[str, Any]]]:
    """Return the settings each camera offers, by channel and key: kind, choices or range, element, value."""
    settings = Settings(hik.device.link)
    channels = tuple(str(camera.channel) for camera in hik.cameras)
    offered = await settings.offered(dict.fromkeys({**SOURCES, **PICTURE_SOURCES}, channels))
    values = await settings.values(offered)
    found: dict[str, dict[str, dict[str, Any]]] = {}
    for setting in offered:
        capability, value = setting.capability, values.get(setting.ref)
        found.setdefault(setting.channel, {})[setting.key] = {
            "kind": setting.spec.kind,
            **(
                {"options": list(capability.options)}
                if capability.options
                else {"range": [capability.minimum, capability.maximum, capability.step]}
            ),
            "field": value.field if value else None,
            "value": value.value if value else None,
        }
    return found


async def made_of(device: Device) -> dict[str, Any]:
    """Return what the library makes of a device now, as plain data."""
    hik = await Hikvision.from_device(device)
    report = (await device.report()).as_dict()
    made = {
        "identity": {
            field.name: getattr(device.identity, field.name) for field in dataclasses.fields(device.identity)
        },
        "kind": hik.kind,
        "supports": dataclasses.asdict(hik.supports),
        "behaviours": report["behaviours"],
        "cameras": {
            str(camera.channel): [stream.id.isapi for stream in camera.streams] for camera in hik.cameras
        },
        "events": [str(source) for source in hik.events.sources] if hik.events else None,
        "ports": [str(port) for port in hik.ports],
        "report": {
            "coverage": report["coverage"],
            "unknown": report["unknown"],
            "failed": report["failed"],
            "not_covered": [f"{write['method']} {write['path']}" for write in report["not_covered"]],
        },
        "settings": await settings_of(hik),
    }
    # The enums as their values and the firmware as it is written: what a consumer stores
    plain: dict[str, Any] = json.loads(json.dumps(made, default=str))
    return plain


@pytest.mark.parametrize("profile", report_profiles(), ids=lambda profile: profile.split("/")[-1])
async def test_what_the_library_makes_of_a_reported_device(
    serve: Serve, session: aiohttp.ClientSession, snapshot: SnapshotAssertion, profile: str
) -> None:
    """Its identity, kind, support, behaviours, cameras, events, ports, report and settings, as snapshotted."""
    fake = FakeIsapiDevice(profile)
    server = await serve(fake)
    device = await Device.from_link(
        IsapiLink(session, Endpoint("127.0.0.1", server.port), fake.username, fake.password)
    )
    assert await made_of(device) == snapshot
    # Only reads: GETs, and the searches an indoor station's relays are read with
    assert {request for request in fake.requests if request[0] != "GET"} <= {("POST", RELAY_STATUS_PATH)}
