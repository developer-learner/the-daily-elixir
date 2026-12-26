"""Pure functions that decide which sentences may be printed."""

import re
from typing import Optional

from pydantic import BaseModel

# ---------------------------------------------------------------------------
# Pydantic models
# ---------------------------------------------------------------------------


class Struck(BaseModel):
    """A sentence that was rejected, with the reason."""

    text: str
    reason: str


class Column(BaseModel):
    """Result of checking a column of text against facts."""

    sentences: list[str]
    struck: list[Struck]


# ---------------------------------------------------------------------------
# Constants and lookup tables
# ---------------------------------------------------------------------------

_UNIT_WORDS: dict[str, int] = {
    "zero": 0,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
}

_TEN_WORDS: dict[str, int] = {
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
}

_SCALE_MULTIPLIERS: dict[str, int] = {
    "hundred": 100,
    "thousand": 1000,
}

_SPECIAL_VALUES: dict[str, int] = {
    "dozen": 12,
}

_ORDINAL_WORDS: dict[str, int] = {
    "first": 1,
    "second": 2,
    "third": 3,
    "fourth": 4,
    "fifth": 5,
    "sixth": 6,
    "seventh": 7,
    "eighth": 8,
    "ninth": 9,
}

_MONTHS: set[str] = {
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
}

_WEEKDAYS: set[str] = {
    "Monday", "Tuesday", "Wednesday", "Thursday",
    "Friday", "Saturday", "Sunday",
}

_NAME_SET: set[str] = _MONTHS | _WEEKDAYS

_ALL_NUMBER_WORDS: frozenset[str] = frozenset(
    list(_UNIT_WORDS.keys())
    + list(_TEN_WORDS.keys())
    + list(_SCALE_MULTIPLIERS.keys())
    + list(_SPECIAL_VALUES.keys())
)

_TENS_FOR_ORDINAL: frozenset[str] = frozenset()

# Single pattern covering times, digit groups, and word tokens.
_TOKEN_RE = re.compile(r"\d{1,2}:\d{2}|\d+(?:,\d{3})*|[A-Za-z]+")

_SENTENCE_BOUNDARY_RE = re.compile(r"(?<=[.!?…]) ")

_CAPITALISED_WORD_RE = re.compile(r"\b[A-Z][a-z]+\b")


def _normalise_time(value: str) -> str:
    """Strip the leading zero from the hour part of a time value like ``09:05``."""
    if ":" in value:
        h_str, m_str = value.split(":")
        return f"{int(h_str)}:{m_str}"
    return value


# ---------------------------------------------------------------------------
# Core helper: one pass over tokens to find numbers
# ---------------------------------------------------------------------------


