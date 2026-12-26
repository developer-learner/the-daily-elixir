"""Archive analytics over commit histories."""

from __future__ import annotations

import logging
from datetime import date, timedelta
from typing import Dict

from pydantic import BaseModel

from src.phrases import long_date, number_word, title_name
from src.repos import Commit

logger = logging.getLogger(__name__)


class DayInfo(BaseModel):
    """Aggregated commit data for a single calendar day."""

    day: date
    total_changes: int
    project_counts: Dict[str, int]

    @property
    def busiest_project(self) -> str:
        """Return the project with the most changes; ties broken by folder name."""
        return min(self.project_counts, key=lambda p: (-self.project_counts[p], p))


def _group_by_day(histories: dict[str, list[Commit]], until: date) -> list[DayInfo]:
    """Group commits by day and count changes per project.

    Only includes days whose date is not after *until*.
    Returns sorted list of DayInfo ordered by date ascending.
    """
    day_map: dict[date, dict[str, int]] = {}
    for project, commits in histories.items():
        for commit in commits:
            commit_date = commit.at.date()
            if commit_date <= until:
                if commit_date not in day_map:
                    day_map[commit_date] = {}
                day_map[commit_date][project] = day_map[commit_date].get(project, 0) + 1

    result = [
        DayInfo(day=d, total_changes=sum(p.values()), project_counts=p)
        for d, p in day_map.items()
    ]
    result.sort(key=lambda info: info.day)
    return result


def shelf(histories: dict[str, list[Commit]], until: date) -> list[dict]:
    """Build yearly archive entries from *until* back to the first change year.

    Each entry contains ``year``, ``changes``, and ``days`` (per-day breakdown).
    Years with no changes are included with zero counts.
    Returns an empty list when there are no changes at all.
    """
    day_infos = _group_by_day(histories, until)
    if not day_infos:
        logger.debug("shelf: no changes found up to %s", until.isoformat())
        return []

    first_year = day_infos[0].day.year
    current_year = until.year

    years_desc: list[int] = list(range(current_year, first_year - 1, -1))

    year_data: dict[int, tuple[int, list[dict]]] = {y: (0, []) for y in years_desc}

    for info in day_infos:
        y = info.day.year
        if y in year_data:
            total, days_list = year_data[y]
            days_list.append(
                {
                    "day": info.day.isoformat(),
                    "changes": info.total_changes,
                    "project": title_name(info.busiest_project),
                }
            )
            year_data[y] = (total + info.total_changes, days_list)

    result: list[dict] = []
    for y in years_desc:
        total, days_list = year_data[y]
        result.append({"year": y, "changes": total, "days": days_list})

    logger.debug("shelf: built %d year entries", len(result))
    return result


def _find_longest_run(day_infos: list[DayInfo]) -> tuple[int, date] | None:
    """Find the longest consecutive run of days with changes.

    Returns (run_length, last_day_of_run) or None if no run longer than one day exists.
    """
    if len(day_infos) < 2:
        return None

    best_len = 1
    best_end = day_infos[0].day
    cur_len = 1
    cur_start_idx = 0

    for i in range(1, len(day_infos)):
        if (day_infos[i].day - day_infos[i - 1].day) == timedelta(days=1):
            cur_len += 1
        else:
            if cur_len > best_len:
                best_len = cur_len
                best_end = day_infos[cur_start_idx + cur_len - 1].day
            cur_len = 1
            cur_start_idx = i

    if cur_len > best_len:
        best_len = cur_len
        best_end = day_infos[cur_start_idx + cur_len - 1].day

    if best_len > 1:
        return (best_len, best_end)
    return None


def _find_longest_silence(day_infos: list[DayInfo]) -> tuple[int, date, str] | None:
    """Find the longest gap between two consecutive active days.

    Returns (gap_length, day_that_ended_the_silence, project_on_that_day) or None.
    The gap is the number of days without changes between two days that have changes.
    """
    if len(day_infos) < 2:
        return None

    best_gap = 0
    best_end_day: date | None = None
    best_project = ""

    for i in range(1, len(day_infos)):
        gap = (day_infos[i].day - day_infos[i - 1].day).days - 1
        if gap > best_gap:
            best_gap = gap
            best_end_day = day_infos[i].day
            best_project = day_infos[i].busiest_project

    if best_gap >= 1 and best_end_day is not None:
        return (best_gap, best_end_day, best_project)
    return None


def records(histories: dict[str, list[Commit]], until: date) -> list[dict]:
    """Build record entries highlighting notable patterns in commit history.

    Produces up to three records: busiest day, longest run, and longest silence.
    Returns an empty list when there are no changes at all.
    """
    day_infos = _group_by_day(histories, until)
    if not day_infos:
        logger.debug("records: no changes found up to %s", until.isoformat())
        return []

    result: list[dict] = []

    # 1. The busiest day — earliest wins on tie
    busiest_info = max(day_infos, key=lambda info: info.total_changes)
    busiest_count = busiest_info.total_changes
    busiest_project = title_name(busiest_info.busiest_project)
    count_str = "one change" if busiest_count == 1 else f"{busiest_count:,} changes"
    result.append(
        {
            "title": "The busiest day",
            "text": f"{long_date(busiest_info.day)}: {count_str}, mostly {busiest_project}.",
            "day": busiest_info.day.isoformat(),
        }
    )

    # 2. The longest run — only when longer than one day
    run = _find_longest_run(day_infos)
    if run is not None:
        run_len, run_end = run
        run_word = number_word(run_len).capitalize()
        result.append(
            {
                "title": "The longest run",
                "text": f"{run_word} days without a day off, up to {long_date(run_end)}.",
                "day": run_end.isoformat(),
            }
        )

    # 3. The longest silence — only when there is at least one silent day
    silence = _find_longest_silence(day_infos)
    if silence is not None:
        gap_len, end_day, project = silence
        gap_word = number_word(gap_len).capitalize()
        project_title = title_name(project)
        result.append(
            {
                "title": "The longest silence",
                "text": f"{gap_word} day{'s' if gap_len != 1 else ''}, until {project_title} broke it on {long_date(end_day)}.",
                "day": end_day.isoformat(),
            }
        )

    logger.debug("records: built %d record entries", len(result))
    return result