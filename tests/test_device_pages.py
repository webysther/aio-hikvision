"""Tests of docs/devices: the index leads every model to its page, and each page keeps to its group.

Each rule of KNOWN_RULES is on the page of its device, with what it changes, and each row of a Rules
table is a rule; each profile of tests/fakes/fixtures is on one page; every relative link of the pages
resolves, its anchor too; and no address, MAC address, e-mail or handle is written there.
"""

from __future__ import annotations

import ipaddress
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final
from urllib.parse import unquote, urlsplit

import pytest

from aiohikvision.behaviours.rules import KNOWN_RULES
from aiohikvision.models.capabilities import Capabilities
from aiohikvision.patterns.hikvision import Kind

if TYPE_CHECKING:
    from collections.abc import Iterable

    from aiohikvision.behaviours.rules import Rule

ROOT: Final = Path(__file__).resolve().parent.parent
PAGES: Final = ROOT / "docs/devices"
INDEX: Final = PAGES / "README.md"
GROUPS: Final = sorted(path for path in PAGES.glob("*.md") if path != INDEX)
"""The page of each group of devices."""
FIXTURES: Final = ROOT / "tests/fakes/fixtures"
# The profiles scripts/profile_from_report.py makes of the device reports, one folder each
REPORT_PROFILES: Final = FIXTURES / "reports"

SECTIONS: Final = ("Series", "Reports", "Rules", "Test data", "Still unknown")
"""The headings of the sections of a group's page, in their order."""

PAGE_OF_KIND: Final = {
    Kind.CAMERA: PAGES / "cameras.md",
    Kind.RECORDER: PAGES / "recorders.md",
    Kind.DOOR_STATION: PAGES / "door-stations.md",
    Kind.INDOOR_STATION: PAGES / "indoor-stations.md",
    Kind.OTHER: PAGES / "other-devices.md",
}
"""The page of each kind the library tells apart (``hik.kind``)."""

DOCUMENTATION: Final = tuple(
    ipaddress.IPv4Network(network)
    for network in ("127.0.0.0/8", "192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24")
)
"""The IPv4 addresses a page may write: loopback, and those RFC 5737 keeps for documentation."""
DOCUMENTATION_IPV6: Final = ipaddress.IPv6Network("2001:db8::/32")
"""The IPv6 addresses a page may write: those RFC 3849 keeps for documentation."""
DOCUMENTATION_MAC: Final = "00005e0053"
"""The first digits of the MAC addresses a page may write: those RFC 7042 keeps for documentation."""

MAX_OCTET: Final = 255
"""The highest number of a byte of an IPv4 address."""

FENCE: Final = re.compile(r"^ *(```|~~~)")
HEADING: Final = re.compile(r"^(#{1,6}) +(.+?) *$")
LINK: Final = re.compile(r"\[([^\]]*)\]\(([^()\s]+)\)")
CODE: Final = re.compile(r"`([^`]+)`")
ISSUE: Final = re.compile(r"https://github\.com/[\w.-]+/[\w.-]+/issues/\d+")
IPV4: Final = re.compile(r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?!\.?\d)")
"""Four numbers joined by dots, not after a letter nor a dot: a firmware V3.9.0.1 is no address."""
IPV6: Final = re.compile(r"(?<![\w:.])[0-9a-f]{0,4}(?::[0-9a-f]{0,4}){2,7}(?![\w:])", re.IGNORECASE)
"""Groups of hexadecimal digits joined by colons: what may be an IPv6 address, which ipaddress decides."""
MAC: Final = re.compile(
    r"(?<![0-9a-f])(?:[0-9a-f]{2}(?:[:-][0-9a-f]{2}){5}|[0-9a-f]{4}(?:\.[0-9a-f]{4}){2}|[0-9a-f]{12})(?![0-9a-f])",
    re.IGNORECASE,
)
"""A MAC address with colons or hyphens between its bytes, dots between its groups of four, or bare."""
EMAIL: Final = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
HANDLE: Final = re.compile(r"(?<![\w`])@[A-Za-z0-9][\w-]*")
"""A handle (@name), outside the spans of code, where a decorator may be written."""
CELL_BAR: Final = re.compile(r"(?<!\\)\|")
"""The bar that separates two cells of a table; an escaped one (\\|) is part of its cell."""


def prose(path: Path) -> list[str]:
    """Return the lines of a Markdown file outside its blocks of code."""
    lines: list[str] = []
    fenced = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if FENCE.match(line):
            fenced = not fenced
        elif not fenced:
            lines.append(line)
    return lines


