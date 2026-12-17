"""The profiles made from device reports: named, on their pages, naming their issues, identifying nobody.

A device report attached to an issue is stored outside the repository; what stays here is the profile
made from it, once, in tests/fakes/fixtures/reports, with ``_source.json``: the issues the report came in
and the version of the library that made it.
"""

from __future__ import annotations

import ipaddress
import json
import re
from typing import TYPE_CHECKING, Final

import pytest

from aiohikvision.__main__ import file_safe
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.parsers.identity import parse_identity
from tests.fakes.isapi import REPORT_PROFILES
from tests.test_device_pages import GROUPS, rows, sections, targets

if TYPE_CHECKING:
    from pathlib import Path

    from aiohikvision.models.identity import Identity

SOURCE: Final = "_source.json"
"""The file of a profile that names where its report came from."""
ISSUES: Final = "https://github.com/webysther/aio-hikvision/issues/"
ISSUE_URL: Final = re.compile(re.escape(ISSUES) + r"[1-9]\d*")
"""An issue of the library: a device report comes in one."""
VERSION: Final = re.compile(r"\d+\.\d+\.\d+(?:(?:a|b|rc)\d+)?")
"""A version of the library, as a report names the one that made it."""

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


def profiles() -> list[Path]:
    """Return the folders of the profiles made from reports."""
    return sorted(folder for folder in REPORT_PROFILES.iterdir() if folder.is_dir())


def identity_of(profile: Path) -> Identity:
    """Return who the device of a profile is, from its device information."""
    return parse_identity(parse((profile / "ISAPI_System_deviceInfo.xml").read_text(encoding="utf-8")))


def issues_of(profile: Path) -> list[str]:
    """Return the issues a profile's report came in, as its source names them."""
    issues: list[str] = json.loads((profile / SOURCE).read_text(encoding="utf-8"))["issues"]
    return issues


def reported() -> list[tuple[str, str, list[str]]]:
    """Return each report the device pages list from an issue of the library: model, firmware, issues."""
    found = []
    for page in GROUPS:
        for row in rows(sections(page)["Reports"]):
            issues = [target for target in targets([row["Report"]]) if target.startswith(ISSUES)]
            if issues:
                found.append((row["Model"], row["Firmware"], issues))
    return found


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


def test_there_are_profiles_of_reports() -> None:
    """The tests below check something: at least one report was made a profile."""
    assert profiles()


@pytest.mark.parametrize("profile", profiles(), ids=lambda path: path.name)
def test_a_profile_is_named_by_its_model_and_firmware(profile: Path) -> None:
    """Its name is its report's: the model and firmware as the report command writes them in a file's name."""
    identity = identity_of(profile)
    model, firmware = file_safe(identity.model, "device"), file_safe(str(identity.firmware), "firmware")
    assert profile.name == f"{model}_{firmware}"
    assert (profile / "_index.json").is_file()


@pytest.mark.parametrize("profile", profiles(), ids=lambda path: path.name)
def test_a_profile_names_the_issue_of_its_report(profile: Path) -> None:
    """Its source names at least one issue of the library, and the version that made the report."""
    source = json.loads((profile / SOURCE).read_text(encoding="utf-8"))
    assert source["issues"]
    assert [issue for issue in source["issues"] if not ISSUE_URL.fullmatch(issue)] == []
    assert VERSION.fullmatch(source["library"])


def test_every_report_of_the_pages_has_one_profile() -> None:
    """Each report a device page lists from an issue of the library is a profile: model, firmware, issues."""
    made = sorted(
        (identity.model, str(identity.firmware), issues_of(profile))
        for profile in profiles()
        for identity in [identity_of(profile)]
    )
    assert made == sorted(reported())


@pytest.mark.parametrize(
    "path",
    [path for profile in profiles() for path in sorted(profile.iterdir())],
    ids=lambda path: f"{path.parent.name}/{path.name}",
)
def test_nothing_in_a_profile_identifies_a_home(path: Path) -> None:
    """Nothing identifying in a file of a profile made from a report."""
    assert identifying(path.read_text(encoding="utf-8")) == []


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
