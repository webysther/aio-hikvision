"""Write the device tables of DEVICES.md and of every README from the profiles and the devices confirmed.

Run from anywhere::

    python scripts/device_tables.py           # rewrite the tables
    python scripts/device_tables.py --check   # write nothing; exit 1 naming each file out of date

The tables change whenever a profile is added to ``tests/fakes/fixtures/reports`` or a project built on
the library confirms a device, so they are written from those, never by hand. Each one sits between two
HTML comments the script owns, ``<!-- device_tables.py: <region> -->`` and ``<!-- /device_tables.py -->``;
the text around them stays as it is written.

- DEVICES.md, "Tested devices": a row per model and firmware, of the devices confirmed
  (``scripts/assets/devices_confirmed.json``) and of the profiles of real devices (the models made up,
  ``DS-0000…``, left out). A confirmed device and a profile, or two confirmed devices, of the same model
  and the same firmware, or one firmware the other and its build (``V3.7.3`` and ``V3.7.3 build
  260915``), are one row, showing the longer firmware. Yes when a project confirms it, else Partial.
  Rows by kind, as the Supported devices table orders the kinds, then model (case left out), then
  firmware.
- DEVICES.md, "<Section>: test data": a row per profile of the section, those captured here first, by
  file name, then those of the reports by model (case left out), firmware and uid.
- Each README*.md: the tested devices again, in the README's language, then the line that links them in
  DEVICES.md. The header of their last column is the one of the table of what it reaches, just above.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

ROOT: Final = Path(__file__).resolve().parents[1]
"""The repository: the tables and their sources are found from it."""
FIXTURES: Final = Path("tests/fakes/fixtures")
"""The profiles captured here, from the repository; those made from device reports are in ``reports/``."""
REPORTS: Final = FIXTURES / "reports"
CONFIRMED: Final = Path("scripts/assets/devices_confirmed.json")
"""The devices the projects built on the library confirm in their READMEs, as they write them."""
DEVICES_PAGE: Final = Path("DEVICES.md")
README_GLOB: Final = "README*.md"

MADE_UP: Final = "DS-0000"
"""How the models made up for the profiles captured here start (a camera's, a recorder's): no real device."""
MADE_UP_SECTIONS: Final = {"DS-0000CAM": "Cameras", "DS-0000NVR": "Recorders"}
"""The section of the test data of each made-up model, by the start its capture gave it."""
UID_SHOWN: Final = 8
"""How many hex digits of a profile's uid its row shows, as its file's name ends with them."""
BUILD: Final = " build "
"""What joins a firmware's version and its build, as devices write it: ``V3.7.3 build 260915``."""

MARKER: Final = "<!-- device_tables.py: {region} -->"
"""The line before a table the script writes."""
END_MARKER: Final = "<!-- /device_tables.py -->"
"""The line after it."""
TESTED_REGION: Final = "tested devices"
TEST_DATA_REGION: Final = "{section} test data"
"""The region of a section's test data, its section in lower case: ``cameras test data``."""

TESTED: Final = "Tested"
"""The header of the column that says whether a device was tested, in DEVICES.md."""
YES: Final = "Yes"
PARTIAL: Final = "Partial"
DEVICES_URL: Final = "https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#tested-devices"
"""Where the READMEs link the tested devices: absolute, as the README is also the PyPI page."""


@dataclass(frozen=True, slots=True)
class Kind:
    """A kind of device of the Supported devices table, and the models that are of it."""

    name: str
    """Its name, as the Supported devices table writes it."""
    section: str
    """The section of DEVICES.md that holds it, whose test data has its profiles."""
    prefixes: tuple[str, ...]
    """How its models start, as the index of DEVICES.md says."""


