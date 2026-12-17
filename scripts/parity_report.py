"""Print, for hikvision and hikconnect, the share of their rows of docs/coverage.md found the same.

The parity tests are kept for these two, the libraries the extra ``shim`` stands in for; what
the other projects of the table read is tested in tests/upstream, and has no percentage here.
Run from the repository root, with the parity group installed and the clones of tests/clones.py
in place (``python scripts/clone_projects.py``)::

    PYTHONPATH=src python scripts/parity_report.py            # runs pytest -m parity tests/parity
    PYTHONPATH=src python scripts/parity_report.py --json out.json   # and keeps the results
    PYTHONPATH=src python scripts/parity_report.py --results out.json  # reads kept results

A row counts as the README counts it: 1 when every test of the row passes, a half when some
pass and others are expected failures (a difference by design or a known gap, ``xfail``), 0
when none passes. A row whose tests were all skipped (a clone or a dependency missing, or
behaviour that lives outside the project's client), or that has no test yet, is not measured:
the percentage is over the measured rows, and the unmeasured are listed. A project none of whose
rows was measured is left out.

It exits 0 only when the run measured something of each project and nothing failed: pytest's own
exit code when it is not 0 (a test without a row failed, ``test_shim.py``'s, or the collection
broke, a row renamed in docs/coverage.md), else 1 when a row's test failed or a project has no
measured row (every test skipped: the clones or the group's dependencies missing).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

import pytest

ROOT: Final = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tests.parity._harness import PROJECTS, feature_rows  # noqa: E402  # the repository root first

if TYPE_CHECKING:
    from collections.abc import Sequence

HALF: Final = 0.5
"""What a row some of whose tests pass counts, as the README counts a 🟡."""


class Collector:
    """A pytest plugin that keeps the row and the outcome of each parity test."""

    def __init__(self) -> None:
        """Start with no test seen."""
        self.rows: dict[str, tuple[str, str]] = {}
        self.outcomes: dict[str, str] = {}

    def pytest_collection_modifyitems(self, items: list[pytest.Item]) -> None:
        """Keep the row each test measures, from its ``row`` marker."""
        for item in items:
            marker = item.get_closest_marker("row")
            if marker is not None:
                self.rows[item.nodeid] = (marker.args[0], marker.kwargs["project"])

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        """Keep how each test ended: passed, xfailed (expected to differ), failed or skipped."""
        if report.skipped and hasattr(report, "wasxfail"):
            self.outcomes[report.nodeid] = "xfailed"
        elif report.skipped:
            self.outcomes.setdefault(report.nodeid, "skipped")
        elif report.when == "call":
            self.outcomes[report.nodeid] = "passed" if report.passed else "failed"
        elif report.failed:
            self.outcomes[report.nodeid] = "failed"

    def results(self) -> list[dict[str, str]]:
        """Return each test with its project, row and outcome."""
        return [
            {"test": test, "project": project, "row": feature, "outcome": self.outcomes.get(test, "skipped")}
            for test, (feature, project) in self.rows.items()
        ]


def run(arguments: Sequence[str]) -> tuple[list[dict[str, str]], int]:
    """Run the parity tests and return their results, and pytest's exit code."""
    collector = Collector()
    exit_code = pytest.main(
        ["-m", "parity", "-p", "no:cacheprovider", "-q", str(ROOT / "tests" / "parity"), *arguments],
        plugins=[collector],
    )
    return collector.results(), int(exit_code)


def score(outcomes: list[str]) -> float | None:
    """Return what a row counts from the outcomes of its tests; None when none was measured."""
    measured = [outcome for outcome in outcomes if outcome != "skipped"]
    if not measured:
        return None
    passed = measured.count("passed")
    if passed == len(measured):
        return 1.0
    return HALF if passed else 0.0


def report(results: list[dict[str, str]], *, verbose: bool = False) -> dict[str, dict[str, Any]]:
    """Return, per project, its rows' scores, the measured percentage and the rows not measured."""
    by_row: dict[tuple[str, str], list[str]] = defaultdict(list)
    for result in results:
        by_row[result["project"], result["row"]].append(result["outcome"])
    rows = feature_rows()
    summary: dict[str, dict[str, Any]] = {}
    for project in PROJECTS:
        own = [feature for feature, projects in rows.items() if project in projects]
        scores = {feature: score(by_row.get((project, feature), [])) for feature in own}
        measured = {feature: value for feature, value in scores.items() if value is not None}
        if not measured:
            continue
        percent = round(100 * sum(measured.values()) / len(measured))
        summary[project] = {
            "rows": len(own),
            "measured": len(measured),
            "percent": percent,
            "scores": measured,
            "unmeasured": [feature for feature, value in scores.items() if value is None],
        }
        print(f"{project}: {percent}% of {len(measured)} measured rows (of its {len(own)})")  # noqa: T201
        if verbose:
            for feature, value in measured.items():
                print(f"  {value:>4} {feature}")  # noqa: T201
            for feature in summary[project]["unmeasured"]:
                print(f"     - {feature}")  # noqa: T201
    return summary


def main(argv: Sequence[str] | None = None) -> int:
    """Run or read the parity results, and print the percentages."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--results", type=Path, help="read the results kept by --json instead of running")
    parser.add_argument("--json", type=Path, help="keep the results of the run in this file")
    parser.add_argument("-v", "--verbose", action="store_true", help="list each row's score")
    arguments, pytest_arguments = parser.parse_known_args(argv)
    exit_code = int(pytest.ExitCode.OK)
    if arguments.results is not None:
        results = json.loads(arguments.results.read_text(encoding="utf-8"))
    else:
        results, exit_code = run(pytest_arguments)
        if arguments.json is not None:
            arguments.json.write_text(json.dumps(results, indent=1), encoding="utf-8")
    summary = report(results, verbose=arguments.verbose)
    unmeasured = [project for project in PROJECTS if project not in summary]
    for project in unmeasured:
        print(f"{project}: no row measured, every test skipped (its clone or a dependency missing?)")  # noqa: T201
    if exit_code != pytest.ExitCode.OK:
        return exit_code
    failed = any(result["outcome"] == "failed" for result in results)
    return 1 if failed or unmeasured else 0


if __name__ == "__main__":
    sys.exit(main())
