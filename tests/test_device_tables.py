"""Tests of scripts/device_tables.py: the device tables of DEVICES.md and the READMEs are those it writes.

A profile added to the test data or a device confirmed by a project changes the tables: CI fails until the
script has written them again. Its rules are checked on their own: which devices make one row, the kind of a
model by its longest prefix, and what it refuses.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

import pytest

from tests.scripts import load_script

if TYPE_CHECKING:
    from types import ModuleType

ROOT: Final = Path(__file__).resolve().parent.parent
TRANSLATIONS: Final = Path("assets/readme")
"""Where the READMEs of the other languages are."""
BRIDGE: Final = {"name": "Bridge", "url": "https://example.com/bridge#tested"}
"""A project that confirms devices, made up for the tests."""
STATION: Final = {"name": "Station", "url": "https://example.com/station#supported"}


@pytest.fixture(scope="module")
def script() -> ModuleType:
    """Return the script, imported by path."""
    module: ModuleType = load_script("device_tables")
    return module


def project(script: ModuleType, data: dict[str, str]) -> Any:  # noqa: ANN401  # a class of the script
    """Return a project of the script from its JSON object."""
    return script.Project(data["name"], data["url"])


def profile(script: ModuleType, model: str, firmware: str, uid: str = "ab" * 32) -> Any:  # noqa: ANN401
    """Return a profile of the reports of a model and firmware."""
    file = script.REPORTS / f"{model.replace('/', '-')}_{uid[:8]}.json"
    return script.Profile(file, uid, model, firmware)


def test_the_tables_are_up_to_date(script: ModuleType) -> None:
    """DEVICES.md and every README hold the tables the profiles and the devices confirmed make."""
    stale = [path.as_posix() for path in script.stale(ROOT)]
    assert stale == [], f"out of date: {', '.join(stale)}; run python scripts/device_tables.py"


def test_the_check_exits_0_on_the_repository(script: ModuleType) -> None:
    """The check of CI writes nothing and passes on the repository."""
    assert script.main(["--check"]) == 0


@pytest.mark.parametrize(
    ("first", "second", "same"),
    [
        ("V3.7.3", "V3.7.3", True),
        ("V3.7.3", "V3.7.3 build 260915", True),
        ("V3.7.3 build 260915", "V3.7.3", True),
        ("V3.7.3", "V3.7.30 build 260915", False),
        ("V3.7.3 build 250101", "V3.7.3 build 260915", False),
        ("V3.7", "V3.7.3", False),
    ],
)
def test_a_firmware_and_its_build_are_one(script: ModuleType, first: str, second: str, same: bool) -> None:
    """Two firmwares are one when equal or when one is the other and its build."""
    assert script.same_firmware(first, second) is same


def test_a_model_is_one_row_with_its_firmwares(script: ModuleType) -> None:
    """A model is one row: a firmware and the same with its build are one, the longer kept, each once.

    It is Yes when a project confirms one of its firmwares, its source every such project then the
    test data; the made-up models are left out.
    """
    station, bridge = project(script, STATION), project(script, BRIDGE)
    confirmed = [
        script.Confirmed(station, "DS-KD8003-IME1(B)", "V3.7.3"),
        script.Confirmed(bridge, "DS-KD8003-IME1(B)", "V3.7.3 build 260915"),
        script.Confirmed(bridge, "DS-KV6113-PE1(C)", "V3.7.0"),
    ]
    profiles = [
        profile(script, "DS-KD8003-IME1(B)", "V3.7.3 build 260915"),
        profile(script, "DS-KD8003-IME1(B)", "V3.7.1 build 250929"),
        profile(script, "DS-KV6113-PE1(C)", "V2.2.57 build 230110"),
        profile(script, "DS-KV9503-WBE1", "V2.3.13 build 240904"),
        profile(script, "DS-0000CAM-G2A", "V1.0.0 build 260101"),
    ]
    rows = script.tested_devices(confirmed, profiles)
    found = [(row.model, row.by_version(), [p.name for p in row.projects], row.profiled) for row in rows]
    assert found == [
        ("DS-KD8003-IME1(B)", ["V3.7.1 build 250929", "V3.7.3 build 260915"], ["Station", "Bridge"], True),
        ("DS-KV6113-PE1(C)", ["V2.2.57 build 230110", "V3.7.0"], ["Bridge"], True),
        ("DS-KV9503-WBE1", ["V2.3.13 build 240904"], [], True),
    ]
    lines = script.tested_table(rows)
    assert lines[2] == (
        r"| Door stations | DS-KD8003-IME1(B) | V3.7.1 build 250929 \| V3.7.3 build 260915 | Yes"
        " | [Station](https://example.com/station#supported); [Bridge](https://example.com/bridge#tested);"
        " [test data](#door-stations-test-data) |"
    )
    assert lines[4] == (
        "| Door stations | DS-KV9503-WBE1 | V2.3.13 build 240904 | Partial"
        " | [test data](#door-stations-test-data) |"
    )


def test_the_firmwares_go_by_version_as_numbers(script: ModuleType) -> None:
    """A model's firmwares are ordered by the numbers of their version: V2.3.5 before V2.3.13."""
    profiles = [
        profile(script, "DS-KV9503-WBE1", "V2.3.13 build 250407"),
        profile(script, "DS-KV9503-WBE1", "V2.3.5 build 230906"),
        profile(script, "DS-KV9503-WBE1", "V2.3.13 build 240904"),
    ]
    (row,) = script.tested_devices([], profiles)
    assert row.by_version() == ["V2.3.5 build 230906", "V2.3.13 build 240904", "V2.3.13 build 250407"]
    assert row.versions() == ["V2.3.5", "V2.3.13"]