KINDS: Final = (
    Kind("Network cameras", "Cameras", ("DS-2CD", "iDS-2CD", "DS-I")),
    Kind("PTZ cameras", "Cameras", ("DS-2D", "DS-2SE", "DS-2SC", "PTZ-")),
    Kind("Thermal cameras", "Cameras", ("DS-2T",)),
    Kind("Recorders (NVR, DVR)", "Recorders", ("DS-7", "iDS-7", "HWN-", "NVR-", "ERI-K", "N46")),
    Kind("Door stations", "Door stations", ("DS-KD", "DS-KV", "VDM")),
    Kind("Indoor stations", "Indoor stations", ("DS-KH",)),
    Kind("Alarm panels (AX PRO, AX Hub)", "Other devices", ("DS-PWA", "DS-PHA")),
    Kind("Access control", "Other devices", ("DS-K1T",)),
)
"""The kinds, in the order of the Supported devices table, which the tested devices keep."""
SECTIONS: Final = ("Cameras", "Recorders", "Door stations", "Indoor stations", "Other devices")
"""The sections of the kinds in DEVICES.md, each with its test data, in the page's order."""


@dataclass(frozen=True, slots=True)
class Language:
    """How a README writes the tested devices."""

    model: str
    firmware: str
    yes: str
    partial: str
    link: str
    """The line after the table, ``{url}`` where it links the tested devices of DEVICES.md."""


LANGUAGES: Final = {
    "en": Language(
        "Model", "Firmware", "Yes", "Partial", "Where each one comes from: [Tested devices]({url})."
    ),
    "ar": Language(
        "الطراز", "البرنامج الثابت", "نعم", "جزئيًا", "من أين جاء كل منها: [الأجهزة المُختبَرة]({url})."
    ),
    "de": Language("Modell", "Firmware", "Ja", "Teilweise", "Woher jedes stammt: [Getestete Geräte]({url})."),
    "es": Language(
        "Modelo", "Firmware", "Sí", "Parcial", "De dónde viene cada uno: [Dispositivos probados]({url})."
    ),
    "fr": Language("Modèle", "Firmware", "Oui", "Partiel", "D'où vient chacun : [Appareils testés]({url})."),
    "it": Language(
        "Modello", "Firmware", "Sì", "Parziale", "Da dove viene ciascuno: [Dispositivi testati]({url})."
    ),
    "pt-BR": Language(
        "Modelo", "Firmware", "Sim", "Parcial", "De onde vem cada um: [Dispositivos testados]({url})."
    ),
    "ru": Language(
        "Модель", "Прошивка", "Да", "Частично", "Откуда каждое: [Протестированные устройства]({url})."
    ),
    "zh-CN": Language("型号", "固件", "是", "部分", "每台设备的来源：[已测试的设备]({url})。"),  # noqa: RUF001  # Chinese punctuation
}
"""Each README's language, by the code its file name carries (``README.pt-BR.md``; ``en`` for none)."""
ENGLISH: Final = "en"
"""The language of README.md and DEVICES.md, which every note of a confirmed device has."""


class TablesError(Exception):
    """The sources or a file cannot make the tables: what to fix is in the message."""


@dataclass(frozen=True, slots=True)
class Project:
    """A project built on the library that confirms devices in its README."""

    name: str
    url: str
    """The section of its README that lists them."""

    @property
    def link(self) -> str:
        """Return the project as a Markdown link to that section."""
        return f"[{self.name}]({self.url})"


@dataclass(frozen=True, slots=True)
class Confirmed:
    """A device a project confirms, as it writes it."""

    project: Project
    model: str
    firmware: str
    note: dict[str, str] | None = None
    """What the model is, when its name does not say it, in each README's language."""


@dataclass(frozen=True, slots=True)
class Profile:
    """A profile of the test data: who its device is, and its file."""

    file: Path
    """From the repository: ``tests/fakes/fixtures/reports/<model>_<uid8>.json``."""
    uid: str
    model: str
    firmware: str

    @property
    def captured(self) -> bool:
        """Tell whether it was captured here, not made from a device report."""
        return self.file.parent == FIXTURES

    @property
    def made_up(self) -> bool:
        """Tell whether its model was made up: no real device stands behind it."""
        return self.model.startswith(MADE_UP)


