"""Tests of DEVICES.md: its index leads every model to the section of its kind, and each section keeps to it.

Each rule of KNOWN_RULES is in the section of its device, with what it changes, and each row of a Rules
table is a rule; each profile of tests/fakes/fixtures is a row of the test data of one section, as the
profile says who it is; each report received is an issue of the library, with its profile; every relative
link of the page resolves, its anchor too; and no address, MAC address, e-mail or handle is written there.
Each kind says whether it was tried on a real device, and each kind tried has the devices that confirm it.
"""

from __future__ import annotations

import ipaddress
import re
from collections import Counter
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING, Final
from urllib.parse import unquote, urlsplit

import pytest

from aiohikvision.behaviours.rules import KNOWN_RULES
from aiohikvision.models.capabilities import Capabilities
from aiohikvision.patterns.hikvision import Kind
from tests.fakes.profiles import captured_profiles, file_of, load, report_profiles

if TYPE_CHECKING:
    from collections.abc import Iterable

    from aiohikvision.behaviours.rules import Rule

ROOT: Final = Path(__file__).resolve().parent.parent
PAGE: Final = ROOT / "DEVICES.md"
INDEX: Final = "Find your device"
"""The section whose table leads from the start of a model's name to the section of its kind."""
SUPPORTED: Final = "Supported devices"
"""The section whose table says what the library gives for each kind."""
CONFIRMED: Final = "### Devices tried"
"""The heading, in the supported devices, of each device tried: those the projects built on the library
confirm (Yes), and those whose answers stand in the test data (Partial)."""
CONFIRMED_COLUMNS: Final = ["Kind", "Model", "Firmware", "Tried on a real device", "Source"]
MADE_UP: Final = "DS-0000"
"""How the models made up for the captured profiles of cameras and a recorder start: no real device."""
CONFIRMED_IN: Final = {
    "Hikvision Bridge": "https://github.com/yannik2480/hikvision_bridge#tested-devices",
    "Hikvision Virtual Indoor Station": "https://github.com/webysther/ha-hikvision-virtual-indoor-station#supported-devices",
}
"""The projects built on the library whose READMEs list the devices they were confirmed on, by name."""
TRIED: Final = re.compile(r"(?P<word>Yes|Partial|No)(?::|$)")
"""How a cell of the supported devices says whether the kind was tried on a real device: a word, then why."""
UID_SHOWN: Final = 8
"""How many hex digits of a profile's uid its row shows, as its file's name ends with them."""
LIBRARY_ISSUE: Final = re.compile(r"https://github\.com/webysther/aio-hikvision/issues/\d+")
"""An issue of the library, where a device report is received."""

KIND_LEVEL: Final = 2
"""The level of the heading of a kind's section (##); its parts are one below."""
SECTIONS: Final = ("Series", "Reports", "Rules", "Test data", "Still unknown")
"""The parts of the section of a kind, in their order, each a heading "<kind>: <part>"."""
EXTRA_SECTIONS: Final = {"Door stations": ("Calls over SIP", "Measured")}
"""The parts only some kinds have, after their series: how a door station's call is carried, and
what was measured on one."""

DOCUMENTATION: Final = tuple(
    ipaddress.IPv4Network(network)
    for network in ("127.0.0.0/8", "192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24")
)
"""The IPv4 addresses the page may write: loopback, and those RFC 5737 keeps for documentation."""
DOCUMENTATION_IPV6: Final = ipaddress.IPv6Network("2001:db8::/32")
"""The IPv6 addresses the page may write: those RFC 3849 keeps for documentation."""
DOCUMENTATION_MAC: Final = "00005e0053"
"""The first digits of the MAC addresses the page may write: those RFC 7042 keeps for documentation."""

MAX_OCTET: Final = 255
"""The highest number of a byte of an IPv4 address."""