def headings(path: Path) -> list[tuple[int, str]]:
    """Return the level and the text of each heading of a Markdown file."""
    return [(len(found[1]), found[2]) for line in prose(path) if (found := HEADING.match(line))]


def slug(heading: str) -> str:
    """Return the anchor GitHub makes of a heading: lower case, punctuation but - and _ out, spaces to -."""
    text = LINK.sub(r"\1", heading).lower()
    return re.sub(r"[^\w\- ]", "", text).replace(" ", "-")


def anchors(path: Path) -> set[str]:
    """Return the anchors of the headings of a Markdown file, a repeated one numbered as GitHub does."""
    seen: Counter[str] = Counter()
    found: set[str] = set()
    for _, heading in headings(path):
        anchor = slug(heading)
        found.add(f"{anchor}-{seen[anchor]}" if seen[anchor] else anchor)
        seen[anchor] += 1
    return found


def sections(path: Path) -> dict[str, list[str]]:
    """Return the lines under each heading of the second level of a page, by its heading."""
    found: dict[str, list[str]] = {}
    current: list[str] = []
    for line in prose(path):
        if line.startswith("## "):
            current = found.setdefault(line.removeprefix("## ").strip(), [])
        else:
            current.append(line)
    return found


def cells(line: str) -> list[str]:
    r"""Split a row of a table into its cells; a bar escaped (\|) stays in its cell."""
    row = line.strip().removeprefix("|")
    if row.endswith("|") and not row.endswith("\\|"):
        row = row[:-1]
    return [cell.strip() for cell in CELL_BAR.split(row)]


def rows(lines: Iterable[str]) -> list[dict[str, str]]:
    """Return the rows of the tables among some lines, each cell by the heading of its column."""
    found: list[dict[str, str]] = []
    columns: list[str] = []
    for line in lines:
        if not line.startswith("|"):
            columns = []
        elif not columns:
            columns = cells(line)
        elif set(line) - set("|-: "):
            values = cells(line)
            assert len(values) == len(columns), f"{len(values)} cells under {len(columns)} columns: {line}"
            found.append(dict(zip(columns, values, strict=True)))
    return found


def targets(lines: Iterable[str]) -> list[str]:
    """Return where the links among some lines lead."""
    return [target for line in lines for _, target in LINK.findall(line)]


def relative(target: str) -> bool:
    """Return whether a link leads into the repository: it names no scheme nor host."""
    parts = urlsplit(target)
    return not parts.scheme and not parts.netloc


def resolve(page: Path, target: str) -> tuple[Path, str]:
    """Return the file or folder a relative link of a page leads to, and its anchor (empty for none)."""
    parts = urlsplit(target)
    path = (page.parent / unquote(parts.path)).resolve() if parts.path else page
    return path, parts.fragment


def leads_somewhere(page: Path, target: str) -> bool:
    """Return whether a relative link leads to a file or folder of the repository, its anchor to a heading."""
    path, anchor = resolve(page, target)
    if not path.is_relative_to(ROOT) or not path.exists():
        return False
    return not anchor or (path.suffix == ".md" and anchor in anchors(path))


def is_source(page: Path, target: str) -> bool:
    """Return whether a link leads to an issue on GitHub, or to a page of docs/."""
    if not relative(target):
        return ISSUE.fullmatch(target) is not None
    path = resolve(page, target)[0]
    return path.is_file() and path.is_relative_to(ROOT / "docs")


def ipv4(written: str) -> ipaddress.IPv4Address | None:
    """Return the address four numbers make, leading zeros read away; None when one is above 255."""
    octets = [int(part) for part in written.split(".")]
    return None if max(octets) > MAX_OCTET else ipaddress.IPv4Address(".".join(map(str, octets)))


def mac_digits(written: str) -> str:
    """Return the hexadecimal digits of a MAC address, in lower case, whatever separates them."""
    return re.sub(r"[:.-]", "", written.lower())


def ipv6(written: str) -> ipaddress.IPv6Address | None:
    """Return the IPv6 address some groups joined by colons make; None when they make none (a time)."""
    try:
        return ipaddress.IPv6Address(written)
    except ipaddress.AddressValueError:
        return None


@dataclass(frozen=True, slots=True)
class Entry:
    """A row of the index: the prefixes a model may start with, and the page they lead to."""

    prefixes: tuple[str, ...]
    """The prefixes, as written; none in the row of the models no prefix takes."""
    page: Path
    """The page they lead to."""