@dataclass(slots=True)
class Tested:
    """A row of the tested devices: a model and firmware, and what stands for it."""

    kind: Kind
    model: str
    firmware: str
    note: dict[str, str] | None = None
    projects: list[Project] = field(default_factory=list)
    """The projects that confirm it, in the order of the data file."""
    profiled: bool = False
    """Whether a profile of the test data stands for it."""

    @property
    def confirmed(self) -> bool:
        """Tell whether a project confirms it (Yes), not only the test data (Partial)."""
        return bool(self.projects)

    def takes(self, model: str, firmware: str) -> bool:
        """Tell whether a device of this model and firmware is this row."""
        return model == self.model and same_firmware(firmware, self.firmware)

    def merge(self, firmware: str) -> None:
        """Keep the longer of two firmwares that are the same one: the one that names its build."""
        if len(firmware) > len(self.firmware):
            self.firmware = firmware


def same_firmware(first: str, second: str) -> bool:
    """Tell whether two firmwares are one: equal, or one the other and its build."""
    return first == second or first.startswith(second + BUILD) or second.startswith(first + BUILD)


def kind_of(model: str, where: str) -> Kind:
    """Return the kind of a model by its longest prefix; ``where`` says where the model was read."""
    matches = [(len(prefix), kind) for kind in KINDS for prefix in kind.prefixes if model.startswith(prefix)]
    if not matches:
        msg = f"{model} ({where}) is of no kind: add its prefix to a kind of KINDS in {Path(__file__).name}"
        raise TablesError(msg)
    return max(matches, key=lambda match: match[0])[1]


def section_of(profile: Profile) -> str:
    """Return the section whose test data holds a profile: its kind's, or its made-up model's."""
    if not profile.made_up:
        return kind_of(profile.model, profile.file.as_posix()).section
    for start, section in MADE_UP_SECTIONS.items():
        if profile.model.startswith(start):
            return section
    where = profile.file.as_posix()
    msg = f"{profile.model} ({where}) is a made-up model of no section: add its start to MADE_UP_SECTIONS"
    raise TablesError(msg)


def slug(heading: str) -> str:
    """Return the anchor GitHub makes of a heading: lower case, punctuation but - out, spaces to -."""
    return re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")


def data_anchor(section: str) -> str:
    """Return the anchor of a section's test data in DEVICES.md."""
    return slug(f"{section}: test data")


# The sources


def read_profiles(root: Path) -> list[Profile]:
    """Return every profile of the test data, those captured here and those of the reports."""
    files = [*sorted((root / FIXTURES).glob("*.json")), *sorted((root / REPORTS).glob("*.json"))]
    profiles: list[Profile] = []
    for file in files:
        data = json.loads(file.read_text(encoding="utf-8"))
        where = file.relative_to(root)
        profiles.append(
            Profile(
                where,
                string_at(data, "uid", where),
                string_at(data, "model", where),
                string_at(data, "firmware", where),
            )
        )
    return profiles


def string_at(data: object, key: str, where: object) -> str:
    """Return the text a JSON object holds at a key; raise saying where when it holds none."""
    value = data.get(key) if isinstance(data, dict) else None
    if not isinstance(value, str) or not value:
        msg = f"{where}: {key} is not a text"
        raise TablesError(msg)
    return value


def note_of(device: dict[str, object], where: str) -> dict[str, str] | None:
    """Return a confirmed device's note in each README's language, None for none."""
    note = device.get("note")
    if note is None:
        return None
    if not isinstance(note, dict) or set(note) != set(LANGUAGES):
        msg = f"{where}: note is an object with a text in each language: {', '.join(LANGUAGES)}"
        raise TablesError(msg)
    return {language: string_at(note, language, f"{where} note") for language in LANGUAGES}


def read_confirmed(root: Path) -> list[Confirmed]:
    """Return the devices the projects confirm, in the order of the data file."""
    data = json.loads((root / CONFIRMED).read_text(encoding="utf-8"))
    projects = data.get("projects") if isinstance(data, dict) else None
    if not isinstance(projects, list):
        msg = f"{CONFIRMED}: projects is not a list"
        raise TablesError(msg)
    confirmed: list[Confirmed] = []
    for number, entry in enumerate(projects):
        where = f"{CONFIRMED} project {number}"
        project = Project(string_at(entry, "name", where), string_at(entry, "url", where))
        devices = entry.get("devices") if isinstance(entry, dict) else None
        if not isinstance(devices, list) or not devices:
            msg = f"{where}: devices is not a list of devices"
            raise TablesError(msg)
        for index, device in enumerate(devices):
            at = f"{where} device {index}"
            if not isinstance(device, dict):
                msg = f"{at}: not an object"
                raise TablesError(msg)
            confirmed.append(
                Confirmed(
                    project,
                    string_at(device, "model", at),
                    string_at(device, "firmware", at),
                    note_of(device, at),
                )
            )
    return confirmed


