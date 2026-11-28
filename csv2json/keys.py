"""Turn CSV column names into camelCase JSON keys.

The hard part is not the casing, it is agreeing on where the words are.
``first_name``, ``First Name``, ``FIRST-NAME`` and ``firstName`` all name the
same column, and all four have to land on the same key.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

FALLBACK_PREFIX = "column"


def _kind(ch: str) -> str:
    """Classify an alphanumeric character as digit, upper or lower.

    Caseless letters (Devanagari, CJK, ...) count as lower, so they never
    introduce a word boundary on their own.
    """
    if ch.isdigit():
        return "d"
    if ch.isupper():
        return "u"
    return "l"


def split_words(name: str) -> list[str]:
    """Split a column name into words.

    Punctuation, whitespace and underscores separate words and are dropped.
    Within a run of alphanumerics, a boundary falls on a case transition
    (``orderTotal``), on a letter/digit transition (``q1``, ``total2024``), and
    before the last capital of an acronym followed by a word
    (``HTTPStatus`` -> ``HTTP``, ``Status``).
    """
    words: list[str] = []
    current = ""
    prev = ""

    for ch in name:
        if not ch.isalnum():
            if current:
                words.append(current)
                current = ""
            prev = ""
            continue

        kind = _kind(ch)
        if not current:
            current = ch
        elif (prev == "d") != (kind == "d"):
            words.append(current)
            current = ch
        elif prev == "l" and kind == "u":
            words.append(current)
            current = ch
        elif prev == "u" and kind == "l" and len(current) > 1:
            # "HTTPStatus": the S belongs to the following word, not the acronym.
            words.append(current[:-1])
            current = current[-1] + ch
        else:
            current += ch
        prev = kind

    if current:
        words.append(current)
    return words


def to_camel_case(name: str, *, pascal: bool = False) -> str:
    """Convert a column name to ``camelCase``, or ``PascalCase`` if asked.

    Acronyms are folded like any other word, so ``customerID`` becomes
    ``customerId``. Returns an empty string when the name holds no letters or
    digits at all; callers decide what to do about that.
    """
    words = split_words(name)
    if not words:
        return ""

    parts = []
    for index, word in enumerate(words):
        if index == 0 and not pascal:
            parts.append(word.lower())
        else:
            parts.append(word[:1].upper() + word[1:].lower())
    return "".join(parts)


def make_keys(
    headers: Iterable[str],
    *,
    pascal: bool = False,
    reserved: Sequence[str] = (),
) -> list[str]:
    """Build one unique JSON key per column, in column order.

    A header with nothing usable in it (blank, or ``"***"``) falls back to
    ``column3`` for the third column. Two headers that collapse to the same key
    are numbered in column order: ``firstName``, ``firstName2``. Keys in
    ``reserved`` are treated as already taken.
    """
    taken = set(reserved)
    keys: list[str] = []

    for position, header in enumerate(headers, start=1):
        base = to_camel_case(header or "", pascal=pascal)
        if not base:
            base = to_camel_case(f"{FALLBACK_PREFIX} {position}", pascal=pascal)

        key = base
        suffix = 2
        while key in taken:
            key = f"{base}{suffix}"
            suffix += 1

        taken.add(key)
        keys.append(key)

    return keys


def unique_key(base: str, taken: Iterable[str]) -> str:
    """Return ``base``, or ``base2``, ``base3``... if it is already taken."""
    used = set(taken)
    key = base
    suffix = 2
    while key in used:
        key = f"{base}{suffix}"
        suffix += 1
    return key
