"""src/archive.py: the shelf of back issues and what it remembers."""
from datetime import date, datetime, timedelta, timezone

from src.archive import records, shelf
from src.repos import Commit

DAY = date(2026, 12, 25)


def on(day, count=1, subject="feat: a thing"):
    start = datetime.fromisoformat(day + "T08:00:00").replace(tzinfo=timezone.utc)
    return [Commit(start + timedelta(seconds=i), subject) for i in range(count)]


TOWN = {
    "old-app": on("2024-02-29", 3) + on("2024-03-01", 2) + on("2024-03-02"),
    "vortex": on("2024-03-01", 2) + on("2026-12-24", 5) + on("2026-12-26", 50),
}


def test_the_shelf_runs_from_this_year_back_to_the_first():
    years = shelf(TOWN, DAY)
    assert [(y["year"], y["changes"]) for y in years] == [(2026, 5), (2025, 0), (2024, 8)]
    assert years[1]["days"] == []
    assert years[2]["days"] == [
        {"day": "2024-02-29", "changes": 3, "project": "Old App"},
        {"day": "2024-03-01", "changes": 4, "project": "Old App"},
        {"day": "2024-03-02", "changes": 1, "project": "Old App"}]


def test_an_empty_town_has_an_empty_shelf():
    assert shelf({"a": []}, DAY) == [] and records({}, DAY) == []


def test_records():
    assert records(TOWN, DAY) == [
        {"title": "The busiest day", "text": "24 December 2026: 5 changes, mostly Vortex.", "day": "2026-12-24"},
        {"title": "The longest run", "text": "Three days without a day off, up to 2 March 2024.", "day": "2024-03-02"},
        {"title": "The longest silence", "text": "1,026 days, until Vortex broke it on 24 December 2026.", "day": "2026-12-24"}]


def test_a_single_day_holds_one_record():
    assert records({"a": on("2026-12-01")}, DAY) == [
        {"title": "The busiest day", "text": "1 December 2026: one change, mostly A.", "day": "2026-12-01"}]


def test_equal_records_go_to_the_first():
    town = {"a": on("2026-12-01", 2) + on("2026-12-02", 2) + on("2026-12-05", 2) + on("2026-12-06", 2) + on("2026-12-09", 2)}
    result = records(town, DAY)
    assert [r["day"] for r in result] == ["2026-12-01", "2026-12-02", "2026-12-05"]
    assert result[2]["text"] == "Two days, until A broke it on 5 December 2026."


def test_a_silence_of_one_day():
    assert records({"a": on("2026-12-01") + on("2026-12-03")}, DAY)[1]["text"] == "One day, until A broke it on 3 December 2026."