# The rows


def tested_devices(confirmed: Iterable[Confirmed], profiles: Iterable[Profile]) -> list[Tested]:
    """Return the tested devices: those confirmed and the profiles, each model and firmware once."""
    rows: list[Tested] = []
    for device in confirmed:
        row = next((row for row in rows if row.takes(device.model, device.firmware)), None)
        if row is None:
            kind = kind_of(device.model, f"{CONFIRMED}, {device.project.name}")
            row = Tested(kind, device.model, device.firmware, device.note)
            rows.append(row)
        row.merge(device.firmware)
        row.note = row.note or device.note
        if device.project not in row.projects:
            row.projects.append(device.project)
    for profile in profiles:
        if profile.made_up:
            continue
        row = next((row for row in rows if row.takes(profile.model, profile.firmware)), None)
        if row is None:
            row = Tested(kind_of(profile.model, profile.file.as_posix()), profile.model, profile.firmware)
            rows.append(row)
        row.merge(profile.firmware)
        row.profiled = True
    return sorted(rows, key=lambda row: (KINDS.index(row.kind), row.model.lower(), row.model, row.firmware))


def section_profiles(profiles: Iterable[Profile], section: str) -> list[Profile]:
    """Return the profiles of a section's test data: those captured here, then those of the reports."""
    found = [profile for profile in profiles if section_of(profile) == section]
    return sorted(
        found,
        key=lambda profile: (
            not profile.captured,
            profile.file.name if profile.captured else "",
            profile.model.lower(),
            profile.model,
            profile.firmware,
            profile.uid,
        ),
    )


def table(header: Sequence[str], rows: Iterable[Sequence[str]]) -> list[str]:
    """Return the lines of a Markdown table."""
    return [
        "| " + " | ".join(header) + " |",
        "|" + "---|" * len(header),
        *("| " + " | ".join(row) + " |" for row in rows),
    ]


def tested_table(rows: Iterable[Tested]) -> list[str]:
    """Return the tested devices as DEVICES.md lists them, each with what stands for it."""
    lines: list[tuple[str, ...]] = []
    for row in rows:
        source = [project.link for project in row.projects]
        if row.profiled:
            source.append(f"[test data](#{data_anchor(row.kind.section)})")
        word = YES if row.confirmed else PARTIAL
        lines.append((row.kind.name, model_cell(row, ENGLISH), row.firmware, word, "; ".join(source)))
    return table(("Kind", "Model", "Firmware", TESTED, "Source"), lines)


def model_cell(row: Tested, language: str) -> str:
    """Return a row's model, with its note in a language when it has one."""
    return f"{row.model} ({row.note[language]})" if row.note else row.model


def profiles_table(profiles: Iterable[Profile]) -> list[str]:
    """Return a section's test data: each profile's file, model, firmware and the start of its uid."""
    return table(
        ("Profile", "Model", "Firmware", "UID"),
        (
            (
                f"[`{profile.file.name}`]({profile.file.as_posix()})",
                profile.model,
                profile.firmware,
                f"`{profile.uid[:UID_SHOWN]}`",
            )
            for profile in profiles
        ),
    )


def readme_table(rows: Iterable[Tested], language: str, header: str) -> list[str]:
    """Return the tested devices as a README lists them, in its language, then the line that links them."""
    words = LANGUAGES[language]
    lines = table(
        (words.model, words.firmware, header),
        (
            (model_cell(row, language), row.firmware, words.yes if row.confirmed else words.partial)
            for row in rows
        ),
    )
    return [*lines, "", words.link.format(url=DEVICES_URL)]


# The files


def language_of(readme: Path) -> str:
    """Return the language of a README by its file name: ``README.pt-BR.md`` is ``pt-BR``."""
    code = readme.name.removeprefix("README").removesuffix(".md").removeprefix(".") or ENGLISH
    if code not in LANGUAGES:
        msg = f"{readme.name}: no language {code} in LANGUAGES of {Path(__file__).name}"
        raise TablesError(msg)
    return code


