"""Read delimited text and yield JSON objects, one per data row."""

from __future__ import annotations

import csv
import itertools
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from typing import TextIO

from .keys import make_keys, unique_key
from .values import JsonValue, convert_row

#: Delimiters the sniffer is allowed to guess between.
CANDIDATE_DELIMITERS = ",;\t|"

#: Lines read ahead to guess the delimiter. Enough for a header plus context,
#: small enough that piped input starts converting immediately.
SNIFF_LINES = 20

#: Key holding cells that run past the last column of the header.
EXTRA_VALUES_KEY = "extraValues"

EXTRA_VALUES_KEY_PASCAL = "ExtraValues"


class ConversionError(Exception):
    """The input could not be read as delimited text at all."""


@dataclass
class Report:
    """What the conversion did, for the summary line and the exit code."""

    keys: list[str] = field(default_factory=list)
    delimiter: str = ","
    rows: int = 0
    blank_rows: int = 0
    short_rows: int = 0
    long_rows: int = 0


@dataclass
class Options:
    """Everything the caller can change about a conversion."""

    delimiter: str | None = None
    has_header: bool = True
    infer_types: bool = True
    empty_as_null: bool = True
    pascal_case: bool = False


def sniff_delimiter(sample: str, fallback: str = ",") -> str:
    """Guess the delimiter from a sample, falling back when it is unclear.

    A single-column file has no delimiter to find, which the sniffer reports as
    an error; comma is the right answer there anyway.
    """
    if not sample.strip():
        return fallback
    try:
        return csv.Sniffer().sniff(sample, delimiters=CANDIDATE_DELIMITERS).delimiter
    except csv.Error:
        return fallback


def convert(
    stream: TextIO,
    options: Options | None = None,
) -> tuple[Iterator[dict[str, JsonValue]], Report]:
    """Set up a conversion and return its rows plus a live report.

    The header is read eagerly, so ``report.keys`` and ``report.delimiter`` are
    populated before iteration starts. The counts fill in as rows are consumed,
    which keeps memory flat on large files.
    """
    options = options or Options()
    report = Report()

    lines = iter(stream)
    lookahead = list(itertools.islice(lines, SNIFF_LINES))

    report.delimiter = options.delimiter or sniff_delimiter("".join(lookahead))
    reader = csv.reader(itertools.chain(lookahead, lines), delimiter=report.delimiter)

    try:
        header = next(reader, None)
    except csv.Error as error:  # pragma: no cover - csv rejects very long fields
        raise ConversionError(str(error)) from error

    if header is None:
        return iter(()), report

    if options.has_header:
        report.keys = make_keys(header, pascal=options.pascal_case)
        first_data_row = None
    else:
        report.keys = make_keys([""] * len(header), pascal=options.pascal_case)
        first_data_row = header

    extra_key = unique_key(
        EXTRA_VALUES_KEY_PASCAL if options.pascal_case else EXTRA_VALUES_KEY,
        report.keys,
    )

    rows = _iter_rows(reader, first_data_row, report, extra_key, options)
    return rows, report


def _iter_rows(
    reader: Iterable[list[str]],
    first_data_row: list[str] | None,
    report: Report,
    extra_key: str,
    options: Options,
) -> Iterator[dict[str, JsonValue]]:
    """Convert each data row, counting the ones that do not fit the header."""
    source = reader if first_data_row is None else itertools.chain([first_data_row], reader)
    width = len(report.keys)

    for cells in source:
        if not any(cell.strip() for cell in cells):
            report.blank_rows += 1
            continue

        row = convert_row(
            report.keys,
            cells,
            infer_types=options.infer_types,
            empty_as_null=options.empty_as_null,
        )

        if len(cells) > width:
            report.long_rows += 1
            row[extra_key] = cells[width:]
        elif len(cells) < width:
            report.short_rows += 1

        report.rows += 1
        yield row


def convert_text(text: str, options: Options | None = None) -> list[dict[str, JsonValue]]:
    """Convert a CSV string to a list of objects. For callers holding the data."""
    import io

    rows, _ = convert(io.StringIO(text, newline=""), options)
    return list(rows)