FENCE: Final = re.compile(r"^ *(```|~~~)")
HEADING: Final = re.compile(r"^(#{1,6}) +(.+?) *$")
LINK: Final = re.compile(r"\[([^\]]*)\]\(([^()\s]+)\)")
CODE: Final = re.compile(r"`([^`]+)`")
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


def numbered(path: Path) -> list[tuple[int, str, str]]:
    """Return the level, text and anchor of each heading, a repeated anchor numbered as GitHub does."""
    seen: Counter[str] = Counter()
    found: list[tuple[int, str, str]] = []
    for level, heading in headings(path):
        anchor = slug(heading)
        found.append((level, heading, f"{anchor}-{seen[anchor]}" if seen[anchor] else anchor))
        seen[anchor] += 1
    return found


def anchors(path: Path) -> set[str]:
    """Return the anchors of the headings of a Markdown file."""
    return {anchor for _, _, anchor in numbered(path)}


def part(name: str) -> str:
    """Return a part's name as its heading writes it, after the kind: its first letter in lower case."""
    return name[:1].lower() + name[1:]


@dataclass(frozen=True, slots=True)
class Group:
    """The section of DEVICES.md about one kind of device, by its heading."""

    title: str
    """Its heading, which starts the heading of each of its parts: "Cameras: series"."""

    @property
    def anchor(self) -> str:
        """Return the anchor of its heading."""
        return slug(self.title)

    def __str__(self) -> str:
        """Return its heading, as a test's id."""
        return self.title


@cache
def chapters() -> dict[str, list[str]]:
    """Return the lines under each heading of the second level of the page, its parts included."""
    found: dict[str, list[str]] = {}
    current: list[str] = []
    for line in prose(PAGE):
        if line.startswith("## "):
            current = found.setdefault(line.removeprefix("## ").strip(), [])
        else:
            current.append(line)
    return found


def groups() -> list[Group]:
    """Return the sections of the kinds: those of the second level that have their series."""
    outline = headings(PAGE)
    titles = [text for level, text in outline if level == KIND_LEVEL]
    return [Group(title) for title in titles if (KIND_LEVEL + 1, f"{title}: {part('Series')}") in outline]


GROUPS: Final = groups()
"""The section of each kind of device."""

GROUP_OF_KIND: Final = {
    Kind.CAMERA: Group("Cameras"),
    Kind.RECORDER: Group("Recorders"),
    Kind.DOOR_STATION: Group("Door stations"),
    Kind.INDOOR_STATION: Group("Indoor stations"),
    Kind.OTHER: Group("Other devices"),
}
"""The section of each kind the library tells apart (``hik.kind``)."""


def parts(group: Group) -> list[str]:
    """Return the headings of the third level of a kind's section, in their order."""
    return [line.removeprefix("### ").strip() for line in chapters()[group.title] if line.startswith("### ")]


def sections(group: Group) -> dict[str, list[str]]:
    """Return the lines of each part of a kind's section, by the part's name ("Reports")."""
    found: dict[str, list[str]] = {}
    current: list[str] = []
    prefix = f"### {group.title}: "
    for line in chapters()[group.title]:
        if line.startswith(prefix):
            name = line.removeprefix(prefix).strip()
            current = found.setdefault(name[:1].upper() + name[1:], [])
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


def resolve(target: str) -> tuple[Path, str]:
    """Return the file or folder a relative link of the page leads to, and its anchor (empty for none)."""
    parts = urlsplit(target)
    path = (PAGE.parent / unquote(parts.path)).resolve() if parts.path else PAGE
    return path, parts.fragment


def leads_somewhere(target: str) -> bool:
    """Return whether a relative link leads to a file or folder of the repository, its anchor to a heading."""
    path, anchor = resolve(target)
    if not path.is_relative_to(ROOT) or not path.exists():
        return False
    return not anchor or (path.suffix == ".md" and anchor in anchors(path))


