"""Compose a daily town bulletin from project histories.

Pure functions only; no I/O and no mutation of the inputs.
"""

from __future__ import annotations

import datetime as dt
import logging
from dataclasses import dataclass
from typing import Optional

from src.phrases import (
    Facts,
    clean_subject,
    farewell_text,
    headline,
    is_pass,
    long_date,
    story_text,
    title_name,
    weather,
)
from src.ledger import Answer
from src.repos import Commit

_LOG = logging.getLogger(__name__)

_RETURN_GAP_DAYS = 14
_LONG_DAY_CHANGES = 20
_PASS_BONUS = 20
_ARRIVAL_BONUS = 200
_RETURN_BONUS = 100
_MISSING_MIN_COMMITS = 5
_MISSING_IDLE_DAYS = 30
_STORY_COUNT = 4
_SKYLINE_SIZE = 10
_HOURS_PER_DAY = 24


@dataclass(frozen=True)
class _Story:
    """One project's activity on the day being reported."""

    project: str
    name: str
    headline: str
    text: str
    last: str
    changes: int
    details: list[str]
    hours: list[int]
    score: int
    answer_word: Optional[str] = None


def _commits_through(
    commits: list[Commit], day: dt.date
) -> list[Commit]:
    """The commits up to and including *day*, oldest first."""
    return [commit for commit in commits if commit.at.date() <= day]


def _first_day(commits: list[Commit]) -> Optional[dt.date]:
    """The date of the earliest commit, or None when there are none."""
    if not commits:
        return None
    return min(commit.at for commit in commits).date()


def _last_day(commits: list[Commit]) -> Optional[dt.date]:
    """The date of the latest commit, or None when there are none."""
    if not commits:
        return None
    return max(commit.at for commit in commits).date()


def first_day(histories: dict[str, list[Commit]]) -> Optional[dt.date]:
    """The date of the earliest commit in any project, None when there is none."""
    dates = [_first_day(commits) for commits in histories.values()]
    known = [found for found in dates if found is not None]
    if not known:
        return None
    return min(known)


def _time_of(commit: Commit) -> str:
    """A commit's clock time as ``HH:MM``."""
    return commit.at.strftime("%H:%M")


def _distinct_hours(commits: list[Commit]) -> list[int]:
    """The sorted clock hours that commits fall into."""
    return sorted({commit.at.hour for commit in commits})


def _details_of(commits: list[Commit]) -> list[str]:
    """Clean subjects of *commits*, newest first, unique, at most four."""
    seen: set[str] = set()
    details: list[str] = []
    for commit in reversed(commits):
        subject = clean_subject(commit.subject)
        if subject is None or subject in seen:
            continue
        seen.add(subject)
        details.append(subject)
        if len(details) == _STORY_COUNT:
            break
    return details


def _kind_of(
    passes: int,
    gap_days: Optional[int],
    changes: int,
    commits: list[Commit],
    answer: Optional[Answer] = None,
    day: Optional[dt.date] = None,
    last_earlier: Optional[dt.date] = None,
) -> str:
    """The first kind that applies to a day of work."""
    if gap_days is None:
        return "arrival"
    if (
        answer is not None
        and answer.answer == "rest"
        and day is not None
        and last_earlier is not None
        and answer.day < day
        and last_earlier <= answer.day
    ):
        return "risen"
    if gap_days >= _RETURN_GAP_DAYS:
        return "return"
    night_commits = sum(
        1 for commit in commits if commit.at.hour < 5
    )
    if night_commits >= 3:
        return "night"
    if passes >= 1:
        return "passed"
    if changes >= _LONG_DAY_CHANGES:
        return "long"
    return "work"


def _score_of(kind: str, changes: int, passes: int) -> int:
    """How loud a story gets to be."""
    bonus = 0
    if kind == "arrival":
        bonus += _ARRIVAL_BONUS
    elif kind == "risen":
        bonus += 300
    elif kind == "return":
        bonus += _RETURN_BONUS
    return changes + _PASS_BONUS * passes + bonus