def _find_numbers(text: str) -> list[tuple[str, str]]:
    """Return every number found in *text* as (as_written, digits_string).

    Works on ONE list of tokens produced by ``_TOKEN_RE``.  The hyphen is
    not part of any token, so ``fifty-four`` becomes two tokens ``fifty``
    and ``four``, and ``and`` is a token like any other word.

    Handles:
    - Time expressions (e.g. ``10:18`` → ``("10:18", "10:18")``)
    - Digit groups with comma separators (e.g. ``1,002`` → ``("1,002", "1002")``)
    - Number words, including sequences joined by ``and`` after scale words
      (e.g. ``two thousand four hundred and fifty-four`` → ``"2454"``)

    The word ``one`` standing alone is never treated as a number.
    """
    results: list[tuple[str, str]] = []
    tokens: list[tuple[int, int, str]] = [
        (m.start(), m.end(), m.group(0)) for m in _TOKEN_RE.finditer(text)
    ]

    i = 0
    while i < len(tokens):
        tok_start, tok_end, tok_text = tokens[i]
        lower = tok_text.lower()

        # --- Pass: time (H:MM or HH:MM) ---
        if ":" in tok_text:
            results.append((tok_text, tok_text))
            i += 1
            continue

        # --- Pass: digit group (with optional comma separators) ---
        if tok_text[0].isdigit():
            digits = tok_text.replace(",", "")
            results.append((tok_text, digits))
            i += 1
            continue

        # --- Pass: number word run ---
        if lower not in _ALL_NUMBER_WORDS:
            i += 1
            continue

        # Collect the run of consecutive number-word / "and" tokens
        run_indices: list[int] = [i]
        j = i + 1
        while j < len(tokens):
            nxt_lower = tokens[j][2].lower()
            if nxt_lower in _ALL_NUMBER_WORDS:
                run_indices.append(j)
                j += 1
            elif nxt_lower == "and":
                # "and" is accepted only when a scale word appears earlier
                # in the run AND a number word immediately follows it.
                has_scale_before = any(
                    tokens[k][2].lower() in _SCALE_MULTIPLIERS
                    for k in run_indices
                )
                has_number_after = (
                    j + 1 < len(tokens)
                    and tokens[j + 1][2].lower() in _ALL_NUMBER_WORDS
                )
                if has_scale_before and has_number_after:
                    run_indices.append(j)
                    j += 1
                else:
                    break
            else:
                break

        # Append an ordinal that follows a tens word
        if (
            tokens[j - 1][2].lower() in _TEN_WORDS
            and j < len(tokens)
            and tokens[j][2].lower() in _ORDINAL_WORDS
        ):
            run_indices.append(j)

        # Compute the numeric value of the run
        total = 0
        current = 0
        for idx in run_indices:
            word = tokens[idx][2].lower()
            if word == "and":
                continue
            if word in _UNIT_WORDS:
                current += _UNIT_WORDS[word]
            elif word in _TEN_WORDS:
                current += _TEN_WORDS[word]
            elif word in _ORDINAL_WORDS:
                current += _ORDINAL_WORDS[word]
            elif word in _SPECIAL_VALUES:
                current = max(current, 1) * _SPECIAL_VALUES[word]
            elif word in _SCALE_MULTIPLIERS:
                if word == "thousand":
                    total += max(current, 1) * _SCALE_MULTIPLIERS[word]
                    current = 0
                else:
                    current = max(current, 1) * _SCALE_MULTIPLIERS[word]

        value = total + current

        # A run consisting of only the word "one" is left out
        if len(run_indices) == 1 and tokens[i][2].lower() == "one":
            i += 1
            continue

        written_form = text[tokens[run_indices[0]][0]:tokens[run_indices[-1]][1]]
        results.append((written_form, str(value)))

        i = run_indices[-1] + 1

    return results


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def split_sentences(text: str) -> list[str]:
    """Split *text* into sentences.

    Normalises every run of whitespace to a single space, then splits after
    ``.``, ``!``, ``?`` or ``…`` when followed by a space.  For example,
    ``10:18.`` ends a sentence because the period is followed by a space.
    """
    normalised = " ".join(text.split())
    if not normalised:
        return []
    parts = _SENTENCE_BOUNDARY_RE.split(normalised)
    return [p for p in parts if p]


def numbers_in(text: str) -> list[str]:
    """Return every number in *text*, in order, as digit strings.

    Times are kept as written (without leading zeros): ``10:18`` → ``"1018"``,
    ``9:05`` → ``"905"``.  Commas inside digit groups are removed:
    ``1,002`` → ``"1002"``.  Number words are converted to their numeric
    value.  The word ``one`` standing alone is never a number.
    """
    return [digits for _, digits in _find_numbers(text)]


def check_column(text: str, facts: list[str]) -> Column:
    """Check each sentence in *text* against the combined *facts*.

    A sentence is **kept** when:

    * every number it contains appears among the numbers of all facts together, and
    * every capitalised month or weekday name in it also appears in the facts.

    Otherwise the sentence is **struck**, with the reason
    ``The record does not show X.`` where *X* is the first offending item
    (numbers checked first, then names), written exactly as the sentence has it.
    """
    fact_text = " ".join(facts)
    fact_numbers: set[str] = {
        _normalise_time(digits) for _, digits in _find_numbers(fact_text)
    }
    fact_names: set[str] = set(_CAPITALISED_WORD_RE.findall(fact_text))

    sentences = split_sentences(text)
    kept: list[str] = []
    struck: list[Struck] = []

    for sentence in sentences:
        normalised = " ".join(sentence.split())
        extracted = _find_numbers(normalised)

        # Check numbers first
        bad_number: Optional[str] = None
        for written, digits in extracted:
            if _normalise_time(digits) not in fact_numbers:
                bad_number = written
                break

        if bad_number is not None:
            struck.append(
                Struck(
                    text=normalised,
                    reason=f"The record does not show {bad_number}.",
                )
            )
            continue

        # Check month / weekday names
        bad_name: Optional[str] = None
        for word in _CAPITALISED_WORD_RE.findall(normalised):
            if word in _NAME_SET and word not in fact_names:
                bad_name = word
                break

        if bad_name is not None:
            struck.append(
                Struck(
                    text=normalised,
                    reason=f"The record does not show {bad_name}.",
                )
            )
            continue

        kept.append(normalised)

    return Column(sentences=kept, struck=struck)
