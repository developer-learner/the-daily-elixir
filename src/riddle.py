import random
import re
import zlib
from datetime import date

from src.phrases import clean_subject, long_date, title_name
from src.repos import Commit

_PLAIN_WORD = re.compile(r"^[A-Za-z][a-z'’-]*\.?$")


def _is_plain(text: str) -> bool:
    tokens = text.split()
    if not tokens:
        return False
    for token in tokens:
        word = token
        if word.endswith("."):
            word = word[:-1]
        elif word.endswith(",") or word.endswith(";"):
            word = word[:-1]
        if not word:
            return False
        if not _PLAIN_WORD.match(word):
            return False
    return True


def riddle_of(histories: dict[str, list[Commit]], day: date) -> dict | None:
    projects: list[tuple[str, str, list[tuple[str, date]]]] = []
    for folder in sorted(histories.keys()):
        name = title_name(folder)
        name_lower = name.lower()
        folder_lower = folder.lower()
        first_seen: dict[str, date] = {}
        for commit in histories[folder]:
            if commit.at.date() >= day:
                continue
            subject = clean_subject(commit.subject)
            if subject is None:
                continue
            if not (25 <= len(subject) <= 90):
                continue
            if name_lower in subject.lower():
                continue
            if folder_lower in subject.lower():
                continue
            if not _is_plain(subject):
                continue
            if subject not in first_seen:
                first_seen[subject] = commit.at.date()
        if first_seen:
            clues = sorted((text, d) for text, d in first_seen.items())
            projects.append((folder, name, clues))
    if len(projects) < 3:
        return None
    today_turn = day.toordinal() % 60
    due: list[tuple[str, str, list[tuple[str, date]]]] = []
    for folder, name, clues in projects:
        matching = [(text, d) for text, d in clues if zlib.crc32(text.encode("utf-8")) % 60 == today_turn]
        if matching:
            due.append((folder, name, matching))
    pool = due if due else projects
    rng = random.Random(day.toordinal())
    pi = rng.randrange(len(pool))
    folder_a, name_a, clues_a = pool[pi]
    ci = rng.randrange(len(clues_a))
    clue_text, clue_date = clues_a[ci]
    others = [p for p in projects if p[0] != folder_a and clue_text not in [c[0] for c in p[2]]]
    if len(others) < 2:
        return None
    chosen_others = rng.sample(sorted(others, key=lambda p: p[0]), 2)
    entries = [(name_a, clue_text, clue_date)] + [(p[1], clue_text, clue_date) for p in chosen_others]
    rng.shuffle(entries)
    answer = name_a
    choices = [entry[0] for entry in entries]
    return {
        "text": clue_text,
        "choices": choices,
        "answer": answer,
        "day": clue_date.isoformat(),
        "date_text": long_date(clue_date),
    }
