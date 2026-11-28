"""Decide what a CSV cell means as a JSON value.

Every CSV cell is text, so ``42`` and ``"42"`` are indistinguishable in the
file. Inference picks the JSON type a reader almost certainly wants, while
refusing the conversions that silently destroy data: zero-padded identifiers,
phone numbers, and integers too long for a double.
"""

from __future__ import annotations

import math
import re

#: Integers wider than this stay strings. JSON has one number type, and a
#: consumer parsing into a double loses precision past 2**53.
MAX_INT_DIGITS = 15

TRUE_WORDS = frozenset({"true"})
FALSE_WORDS = frozenset({"false"})
NULL_WORDS = frozenset({"null", "nil", "none", "n/a", "na"})

_INTEGER = re.compile(r"[+-]?[0-9]+\Z")
# No leading zeros, and a dot or an exponent, otherwise it is an integer.
_DECIMAL = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?\Z")

JsonValue = str | int | float | bool | None


def to_json_value(cell: str, *, empty_as_null: bool = True) -> JsonValue:
    """Convert one cell to a JSON value, falling back to the original text.

    Surrounding whitespace is ignored when reading the value, so ``" 42 "`` is
    the number 42, but a cell that stays text keeps its original spelling.
    """
    text = cell.strip()

    if not text:
        return None if empty_as_null else cell

    lowered = text.lower()
    if lowered in TRUE_WORDS:
        return True
    if lowered in FALSE_WORDS:
        return False
    if lowered in NULL_WORDS:
        return None

    number = _as_integer(text)
    if number is not None:
        return number

    return _as_float(text) if _DECIMAL.fullmatch(text) else cell


def _as_integer(text: str) -> int | None:
    """Parse an integer, but only when the text is its canonical spelling.

    The round-trip check is what protects ``007``, ``+5`` and ``-0``: all three
    parse fine and none of them survives being written back out.
    """
    if not _INTEGER.fullmatch(text):
        return None
    if len(text.lstrip("+-")) > MAX_INT_DIGITS:
        return None

    value = int(text)
    return value if str(value) == text else None


def _as_float(text: str) -> float | str:
    """Parse a decimal, keeping the text if the result is not finite."""
    if "." not in text and "e" not in text and "E" not in text:
        return text

    value = float(text)
    return value if math.isfinite(value) else text


def convert_row(
    keys: list[str],
    cells: list[str],
    *,
    infer_types: bool = True,
    empty_as_null: bool = True,
) -> dict[str, JsonValue]:
    """Pair keys with cells into one JSON object.

    A short row gets ``None`` for the columns it never reached, which keeps the
    object shape identical across the whole file. Surplus cells are the caller's
    problem; this only consumes ``len(keys)`` of them.
    """
    row: dict[str, JsonValue] = {}

    for index, key in enumerate(keys):
        if index >= len(cells):
            row[key] = None
        elif infer_types:
            row[key] = to_json_value(cells[index], empty_as_null=empty_as_null)
        else:
            row[key] = cells[index]

    return row
