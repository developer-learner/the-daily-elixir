"""src/desk.py: what goes in the paper."""
from datetime import date, datetime, timedelta, timezone

from src.desk import compose, first_day
from src.ledger import Answer
from src.repos import Commit

DAY = date(2026, 12, 25)
NOW = datetime(2026, 12, 26, 9, 0, tzinfo=timezone.utc)


def at(text, subject="fix: something"):
    return Commit(datetime.fromisoformat(text).replace(tzinfo=timezone.utc), subject)


def spread(count, day="2026-12-25", subject="feat: thing"):
    start = datetime.fromisoformat(day + "T08:00:00").replace(tzinfo=timezone.utc)
    return [Commit(start + timedelta(minutes=i), f"{subject} {i}") for i in range(count)]


OLD = [at("2026-12-20T08:00:00", "feat: older")]


def paper(histories, unreadable=(), day=DAY, now=NOW):
    return compose(day, now, histories, list(unreadable))


def test_first_day():
    assert first_day({"a": [at("2026-03-02T08:00:00")], "b": [at("2025-01-09T08:00:00")], "c": []}) == date(2025, 1, 9)
    assert first_day({"a": []}) is None


def test_heading_of_the_paper():
    result = paper({"a": OLD + spread(3)})
    assert result["day"] == "2026-12-25"
    assert result["date_text"] == "Friday, 25 December 2026"
    assert result["number"] == 6
    assert result["complete"] is True
    assert result["earlier"] is True
    assert result["later"] is True
    assert result["weather"] == {"word": "Light airs", "text": "3 changes in one project"}


def test_first_and_last_papers_know_their_ends():
    first = paper({"a": OLD}, day=date(2026, 12, 20))
    assert first["number"] == 1
    assert first["earlier"] is False
    today = paper({"a": OLD}, day=date(2026, 12, 26))
    assert today["later"] is False
    assert today["complete"] is False


def test_order_of_stories_and_briefs():
    histories = {name: OLD + spread(n) for name, n in
                 {"six": 6, "five": 5, "four": 4, "three": 3, "two": 2, "one": 1}.items()}
    result = paper(histories)
    assert result["lead"]["project"] == "six"
    assert [s["project"] for s in result["stories"]] == ["five", "four", "three"]
    assert result["briefs"] == ["Two: 2 changes, the last at 08:01.", "One: one change, at 08:00."]
    assert result["weather"]["text"] == "21 changes in six projects"


def test_equal_scores_are_in_name_order():
    result = paper({"b": OLD + spread(2), "a": OLD + spread(2)})
    assert [result["lead"]["project"], result["stories"][0]["project"]] == ["a", "b"]


def test_a_story_carries_its_facts():
    result = paper({"song-room": OLD + spread(3)})
    lead = result["lead"]
    assert lead["name"] == "Song Room"
    assert lead["headline"] == "Work Continues at Song Room"
    assert lead["text"].startswith("Song Room made 3 changes between 08:00 and 08:02.")
    assert lead["changes"] == 3
    assert lead["details"] == ["Thing 2", "Thing 1", "Thing 0"]


def test_details_are_newest_first_unique_readable_and_at_most_four():
    today = [at("2026-12-25T08:00:00", "feat: a"), at("2026-12-25T08:01:00", "[task T1] attempt 1"),
             at("2026-12-25T08:02:00", "fix: a"), at("2026-12-25T08:03:00", "b"), at("2026-12-25T08:04:00", "c"),
             at("2026-12-25T08:05:00", "d"), at("2026-12-25T08:06:00", "e")]
    assert paper({"p": OLD + today})["lead"]["details"] == ["E", "D", "C", "B"]


def test_a_new_project_is_an_arrival_and_outranks_ordinary_work():
    result = paper({"busy": OLD + spread(150), "baby": spread(1)})
    assert result["lead"]["headline"] == "A New Arrival: Baby"


def test_a_project_back_after_fourteen_days_is_a_return():
    back = paper({"p": [at("2026-12-11T08:00:00")] + spread(2)})
    assert back["lead"]["headline"] == "P Returns After 14 Days"
    not_yet = paper({"p": [at("2026-12-12T08:00:00")] + spread(2)})
    assert not_yet["lead"]["headline"] == "Work Continues at P"