def index() -> list[Entry]:
    """Return the rows of the table of the index."""
    entries: list[Entry] = []
    for row in rows(sections(INDEX)["Find your device"]):
        (target,) = targets([row["Page"]])
        entries.append(Entry(tuple(CODE.findall(row["A model that starts with"])), resolve(INDEX, target)[0]))
    return entries


def brands(page: Path) -> set[str]:
    """Return the models a page names, among its series, as sold under another brand."""
    return {
        model
        for row in rows(sections(page)["Series"])
        if "another brand" in row["Prefix"]
        for model in CODE.findall(row["Prefix"])
    }


def page_of(model: str) -> Path:
    """Return the page of a model, as the index says.

    The page of its longest prefix, in any case; else the page that names it as sold under another
    brand; else the page of the models no prefix takes.
    """
    entries = index()
    prefixed = {
        len(prefix): entry.page
        for entry in entries
        for prefix in entry.prefixes
        if model.upper().startswith(prefix.upper())
    }
    if prefixed:
        return prefixed[max(prefixed)]
    branded = [page for page in GROUPS if model in brands(page)]
    assert len(branded) <= 1, f"{model} is on {len(branded)} pages"
    return branded[0] if branded else next(entry.page for entry in entries if not entry.prefixes)


def firmware_of(rule: Rule) -> tuple[str, ...]:
    """Return how a page writes the firmware of a rule: each version its range names, once, or any."""
    versions = rule.match.firmware
    if versions is None:
        return ("any",)
    return tuple(
        dict.fromkeys(
            "V" + ".".join(map(str, bound.version))
            for bound in (versions.lower, versions.upper)
            if bound is not None
        )
    )


def names_version(cell: str, version: str) -> bool:
    """Return whether a cell names a whole version: V2.2.53 is not named by V2.2.5."""
    return re.search(rf"(?<![\w.]){re.escape(version)}(?![\w.])", cell) is not None


def changes_of(rule: Rule) -> list[str]:
    """Return how a page writes what a rule changes: each behaviour and its value, in backticks."""
    return [f"`{name}` is `{value.value}`" for name, value in rule.sets.changes().items()]


def rules_rows() -> list[tuple[Path, dict[str, str]]]:
    """Return every row of the Rules tables of the pages, with its page."""
    return [(page, row) for page in GROUPS for row in rows(sections(page)["Rules"])]


def without_code(text: str) -> str:
    """Return a text without its spans and blocks of code."""
    return CODE.sub("", re.sub(r"^ *(```|~~~).*?^ *\1", "", text, flags=re.MULTILINE | re.DOTALL))


def named(rule: Rule) -> tuple[str, Path]:
    """Return how a page names the devices of a rule, and the page that has to.

    A rule for a model is on the page of the model it was seen on; one for a deviceType only, on the
    page of the kind the library makes of that deviceType.
    """
    match = rule.match
    if match.model is not None:
        seen = rule.measured.model if rule.measured else match.model
        return f"`{match.model}`", page_of(seen)
    assert match.device_type is not None, "a rule for every device belongs to no page"
    return f"`{match.device_type}`", PAGE_OF_KIND[Kind.of(match.device_type, Capabilities())]


def test_the_index_leads_to_every_page() -> None:
    """The index links every page of a group, and its table leads to those pages only."""
    assert {entry.page for entry in index()} == set(GROUPS)


def test_each_prefix_leads_to_one_page() -> None:
    """No prefix is in two rows of the index, and one row takes the models that start with none."""
    entries = index()
    prefixes = [prefix.upper() for entry in entries for prefix in entry.prefixes]
    assert sorted(prefixes) == sorted(set(prefixes))
    assert sum(not entry.prefixes for entry in entries) == 1


def test_each_kind_has_its_page() -> None:
    """Every kind the library tells apart has a page of its own, and every page is of a kind."""
    assert set(PAGE_OF_KIND) == set(Kind)
    assert sorted(PAGE_OF_KIND.values()) == GROUPS


@pytest.mark.parametrize(
    ("model", "page"),
    [
        ("DS-2CD2347G3-LIS2UY/SL", "cameras.md"),
        ("ids-2cd0000", "cameras.md"),
        ("DS-2CE0000", "recorders.md"),
        ("DS-2X0000", "cameras.md"),
        ("IDS-70000", "recorders.md"),
        ("DS-KV6124-WBE1", "door-stations.md"),
        ("ds-kh0000", "indoor-stations.md"),
        ("SF-VI111", "door-stations.md"),
        ("HWN-2108MH-8P", "recorders.md"),
        ("SMA-VIPTS1-700407", "indoor-stations.md"),
        ("DS-K0000", "other-devices.md"),
    ],
)
def test_a_model_goes_to_the_page_of_its_longest_prefix(model: str, page: str) -> None:
    """The page of its longest prefix, in any case; else the page of its brand; else the rest.

    A DS-2CE goes to the recorders, not to the other cameras of DS-2.
    """
    assert page_of(model) == PAGES / page


