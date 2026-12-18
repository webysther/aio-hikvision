"""The capability report: what a device is and answers, anonymized, and what is missing."""

from __future__ import annotations

import json
import re
from typing import TYPE_CHECKING

import aiohttp
import pytest

from aiohikvision import AudioCodec, Device, Domain, __version__
from aiohikvision.isapi.wire.faults import BadCredentials
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.report import NEVER_READ, REPORT_PATHS, Coverage, Outcome, readable
from tests.fakes import FakeIsapiDevice
from tests.fakes.profiles import profile_document, report_profiles

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable, Iterator

    from aiohttp.test_utils import TestServer

type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]
ADDRESS = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
MARKUP_NAME = re.compile(r"</?[\w.:-]+|[\w.:-]+(?=\s*=\s*[\"'])|\"[\w.:-]+\"(?=\s*:)")
"""The names of XML tags and attributes and of JSON keys, where a secret may be part of a name."""
DOCUMENTATION = ("192.0.2.", "198.51.100.", "203.0.113.", "127.", "0.0.0.0", "255.")  # noqa: S104  # kept


@pytest.fixture
async def session() -> AsyncIterator[aiohttp.ClientSession]:
    """Yield a session for the links of a test."""
    async with aiohttp.ClientSession() as client:
        yield client


def strings(data: object) -> Iterator[str]:
    """Yield every string of JSON data, its keys among them."""
    if isinstance(data, str):
        yield data
    elif isinstance(data, dict):
        for key, value in data.items():
            yield key
            yield from strings(value)
    elif isinstance(data, list):
        for item in data:
            yield from strings(item)


async def connect(serve: Serve, session: aiohttp.ClientSession, fake: FakeIsapiDevice) -> Device:
    """Return the device of a fake."""
    server = await serve(fake)
    return await Device.from_link(
        IsapiLink(session, Endpoint("127.0.0.1", server.port), fake.username, fake.password)
    )


@pytest.mark.parametrize("profile", ["door_station", "camera_g3", "camera_noio", "nvr", *report_profiles()])
async def test_a_report_shares_nothing_of_a_home(
    serve: Serve, session: aiohttp.ClientSession, profile: str
) -> None:
    """No account, serial, MAC, real address or name of a home leaves in a report; GET only.

    A secret may stay only inside a markup name, as it is masked: the fake's account, ``operator``, is
    part of an element's name in an alarm panel's documents (``operatorKeypadPassword``).
    """
    fake = FakeIsapiDevice(profile)
    device = await connect(serve, session, fake)
    report = await device.report(secrets=["Door Station"])
    text = report.to_json()
    assert json.loads(text) == json.loads(json.dumps(report.as_dict()))
    outside_names = [MARKUP_NAME.sub("", string) for string in strings(json.loads(text))]
    for secret in (fake.password, fake.username, device.identity.serial, "Door Station"):
        assert not any(secret in string for string in outside_names), secret
    assert not re.search(r"\b[0-9a-f]{2}(:[0-9a-f]{2}){5}\b", text, re.IGNORECASE)
    for address in ADDRESS.findall(text):
        assert address.startswith(DOCUMENTATION), address
    assert {method for method, _ in fake.requests} == {"GET"}
    assert all(readable(path) for _, path in fake.requests)
    assert report.library == __version__


async def test_what_a_door_station_report_says(serve: Serve, session: aiohttp.ClientSession) -> None:
    """The report of a DS-KD8003: its domains, how each is covered, its behaviours, its documents."""
    device = await connect(serve, session, FakeIsapiDevice("door_station"))
    report = await device.report()
    assert report.device["model"] == "DS-KD8003-IME1(B)"
    assert report.domains[Domain.VIDEO_INTERCOM] == "present"
    assert report.coverage == {
        Domain.STREAMING: Coverage.SERVICE,
        Domain.EVENTS: Coverage.DOOR_STATION,
        Domain.IO: Coverage.DOOR_STATION,
        Domain.VIDEO_INTERCOM: Coverage.DOOR_STATION,
        Domain.ACCESS_CONTROL: Coverage.DOOR_STATION,
        Domain.TWO_WAY_AUDIO: Coverage.DOOR_STATION,
    }
    assert report.behaviours["talk_packet"] == {"value": "40ms", "decided_by": "rule", "rule": "DS-KD8003*"}
    assert report.unknown == ()
    paths = {entry.path: entry for entry in report.entries}
    assert paths["/ISAPI/Streaming/channels/102/capabilities"].outcome is Outcome.ANSWERED
    assert "/ISAPI/Smart/capabilities" not in paths  # the device has no smart detections
    assert paths["/ISAPI/System/IO/status"].outcome is Outcome.UNSUPPORTED
    body = paths["/ISAPI/Streaming/status"].body or ""
    assert "<totalStreamingSessions>5</totalStreamingSessions>" in body