def region(lines: list[str], name: str, where: Path) -> tuple[int, int]:
    """Return the lines of a region's markers; raise when one is missing or the region is there twice."""
    start = MARKER.format(region=name)
    starts = [number for number, line in enumerate(lines) if line.strip() == start]
    if len(starts) != 1:
        msg = f"{where}: {len(starts)} lines {start}, one expected"
        raise TablesError(msg)
    end = next(
        (number for number in range(starts[0] + 1, len(lines)) if lines[number].strip() == END_MARKER), None
    )
    if end is None:
        msg = f"{where}: no {END_MARKER} after {start}"
        raise TablesError(msg)
    return starts[0], end


def replace(lines: list[str], name: str, content: list[str], where: Path) -> list[str]:
    """Return the lines with a region holding the content, a blank line around it."""
    start, end = region(lines, name, where)
    return [*lines[: start + 1], "", *content, "", *lines[end:]]


def header_above(lines: list[str], start: int, where: Path) -> str:
    """Return the header of the last column of the table just above a line: what it reaches."""
    number = start - 1
    while number >= 0 and not lines[number].startswith("|"):
        number -= 1
    while number > 0 and lines[number - 1].startswith("|"):
        number -= 1
    if number < 0:
        msg = f"{where}: no table above {MARKER.format(region=TESTED_REGION)}"
        raise TablesError(msg)
    return lines[number].strip().strip("|").split("|")[-1].strip()


def devices_page(text: str, rows: list[Tested], profiles: list[Profile]) -> str:
    """Return DEVICES.md with its tables written."""
    lines = replace(text.split("\n"), TESTED_REGION, tested_table(rows), DEVICES_PAGE)
    for section in SECTIONS:
        name = TEST_DATA_REGION.format(section=section.lower())
        lines = replace(lines, name, profiles_table(section_profiles(profiles, section)), DEVICES_PAGE)
    return "\n".join(lines)


def readme(text: str, rows: list[Tested], path: Path) -> str:
    """Return a README with its tested devices written."""
    lines = text.split("\n")
    start, _ = region(lines, TESTED_REGION, path)
    header = header_above(lines, start, path)
    return "\n".join(replace(lines, TESTED_REGION, readme_table(rows, language_of(path), header), path))


def written(root: Path) -> dict[Path, str]:
    """Return what each file holds with its tables written, by its path from the repository."""
    profiles = read_profiles(root)
    rows = tested_devices(read_confirmed(root), profiles)
    files = {DEVICES_PAGE: devices_page((root / DEVICES_PAGE).read_text(encoding="utf-8"), rows, profiles)}
    for path in sorted(root.glob(README_GLOB)):
        name = path.relative_to(root)
        files[name] = readme(path.read_text(encoding="utf-8"), rows, name)
    return files


def stale(root: Path) -> list[Path]:
    """Return the files whose tables are not those the sources make."""
    return [path for path, text in written(root).items() if (root / path).read_text(encoding="utf-8") != text]


def write(root: Path) -> list[Path]:
    """Write the tables into every file whose tables are out of date; return those files."""
    changed: list[Path] = []
    for path, text in written(root).items():
        if (root / path).read_text(encoding="utf-8") != text:
            (root / path).write_text(text, encoding="utf-8")
            changed.append(path)
    return changed


def main(argv: Sequence[str] | None = None) -> int:
    """Write the tables, or with ``--check`` tell which files are out of date."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--check", action="store_true", help="write nothing; exit 1 when a file is out of date"
    )
    parser.add_argument("--root", type=Path, default=ROOT, help=argparse.SUPPRESS)
    arguments = parser.parse_args(argv)
    try:
        changed = stale(arguments.root) if arguments.check else write(arguments.root)
    except TablesError as error:
        print(error, file=sys.stderr)  # noqa: T201  # a command of the terminal
        return 2
    for path in changed:
        verb = "out of date (run python scripts/device_tables.py)" if arguments.check else "written"
        print(f"{path}: {verb}")  # noqa: T201  # a command of the terminal
    return 1 if arguments.check and changed else 0


if __name__ == "__main__":
    sys.exit(main())