def test_a_return_outranks_ordinary_work():
    result = paper({"busy": OLD + spread(90), "back": [at("2026-11-01T08:00:00")] + spread(1)})
    assert result["lead"]["project"] == "back"


def test_passing_inspection_counts_successes_and_merges():
    today = [at("2026-12-25T08:00:00", "[success] spec v1"), at("2026-12-25T09:00:00", "Merge pull request #1 from a/b")]
    result = paper({"p": OLD + today, "busy": OLD + spread(19)})
    assert result["lead"]["headline"] == "P Passes Inspection Twice"


def test_twenty_changes_make_a_long_day():
    assert paper({"p": OLD + spread(20)})["lead"]["headline"] == "Long Day at P"
    assert paper({"p": OLD + spread(19)})["lead"]["headline"] == "Work Continues at P"


def test_long_day_counts_the_hours_worked():
    today = spread(20) + [at("2026-12-25T23:30:00")]
    assert paper({"p": OLD + today})["lead"]["text"].endswith("The lights were on in two of the day's 24 hours.")


def test_a_quiet_day_says_so():
    result = paper({"p": OLD})
    assert result["lead"] == {"project": None, "name": None, "headline": "Nothing Happened",
                              "text": "Residents describe the day as lovely.", "changes": 0, "details": []}
    assert result["stories"] == [] and result["briefs"] == [] and result["skyline"] == []
    assert result["weather"] == {"word": "Still", "text": "No changes"}


def test_a_back_issue_knows_nothing_of_later_days():
    histories = {"p": OLD + spread(4), "later": spread(9)}
    result = paper(histories, day=date(2026, 12, 20))
    assert result["lead"]["project"] == "p"
    assert result["weather"]["text"] == "One change in one project"
    assert result["missing"] is None


def test_the_day_runs_from_midnight_to_midnight():
    edge = [at("2026-12-24T23:59:59", "x"), at("2026-12-25T00:00:00", "y"), at("2026-12-25T23:59:59", "z"),
            at("2026-12-26T00:00:00", "w")]
    assert paper({"p": OLD + edge})["lead"]["details"] == ["Z", "Y"]


def test_missing_needs_thirty_days_and_five_changes():
    gone = spread(5, day="2026-11-25")
    assert paper({"p": OLD, "gone": gone})["missing"] == {
        "project": "gone", "name": "Gone",
        "text": "Last seen 25 November 2026, after 5 changes. Gone 30 days. If found, please open.",
        "answer": None}
    assert paper({"p": OLD, "gone": spread(5, day="2026-11-26")})["missing"] is None
    assert paper({"p": OLD, "gone": spread(4, day="2026-11-25")})["missing"] is None


def test_missing_takes_turns():
    histories = {"p": OLD, "x": spread(5, day="2026-01-05"), "y": spread(6, day="2026-01-05")}
    names = [paper(histories, day=DAY + timedelta(days=i), now=NOW + timedelta(days=9))["missing"]["project"]
             for i in range(4)]
    assert names in (["x", "y", "x", "y"], ["y", "x", "y", "x"])


def test_skyline_lists_the_ten_busiest():
    histories = {f"p{n:02}": OLD + spread(n) for n in range(1, 13)}
    town = paper(histories)["skyline"]
    assert len(town) == 10
    assert town[0] == {"name": "P12", "changes": 12, "hours": [8]}
    assert [b["changes"] for b in town] == list(range(12, 2, -1))


def test_skyline_hours_are_sorted_and_unique():
    today = [at("2026-12-25T00:10:00"), at("2026-12-25T00:50:00"), at("2026-12-25T23:00:00")]
    assert paper({"p": OLD + today})["skyline"][0]["hours"] == [0, 23]


def test_unreadable_projects_are_named():
    assert paper({"p": OLD}, ["code-lens"])["unreadable"] == ["Code Lens"]


GONE = spread(5, day="2026-06-05") + [at("2026-06-06T10:00:00", "feat: add the login page"), at("2026-06-06T10:05:00", "chore: tidy")]


def answered(answer, day):
    return {"gone": Answer(answer=answer, day=date.fromisoformat(day))}


def told(histories, answers, day=DAY):
    return compose(day, NOW, histories, [], answers)