def _story_of(
    folder: str,
    day_commits: list[Commit],
    earlier: list[Commit],
    answer: Optional[Answer] = None,
    day: Optional[dt.date] = None,
) -> _Story:
    """Build one story from the commits a project made on the day."""
    passes = sum(1 for commit in day_commits if is_pass(commit.subject))
    last_earlier = _last_day(earlier)
    report_date = max(commit.at.date() for commit in day_commits)
    gap_days = None if last_earlier is None else (report_date - last_earlier).days
    rested = ""
    if (
        answer is not None
        and answer.answer == "rest"
        and day is not None
        and last_earlier is not None
        and answer.day < day
        and last_earlier <= answer.day
    ):
        rested = long_date(answer.day)
    night = ""
    early_commits = [c for c in day_commits if c.at.hour < 5]
    if early_commits:
        night = _time_of(early_commits[-1])
    facts = Facts(
        kind=_kind_of(passes, gap_days, len(day_commits), day_commits, answer, day, last_earlier),
        name=title_name(folder),
        first=_time_of(day_commits[0]),
        last=_time_of(day_commits[-1]),
        changes=len(day_commits),
        passes=passes,
        hours=len(_distinct_hours(day_commits)),
        gap_days=gap_days or 0,
        rested=rested,
        night=night,
    )
    return _Story(
        project=folder,
        name=facts.name,
        headline=headline(facts),
        text=story_text(facts),
        last=facts.last,
        changes=len(day_commits),
        details=_details_of(day_commits),
        hours=_distinct_hours(day_commits),
        score=_score_of(facts.kind, len(day_commits), passes),
    )


def _stories_of(
    histories: dict[str, list[Commit]],
    day: dt.date,
    answers: dict[str, Answer],
) -> list[_Story]:
    """Every story of the day, loudest first then by folder name."""
    stories: list[_Story] = []
    for folder, commits in histories.items():
        through = _commits_through(commits, day)
        day_commits = [
            commit for commit in through if commit.at.date() == day
        ]
        if not day_commits:
            continue
        earlier = [
            commit for commit in through if commit.at.date() < day
        ]
        answer = answers.get(folder)
        if answer is not None and answer.day > day:
            answer = None
        stories.append(_story_of(folder, day_commits, earlier, answer, day))
    stories.sort(key=lambda story: (-story.score, story.project))
    return stories


def _lead_of(stories: list[_Story]) -> dict[str, object]:
    """The top story, or a quiet day placeholder."""
    if stories:
        lead = stories[0]
        return {
            "project": lead.project,
            "name": lead.name,
            "headline": lead.headline,
            "text": lead.text,
            "changes": lead.changes,
            "details": list(lead.details),
        }
    return {
        "project": None,
        "name": None,
        "headline": "Nothing Happened",
        "text": "Residents describe the day as lovely.",
        "changes": 0,
        "details": [],
    }


def _brief_of(story: _Story) -> str:
    """One sentence about a story that did not make the front page."""
    count = f"{story.changes:,}"
    if story.changes == 1:
        return f"{story.name}: one change, at {story.last}."
    return f"{story.name}: {count} changes, the last at {story.last}."


def _briefs_of(stories: list[_Story]) -> list[str]:
    """Sentences for stories after the lead and its three articles."""
    return [_brief_of(story) for story in stories[_STORY_COUNT:]]


