"""The device reports of data/reports: named, listed, each with its profile, none identifying a home."""

from __future__ import annotations

import ipaddress
import json
import re
import sys
from pathlib import Path
from typing import Any, Final

import pytest

from tests.fakes.isapi import REPORT_PROFILES
from tests.scripts import load_script

DATA: Final = Path(__file__).parents[1] / "data"
REPORTS: Final = DATA / "reports"
REPORT_CELL: Final = re.compile(r"^\[(?P<file>[^\]]+\.json)\]\((?P=file)\)$")
"""The first cell of a row of the README's table: the report, linked to itself."""
ISSUE_COLUMN: Final = 4
"""The column of the issues in the README's table: Report, Model, Firmware, Library, Issue, Masked here."""
ISSUE_LINK: Final = re.compile(r"\[#(?P<number>\d+)\]\((?P<url>[^)]+)\)")
ISSUES: Final = "https://github.com/webysther/aio-hikvision/issues/"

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


def rows() -> dict[str, list[tuple[str, str]]]:
    """Return the reports the README lists, each with the issues it came from: their number and address."""
    listed = {}
    for line in (REPORTS / "README.md").read_text().splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        report = REPORT_CELL.match(cells[0])
        if line.startswith("|") and report is not None:
            listed[report["file"]] = [
                (link["number"], link["url"]) for link in ISSUE_LINK.finditer(cells[ISSUE_COLUMN])
            ]
    return listed


def stored() -> list[Path]:
    """Return the report files."""
    return sorted(REPORTS.glob("*.json"))


def strings(data: Any) -> list[str]:  # noqa: ANN401  # any JSON
    """Return every text of a JSON document: a report's documents are texts within it."""
    if isinstance(data, dict):
        return [text for value in data.values() for text in strings(value)]
    if isinstance(data, list):
        return [text for value in data for text in strings(value)]
    return [data] if isinstance(data, str) else []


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


def test_every_report_is_listed_with_its_issue() -> None:
    """The README's table and the folder hold the same reports, each from an issue of the library."""
    listed = rows()
    assert sorted(listed) == [path.name for path in stored()]
    for issues in listed.values():
        assert issues  # at least one
        assert all(url == f"{ISSUES}{number}" for number, url in issues)


def test_a_row_may_name_several_issues(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """A newer report of the same model and firmware names the issues of both, as the README says."""
    readme = tmp_path / "README.md"
    readme.write_text(
        "| Report | Model | Firmware | Library | Issue | Masked here |\n|---|---|---|---|---|---|\n"
        f"| [A_B.json](A_B.json) | A | B | 0.3.0 | [#1]({ISSUES}1), [#7]({ISSUES}7) | nothing |\n"
    )
    monkeypatch.setattr(sys.modules[__name__], "REPORTS", tmp_path)
    assert rows() == {"A_B.json": [("1", f"{ISSUES}1"), ("7", f"{ISSUES}7")]}


@pytest.mark.parametrize("path", stored(), ids=lambda path: path.stem)
def test_a_report_is_named_by_its_model_and_firmware(path: Path) -> None:
    """Its name is the one the script gives its profile, from the report's device."""
    assert (
        load_script("profile_from_report").name_of(json.loads(path.read_text(encoding="utf-8"))) == path.stem
    )


def test_every_report_has_its_profile() -> None:
    """Each report was made a profile, under its name, and each profile of reports has its report."""
    profiles = sorted(folder.name for folder in REPORT_PROFILES.iterdir() if folder.is_dir())
    assert profiles == [path.stem for path in stored()]
    assert all((REPORT_PROFILES / name / "_index.json").is_file() for name in profiles)


@pytest.mark.parametrize("path", sorted(DATA.rglob("*.*")), ids=lambda path: path.name)
def test_nothing_in_data_identifies_a_home(path: Path) -> None:
    """Nothing identifying in a file of data/, nor in the documents a report holds as texts."""
    raw = path.read_text(encoding="utf-8")
    texts = [raw, *(strings(json.loads(raw)) if path.suffix == ".json" else ())]
    assert [found for text in texts for found in identifying(text)] == []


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