def test_the_rows_go_by_kind_then_model(script: ModuleType) -> None:
    """The kinds keep the order of the Supported devices table; the models ignore case."""
    profiles = [
        profile(script, "DS-KH6320-WTE1", "V2.2.20"),
        profile(script, "iDS-7204HUHI-M1/E", "V4.75.011"),
        profile(script, "DS-7608NI-I2", "V4.31.108"),
        profile(script, "DS-2CD2132F-IS", "V5.2.5"),
        profile(script, "N46PCK", "V4.30.216"),
    ]
    rows = script.tested_devices([], profiles)
    assert [row.model for row in rows] == [
        "DS-2CD2132F-IS",
        "DS-7608NI-I2",
        "iDS-7204HUHI-M1/E",
        "N46PCK",
        "DS-KH6320-WTE1",
    ]


def test_the_devices_by_version(script: ModuleType) -> None:
    """By kind, then version as numbers, builds left out, the models of each in one cell, case left out."""
    profiles = [
        profile(script, "DS-PWA64-L-WE", "V1.2.9 build 230711"),
        profile(script, "DS-PWA64-L-WE", "V1.2.9 build 240516"),
        profile(script, "ds-PWA48-E-WB", "V1.2.9 build 240621"),
        profile(script, "DS-PWA48-M-WB", "V1.2.51 build 220309"),
        profile(script, "DS-PWA48-E-WB", "V1.3.0 build 241205"),
        profile(script, "DS-KV9503-WBE1", "V2.3.13 build 240904"),
    ]
    lines = script.versions_table(script.tested_devices([], profiles))
    assert lines == [
        "| Kind | Firmware | Models |",
        "|---|---|---|",
        "| Door stations | V2.3.13 | DS-KV9503-WBE1 |",
        r"| Alarm panels (AX PRO, AX Hub) | V1.2.9 | ds-PWA48-E-WB \| DS-PWA64-L-WE |",
        "| Alarm panels (AX PRO, AX Hub) | V1.2.51 | DS-PWA48-M-WB |",
        "| Alarm panels (AX PRO, AX Hub) | V1.3.0 | DS-PWA48-E-WB |",
    ]


