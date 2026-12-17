"""What devices say they can do, read from their /ISAPI/System/capabilities."""

from __future__ import annotations

from pathlib import Path

import pytest

from aiohikvision import Capabilities, Domain, Support
from aiohikvision.isapi.wire.faults import NotIsapi
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.models.capabilities import DOMAIN_EVIDENCE, DOMAIN_IMPLIED_BY
from aiohikvision.parsers.capabilities import parse_capabilities
from aiohikvision.parsers.identity import parse_identity

FIXTURES = Path(__file__).parents[1] / "fakes" / "fixtures"


def capabilities_of(profile: str) -> Capabilities:
    """Return the capabilities of a device of the fixtures."""
    return parse_capabilities(parse((FIXTURES / profile / "ISAPI_System_capabilities.xml").read_text()))


@pytest.mark.parametrize(
    ("profile", "domains"),
    [
        (
            "door_station",
            {Domain.STREAMING, Domain.EVENTS, Domain.IO, Domain.VIDEO_INTERCOM, Domain.ACCESS_CONTROL}
            | {Domain.TWO_WAY_AUDIO},
        ),
        ("camera_g3", {Domain.STREAMING, Domain.EVENTS, Domain.IO, Domain.TWO_WAY_AUDIO, Domain.SMART}),
        ("camera_noio", {Domain.STREAMING, Domain.EVENTS, Domain.SMART}),
        (
            "nvr",
            {Domain.STREAMING, Domain.EVENTS, Domain.IO, Domain.TWO_WAY_AUDIO, Domain.SMART, Domain.PTZ}
            | {Domain.HOLIDAYS, Domain.THERMAL},
        ),
    ],
)
def test_the_domains_each_device_shows(profile: str, domains: set[Domain]) -> None:
    """A domain is present when the document shows it, absent otherwise."""
    capabilities = capabilities_of(profile)
    assert set(capabilities.domains) == domains
    for domain in set(Domain) - domains:
        assert capabilities.support(domain) is Support.ABSENT


def test_a_device_that_says_nothing() -> None:
    """Without a document, every domain is unknown: the services ask the device."""
    capabilities = parse_capabilities(None)
    assert not capabilities.tree
    assert {capabilities.support(domain) for domain in Domain} == {Support.UNKNOWN}
    assert capabilities.domains == ()
    assert capabilities.tree.flag("isSupportSnapshot") is Support.UNKNOWN
    assert Capabilities() == capabilities


def test_every_element_by_its_path() -> None:
    """Each element is found by its path or by its name, with what it offers."""
    tree = capabilities_of("door_station").tree
    assert tree.values["SysCap/IOCap/IOInputPortNums"] == "4"
    assert tree.find("IOOutputPortNums") == "SysCap/IOCap/IOOutputPortNums"
    assert tree.count("IOOutputPortNums") == 2
    assert tree.count("SysCap") is None  # a section holds no number
    assert tree.text("NetworkCap") == ""  # a section is there, empty
    assert tree.flag("isSupportHttps") is Support.PRESENT
    assert tree.flag("isSupportWireless") is Support.ABSENT
    assert tree.flag("isSupportTeleportation") is Support.ABSENT  # not in a document that came
    assert tree.text("isSupportTeleportation") is None
    assert tree.options["SecurityCap/RSAKeyLength"] == ("1024", "2048")


def test_an_element_named_twice_keeps_the_first() -> None:
    """Some devices write an element twice (the NVR's isSupportTokenAuthenticate): the first counts."""
    document = parse("<DeviceCap><a>1</a><a>2</a><b><c>x</c></b></DeviceCap>")
    tree = parse_capabilities(document).tree
    assert tree.values == {"a": "1", "b": "", "b/c": "x"}


def without_video(document: str) -> str:
    """Return a capabilities document without isSupportSnapshot nor VideoCap, as some door stations send."""
    variant = document.replace("<VideoCap>\n</VideoCap>\n", "").replace(
        "<isSupportSnapshot>true</isSupportSnapshot>\n", ""
    )
    assert "VideoCap" not in variant
    assert "isSupportSnapshot" not in variant
    return variant


