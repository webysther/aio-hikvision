# Copyright (c) 2026 yannik2480, MIT License
"""Authentication negotiation, lockout protection and error mapping of IsapiLink."""

import asyncio

import aiohttp
import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

from aiohikvision.isapi.wire import faults
from aiohikvision.isapi.wire import link as link_module
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from tests.fakes.isapi import FakeIsapiDevice


async def _serve(device: FakeIsapiDevice):
    server = TestServer(device.app())
    await server.start_server()
    return server


@pytest.fixture
async def rig():
    started = []

    async def make(device: FakeIsapiDevice, *, username=None, password=None, trusted=False):
        server = await _serve(device)
        session = aiohttp.ClientSession()
        started.append((server, session))
        link = IsapiLink(
            session,
            Endpoint(server.host, server.port, "http"),
            username if username is not None else device.username,
            password if password is not None else device.password,
            trusted=trusted,
        )
        return link

    yield make
    for server, session in started:
        await session.close()
        await server.close()


async def test_first_request_is_unauthenticated_and_digest_follows(rig) -> None:
    device = FakeIsapiDevice()
    link = await rig(device)
    info = await link.read_xml("/ISAPI/System/deviceInfo")
    assert info.text("deviceType") == "NVR"
    assert link.auth_scheme == "digest"
    assert device.failed_logins == 0
    assert device.requests[0] == ("GET", "/ISAPI/System/deviceInfo")


async def test_wrong_password_stops_after_one_attempt(rig) -> None:
    device = FakeIsapiDevice()
    link = await rig(device, password="wrong")
    with pytest.raises(faults.BadCredentials):
        await link.read_xml("/ISAPI/System/deviceInfo")
    assert device.failed_logins == 1
    # Further calls never reach the device.
    before = len(device.requests)
    for _ in range(3):
        with pytest.raises(faults.BadCredentials):
            await link.read_xml("/ISAPI/Event/triggers")
    assert len(device.requests) == before
    assert device.failed_logins == 1

    link.replace_credentials(device.username, device.password)
    assert (await link.read_xml("/ISAPI/System/deviceInfo")) is not None


async def test_expired_nonce_is_renewed_once_without_counting_as_failure(rig) -> None:
    device = FakeIsapiDevice()
    link = await rig(device)
    await link.read_xml("/ISAPI/System/deviceInfo")
    device.expire_nonces()
    assert (await link.read_xml("/ISAPI/Event/triggers")) is not None
    assert device.failed_logins == 0


async def test_parallel_requests_survive_an_expired_nonce(rig) -> None:
    device = FakeIsapiDevice()
    link = await rig(device)
    await link.read_xml("/ISAPI/System/deviceInfo")
    for _ in range(3):
        device.expire_nonces()
        results = await asyncio.gather(
            link.read_xml("/ISAPI/Event/triggers"),
            link.read_xml("/ISAPI/System/deviceInfo"),
        )
        assert all(result is not None for result in results)
    assert link.blocked is None
    assert device.failed_logins == 0


async def test_nonce_counts_reach_the_device_in_order(rig) -> None:
    device = FakeIsapiDevice(strict_count=True)
    link = await rig(device)
    paths = ["/ISAPI/System/deviceInfo", "/ISAPI/Event/triggers"] * 6
    results = await asyncio.gather(*(link.read_xml(path) for path in paths))
    assert all(result is not None for result in results)
    assert device.failed_logins == 0


