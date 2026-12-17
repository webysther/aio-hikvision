"""The profiles of the fake device: one JSON file each, with a uid of their own, identifying nobody.

A device report attached to an issue, or made from what other projects' issues recorded, is stored
outside the repository with that issue; what stays here is the profile made from it, once, in
tests/fakes/fixtures/reports: its ``uid`` is the sha256 of the report, the one link to the report and its
issue. A profile names no issue nor firmware: it is named by its model and the first 8 hex digits of its
uid, a name that never changes when a more complete report of its model and firmware comes later, and
that leads to its report by itself. Of the reports of a model and firmware, the most complete made a
profile, and so did each other that holds a path or a section the ones kept before it do not (two devices
of one model and firmware may answer differently); a report that adds nothing made none.
"""

from __future__ import annotations

import contextlib
import ipaddress
import json
import re
from collections import Counter
from typing import TYPE_CHECKING, Any, Final

import pytest
from defusedxml import ElementTree

from aiohikvision.__main__ import file_safe
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.parsers.identity import parse_identity
from tests.fakes.profiles import (
    FIXTURES,
    REPORT_PROFILES,
    Document,
    Profile,
    captured_profiles,
    file_of,
    load,
    read,
    report_profiles,
    uid_of,
)

if TYPE_CHECKING:
    from pathlib import Path

UID: Final = re.compile(r"[0-9a-f]{64}")
"""A profile's uid: a sha256, in hex."""
VERSION: Final = re.compile(r"\d+\.\d+\.\d+(?:(?:a|b|rc)\d+)?")
"""A version of the library, as a report names the one that made it."""
DEVICE_INFO: Final = "/ISAPI/System/deviceInfo"
ANSWERED: Final = 200
"""The status of a document a device answered: the only ones whose sections count."""
NAMED: Final = re.compile(r"(?P<model>.+)_(?P<uid>[0-9a-f]{8})")
"""A report's profile's name: its model as a file's name writes it, then the start of its uid."""

IPV4: Final = re.compile(r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w.])")
DOCUMENTATION: Final = tuple(
    ipaddress.ip_network(network) for network in ("192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24")
)
MAC: Final = re.compile(r"\b[0-9a-f]{2}(?:[:-]?[0-9a-f]{2}){5}\b", re.IGNORECASE)
"""A MAC address, its bytes parted by ``:`` or ``-``, or not at all."""
DOCUMENTATION_MAC: Final = "00005e0053"
"""The MAC addresses of documentation (RFC 7042), without their separators."""
IPV6: Final = re.compile(r"(?<![\w:.])[0-9a-f]{0,4}(?::[0-9a-f]{0,4}){2,7}(?![\w:])", re.IGNORECASE)
"""What could be an IPv6 address: groups of hex digits parted by at least two ``:``."""
DOCUMENTATION_V6: Final = ipaddress.ip_network("2001:db8::/32")
EMAIL: Final = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
SERIAL_LIKE: Final = (
    # The tail of a Hikvision serial: nine digits and more
    re.compile(r"(?<![\d.])\d{9,}(?![\d.])"),
    # A serial whole: the date it was made, four letters, the device's number
    re.compile(r"\d{8}[A-Z]{4}[A-Z\d]{6,}"),
)


def kept(address: str) -> bool:
    """Return whether an IPv4 address identifies nobody: loopback, 0.0.0.0, a mask, or of documentation.

    Four numbers that make no address (a version) are no address either.
    """
    try:
        parsed = ipaddress.ip_address(address)
    except ValueError:
        return True
    return (
        parsed.is_loopback
        or parsed.is_unspecified
        or address.startswith("255.")
        or any(parsed in network for network in DOCUMENTATION)
    )


def kept_v6(address: str) -> bool:
    """Return whether what looks like an IPv6 address identifies nobody: loopback, ``::``, of documentation.

    What makes no address (a time, ``12:30:45``, or a MAC address) is no address either.
    """
    try:
        parsed = ipaddress.IPv6Address(address)
    except ValueError:
        return True
    return parsed.is_loopback or parsed.is_unspecified or parsed in DOCUMENTATION_V6