def _missing_of(
    histories: dict[str, list[Commit]],
    day: dt.date,
    answers: dict[str, Answer],
) -> Optional[dict[str, object]]:
    """A long-absent project, picked by the day's own arithmetic."""
    candidates: list[tuple[str, dt.date, int]] = []
    for folder, commits in histories.items():
        answer = answers.get(folder)
        if answer is not None and answer.day <= day:
            through_up_to_answer = _commits_through(commits, answer.day)
            last_before = (
                max(commit.at for commit in through_up_to_answer).date()
                if through_up_to_answer
                else None
            )
            if answer.answer == "rest":
                if last_before is not None and last_before <= answer.day:
                    continue
            elif answer.answer == "search":
                if (day - answer.day).days < 14:
                    continue
        through = _commits_through(commits, day)
        if len(through) < _MISSING_MIN_COMMITS:
            continue
        last = max(commit.at for commit in through).date()
        idle = (day - last).days
        if idle >= _MISSING_IDLE_DAYS:
            candidates.append((folder, last, len(through)))
    if not candidates:
        return None
    candidates.sort(key=lambda candidate: candidate[0])
    folder, last_seen, total = candidates[day.toordinal() % len(candidates)]
    gone = (day - last_seen).days
    text = (
        f"Last seen {long_date(last_seen)}, after {total:,} changes. "
        f"Gone {gone:,} days. If found, please open."
    )
    answer = answers.get(folder)
    answer_word = answer.answer if answer is not None and answer.day > day else None
    return {"project": folder, "name": title_name(folder), "text": text, "answer": answer_word}


def _farewells_of(
    histories: dict[str, list[Commit]],
    day: dt.date,
    answers: dict[str, Answer],
) -> list[dict[str, object]]:
    """Projects saying goodbye today because their rest answer lands now."""
    farewells: list[dict[str, object]] = []
    for folder in sorted(histories.keys()):
        answer = answers.get(folder)
        if answer is None or answer.answer != "rest" or answer.day != day:
            continue
        through = _commits_through(histories[folder], day)
        if not through:
            continue
        dates = [commit.at.date() for commit in through]
        first_date = min(dates)
        last_date = max(dates)
        count = len(through)
        day_counts: dict[dt.date, int] = {}
        for d in dates:
            day_counts[d] = day_counts.get(d, 0) + 1
        busiest_date = min(
            (d for d, c in day_counts.items() if c == max(day_counts.values()))
        )
        busiest_count = day_counts[busiest_date]
        name = title_name(folder)
        text = farewell_text(name, first_date, last_date, count, busiest_date, busiest_count)
        last_words: Optional[str] = None
        for commit in reversed(through):
            subject = clean_subject(commit.subject)
            if subject is not None:
                last_words = subject
                break
        farewells.append({
            "project": folder,
            "name": name,
            "text": text,
            "last_words": last_words,
        })
    return farewells


def _skyline_of(stories: list[_Story]) -> list[dict[str, object]]:
    """The busiest projects, most changes first."""
    busiest = sorted(
        stories, key=lambda story: (-story.changes, story.project)
    )[:_SKYLINE_SIZE]
    return [
        {"name": story.name, "changes": story.changes, "hours": list(story.hours)}
        for story in busiest
    ]


def compose(
    day: dt.date,
    now: dt.datetime,
    histories: dict[str, list[Commit]],
    unreadable: list[str],
    answers: dict[str, Answer] | None = None,
) -> dict[str, object]:
    """Build the bulletin for *day* from every project's history."""
    resolved_answers = answers if answers is not None else {}
    stories = _stories_of(histories, day, resolved_answers)
    origin = first_day(histories)
    total_changes = sum(story.changes for story in stories)
    return {
        "day": day.isoformat(),
        "date_text": f"{day.strftime('%A')}, {long_date(day)}",
        "complete": day < now.date(),
        "number": None if origin is None else (day - origin).days + 1,
        "earlier": False if origin is None else day > origin,
        "later": day < now.date(),
        "weather": weather(total_changes, len(stories)),
        "lead": _lead_of(stories),
        "stories": [
            {
                "project": story.project,
                "name": story.name,
                "headline": story.headline,
                "text": story.text,
                "changes": story.changes,
                "details": list(story.details),
            }
            for story in stories[1 : _STORY_COUNT]
        ],
        "briefs": _briefs_of(stories),
        "missing": _missing_of(histories, day, resolved_answers),
        "farewells": _farewells_of(histories, day, resolved_answers),
        "skyline": _skyline_of(stories),
        "unreadable": [title_name(folder) for folder in unreadable],
    }