@pytest.fixture
def no_pause(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(link_module, "HICCUP_PAUSE", 0.0)


async def test_one_refusal_of_working_credentials_does_not_block(rig, no_pause) -> None:
    device = FakeIsapiDevice()
    link = await rig(device)
    await link.read_xml("/ISAPI/System/deviceInfo")
    device.refuse_next = 2  # the request and its retry with a fresh nonce
    with pytest.raises(faults.AuthHiccup):
        await link.read_xml("/ISAPI/Event/triggers")
    assert link.blocked is None
    assert (await link.read_xml("/ISAPI/Event/triggers")) is not None
    assert device.failed_logins == 2


async def test_link_pauses_after_a_refusal(rig) -> None:
    device = FakeIsapiDevice()
    link = await rig(device)
    await link.read_xml("/ISAPI/System/deviceInfo")
    device.refuse_next = 2
    with pytest.raises(faults.AuthHiccup):
        await link.read_xml("/ISAPI/Event/triggers")
    before = len(device.requests)
    with pytest.raises(faults.AuthHiccup):
        await link.read_xml("/ISAPI/Event/triggers")
    assert len(device.requests) == before
    assert link.blocked is None


async def test_stored_credentials_survive_a_replaced_nonce_on_first_use(rig) -> None:
    # Another client of the same account made the device issue a new nonce.
    device = FakeIsapiDevice(refuse_next=1)
    link = await rig(device, trusted=True)
    assert (await link.read_xml("/ISAPI/System/deviceInfo")) is not None
    assert link.blocked is None
    assert device.failed_logins == 1


async def test_new_credentials_get_no_second_attempt(rig) -> None:
    device = FakeIsapiDevice(refuse_next=1)
    link = await rig(device)
    with pytest.raises(faults.BadCredentials):
        await link.read_xml("/ISAPI/System/deviceInfo")
    assert device.failed_logins == 1


async def test_a_refusal_without_a_challenge_is_asked_for_one(rig) -> None:
    device = FakeIsapiDevice()
    link = await rig(device)
    await link.read_xml("/ISAPI/System/deviceInfo")
    device.refuse_unchallenged = 1
    before = len(device.requests)
    assert await link.read_xml("/ISAPI/Event/triggers") is not None
    # The request, the probe without a login that brings a nonce, and the request again
    assert [path for _, path in device.requests[before:]] == [
        "/ISAPI/Event/triggers",
        "/ISAPI/System/deviceInfo",
        "/ISAPI/Event/triggers",
    ]
    assert (device.challenges_sent, device.failed_logins) == (2, 0)
    assert link.blocked is None


async def test_stored_credentials_outlive_a_refusal_without_a_challenge(rig) -> None:
    device = FakeIsapiDevice(refuse_unchallenged=1)
    link = await rig(device, trusted=True)
    assert await link.read_xml("/ISAPI/System/deviceInfo") is not None
    assert device.challenges_sent == 2


async def test_a_stream_refused_without_a_challenge_is_opened_again(rig) -> None:
    device = FakeIsapiDevice(refuse_unchallenged=1)
    link = await rig(device, trusted=True)
    async with link.open_stream("/ISAPI/Event/notification/alertStream") as response:
        assert response.status == 200
    assert device.challenges_sent == 2


async def test_new_credentials_refused_without_a_challenge_are_not_sent_again(rig) -> None:
    device = FakeIsapiDevice(refuse_unchallenged=1)
    link = await rig(device)
    with pytest.raises(faults.BadCredentials):
        await link.read_xml("/ISAPI/System/deviceInfo")
    # The probe and the signed request, and nothing after it
    assert len(device.requests) == 2
    assert device.challenges_sent == 1


async def test_refusals_without_a_challenge_do_not_go_on_for_ever(rig, no_pause) -> None:
    device = FakeIsapiDevice()
    link = await rig(device)
    await link.read_xml("/ISAPI/System/deviceInfo")
    device.refuse_unchallenged = 3
    with pytest.raises(faults.AuthHiccup):
        await link.read_xml("/ISAPI/Event/triggers")
    assert device.refuse_unchallenged == 1
    # The credentials are in doubt since: one more refusal is enough
    with pytest.raises(faults.BadCredentials):
        await link.read_xml("/ISAPI/Event/triggers")
    assert device.refuse_unchallenged == 0
    assert isinstance(link.blocked, faults.BadCredentials)


async def test_changed_password_blocks_on_the_second_refusal(rig, no_pause) -> None:
    device = FakeIsapiDevice()
    link = await rig(device)
    await link.read_xml("/ISAPI/System/deviceInfo")
    device.password = "changed-on-device"
    with pytest.raises(faults.AuthHiccup):
        await link.read_xml("/ISAPI/Event/triggers")
    with pytest.raises(faults.BadCredentials):
        await link.read_xml("/ISAPI/Event/triggers")
    assert isinstance(link.blocked, faults.BadCredentials)
    before = len(device.requests)
    with pytest.raises(faults.BadCredentials):
        await link.read_xml("/ISAPI/Event/triggers")
    assert len(device.requests) == before
    # Well below the device's failed-login lock.
    assert device.failed_logins == 3


async def test_changed_stored_password_costs_at_most_three_logins(rig, no_pause) -> None:
    device = FakeIsapiDevice(password="changed-on-device")
    link = await rig(device, password="stored-before", trusted=True)
    with pytest.raises(faults.AuthHiccup):
        await link.read_xml("/ISAPI/System/deviceInfo")
    with pytest.raises(faults.BadCredentials):
        await link.read_xml("/ISAPI/System/deviceInfo")
    assert device.failed_logins == 3
    assert device.failed_logins < device.lock_after


async def test_no_retry_when_the_account_is_about_to_lock(rig, no_pause) -> None:
    # The device locks after three failed logins, and says how many remain
    device = FakeIsapiDevice(lock_after=3, report_retries=True)
    link = await rig(device)
    await link.read_xml("/ISAPI/System/deviceInfo")
    device.password = "changed-on-device"
    with pytest.raises(faults.BadCredentials) as caught:
        await link.read_xml("/ISAPI/Event/triggers")
    # Stopped at once: the last logins are left to the person who types the password
    assert caught.value.retries_left == 2
    assert device.failed_logins == 1
    assert isinstance(link.blocked, faults.BadCredentials)


async def test_retries_while_the_account_is_far_from_its_lock(rig, no_pause) -> None:
    device = FakeIsapiDevice(lock_after=10, report_retries=True)
    link = await rig(device)
    await link.read_xml("/ISAPI/System/deviceInfo")
    device.password = "changed-on-device"
    with pytest.raises(faults.AuthHiccup):
        await link.read_xml("/ISAPI/Event/triggers")


async def test_lock_is_reported_and_blocks(rig) -> None:
    device = FakeIsapiDevice(lock_after=0)
    link = await rig(device)
    with pytest.raises(faults.LockedOut) as caught:
        await link.read_xml("/ISAPI/System/deviceInfo")
    assert caught.value.retry_after == 1800
    assert isinstance(link.blocked, faults.LockedOut)


async def test_optional_unsupported_is_remembered(rig) -> None:
    device = FakeIsapiDevice()
    link = await rig(device)
    assert await link.read_xml("/ISAPI/System/Holidays", optional=True) is None
    count = len(device.requests)
    assert await link.read_xml("/ISAPI/System/Holidays", optional=True) is None
    assert len(device.requests) == count
    with pytest.raises(faults.Unsupported):
        await link.read_xml("/ISAPI/ContentMgmt/storage/hdd")
    # 503 on the host capability endpoint is "unsupported", not an outage.
    assert await link.read_xml("/ISAPI/Event/notification/httpHosts/capabilities", optional=True) is None


async def test_optional_unsupported_with_query_is_remembered(rig) -> None:
    device = FakeIsapiDevice()
    link = await rig(device)
    path = "/ISAPI/System/Holidays?format=json"
    assert await link.read_json(path, optional=True) is None
    count = len(device.requests)
    assert await link.read_json(path, optional=True) is None
    assert len(device.requests) == count


def _asked(device: FakeIsapiDevice, path: str) -> int:
    return device.requests.count(("GET", path))


async def test_an_unsupported_query_says_nothing_of_its_resource(rig) -> None:
    path = "/ISAPI/Example/mode"
    device = FakeIsapiDevice(
        documents={path: "<Mode/>", f"{path}?format=json&security=1": '{"Mode": {}}'},
        overrides={f"{path}?format=json": (404, "")},
    )
    link = await rig(device)
    for _ in range(2):
        assert await link.read_json(f"{path}?format=json", optional=True) is None
    assert _asked(device, f"{path}?format=json") == 1
    assert link.unsupported == {f"{path}?format=json"}
    assert await link.read_xml(path, optional=True) is not None
    assert await link.read_json(f"{path}?format=json&security=1", optional=True) == {"Mode": {}}


async def test_a_query_is_remembered_though_its_resource_was_served(rig) -> None:
    path = "/ISAPI/Example/mode"
    device = FakeIsapiDevice(documents={path: "<Mode/>"}, overrides={f"{path}?format=json": (404, "")})
    link = await rig(device)
    await link.read_xml(path)
    with pytest.raises(faults.Unsupported):
        await link.read_json(f"{path}?format=json")
    assert link.unsupported == {f"{path}?format=json"}
    assert await link.read_xml(path, optional=True) is not None


INVALID_OPERATION = '{"statusCode": 4, "subStatusCode": "invalidOperation"}'
"""What a door station answered a command of a call it was not in (Hikvision-Addons #141, a DS-KV6113)."""


@pytest.mark.parametrize("status", [200, 403])
async def test_an_invalid_operation_written_says_nothing_of_the_path(rig, status: int) -> None:
    """A write refused as invalid now is not a path the device lacks: its reads are still asked for."""
    path = "/ISAPI/Example/mode"
    device = FakeIsapiDevice(documents={path: "<Mode/>"})

    def refuse_writes(method: str, _body: str) -> web.Response:
        if method == "GET":
            return web.Response(text="<Mode/>", content_type="application/xml")
        return web.Response(status=status, text=INVALID_OPERATION, content_type="application/json")

    device.responders[path] = refuse_writes
    link = await rig(device)
    with pytest.raises(faults.Unsupported, match="invalidOperation"):
        await link.call("PUT", path, body="<Mode/>")
    assert link.unsupported == set()
    assert await link.read_xml(path, optional=True) is not None
    # A path the device does not have is still remembered, written or read
    device.responders[f"{path}/other"] = lambda _method, _body: web.Response(
        status=403,
        text="<ResponseStatus><statusCode>4</statusCode><subStatusCode>notSupport</subStatusCode></ResponseStatus>",
        content_type="application/xml",
    )
    with pytest.raises(faults.Unsupported, match="notSupport"):
        await link.call("PUT", f"{path}/other", body="<Mode/>")
    assert link.unsupported == {f"{path}/other"}


async def test_a_path_served_before_is_asked_for_again_after_a_refusal(rig) -> None:
    path = "/ISAPI/Example/mode"
    device = FakeIsapiDevice(documents={path: "<Mode/>"})
    link = await rig(device)
    await link.read_xml(path, optional=True)
    device.overrides[path] = (404, "")
    with pytest.raises(faults.Unsupported):
        await link.read_xml(path, optional=True)
    assert link.unsupported == set()
    del device.overrides[path]
    assert await link.read_xml(path, optional=True) is not None
    assert _asked(device, path) == 3


@pytest.fixture
async def recorder():
    """An open device that answers who it is, and anything else by the bytes it is given."""
    opened = []

    async def make(answer: bytes) -> IsapiLink:
        async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
            request = await reader.readuntil(b"\r\n\r\n")
            info = b"<?xml version='1.0'?><DeviceInfo/>"
            known = b"HTTP/1.1 200 OK\r\nContent-Type: application/xml\r\nContent-Length: %d\r\n\r\n%s"
            writer.write(known % (len(info), info) if b"/deviceInfo " in request else answer)
            await writer.drain()
            writer.close()

        server = await asyncio.start_server(handle, "127.0.0.1", 0)
        session = aiohttp.ClientSession()
        opened.append((server, session))
        return IsapiLink(session, Endpoint("127.0.0.1", server.sockets[0].getsockname()[1]), "u", "p")

    yield make
    for server, session in opened:
        await session.close()
        server.close()
        await server.wait_closed()


async def _open(link: IsapiLink, path: str) -> None:
    async with link.open_stream(path):
        pass


@pytest.mark.parametrize("ask", [IsapiLink.read_bytes, _open])
async def test_a_request_an_old_recorder_does_not_know_is_refused(recorder, ask) -> None:
    link = await recorder(b"HTTP/1.1 -1 Custom error\r\nContent-Length: 0\r\n\r\n")
    with pytest.raises(faults.DeviceRejected, match="bad status line") as caught:
        await ask(link, "/ISAPI/Example/new")
    parser_error = caught.value.__cause__
    assert isinstance(parser_error, aiohttp.ClientResponseError)
    assert caught.value.status == parser_error.status


@pytest.mark.parametrize("ask", [IsapiLink.read_bytes, _open])
async def test_an_answer_broken_past_its_status_line_is_no_refusal(recorder, ask) -> None:
    link = await recorder(b"HTTP/1.1 200 OK\r\nContent-Length: some\r\n\r\n")
    with pytest.raises(faults.Unreachable, match=r"^ClientResponseError: .*Content-Length") as caught:
        await ask(link, "/ISAPI/Example/new")
    assert isinstance(caught.value.__cause__, aiohttp.ClientResponseError)


async def test_unreachable() -> None:
    async with aiohttp.ClientSession() as session:
        link = IsapiLink(session, Endpoint("127.0.0.1", 1, "http"), "u", "p", connect_timeout=1)
        with pytest.raises(faults.Unreachable):
            await link.read_xml("/ISAPI/System/deviceInfo")


async def test_not_isapi(rig) -> None:
    device = FakeIsapiDevice(require_auth=False)
    device._index["/ISAPI/System/deviceInfo"] = (404, "<html>nope</html>")
    link = await rig(device)
    with pytest.raises(faults.NotIsapi):
        await link.read_xml("/ISAPI/System/deviceInfo")


async def test_write_round_trip(rig) -> None:
    device = FakeIsapiDevice(profile="camera_g3")
    link = await rig(device)
    reply = await link.write_xml(
        "/ISAPI/Smart/LineDetection/1", "<LineDetection><enabled>true</enabled></LineDetection>"
    )
    assert reply.status == 200
    assert device.writes[0][1] == "/ISAPI/Smart/LineDetection/1"


async def test_rejection_warning_says_what_was_offered_but_no_secrets(rig, caplog) -> None:
    device = FakeIsapiDevice()
    link = await rig(device, password="wrong")
    with pytest.raises(faults.BadCredentials):
        await link.read_xml("/ISAPI/System/deviceInfo")
    message = next(r.getMessage() for r in caplog.records if "rejected the credentials" in r.message)
    assert "it offers digest" in message
    assert "qop=auth" in message
    assert "nonce" not in message
    assert "wrong" not in message


async def test_a_write_passes_while_another_waits_for_someone(rig, monkeypatch) -> None:
    """A finger awaited on a reader does not keep the door shut: the other requests go through."""
    monkeypatch.setattr(link_module, "HANDED_OVER_WITHIN", 0.05)
    device = FakeIsapiDevice()
    asked, finger = asyncio.Event(), asyncio.Event()
    done = "<ResponseStatus><statusCode>1</statusCode></ResponseStatus>"

    async def waits(method: str, body: str) -> web.Response:
        asked.set()
        await finger.wait()
        return web.Response(text=done, content_type="application/xml")

    device.responders["/ISAPI/Example/capture"] = waits
    device.responders["/ISAPI/Example/open"] = lambda method, body: web.Response(
        text=done, content_type="application/xml"
    )
    link = await rig(device)
    await link.read_xml("/ISAPI/System/deviceInfo")
    capture = asyncio.create_task(
        link.call("POST", "/ISAPI/Example/capture", body="<a/>", waits_for_someone=True)
    )
    await asked.wait()
    async with asyncio.timeout(30):
        assert (await link.call("PUT", "/ISAPI/Example/open", body="<a/>")).status == 200
    assert not capture.done()
    finger.set()
    assert (await capture).status == 200
    # Given up before the device has it, and after: the request ends with its caller
    for wait in (0, 0.2):
        finger.clear()
        asked.clear()
        capture = asyncio.create_task(
            link.call("POST", "/ISAPI/Example/capture", body="<a/>", waits_for_someone=True)
        )
        await asked.wait()
        await asyncio.sleep(wait)
        capture.cancel()
        with pytest.raises(asyncio.CancelledError):
            await capture
        assert (await link.call("PUT", "/ISAPI/Example/open", body="<a/>")).status == 200