def test_a_door_station_that_shows_no_video() -> None:
    """Its calls imply its streaming: unknown, asked, not absent; the other domains are as shown."""
    document = (FIXTURES / "door_station" / "ISAPI_System_capabilities.xml").read_text()
    capabilities = parse_capabilities(parse(without_video(document)))
    assert capabilities.support(Domain.STREAMING) is Support.UNKNOWN
    assert capabilities.implied(Domain.STREAMING)
    assert Domain.STREAMING not in capabilities.domains
    assert set(capabilities_of("door_station").domains) - set(capabilities.domains) == {Domain.STREAMING}
    # Shown, a domain is not implied
    assert not capabilities_of("door_station").implied(Domain.STREAMING)
    assert not capabilities.implied(Domain.VIDEO_INTERCOM)


def test_a_device_without_calls_nor_video() -> None:
    """Without the calls, a document that shows no video says the device has none."""
    capabilities = parse_capabilities(parse("<DeviceCap><EventCap/></DeviceCap>"))
    assert capabilities.support(Domain.STREAMING) is Support.ABSENT
    assert not capabilities.implied(Domain.STREAMING)
    # Without a document nothing is implied: everything is unknown
    assert not Capabilities().implied(Domain.STREAMING)


@pytest.mark.parametrize(
    "shown",
    [
        "<VideoIntercomCap><isSupportCallStatus>true</isSupportCallStatus></VideoIntercomCap>",
        "<isSupportAccessControlCap>true</isSupportAccessControlCap>",
    ],
)
def test_a_device_with_doors_that_shows_no_events(shown: str) -> None:
    """Its calls or its doors imply its events: unknown, asked, not absent."""
    capabilities = parse_capabilities(parse(f"<DeviceCap>{shown}</DeviceCap>"))
    assert capabilities.support(Domain.EVENTS) is Support.UNKNOWN
    assert capabilities.implied(Domain.EVENTS)
    assert Domain.EVENTS not in capabilities.domains
    # A device with neither has no events when it shows none
    camera = parse_capabilities(parse("<DeviceCap><VideoCap/></DeviceCap>"))
    assert camera.support(Domain.EVENTS) is Support.ABSENT


def test_an_implication_never_chains() -> None:
    """A domain that implies another is not itself implied: each is judged by its own evidence."""
    assert not set(DOMAIN_IMPLIED_BY) & {other for others in DOMAIN_IMPLIED_BY.values() for other in others}


def test_every_domain_has_evidence() -> None:
    """No domain is left without the elements that show it."""
    assert set(DOMAIN_EVIDENCE) == set(Domain)


def test_no_device_information() -> None:
    """No document, or one naming neither serial nor MAC, is no ISAPI device."""
    with pytest.raises(NotIsapi):
        parse_identity(None)
    with pytest.raises(NotIsapi, match="neither serial"):
        parse_identity(parse("<DeviceInfo><model>X</model></DeviceInfo>"))
    # A device that gives its MAC only is named after its model
    identity = parse_identity(parse("<DeviceInfo><macAddress>00:00:5e:00:53:01</macAddress></DeviceInfo>"))
    assert (identity.model, identity.name, identity.stable_id) == (
        "Hikvision device",
        "Hikvision device",
        "00005e005301",
    )


def test_the_counts_a_device_gives_of_itself() -> None:
    """Its alarm inputs and outputs, relays and locks, as deviceInfo counts them; None where it does not."""
    identity = parse_identity(
        parse(
            "<DeviceInfo><serialNumber>DS-0000ACS0020230802WRF00000001</serialNumber>"
            "<alarmInNum>8</alarmInNum><alarmOutNum>1</alarmOutNum><relayNum>2</relayNum>"
            "<electroLockNum>1</electroLockNum></DeviceInfo>"
        )
    )
    assert (identity.inputs, identity.outputs, identity.relays, identity.locks) == (8, 1, 2, 1)
    silent = parse_identity(
        parse("<DeviceInfo><serialNumber>X</serialNumber><alarmInNum>n/a</alarmInNum></DeviceInfo>")
    )
    assert (silent.inputs, silent.outputs, silent.relays, silent.locks) == (None, None, None, None)