def identifying(text: str) -> list[str]:
    """Return what in a text could identify a home: addresses, MAC addresses, e-mails, serials."""
    return [
        *(address for address in IPV4.findall(text) if not kept(address)),
        *(address for address in IPV6.findall(text) if not kept_v6(address)),
        *(
            mac
            for mac in MAC.findall(text)
            if not re.sub("[:-]", "", mac.lower()).startswith(DOCUMENTATION_MAC)
        ),
        *EMAIL.findall(text),
        *(found for pattern in SERIAL_LIKE for found in pattern.findall(text)),
    ]


def all_profiles() -> list[str]:
    """Return every profile, as ``FakeIsapiDevice`` takes them: those captured here, then the reports'."""
    return [*captured_profiles(), *report_profiles()]


def name_of(profile: str) -> str:
    """Return the name of a profile's file, without its folder."""
    return profile.rsplit("/", 1)[-1]


def test_there_are_profiles_of_reports() -> None:
    """The tests below check something: profiles captured here, and profiles made from reports."""
    assert captured_profiles()
    assert report_profiles()


def test_each_profile_is_one_file() -> None:
    """No folder of documents is left: a profile is one JSON file, the reports' in their folder."""
    assert [path.name for path in FIXTURES.iterdir() if path.is_dir()] == [REPORT_PROFILES.name]
    assert [path.name for path in REPORT_PROFILES.iterdir() if not path.name.endswith(".json")] == []


@pytest.mark.parametrize("profile", all_profiles(), ids=name_of)
def test_a_profile_is_written_as_the_fakes_write_it(profile: str) -> None:
    """Read and written again, a profile is the same, byte for byte: one format, whoever made it."""
    file = file_of(profile)
    assert read(file).dumps() == file.read_text(encoding="utf-8")


@pytest.mark.parametrize("profile", all_profiles(), ids=name_of)
def test_a_profile_says_who_its_device_is(profile: str) -> None:
    """Its model and firmware are those of its device information."""
    stored = load(profile)
    identity = parse_identity(parse(stored.documents[DEVICE_INFO].text))
    assert (stored.model, stored.firmware) == (identity.model, str(identity.firmware))


def test_each_profile_has_a_uid_of_its_own() -> None:
    """Each profile has a sha256 of its own: the link of a report's profile to the report and its issue."""
    uids = Counter(load(profile).uid for profile in all_profiles())
    assert [uid for uid in uids if not UID.fullmatch(uid)] == []
    assert [uid for uid, count in uids.items() if count > 1] == []


def test_the_uid_of_a_captured_profile_is_its_documents() -> None:
    """A profile captured here has the sha256 of its documents, as they were when it became a profile."""
    assert {profile: load(profile).uid for profile in captured_profiles()} == {
        profile: uid_of(load(profile).documents) for profile in captured_profiles()
    }


@pytest.mark.parametrize("profile", report_profiles(), ids=name_of)
def test_a_profile_of_a_report_is_named_by_its_model_and_uid(profile: str) -> None:
    """Its name is its model as the report command writes it in a file's name, and the start of its uid."""
    stored = load(profile)
    found = NAMED.fullmatch(name_of(profile))
    assert found is not None
    assert (found["model"], found["uid"]) == (
        file_safe(stored.model, "device"),
        stored.uid[: len(found["uid"])],
    )
    assert stored.library is not None
    assert VERSION.fullmatch(stored.library)


def completeness(profile: str) -> tuple[int, int, int]:
    """Return how complete a profile is, as the profile tool orders them: documents, sections, bytes."""
    documents = load(profile).documents
    return len(documents), len(sections(profile)), sum(len(doc.text) for doc in documents.values())


def by_device() -> dict[tuple[str, str], list[str]]:
    """Return the profiles of the reports of each model and firmware, from the most complete."""
    found: dict[tuple[str, str], list[str]] = {}
    for profile in report_profiles():
        stored = load(profile)
        found.setdefault((stored.model, stored.firmware), []).append(profile)
    return {device: sorted(profiles, key=completeness, reverse=True) for device, profiles in found.items()}


def json_sections(value: Any, above: str = "") -> set[str]:  # noqa: ANN401 - a JSON document's value, any
    """Return the keys of a JSON value, each by the keys above it (a list's items as one)."""
    found: set[str] = set()
    if isinstance(value, dict):
        for key, item in value.items():
            here = f"{above}/{key}"
            found |= {here, *json_sections(item, here)}
    elif isinstance(value, list):
        for item in value:
            found |= json_sections(item, above)
    return found