def group_at(anchor: str) -> Group:
    """Return the kind whose section holds the heading of an anchor."""
    current: Group | None = None
    for level, heading, found in numbered(PAGE):
        if level == KIND_LEVEL:
            current = Group(heading) if Group(heading) in GROUPS else None
        if found == anchor:
            assert current is not None, f"#{anchor} is in the section of no kind"
            return current
    msg = f"no heading has the anchor #{anchor}"
    raise AssertionError(msg)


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
    """A row of the index: the prefixes a model may start with, and the section they lead to."""

    prefixes: tuple[str, ...]
    """The prefixes, as written; none in the row of the models no prefix takes."""
    group: Group
    """The section of the kind they lead to."""


def index() -> list[Entry]:
    """Return the rows of the table of the index."""
    entries: list[Entry] = []
    for row in rows(chapters()[INDEX]):
        (target,) = targets([row["Section"]])
        path, anchor = resolve(target)
        assert path == PAGE, f"the index leads out of the page: {target}"
        entries.append(Entry(tuple(CODE.findall(row["A model that starts with"])), group_at(anchor)))
    return entries


def brands(group: Group) -> set[str]:
    """Return the models a kind's section names, among its series, as sold under another brand."""
    return {
        model
        for row in rows(sections(group)["Series"])
        if "another brand" in row["Prefix"]
        for model in CODE.findall(row["Prefix"])
    }


def group_of(model: str) -> Group:
    """Return the section of a model, as the index says.

    The section of its longest prefix, in any case; else the section that names it as sold under
    another brand; else the section of the models no prefix takes.
    """
    entries = index()
    prefixed = {
        len(prefix): entry.group
        for entry in entries
        for prefix in entry.prefixes
        if model.upper().startswith(prefix.upper())
    }
    if prefixed:
        return prefixed[max(prefixed)]
    branded = [group for group in GROUPS if model in brands(group)]
    assert len(branded) <= 1, f"{model} is in {len(branded)} sections"
    return branded[0] if branded else next(entry.group for entry in entries if not entry.prefixes)


def firmware_of(rule: Rule) -> tuple[str, ...]:
    """Return how the page writes the firmware of a rule: each version its range names, once, or any."""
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
    """Return how the page writes what a rule changes: each behaviour and its value, in backticks."""
    return [f"`{name}` is `{value.value}`" for name, value in rule.sets.changes().items()]


def rules_rows() -> list[tuple[Group, dict[str, str]]]:
    """Return every row of the Rules tables of the kinds, with its kind."""
    return [(group, row) for group in GROUPS for row in rows(sections(group)["Rules"])]


def without_code(text: str) -> str:
    """Return a text without its spans and blocks of code."""
    return CODE.sub("", re.sub(r"^ *(```|~~~).*?^ *\1", "", text, flags=re.MULTILINE | re.DOTALL))


def named(rule: Rule) -> tuple[str, Group]:
    """Return how the page names the devices of a rule, and the section that has to.

    A rule for a model is in the section of the model it was seen on; one for a deviceType only, in
    the section of the kind the library makes of that deviceType.
    """
    match = rule.match
    if match.model is not None:
        seen = rule.measured.model if rule.measured else match.model
        return f"`{match.model}`", group_of(seen)
    assert match.device_type is not None, "a rule for every device belongs to no section"
    return f"`{match.device_type}`", GROUP_OF_KIND[Kind.of(match.device_type, Capabilities())]


def test_the_index_leads_to_every_kind() -> None:
    """The index leads to the section of every kind, and its table to those sections only."""
    assert {entry.group for entry in index()} == set(GROUPS)


def supported() -> list[dict[str, str]]:
    """Return the rows of the table of supported devices, without those of the confirmed devices."""
    lines = chapters()[SUPPORTED]
    return rows(lines[: lines.index(CONFIRMED)])


def confirmed() -> list[str]:
    """Return the lines of the devices tried."""
    lines = chapters()[SUPPORTED]
    return lines[lines.index(CONFIRMED) + 1 :]