@pytest.mark.parametrize(
    ("model", "kind"),
    [
        ("DS-2CD2347G3-LIS2UY/SL", "Network cameras"),
        ("DS-2DE5425IW-AE(T5)(B)", "PTZ cameras"),
        ("DS-2TD1228-2/QA", "Thermal cameras"),
        ("iDS-7208HQHI-M1(A)/S(C)", "Recorders (NVR, DVR)"),
        ("DS-KD-TDM", "Door stations"),
        ("DS-K1T341AM", "Access control"),
        ("DS-PWA64-L-WE", "Alarm panels (AX PRO, AX Hub)"),
    ],
)
def test_a_model_is_of_the_kind_of_its_longest_prefix(script: ModuleType, model: str, kind: str) -> None:
    """The longest prefix decides: a DS-2DE is a PTZ camera, not another DS-2."""
    assert script.kind_of(model, "test").name == kind


def test_the_longest_prefix_wins(script: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    """A prefix inside a longer one of another kind leaves the model to the longer."""
    kinds = (
        script.Kind("Short", "Cameras", ("DS-2",), "`hik.camera`"),
        script.Kind("Long", "Cameras", ("DS-2CD",), "`hik.camera`"),
    )
    monkeypatch.setattr(script, "KINDS", kinds)
    assert script.kind_of("DS-2CD2132F-IS", "test").name == "Long"
    assert script.kind_of("DS-2X", "test").name == "Short"
    assert script.kind_of("ds-2cd2132f-is", "test").name == "Long"  # in any case, as the index


def test_a_model_of_no_kind_is_refused(script: ModuleType) -> None:
    """A model no prefix takes is an error that names it, where it was read, and where to add it."""
    with pytest.raises(
        script.TablesError, match=r"XYZ-100 \(a file\) is of no kind: add its prefix to a kind"
    ):
        script.kind_of("XYZ-100", "a file")


def test_a_made_up_model_of_no_section_is_refused(script: ModuleType) -> None:
    """A made-up model must have a section among MADE_UP_SECTIONS."""
    made_up = script.Profile(script.FIXTURES / "other.json", "ab" * 32, "DS-0000ABC", "V1.0.0")
    with pytest.raises(script.TablesError, match="MADE_UP_SECTIONS"):
        script.section_of(made_up)


def copy_repository(tmp_path: Path) -> Path:
    """Copy what the script reads and writes into a folder of the test."""
    shutil.copy(ROOT / "DEVICES.md", tmp_path / "DEVICES.md")
    shutil.copy(ROOT / "README.md", tmp_path / "README.md")
    shutil.copytree(ROOT / TRANSLATIONS, tmp_path / TRANSLATIONS)
    shutil.copytree(ROOT / "tests/fakes/fixtures", tmp_path / "tests/fakes/fixtures")
    (tmp_path / "scripts/assets").mkdir(parents=True)
    shutil.copy(ROOT / "scripts/assets/devices_confirmed.json", tmp_path / "scripts/assets")
    return tmp_path


def test_a_stale_table_is_found_and_written(
    script: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A device confirmed but not in the tables makes the check fail naming each file; a run writes them."""
    root = copy_repository(tmp_path)
    confirmed = root / "scripts/assets/devices_confirmed.json"
    data = json.loads(confirmed.read_text(encoding="utf-8"))
    data["projects"][0]["devices"].append({"model": "DS-KH9510-WTE1", "firmware": "V2.0.0"})
    confirmed.write_text(json.dumps(data), encoding="utf-8")
    before = (root / "README.md").read_text(encoding="utf-8")

    assert script.main(["--check", "--root", str(root)]) == 1
    out = capsys.readouterr().out
    assert "DEVICES.md: out of date (run python scripts/device_tables.py)" in out
    assert "assets/readme/README.pt-BR.md: out of date" in out
    assert (root / "README.md").read_text(encoding="utf-8") == before

    assert script.main(["--root", str(root)]) == 0
    assert "README.md: written" in capsys.readouterr().out
    translated = (root / "assets/readme/README.pt-BR.md").read_text(encoding="utf-8")
    assert "| DS-KH9510-WTE1 | V2.0.0 | Sim |" in translated
    assert "| Indoor stations | DS-KH9510-WTE1 | V2.0.0 | Yes |" in (root / "DEVICES.md").read_text(
        encoding="utf-8"
    )
    assert script.main(["--check", "--root", str(root)]) == 0


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda text: text.replace("<!-- device_tables.py: tested devices -->\n", ""), "0 lines"),
        (
            lambda text: text.replace("<!-- device_tables.py: cameras test data -->", "<!-- x -->"),
            "<!-- device_tables.py: cameras test data -->, one expected",
        ),
        (lambda text: text.replace("<!-- /device_tables.py -->", ""), "no <!-- /device_tables.py --> after"),
    ],
)
def test_missing_markers_are_reported(
    script: ModuleType,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    change: Any,  # noqa: ANN401  # a function of a text
    message: str,
) -> None:
    """A region without its markers stops the script, which says which file and marker."""
    root = copy_repository(tmp_path)
    page = root / "DEVICES.md"
    page.write_text(change(page.read_text(encoding="utf-8")), encoding="utf-8")
    assert script.main(["--check", "--root", str(root)]) == 2
    error = capsys.readouterr().err
    assert error.startswith("DEVICES.md: ")
    assert message in error


@pytest.mark.parametrize(
    ("data", "message"),
    [
        ([], "projects is not a list"),
        ({"projects": [{"name": "Bridge", "url": "u"}]}, "devices is not a list of devices"),
        ({"projects": [{"name": "Bridge", "url": "u", "devices": ["DS-KD"]}]}, "device 0: not an object"),
        ({"projects": [{"name": "", "url": "u", "devices": []}]}, "name is not a text"),
        (
            {"projects": [{"name": "Bridge", "url": "u", "devices": [{"model": "DS-KD", "firmware": 1}]}]},
            "firmware is not a text",
        ),
    ],
)
def test_a_malformed_data_file_is_refused(
    script: ModuleType, tmp_path: Path, data: object, message: str
) -> None:
    """The devices confirmed are checked as they are read: what is wrong, and where."""
    (tmp_path / "scripts/assets").mkdir(parents=True)
    (tmp_path / "scripts/assets/devices_confirmed.json").write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(script.TablesError, match=message):
        script.read_confirmed(tmp_path)


def test_a_readme_of_an_unknown_language_is_refused(script: ModuleType) -> None:
    """A README in a language the script does not write is an error, not an English table."""
    with pytest.raises(script.TablesError, match="no language xx"):
        script.language_of(Path("README.xx.md"))


REACH: Final = [
    "| Gerät | | Was du bekommst |",
    "|---|---|---|",
    "| [Kameras](https://example.com/DEVICES.md#cameras) | `hik.camera` | Bilder |",
    "| [Türstationen](https://example.com/DEVICES.md#door-stations) | `hik.door_station` | Türen |",
    "| [AX PRO Alarmzentralen](https://example.com/#other) | `hik.alarm_panel` | Zonen |",
    "",
    "Jede Art im Detail: [DEVICES.md](https://example.com/DEVICES.md).",
    "",
    "<!-- device_tables.py: tested devices -->",
    "old",
    "<!-- /device_tables.py -->",
]
"""A German README's table of what it reaches, the paragraph under it, and its region."""


def test_a_readme_without_a_table_above_is_refused(script: ModuleType) -> None:
    """The words of the README's table come from the table above its region: none is an error."""
    lines = ["# A README", "", "<!-- device_tables.py: tested devices -->", "", "<!-- /device_tables.py -->"]
    with pytest.raises(script.TablesError, match="no table above"):
        script.readme("\n".join(lines), [], Path("README.md"))


def test_a_readme_names_its_devices_as_its_table_of_what_it_reaches(script: ModuleType) -> None:
    """The first header and each kind's name are those of the table above, links left out.

    Its firmwares lose their builds, each version once; the other words are the script's, in the README's
    language. Those a project confirms are shown; the others are folded, the summary counting them; the
    link follows.
    """
    profiles = [
        profile(script, "DS-2DE3A400BW-DE", "V5.8.0 build 230519"),
        profile(script, "DS-PWA64-L-WE", "V1.2.9 build 230711"),
        profile(script, "DS-PWA64-L-WE", "V1.2.9 build 240516"),
        profile(script, "DS-PWA48-E-WB", "V1.3.0 build 241205"),
        profile(script, "DS-PWA48-E-WB", "V1.2.9 build 240621"),
    ]
    rows = script.tested_devices([script.Confirmed(project(script, BRIDGE), "DS-KD-TDM", "V1.0.3")], profiles)
    written = script.readme("\n".join(REACH), rows, Path("README.de.md")).split("\n")
    assert written[6:] == [
        "Jede Art im Detail: [DEVICES.md](https://example.com/DEVICES.md).",
        "",
        "<!-- device_tables.py: tested devices -->",
        "",
        "| Gerät | Modell | Firmware | Getestet |",
        "|---|---|---|---|",
        "| Türstationen | DS-KD-TDM | V1.0.3 | Ja |",
        "",
        "<details>",
        "<summary>Mehr anzeigen (3)</summary>",
        "",
        "| Gerät | Modell | Firmware | Getestet |",
        "|---|---|---|---|",
        "| Kameras | DS-2DE3A400BW-DE | V5.8.0 | Teilweise |",
        r"| AX PRO Alarmzentralen | DS-PWA48-E-WB | V1.2.9 \| V1.3.0 | Teilweise |",
        "| AX PRO Alarmzentralen | DS-PWA64-L-WE | V1.2.9 | Teilweise |",
        "",
        "</details>",
        "",
        f"Woher jedes stammt: [Getestete Geräte]({script.DEVICES_URL}). Deins funktioniert und fehlt?"
        f" [Sag es uns]({script.CONFIRM_URL}).",
        "",
        "<!-- /device_tables.py -->",
    ]


def test_a_readme_with_every_device_confirmed_folds_nothing(script: ModuleType) -> None:
    """Without a Partial device there is nothing to fold: the table of those confirmed, then the link."""
    rows = script.tested_devices([script.Confirmed(project(script, BRIDGE), "DS-KD-TDM", "V1.0.3")], [])
    written = script.readme("\n".join(REACH), rows, Path("README.de.md")).split("\n")
    assert written[8:15] == [
        "<!-- device_tables.py: tested devices -->",
        "",
        "| Gerät | Modell | Firmware | Getestet |",
        "|---|---|---|---|",
        "| Türstationen | DS-KD-TDM | V1.0.3 | Ja |",
        "",
        f"Woher jedes stammt: [Getestete Geräte]({script.DEVICES_URL}). Deins funktioniert und fehlt?"
        f" [Sag es uns]({script.CONFIRM_URL}).",
    ]


def test_every_language_names_the_tested_column_and_counts_the_devices(script: ModuleType) -> None:
    """Each README's language has the header of the column Tested and a summary that counts the Partial."""
    for language, words in script.LANGUAGES.items():
        assert words.tested, language
        assert "{count}" in words.more, language
        assert "{url}" in words.confirm, language
    assert script.LANGUAGES[script.ENGLISH].tested == script.TESTED


def test_a_readme_without_the_row_of_a_kind_is_refused(script: ModuleType) -> None:
    """A kind whose object no row of the table of what it reaches has is an error that names both."""
    rows = script.tested_devices([], [profile(script, "DS-KH6320-WTE1", "V2.2.20")])
    expected = r"README.de.md: no row of `hik.indoor_station` \(Indoor stations\)"
    with pytest.raises(script.TablesError, match=expected):
        script.readme("\n".join(REACH), rows, Path("README.de.md"))