@pytest.mark.parametrize("page", GROUPS, ids=lambda path: path.name)
def test_each_page_has_its_sections_in_order(page: Path) -> None:
    """A group's page has its five sections, in their order, and no other."""
    assert tuple(text for level, text in headings(page) if level == 2) == SECTIONS


@pytest.mark.parametrize("rule", KNOWN_RULES, ids=lambda rule: rule.match.model or rule.match.device_type)
def test_each_rule_is_on_the_page_of_its_device(rule: Rule) -> None:
    """The rules of the page of the device a rule was seen on name it, its firmware and what it sets.

    Its model as written, its firmware as whole versions, and each behaviour it sets with its value.
    A rule for a deviceType only (VIS) is on the page of the kind of that deviceType, by its name.
    """
    name, page = named(rule)
    firmware = firmware_of(rule)
    found = [
        row
        for row in rows(sections(page)["Rules"])
        if name in row["Model"] and all(names_version(row["Firmware"], version) for version in firmware)
    ]
    assert found, f"the rules of {page.name} do not name {name}, {' '.join(firmware)}"
    assert [change for change in changes_of(rule) if change not in found[0]["What changes"]] == []


def test_each_row_of_the_rules_is_a_rule() -> None:
    """The Rules tables hold one row per rule of KNOWN_RULES, each naming the model or deviceType of one."""
    found = rules_rows()
    assert len(found) == len(KNOWN_RULES)
    known = {rule.match.model or rule.match.device_type for rule in KNOWN_RULES}
    assert [row["Model"] for _, row in found if not set(CODE.findall(row["Model"])) & known] == []


def test_each_profile_is_the_test_data_of_one_page() -> None:
    """Every profile of tests/fakes/fixtures, and of its reports/, is in the test data of one page."""
    linked = Counter(
        path
        for page in GROUPS
        for path in {
            resolve(page, target)[0] for target in targets(sections(page)["Test data"]) if relative(target)
        }
    )
    folders = [path for path in FIXTURES.iterdir() if path.is_dir() and path != REPORT_PROFILES]
    profiles = sorted([*folders, *(path for path in REPORT_PROFILES.iterdir() if path.is_dir())])
    assert {path.name: linked[path] for path in profiles} == {path.name: 1 for path in profiles}


@pytest.mark.parametrize("page", [INDEX, *GROUPS], ids=lambda path: path.name)
def test_every_link_resolves(page: Path) -> None:
    """Every relative link leads to a file or folder of the repository, and its anchor to a heading there."""
    links = [target for target in targets(prose(page)) if relative(target)]
    assert links
    assert [target for target in links if not leads_somewhere(page, target)] == []


@pytest.mark.parametrize("page", GROUPS, ids=lambda path: path.name)
def test_every_report_links_its_issue_or_a_page_of_the_docs(page: Path) -> None:
    """Each report links the issue it came in, or the page of docs/ that holds it; else there is none yet."""
    lines = sections(page)["Reports"]
    reports = rows(lines)
    assert reports or any(line.startswith("None yet") for line in lines)
    unlinked = [
        report["Model"]
        for report in reports
        if not any(is_source(page, target) for target in targets([report["Report"]]))
    ]
    assert unlinked == []


@pytest.mark.parametrize("page", [INDEX, *GROUPS], ids=lambda path: path.name)
def test_no_address_mac_or_e_mail_is_written(page: Path) -> None:
    """No address but loopback and those for documentation, no MAC address but those, no e-mail nor handle."""
    text = page.read_text(encoding="utf-8")
    addresses = [address for written in IPV4.findall(text) if (address := ipv4(written)) is not None]
    assert [str(address) for address in addresses if not any(address in net for net in DOCUMENTATION)] == []
    addresses6 = [found for written in IPV6.findall(text) if (found := ipv6(written)) is not None]
    assert [str(address) for address in addresses6 if address not in DOCUMENTATION_IPV6] == []
    macs = [mac for mac in MAC.findall(text) if not mac_digits(mac).startswith(DOCUMENTATION_MAC)]
    assert macs == []
    assert EMAIL.findall(text) == []
    assert HANDLE.findall(without_code(text)) == []