def test_the_supported_devices_lead_to_every_kind() -> None:
    """The table of supported devices leads to the section of every kind, and to those only."""
    links = [target for row in supported() for target in targets([row["Section"]])]
    found = {group_at(resolve(target)[1]) for target in links}
    assert found == set(GROUPS)


def test_each_kind_says_whether_it_was_tried() -> None:
    """Each kind says Yes, Partial or No, and why but for a plain No."""
    tried = [TRIED.match(row["Tried on a real device"]) for row in supported()]
    assert [row["Kind"] for row, found in zip(supported(), tried, strict=True) if found is None] == []


def test_each_kind_partly_tried_leads_to_its_test_data() -> None:
    """A kind tried in part (Partial) leads to the test data of its section, which holds profiles."""
    for row in supported():
        found = TRIED.match(row["Tried on a real device"])
        if found and found["word"] == "Partial":
            anchor = next(resolve(target)[1] for target in targets([row["Tried on a real device"]]))
            group = group_at(anchor)
            assert anchor.endswith("-test-data"), row["Kind"]
            assert rows(sections(group)["Test data"]), row["Kind"]


def test_each_device_tried_is_of_a_kind_tried() -> None:
    """The devices tried are of the kinds tried, in their sections, each said Yes or Partial as its kind.

    A Yes is confirmed in the README of a project built on the library; a Partial is not, and its
    model and firmware are a profile of its section's test data. Each kind says Yes when some device
    of it does, else Partial when some does.
    """
    lines = [line for line in confirmed() if line.startswith("|")]
    assert cells(lines[0]) == CONFIRMED_COLUMNS
    devices = rows(lines)
    words = {}
    sections = {}
    for row in supported():
        found = TRIED.match(row["Tried on a real device"])
        assert found is not None, row["Kind"]
        words[row["Kind"]] = found["word"]
        sections[row["Kind"]] = group_at(resolve(targets([row["Section"]])[0])[1])
    for kind, word in words.items():
        said = {row["Tried on a real device"] for row in devices if row["Kind"] == kind}
        assert word == ("Yes" if "Yes" in said else "Partial" if said else "No"), kind
    for row in devices:
        model = row["Model"].split(" (", 1)[0]
        assert group_of(model) == sections[row["Kind"]], model
        assert row["Firmware"].startswith("V"), model
        projects = [project for project in LINK.findall(row["Source"]) if project in CONFIRMED_IN.items()]
        assert bool(projects) == (row["Tried on a real device"] == "Yes"), model
        if row["Tried on a real device"] == "Partial":
            assert "test data" in row["Source"], model


def test_each_profile_of_a_real_device_is_a_device_tried() -> None:
    """Every profile of the test data but the made-up ones is a row of the devices tried, and back."""
    devices = rows(line for line in confirmed() if line.startswith("|"))
    listed = {(row["Model"], row["Firmware"]) for row in devices if "test data" in row["Source"]}
    profiles = {
        (row["Model"], row["Firmware"])
        for group in GROUPS
        for row in rows(sections(group)["Test data"])
        if not row["Model"].startswith(MADE_UP)
    }
    assert listed == profiles


def test_each_prefix_leads_to_one_section() -> None:
    """No prefix is in two rows of the index, and one row takes the models that start with none."""
    entries = index()
    prefixes = [prefix.upper() for entry in entries for prefix in entry.prefixes]
    assert sorted(prefixes) == sorted(set(prefixes))
    assert sum(not entry.prefixes for entry in entries) == 1


def test_each_kind_has_its_section() -> None:
    """Every kind the library tells apart has a section of its own, and every section is of a kind."""
    assert set(GROUP_OF_KIND) == set(Kind)
    assert sorted(GROUP_OF_KIND.values(), key=str) == sorted(GROUPS, key=str)