def xml_sections(text: str) -> set[str]:
    """Return the elements of an XML document, each by the names of its ancestors; none when it is no XML."""
    try:
        root = ElementTree.fromstring(text.encode())
    except ElementTree.ParseError:
        return set()
    found: set[str] = set()
    pending = [(root, "")]
    while pending:
        element, above = pending.pop()
        here = f"{above}/{element.tag.rpartition('}')[2]}"
        found.add(here)
        pending.extend((child, here) for child in element)
    return found


def sections(profile: str) -> set[str]:
    """Return what a profile holds: each path, and each element or key of each answered document."""
    found: set[str] = set()
    for path, document in load(profile).documents.items():
        found.add(path)
        if document.status != ANSWERED:
            continue
        if document.text.lstrip().startswith("{"):
            with contextlib.suppress(ValueError):
                found |= {f"{path} {section}" for section in json_sections(json.loads(document.text))}
        else:
            found |= {f"{path} {section}" for section in xml_sections(document.text)}
    return found


@pytest.mark.parametrize(
    "profiles",
    [profiles for profiles in by_device().values() if len(profiles) > 1],
    ids=lambda found: found[0],
)
def test_each_profile_of_a_model_and_firmware_adds_to_the_more_complete(profiles: list[str]) -> None:
    """Past the most complete of a model and firmware, each holds a path or a section none before it holds."""
    held = sections(profiles[0])
    for profile in profiles[1:]:
        assert sections(profile) - held, f"{profile} holds nothing the ones before it lack"
        held |= sections(profile)


@pytest.mark.parametrize("profile", report_profiles(), ids=name_of)
def test_nothing_in_a_profile_identifies_a_home(profile: str) -> None:
    """Nothing identifying in a document of a profile made from a report, nor in who its device is."""
    stored = load(profile)
    texts = (
        stored.model,
        stored.firmware,
        *stored.documents,
        *(doc.text for doc in stored.documents.values()),
    )
    assert [found for text in texts for found in identifying(text)] == []


def test_a_profile_written_elsewhere_is_read_each_time(tmp_path: Path) -> None:
    """A test's own profile, out of the fixtures, is read again when it changes; its lines kept as written."""
    file = tmp_path / "device.json"
    documents = {
        DEVICE_INFO: Document.of(200, "<DeviceInfo>\r\n</DeviceInfo>\r\n"),
        "/ISAPI/Empty": Document.of(403, ""),
    }
    Profile(uid_of(documents), "DS-0000", "V1.0.0", documents).write(file)
    assert load(file).documents == documents
    assert '"eol": "\\r\\n"' in file.read_text(encoding="utf-8")
    Profile("0" * 64, "DS-0000", "V1.0.0", {}).write(file)
    assert load(str(file)).documents == {}


@pytest.mark.parametrize(
    "text",
    [
        "<ipAddress>10.0.0.7</ipAddress>",
        "<macAddress>a4:14:37:00:11:22</macAddress>",
        "<macAddress>a41437aabbcc</macAddress>",
        "<ipv6Address>2a02:1234:5678::1</ipv6Address>",
        "<v6Address><address>fe80::a614:37ff:feaa:bbcc</address></v6Address>",
        "<email>someone@example.org</email>",
        "<serialNumber>123456789</serialNumber>",
        "<subSerialNumber>DS-2CD0000-I20250101AAWRD12345678</subSerialNumber>",
    ],
)
def test_what_would_identify_a_home_is_found(text: str) -> None:
    """The check finds each kind of value it looks for."""
    assert identifying(text)


def test_what_identifies_nobody_is_kept() -> None:
    """Loopback, 0.0.0.0, masks, the documentation ranges, their MAC addresses and versions pass."""
    kept = ("127.0.0.1", "0.0.0.0", "255.255.255.0", "192.0.2.2", "198.51.100.9", "203.0.113.1")  # noqa: S104
    v6 = ("::1", "::", "2001:db8::1", "12:30:45")
    text = " ".join((*kept, *v6, "00:00:5E:00:53:01", "00005e005302", "V5.11.1", "300.1.2.3"))
    assert identifying(text) == []
