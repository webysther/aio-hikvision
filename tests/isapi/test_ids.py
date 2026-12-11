"""Ids a device reports go into ISAPI paths only when they are plain."""

from __future__ import annotations

import pytest

from aiohikvision.parsers.ids import numeric_id, seg, token_id


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("1", "1"),
        ("101", "101"),
        ("1" * 12, "1" * 12),
        ("1" * 13, None),
        ("1a", None),
        ("../1", None),
        ("", None),
        (None, None),
    ],
)
def test_a_numeric_id(value: str | None, expected: str | None) -> None:
    assert numeric_id(value) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("VMD-1", "VMD-1"),
        ("io_2", "io_2"),
        ("a" * 64, "a" * 64),
        ("a" * 65, None),
        ("a/b", None),
        ("a b", None),
        ("", None),
        (None, None),
    ],
)
def test_a_token_id(value: str | None, expected: str | None) -> None:
    assert token_id(value) == expected


def test_a_segment_is_escaped() -> None:
    assert seg("a/b c") == "a%2Fb%20c"
    assert seg("101") == "101"
