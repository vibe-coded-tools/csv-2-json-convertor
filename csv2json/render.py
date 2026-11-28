"""Write converted rows as JSON, without holding them all in memory."""

from __future__ import annotations

import json
import textwrap
from collections.abc import Iterable, Mapping
from typing import TextIO

INDENT = 2


def write_array(rows: Iterable[Mapping[str, object]], out: TextIO, *, indent: int = INDENT) -> int:
    """Write rows as a pretty-printed JSON array. Returns the row count."""
    pad = " " * indent
    written = 0

    out.write("[")
    for row in rows:
        out.write(",\n" if written else "\n")
        out.write(textwrap.indent(json.dumps(row, indent=indent, ensure_ascii=False), pad))
        written += 1

    out.write("\n]\n" if written else "]\n")
    return written


def write_compact(rows: Iterable[Mapping[str, object]], out: TextIO) -> int:
    """Write rows as a single-line JSON array. Returns the row count."""
    written = 0

    out.write("[")
    for row in rows:
        if written:
            out.write(",")
        out.write(json.dumps(row, separators=(",", ":"), ensure_ascii=False))
        written += 1

    out.write("]\n")
    return written


def write_lines(rows: Iterable[Mapping[str, object]], out: TextIO) -> int:
    """Write one JSON object per line (JSON Lines). Returns the row count."""
    written = 0

    for row in rows:
        out.write(json.dumps(row, separators=(",", ":"), ensure_ascii=False))
        out.write("\n")
        written += 1

    return written