def test_an_unanswered_notice_says_so():
    assert told({"p": OLD, "gone": GONE}, {})["missing"]["answer"] is None
    assert told({"p": OLD}, {})["farewells"] == []


def test_yesterdays_paper_keeps_its_notice_and_shows_todays_answer():
    result = told({"p": OLD, "gone": GONE}, answered("rest", "2026-12-26"))
    assert result["missing"]["project"] == "gone"
    assert result["missing"]["answer"] == "rest"
    assert result["farewells"] == []


def test_the_farewell_runs_in_the_paper_of_the_day_it_was_answered():
    result = told({"p": OLD, "gone": GONE}, answered("rest", "2026-12-25"))
    assert result["missing"] is None
    assert result["farewells"] == [{
        "project": "gone", "name": "Gone", "last_words": "Add the login page",
        "text": "Gone is at rest. It came to town on 5 June 2026 and was last seen on 6 June 2026, after 7 changes. "
                "Its busiest day was 5 June 2026, with five."}]


def test_a_farewell_without_readable_last_words():
    silent = [at(f"2026-06-0{n}T10:00:00", "chore: tidy") for n in range(1, 6)]
    assert told({"gone": silent}, answered("rest", "2026-12-25"))["farewells"][0]["last_words"] is None


def test_a_farewell_knows_nothing_of_later_days():
    later = GONE + [at("2026-12-26T08:00:00", "feat: hello again")]
    assert "after 7 changes" in told({"gone": later}, answered("rest", "2026-12-25"))["farewells"][0]["text"]


def test_a_project_at_rest_is_not_missing():
    result = told({"p": OLD, "gone": GONE}, answered("rest", "2026-12-01"))
    assert result["missing"] is None and result["farewells"] == []


def test_a_search_buys_fourteen_days():
    town = {"p": OLD, "gone": GONE}
    assert told(town, answered("search", "2026-12-25"))["missing"] is None
    assert told(town, answered("search", "2026-12-12"))["missing"] is None
    again = told(town, answered("search", "2026-12-11"))["missing"]
    assert again["project"] == "gone" and again["answer"] is None
    assert told(town, answered("search", "2026-12-26"))["missing"]["answer"] == "search"


def test_a_project_at_rest_that_works_again_leads_the_paper():
    town = {"busy": OLD + spread(150), "new": spread(1), "gone": GONE + [at("2026-12-25T09:00:00", "feat: hello")]}
    result = told(town, answered("rest", "2026-12-12"))
    assert result["lead"]["headline"] == "Gone Is Alive"
    assert "laid to rest on 12 December 2026" in result["lead"]["text"]


def test_it_is_alive_only_once():
    town = {"gone": GONE + [at("2026-12-20T09:00:00", "feat: hello"), at("2026-12-25T09:00:00", "feat: more")]}
    assert told(town, answered("rest", "2026-12-12"))["lead"]["headline"] == "Work Continues at Gone"


def test_an_answer_for_a_project_that_left_town_is_ignored():
    result = told({"p": OLD}, answered("rest", "2026-12-25"))
    assert result["farewells"] == [] and result["missing"] is None


def test_three_changes_in_the_small_hours_are_news():
    late = [at("2026-12-25T00:10:00"), at("2026-12-25T02:00:00"), at("2026-12-25T04:59:00"), at("2026-12-25T21:00:00", "[success] done")]
    lead = paper({"p": OLD + late})["lead"]
    assert lead["headline"] == "Lights Seen at P After Midnight"
    assert lead["text"].endswith("A lamp was still burning at 04:59.")
    early = [at("2026-12-25T00:10:00"), at("2026-12-25T02:00:00"), at("2026-12-25T05:00:00")]
    assert paper({"p": OLD + early})["lead"]["headline"] == "Work Continues at P"


def test_long_absences_are_counted_with_a_comma():
    gone = spread(5, day="2020-04-06")
    assert "Gone 2,454 days." in paper({"p": OLD, "gone": gone})["missing"]["text"]


def test_a_back_issue_does_not_count_later_changes_of_a_missing_project():
    gone = spread(5, day="2026-06-05") + [at("2026-12-26T08:00:00", "feat: later")]
    assert "after 5 changes" in paper({"p": OLD, "gone": gone})["missing"]["text"]