@pytest.mark.parametrize(
    ("model", "title"),
    [
        ("DS-2CD2347G3-LIS2UY/SL", "Cameras"),
        ("ids-2cd0000", "Cameras"),
        ("DS-2CE0000", "Recorders"),
        ("DS-2X0000", "Cameras"),
        ("IDS-70000", "Recorders"),
        ("DS-KV6124-WBE1", "Door stations"),
        ("ds-kh0000", "Indoor stations"),
        ("SF-VI111", "Door stations"),
        ("HWN-2108MH-8P", "Recorders"),
        ("SMA-VIPTS1-700407", "Indoor stations"),
        ("DS-K0000", "Other devices"),
    ],
)
def test_a_model_goes_to_the_section_of_its_longest_prefix(model: str, title: str) -> None:
    """The section of its longest prefix, in any case; else the section of its brand; else the rest.

    A DS-2CE goes to the recorders, not to the other cameras of DS-2.
    """
    assert group_of(model) == Group(title)


@pytest.mark.parametrize("group", GROUPS, ids=str)
def test_each_kind_has_its_parts_in_order(group: Group) -> None:
    """A kind's section has its five parts, and those only it has, in their order, and no other."""
    names = list(SECTIONS)
    names[1:1] = EXTRA_SECTIONS.get(group.title, ())
    assert parts(group) == [f"{group.title}: {part(name)}" for name in names]


@pytest.mark.parametrize("rule", KNOWN_RULES, ids=lambda rule: rule.match.model or rule.match.device_type)
def test_each_rule_is_in_the_section_of_its_device(rule: Rule) -> None:
    """The rules of the section of the device a rule was seen on name it, its firmware and what it sets.

    Its model as written, its firmware as whole versions, and each behaviour it sets with its value.
    A rule for a deviceType only (VIS) is in the section of the kind of that deviceType, by its name.
    """
    name, group = named(rule)
    firmware = firmware_of(rule)
    found = [
        row
        for row in rows(sections(group)["Rules"])
        if name in row["Model"] and all(names_version(row["Firmware"], version) for version in firmware)
    ]
    assert found, f"the rules of {group} do not name {name}, {' '.join(firmware)}"
    assert [change for change in changes_of(rule) if change not in found[0]["What changes"]] == []


def test_each_row_of_the_rules_is_a_rule() -> None:
    """The Rules tables hold one row per rule of KNOWN_RULES, each naming the model or deviceType of one."""
    found = rules_rows()
    assert len(found) == len(KNOWN_RULES)
    known = {rule.match.model or rule.match.device_type for rule in KNOWN_RULES}
    assert [row["Model"] for _, row in found if not set(CODE.findall(row["Model"])) & known] == []


def profiles_of(group: Group) -> list[tuple[Path, dict[str, str]]]:
    """Return the rows of a kind's test data, each with the profile it links."""
    found: list[tuple[Path, dict[str, str]]] = []
    for row in rows(sections(group)["Test data"]):
        (target,) = targets([row["Profile"]])
        assert relative(target), f"a profile is a file of the repository: {target}"
        found.append((resolve(target)[0], row))
    return found


def all_profiles() -> list[str]:
    """Return every profile of tests/fakes/fixtures: those captured here, then those of the reports."""
    return [*captured_profiles(), *report_profiles()]


def test_each_profile_is_the_test_data_of_one_kind() -> None:
    """Every profile of tests/fakes/fixtures, and of its reports/, is a row of the test data of one kind."""
    linked = Counter(path for group in GROUPS for path, _ in profiles_of(group))
    files = sorted(file_of(profile) for profile in all_profiles())
    assert {file.name: linked[file] for file in files} == {file.name: 1 for file in files}
    assert sorted(linked) == files


@pytest.mark.parametrize("group", GROUPS, ids=str)
def test_each_row_of_the_test_data_says_who_its_profile_is(group: Group) -> None:
    """A row names its profile's file, model and firmware, and the start of its uid, as the profile does."""
    written = [(row["Profile"], row["Model"], row["Firmware"], row["UID"]) for _, row in profiles_of(group)]
    expected = [
        (
            f"[`{file.name}`]({file.relative_to(ROOT).as_posix()})",
            stored.model,
            stored.firmware,
            f"`{stored.uid[:UID_SHOWN]}`",
        )
        for file, _ in profiles_of(group)
        if (stored := load(file))
    ]
    assert written == expected