@pytest.mark.parametrize(
    ("device_type", "sub_type"),
    [
        # A DS-KH6320-WTE1 says DVR on V2.2.24 (Hikvision-Addons #194), VIS and indoor on V2.2.100 (#260)
        ("DVR", ""),
        ("VIS", "<subDeviceType>indoor</subDeviceType>"),
    ],
    ids=["dvr", "vis"],
)
async def test_the_report_of_an_indoor_station_that_says_another_type(
    serve: Serve, session: aiohttp.ClientSession, device_type: str, sub_type: str
) -> None:
    """Its intercom is covered by the indoor station's pattern, whatever its deviceType says."""
    info = (
        profile_document("door_station", "/ISAPI/System/deviceInfo")
        .replace("DS-KD8003-IME1(B)", "DS-KH6320-WTE1")
        .replace("<deviceType>VIS</deviceType>", f"<deviceType>{device_type}</deviceType>")
        .replace("<subDeviceType>doorStation</subDeviceType>", sub_type)
    )
    fake = FakeIsapiDevice("door_station", overrides={"/ISAPI/System/deviceInfo": (200, info)})
    report = await (await connect(serve, session, fake)).report()
    assert report.coverage == {
        Domain.STREAMING: Coverage.SERVICE,
        Domain.EVENTS: Coverage.SERVICE,
        Domain.IO: Coverage.INDOOR_STATION,
        Domain.VIDEO_INTERCOM: Coverage.INDOOR_STATION,
        Domain.ACCESS_CONTROL: Coverage.SERVICE,
        Domain.TWO_WAY_AUDIO: Coverage.SERVICE,
    }


async def test_what_is_missing_and_what_failed(serve: Serve, session: aiohttp.ClientSession) -> None:
    """Codecs not recognised, refusals and failures are all said; a model no rule knows is no failure."""
    listing = (
        '<StreamingChannelList xmlns="http://www.isapi.org/ver20/XMLSchema"><StreamingChannel><id>101</id>'
        "<Video><videoCodecType>SVAC</videoCodecType></Video>"
        "<Audio><enabled>true</enabled><audioCompressionType>G.729</audioCompressionType></Audio>"
        "</StreamingChannel></StreamingChannelList>"
    )
    fake = FakeIsapiDevice(
        "camera_g3",
        overrides={
            "/ISAPI/Streaming/channels": (200, listing),
            "/ISAPI/System/status": (
                500,
                "<ResponseStatus><subStatusCode>deviceError</subStatusCode></ResponseStatus>",
            ),
            "/ISAPI/Security/illegalLoginLock": (
                403,
                "<ResponseStatus><statusCode>4</statusCode><subStatusCode>lowPrivilege</subStatusCode></ResponseStatus>",
            ),
        },
    )
    report = await (await connect(serve, session, fake)).report()
    assert report.unknown == (
        "stream 101: video codec not recognised",
        "stream 101: sound codec not recognised",
    )
    assert {behaviour["decided_by"] for behaviour in report.behaviours.values()} == {"default"}
    assert [entry.path for entry in report.failed] == ["/ISAPI/System/status"]
    assert report.failed[0].error is not None
    assert report.as_dict()["failed"] == ["/ISAPI/System/status"]
    outcomes = {entry.path: entry.outcome for entry in report.entries}
    assert outcomes["/ISAPI/Security/illegalLoginLock"] is Outcome.FORBIDDEN
    assert report.coverage[Domain.SMART] is Coverage.SERVICE


