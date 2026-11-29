"""The guard of the device tests: a request that could change a device never leaves."""

from __future__ import annotations

import pytest
from aiohttp.test_utils import TestServer

import aiohikvision
from tests.fakes import FakeIsapiDevice


async def test_only_reads_leave() -> None:
    """A GET and a search of recordings go; a PUT, a DELETE and a two-way audio upload do not."""
    fake = FakeIsapiDevice("door_station")
    server = TestServer(fake.app())
    await server.start_server()
    try:
        async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
            link = hik.device.link
            await link.read_xml("/ISAPI/System/deviceInfo")
            with pytest.raises(AssertionError, match="only read: PUT"):
                await link.write_xml("/ISAPI/System/reboot", "<x/>")
            with pytest.raises(AssertionError, match="only read: DELETE"):
                await link.call("DELETE", "/ISAPI/Event/triggers/1")
            with pytest.raises(AssertionError, match="only read: PUT"):
                async with link.open_stream("/ISAPI/System/x", method="PUT"):
                    pass
            async with link.open_stream("/ISAPI/System/deviceInfo"):
                pass
            with pytest.raises(AssertionError, match="upload"):
                await link.open_upload("/ISAPI/System/TwoWayAudio/channels/1/audioData")
        assert all(method == "GET" for method, _ in fake.requests)
        assert not fake.writes
    finally:
        await server.close()