@pytest.mark.parametrize("profile", report_profiles(), ids=lambda profile: profile.rsplit("/", 1)[-1])
def test_a_report_profile_is_in_the_section_of_its_model(profile: str) -> None:
    """The profile of a report is in the test data of the section the index gives its model.

    The profiles captured here are left out: their models were anonymized (DS-0000…).
    """
    file = file_of(profile)
    holding = [group for group in GROUPS if file in {path for path, _ in profiles_of(group)}]
    assert holding == [group_of(load(file).model)]


def test_every_link_resolves() -> None:
    """Every relative link leads to a file or folder of the repository, and its anchor to a heading there."""
    links = [target for target in targets(prose(PAGE)) if relative(target)]
    assert links
    assert [target for target in links if not leads_somewhere(target)] == []


@pytest.mark.parametrize("group", GROUPS, ids=str)
def test_every_report_is_an_issue_of_the_library_with_its_profile(group: Group) -> None:
    """Each report was received in an issue of the library, and its model and firmware have a profile there.

    A Reports table holds only those: what other projects' issues recorded is in the test data alone, and
    the issue a profile came from is kept outside the repository, with its report. Without any, the part
    says there is none yet.
    """
    lines = sections(group)["Reports"]
    reports = rows(lines)
    assert reports or any(line.startswith("None yet") for line in lines)
    unlinked = [
        report["Model"]
        for report in reports
        if not any(LIBRARY_ISSUE.fullmatch(target) for target in targets([report["Report"]]))
    ]
    assert unlinked == []
    devices = {(row["Model"], row["Firmware"]) for _, row in profiles_of(group)}
    assert [
        report["Model"] for report in reports if (report["Model"], report["Firmware"]) not in devices
    ] == []


def test_no_address_mac_or_e_mail_is_written() -> None:
    """No address but loopback and those for documentation, no MAC address but those, no e-mail nor handle."""
    text = PAGE.read_text(encoding="utf-8")
    addresses = [address for written in IPV4.findall(text) if (address := ipv4(written)) is not None]
    assert [str(address) for address in addresses if not any(address in net for net in DOCUMENTATION)] == []
    addresses6 = [found for written in IPV6.findall(text) if (found := ipv6(written)) is not None]
    assert [str(address) for address in addresses6 if address not in DOCUMENTATION_IPV6] == []
    macs = [mac for mac in MAC.findall(text) if not mac_digits(mac).startswith(DOCUMENTATION_MAC)]
    assert macs == []
    assert EMAIL.findall(text) == []
    assert HANDLE.findall(without_code(text)) == []


READMES: Final = sorted(ROOT.glob("README*.md"))
"""The README and its translations, each of which repeats the devices tried under what it reaches."""
CONFIRMED_LINK: Final = "https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#devices-tried"


@pytest.mark.parametrize("readme", READMES, ids=lambda path: path.name)
def test_each_readme_repeats_the_devices_tried(readme: Path) -> None:
    """Each README lists the devices tried in the same order, each word in its language, then links them."""
    lines = readme.read_text(encoding="utf-8").splitlines()
    link = next(number for number, line in enumerate(lines) if CONFIRMED_LINK in line)
    end = link - 1
    start = end
    while lines[start - 1].startswith("|"):
        start -= 1
    listed = [cells(line) for line in lines[start + 2 : end]]
    devices = rows(line for line in confirmed() if line.startswith("|"))
    assert [(model.split(" (", 1)[0], firmware) for model, firmware, _ in listed] == [
        (row["Model"].split(" (", 1)[0], row["Firmware"]) for row in devices
    ]
    words = {(row["Tried on a real device"], said) for row, (_, _, said) in zip(devices, listed, strict=True)}
    assert len(words) == len({word for word, _ in words}) == len({said for _, said in words})
