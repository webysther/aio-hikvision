"""The values of a JSON document, whichever way a device writes them."""

from __future__ import annotations

from typing import Any

import pytest

from aiohikvision.parsers import _json


@pytest.mark.parametrize(
    ("value", "text", "flag", "integer", "number"),
    [
        (True, None, True, None, None),
        (False, None, False, None, None),
        ("true", "true", True, None, None),
        (" False ", "False", False, None, None),
        (1, "1", True, 1, 1.0),
        ("0", "0", False, 0, 0.0),
        (-3, "-3", None, -3, -3.0),
        (" 12 ", "12", None, 12, 12.0),
        (3.7, "3.7", None, 3, 3.7),
        ("36.5", "36.5", None, 36, 36.5),
        (2**63 + 1, str(2**63 + 1), None, 2**63 + 1, float(2**63 + 1)),
        ("nan", "nan", None, None, None),
        ("1e999", "1e999", None, None, None),
        ("front door", "front door", None, None, None),
        ("  ", None, None, None, None),
        (None, None, None, None, None),
        ([1], None, None, None, None),
        ({"a": 1}, None, None, None, None),
    ],
)
def test_a_value_of_any_type(
    value: Any, text: str | None, flag: bool | None, integer: int | None, number: float | None
) -> None:
    assert _json.text(value) == text
    assert _json.flag(value) is flag
    assert _json.integer(value) == integer
    assert _json.number(value) == number


def test_a_spelling_of_a_table() -> None:
    table = {"door": 1, "7": 2}
    assert [_json.known(table, value, 0) for value in ("DOOR", 7, "gate", "", None)] == [1, 2, 0, None, None]
