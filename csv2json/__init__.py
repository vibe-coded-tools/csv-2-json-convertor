"""Convert CSV data to JSON with camelCase keys."""

from __future__ import annotations

__version__ = "0.1.0"

from .convert import ConversionError, Options, convert, convert_text
from .keys import make_keys, to_camel_case
from .values import to_json_value

__all__ = [
    "ConversionError",
    "Options",
    "convert",
    "convert_text",
    "make_keys",
    "to_camel_case",
    "to_json_value",
    "__version__",
]
