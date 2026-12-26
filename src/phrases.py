"""Pure phrase-building helpers for status summaries.

Standard library only; every function here is pure (no I/O, no globals).
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from datetime import date

logger = logging.getLogger(__name__)

_WORD_BOUNDARY = re.compile(r"[-_ ]+")
_NUMBER_GROUPING = re.compile(r"\B(?=(\d{3})+(?!\d))")
_PREFIX_PATTERN = re.compile(
    r"^(feat|fix|refactor|perf|style)(\([^)]*\))?!?:\s*"
)
_NOISE_PREFIXES = ("docs", "chore", "test", "ci", "build")
_SUCCESS_SUBJECTS = ("[success]", "Merge pull request")
_MAX_SUBJECT_LENGTH = 110
_ELLIPSIS = "\u2026"
_SMALL_NUMBERS = {
    1: "one",
    2: "two",
    3: "three",
    4: "four",
    5: "five",
    6: "six",
    7: "seven",
    8: "eight",
    9: "nine",
    10: "ten",
    11: "eleven",
    12: "twelve",
}
_MONTH_NAMES = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)


@dataclass(frozen=True)
class Facts:
    """Everything a headline or story sentence needs about one subject."""

    name: str
    kind: str
    changes: int
    first: str
    last: str
    passes: int
    gap_days: int
    hours: int
    rested: str = ""
    night: str = ""


def _group_digits(count: int) -> str:
    return _NUMBER_GROUPING.sub(",", str(count))


def title_name(folder: str) -> str:
    words = [word[:1].upper() + word[1:] for word in _WORD_BOUNDARY.split(folder) if word]
    logger.debug("title built from folder %r as %r", folder, " ".join(words))
    return " ".join(words)


def number_word(n: int) -> str:
    spelled = _SMALL_NUMBERS.get(n)
    if spelled is not None:
        return spelled
    return _group_digits(n)


def _times_phrase(passes: int) -> str:
    if passes <= 0:
        logger.warning("subject reported %d inspection passes", passes)
        return ""
    if passes == 1:
        return ""
    if passes == 2:
        return " Twice"
    return " " + number_word(passes).capitalize() + " Times"


def _passed_headline(name: str, passes: int) -> str:
    if 4 <= passes <= 7:
        return f"Inspector Kept Busy at {name}"
    if passes >= 8:
        return f"Inspector All but Moves In at {name}"
    return f"{name} Passes Inspection{_times_phrase(passes)}"


def headline(facts: Facts) -> str:
    if facts.kind == "arrival":
        return f"A New Arrival: {facts.name}"
    if facts.kind == "return":
        return f"{facts.name} Returns After {facts.gap_days} Days"
    if facts.kind == "passed":
        return _passed_headline(facts.name, facts.passes)
    if facts.kind == "long":
        return f"Long Day at {facts.name}"
    if facts.kind == "risen":
        return f"{facts.name} Is Alive"
    if facts.kind == "night":
        return f"Lights Seen at {facts.name} After Midnight"
    logger.debug("kind %r has no headline of its own", facts.kind)
    return f"Work Continues at {facts.name}"


def _change_sentence(facts: Facts) -> str:
    count = _group_digits(facts.changes)
    if facts.changes == 1:
        return f"{facts.name} made one change, at {facts.first}."
    if facts.first == facts.last:
        return f"{facts.name} made {count} changes, all at {facts.first}."
    return f"{facts.name} made {count} changes between {facts.first} and {facts.last}."


def _closing_sentence(facts: Facts) -> str:
    if facts.kind == "arrival":
        return "It is the first anyone here has heard of it."
    if facts.kind == "return":
        return f"The curtains had been drawn for {facts.gap_days} days."
    if facts.kind == "passed":
        n = facts.passes
        if n == 1:
            return "The inspector signed the book once."
        if n == 2:
            return "The inspector signed the book twice."
        return f"The inspector signed the book {number_word(n)} times."
    if facts.kind == "long":
        return f"The lights were on in {number_word(facts.hours)} of the day's 24 hours."
    if facts.kind == "risen":
        return f"It was laid to rest on {facts.rested} and has asked for its room back."
    if facts.kind == "night":
        return f"A lamp was still burning at {facts.night}."
    logger.debug("kind %r has no closing line of its own", facts.kind)
    return "Nobody complained about the noise."


def story_text(facts: Facts) -> str:
    return _change_sentence(facts) + " " + _closing_sentence(facts)


def weather(changes: int, projects: int) -> dict[str, str]:
    if changes < 0 or projects < 0:
        raise ValueError("changes and projects must not be negative")
    if changes == 0:
        word = "Still"
        text = "No changes"
    elif changes <= 9:
        word = "Light airs"
    elif changes <= 49:
        word = "Fresh breeze"
    elif changes <= 149:
        word = "Strong winds"
    else:
        word = "Storm"
    if changes != 0:
        c_text = "One change" if changes == 1 else f"{_group_digits(changes)} changes"
        p_text = "one project" if projects == 1 else f"{number_word(projects)} projects"
        text = f"{c_text} in {p_text}"
    logger.debug("weather for %d changes over %d projects is %r", changes, projects, word)
    return {"word": word, "text": text}


def clean_subject(subject: str) -> str | None:
    cleaned = subject.strip()
    if cleaned.startswith("[") or cleaned.startswith("Merge ") or cleaned.startswith(_NOISE_PREFIXES):
        logger.debug("subject %r carries no news", subject)
        return None
    stripped = _PREFIX_PATTERN.sub("", cleaned)
    if not stripped:
        logger.debug("subject %r was only a prefix", subject)
        return None
    tidied = stripped[:1].upper() + stripped[1:]
    if len(tidied) > _MAX_SUBJECT_LENGTH:
        cut_at = tidied.rfind(" ", 0, _MAX_SUBJECT_LENGTH - len(_ELLIPSIS))
        if cut_at <= 0:
            cut_at = _MAX_SUBJECT_LENGTH - len(_ELLIPSIS)
        tidied = tidied[:cut_at].rstrip() + _ELLIPSIS
    return tidied


def is_pass(subject: str) -> bool:
    return subject.startswith(_SUCCESS_SUBJECTS)


def long_date(day: date) -> str:
    return f"{day.day} {_MONTH_NAMES[day.month - 1]} {day.year}"


def farewell_text(
    name: str,
    first: date,
    last: date,
    changes: int,
    busiest: date,
    busiest_count: int,
) -> str:
    text = (
        f"{name} is at rest. It came to town on {long_date(first)}"
        f" and was last seen on {long_date(last)}, after {_group_digits(changes)} changes."
    )
    if busiest_count != 1:
        text += f" Its busiest day was {long_date(busiest)}, with {number_word(busiest_count)}."
    return text