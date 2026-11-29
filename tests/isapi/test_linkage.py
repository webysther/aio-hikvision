"""The vocabulary of event types, and adding the "notify the center" linkage to a trigger."""

import aiohttp
import pytest
from aiohttp.test_utils import TestServer

from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.parsers.vocabulary import Kind, canonical
from aiohikvision.services import linkage
from tests.fakes.isapi import FakeIsapiDevice


@pytest.fixture
async def link_to():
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


def test_vocabulary_aliases() -> None:
    assert canonical("VMD") is Kind.MOTION
    assert canonical("motionDetection") is Kind.MOTION
    assert canonical("fieldDetection") is Kind.INTRUSION
    assert canonical("linedetection") is Kind.LINE_CROSSING
    assert canonical("Shelteralarm") is Kind.TAMPER
    assert canonical("somethingNew") is Kind.OTHER


async def test_add_center_linkage(link_to) -> None:
    device = FakeIsapiDevice(profile="nvr")
    link = await link_to(device)
    assert await linkage.ensure_center(link, "fielddetection-1", dry_run=True) is True
    assert device.writes == []
    assert await linkage.ensure_center(link, "fielddetection-1", dry_run=False) is True
    written = device.writes[-1][2]
    assert written.count("<notificationMethod>center</notificationMethod>") == 1
    assert "<notificationMethod>record</notificationMethod>" in written
    # Already present: nothing to do.
    assert await linkage.ensure_center(link, "VMD-4", dry_run=False) is False