async def test_a_sound_the_recorder_does_not_know(serve: Serve, session: aiohttp.ClientSession) -> None:
    """A sound codec the device says it does not know is no codec the library misses.

    hikvision_next #105 and #288: a DS-7608NI-K2 on V4.32.115 and a DS-7608NI-K1/8P on V4.75.206
    write ``UNKOWN``, so spelt, for the sound of the cameras they relay.
    """
    listing = (
        '<StreamingChannelList xmlns="http://www.isapi.org/ver20/XMLSchema"><StreamingChannel><id>101</id>'
        "<Audio><enabled>true</enabled><audioCompressionType>UNKOWN</audioCompressionType></Audio>"
        "</StreamingChannel></StreamingChannelList>"
    )
    fake = FakeIsapiDevice("nvr", overrides={"/ISAPI/Streaming/channels": (200, listing)})
    device = await connect(serve, session, fake)
    assert device.streaming is not None
    (stream,) = await device.streaming.streams()
    assert stream.audio is AudioCodec.UNKNOWN
    assert (await device.report()).unknown == ()


@pytest.mark.parametrize(
    ("profile", "served"),
    [
        (
            "camera_g3",
            {
                Domain.EVENTS: Coverage.SERVICE,
                Domain.IO: Coverage.SERVICE,
                Domain.TWO_WAY_AUDIO: Coverage.SERVICE,
            },
        ),
        ("camera_noio", {Domain.EVENTS: Coverage.SERVICE}),
        (
            "nvr",
            {
                Domain.EVENTS: Coverage.SERVICE,
                Domain.IO: Coverage.SERVICE,
                Domain.TWO_WAY_AUDIO: Coverage.SERVICE,
            },
        ),
    ],
)
async def test_what_serves_each_domain_of_a_camera(
    serve: Serve, session: aiohttp.ClientSession, profile: str, served: dict[Domain, Coverage]
) -> None:
    """Out of a door station, events, IO and the speaker's volumes (settings) are services of Device."""
    device = await connect(serve, session, FakeIsapiDevice(profile))
    report = await device.report()
    assert {domain: report.coverage[domain] for domain in served} == served
    assert Domain.TWO_WAY_AUDIO in served or Domain.TWO_WAY_AUDIO not in report.coverage
    assert Coverage.DOOR_STATION not in report.coverage.values()


async def test_the_report_reads_what_the_picture_and_the_events_are_read_from(
    serve: Serve, session: aiohttp.ClientSession
) -> None:
    """The channel's picture and its supplement light, and the triggers' capabilities the events fall back on."""
    fake = FakeIsapiDevice(
        "camera_g3",
        overrides={
            "/ISAPI/Event/triggers": (
                500,
                "<ResponseStatus><statusString>Device Error</statusString>"
                "<subStatusCode>deviceError</subStatusCode></ResponseStatus>",
            )
        },
    )
    report = await (await connect(serve, session, fake)).report()
    outcomes = {entry.path: entry.outcome for entry in report.entries}
    for path in (
        "/ISAPI/Image/channels/1",
        "/ISAPI/Image/channels/1/supplementLight",
        "/ISAPI/Event/triggersCap",
    ):
        assert ("GET", path) in fake.requests
        assert path in outcomes
    assert outcomes["/ISAPI/Image/channels/1/supplementLight"] is Outcome.ANSWERED
    assert outcomes["/ISAPI/Event/triggers"] is Outcome.FAILED
    assert "/ISAPI/Image/channels" in outcomes  # the list stays


async def test_a_refused_login_stops_the_report(serve: Serve, session: aiohttp.ClientSession) -> None:
    """The report stops at a refused login: the device's lockout is never approached."""
    fake = FakeIsapiDevice("door_station")
    device = await connect(serve, session, fake)
    device.link.replace_credentials(fake.username, "wrong")
    with pytest.raises(BadCredentials):
        await device.report()
    # Refused on a document too, not only on the list of streams
    device = await connect(serve, session, fake)
    device.streaming = None
    device.link.replace_credentials(fake.username, "wrong")
    with pytest.raises(BadCredentials):
        await device.report()


def test_the_report_reads_nothing_it_must_not() -> None:
    """No listed path acts or hands out secrets; the words of NEVER_READ are refused."""
    assert all(readable(path) for path, _ in REPORT_PATHS)
    for path in ("/ISAPI/System/reboot", "/ISAPI/Streaming/channels/101/picture", "/ISAPI/Security/users"):
        assert not readable(path)
    # The searches the access log takes are read, never its entries
    assert readable("/ISAPI/AccessControl/AcsEvent/capabilities?format=json")
    assert not readable("/ISAPI/AccessControl/AcsEvent?format=json")
    assert all(word == word.lower() for word in NEVER_READ)
