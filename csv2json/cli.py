"""Command line entry point for csv-2-json-convertor."""

from __future__ import annotations

import argparse
import contextlib
import os
import sys
from collections.abc import Iterator, Sequence
from typing import TextIO

from . import __version__
from .convert import ConversionError, Options, Report, convert
from .render import write_array, write_compact, write_lines

DELIMITER_NAMES = {
    "tab": "\t",
    "\\t": "\t",
    "comma": ",",
    "semicolon": ";",
    "pipe": "|",
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="csv-2-json-convertor",
        description="Convert CSV data to JSON with camelCase keys.",
        epilog="Reads standard input when no file is given, so pasted data works too.",
    )
    parser.add_argument(
        "input",
        nargs="?",
        default="-",
        help="CSV file to read, or - for standard input (the default)",
    )
    parser.add_argument(
        "-o",
        "--output",
        help="write JSON here instead of standard output",
    )
    parser.add_argument(
        "-d",
        "--delimiter",
        help="column delimiter; accepts tab, comma, semicolon, pipe or a literal "
        "character. Guessed from the data when omitted",
    )
    parser.add_argument(
        "--encoding",
        default="utf-8-sig",
        help="input encoding (default: %(default)s, which also strips a BOM)",
    )
    parser.add_argument(
        "--no-header",
        action="store_true",
        help="treat the first line as data and name the columns column1, column2, ...",
    )
    parser.add_argument(
        "--pascal-case",
        action="store_true",
        help="name keys FirstName instead of firstName",
    )
    parser.add_argument(
        "--no-infer-types",
        action="store_true",
        help="keep every value as a string instead of detecting numbers, "
        "booleans and nulls",
    )
    parser.add_argument(
        "--keep-empty-strings",
        action="store_true",
        help='render an empty cell as "" instead of null',
    )

    shape = parser.add_mutually_exclusive_group()
    shape.add_argument(
        "--compact",
        action="store_true",
        help="write the array on one line",
    )
    shape.add_argument(
        "--jsonl",
        action="store_true",
        help="write one JSON object per line (JSON Lines) instead of an array",
    )

    parser.add_argument(
        "-q",
        "--quiet",
        action="store_true",
        help="do not print the summary to standard error",
    )
    parser.add_argument("--version", action="version", version=__version__)
    return parser


def resolve_delimiter(raw: str | None) -> str | None:
    """Turn a --delimiter value into the single character csv needs."""
    if raw is None:
        return None

    delimiter = DELIMITER_NAMES.get(raw.lower(), raw)
    if len(delimiter) != 1:
        raise ConversionError(
            f"delimiter must be a single character, got {raw!r}. "
            "Try tab, comma, semicolon or pipe."
        )
    return delimiter


@contextlib.contextmanager
def open_input(path: str, encoding: str) -> Iterator[TextIO]:
    """Open the CSV source, using standard input for ``-``."""
    if path == "-":
        stream = sys.stdin
        with contextlib.suppress(AttributeError, ValueError):
            stream.reconfigure(encoding=encoding, newline="")
        yield stream
        return

    try:
        handle = open(path, encoding=encoding, newline="")
    except OSError as error:
        raise ConversionError(f"cannot read {path}: {error.strerror}") from error

    try:
        yield handle
    finally:
        handle.close()


@contextlib.contextmanager
def open_output(path: str | None) -> Iterator[TextIO]:
    """Open the JSON destination, using standard output when none is given."""
    if path is None:
        yield sys.stdout
        return

    try:
        handle = open(path, "w", encoding="utf-8")
    except OSError as error:
        raise ConversionError(f"cannot write {path}: {error.strerror}") from error

    try:
        yield handle
    finally:
        handle.close()


def summarize(report: Report, written: int) -> str:
    """One line describing the conversion, for standard error."""
    delimiter = {",": "comma", ";": "semicolon", "\t": "tab", "|": "pipe"}.get(
        report.delimiter, repr(report.delimiter)
    )
    parts = [
        f"{written} row{'s' if written != 1 else ''}",
        f"{len(report.keys)} column{'s' if len(report.keys) != 1 else ''}",
        f"{delimiter} delimited",
    ]
    if report.blank_rows:
        parts.append(f"{report.blank_rows} blank lines skipped")
    if report.short_rows:
        parts.append(f"{report.short_rows} rows padded with null")
    if report.long_rows:
        parts.append(f"{report.long_rows} rows had surplus cells")
    return ", ".join(parts)


def run(args: argparse.Namespace) -> int:
    options = Options(
        delimiter=resolve_delimiter(args.delimiter),
        has_header=not args.no_header,
        infer_types=not args.no_infer_types,
        empty_as_null=not args.keep_empty_strings,
        pascal_case=args.pascal_case,
    )

    with open_input(args.input, args.encoding) as source:
        rows, report = convert(source, options)
        with open_output(args.output) as target:
            if args.jsonl:
                written = write_lines(rows, target)
            elif args.compact:
                written = write_compact(rows, target)
            else:
                written = write_array(rows, target)

    if not args.quiet:
        print(summarize(report, written), file=sys.stderr)

    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return run(args)
    except ConversionError as error:
        print(f"csv-2-json-convertor: {error}", file=sys.stderr)
        return 1
    except BrokenPipeError:  # pragma: no cover - happens under `| head`
        # Point stdout at the void so the interpreter's exit flush stays quiet.
        with contextlib.suppress(OSError, ValueError):
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 0
    except KeyboardInterrupt:  # pragma: no cover
        return 130


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
