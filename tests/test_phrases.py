"""src/phrases.py: every sentence the paper can print."""
from datetime import date

import pytest

from src.phrases import (Facts, clean_subject, farewell_text, headline, is_pass, long_date, number_word, story_text,
                         title_name, weather)


def facts(**changes):
    base = {"name": "Vortex", "kind": "work", "changes": 5, "first": "09:10", "last": "11:20",
            "passes": 0, "gap_days": 0, "hours": 3}
    return Facts(**{**base, **changes})


@pytest.mark.parametrize("folder,shown", [
    ("sw-dev-blueprint", "Sw Dev Blueprint"), ("ChatUI", "ChatUI"), ("k_app", "K App"), ("vortex", "Vortex")])
def test_title_name(folder, shown):
    assert title_name(folder) == shown


@pytest.mark.parametrize("n,word", [(1, "one"), (2, "two"), (12, "twelve"), (13, "13"), (1234, "1,234"), (0, "0")])
def test_number_word(n, word):
    assert number_word(n) == word


@pytest.mark.parametrize("given,expected", [
    ({"kind": "arrival"}, "A New Arrival: Vortex"),
    ({"kind": "return", "gap_days": 40}, "Vortex Returns After 40 Days"),
    ({"kind": "passed", "passes": 1}, "Vortex Passes Inspection"),
    ({"kind": "passed", "passes": 2}, "Vortex Passes Inspection Twice"),
    ({"kind": "passed", "passes": 3}, "Vortex Passes Inspection Three Times"),
    ({"kind": "passed", "passes": 4}, "Inspector Kept Busy at Vortex"),
    ({"kind": "passed", "passes": 7}, "Inspector Kept Busy at Vortex"),
    ({"kind": "passed", "passes": 8}, "Inspector All but Moves In at Vortex"),
    ({"kind": "night", "night": "03:12", "name": "Tea Shop"}, "Lights Seen at Tea Shop After Midnight"),
    ({"kind": "long"}, "Long Day at Vortex"),
    ({"kind": "work"}, "Work Continues at Vortex")])
def test_headline(given, expected):
    assert headline(facts(**given)) == expected


@pytest.mark.parametrize("given,expected", [
    ({}, "Vortex made 5 changes between 09:10 and 11:20. Nobody complained about the noise."),
    ({"changes": 1, "last": "09:10"}, "Vortex made one change, at 09:10. Nobody complained about the noise."),
    ({"changes": 3, "last": "09:10"}, "Vortex made 3 changes, all at 09:10. Nobody complained about the noise."),
    ({"kind": "arrival"}, "Vortex made 5 changes between 09:10 and 11:20. It is the first anyone here has heard of it."),
    ({"kind": "return", "gap_days": 40},
     "Vortex made 5 changes between 09:10 and 11:20. The curtains had been drawn for 40 days."),
    ({"kind": "passed", "passes": 1}, "Vortex made 5 changes between 09:10 and 11:20. The inspector signed the book once."),
    ({"kind": "passed", "passes": 2}, "Vortex made 5 changes between 09:10 and 11:20. The inspector signed the book twice."),
    ({"kind": "passed", "passes": 7},
     "Vortex made 5 changes between 09:10 and 11:20. The inspector signed the book seven times."),
    ({"kind": "long", "changes": 1200, "hours": 9},
     "Vortex made 1,200 changes between 09:10 and 11:20. The lights were on in nine of the day's 24 hours."),
    ({"kind": "long", "changes": 20, "hours": 1},
     "Vortex made 20 changes between 09:10 and 11:20. The lights were on in one of the day's 24 hours.")])
def test_story_text(given, expected):
    assert story_text(facts(**given)) == expected


@pytest.mark.parametrize("changes,projects,word,text", [
    (0, 0, "Still", "No changes"), (1, 1, "Light airs", "One change in one project"),
    (9, 2, "Light airs", "9 changes in two projects"), (10, 1, "Fresh breeze", "10 changes in one project"),
    (49, 3, "Fresh breeze", "49 changes in three projects"), (50, 3, "Strong winds", "50 changes in three projects"),
    (149, 3, "Strong winds", "149 changes in three projects"), (1150, 14, "Storm", "1,150 changes in 14 projects")])
def test_weather(changes, projects, word, text):
    assert weather(changes, projects) == {"word": word, "text": text}


@pytest.mark.parametrize("subject,shown", [
    ("feat(ui): a rare failure is named", "A rare failure is named"), ("fix!: stop at noon", "Stop at noon"),
    ("Add the storage tables", "Add the storage tables"), ("  refactor:   tidy  ", "Tidy"),
    ("[task T8] attempt 1", None), ("Merge pull request #3 from x/y", None), ("Merge branch 'a'", None),
    ("docs: record spec v155", None), ("chore(deps): bump", None), ("test: more", None), ("ci: x", None),
    ("build: x", None), ("", None), ("feat:", None), ("Merged cells show", "Merged cells show")])
def test_clean_subject(subject, shown):
    assert clean_subject(subject) == shown


def test_long_subject_is_cut_between_words():
    shown = clean_subject("word " * 40)
    assert shown.endswith("word…")
    assert 90 <= len(shown) <= 110


@pytest.mark.parametrize("subject,expected", [
    ("[success] spec v3", True), ("Merge pull request #3 from x/y", True), ("Merge branch 'a'", False),
    ("a [success] story", False)])
def test_is_pass(subject, expected):
    assert is_pass(subject) is expected


def test_long_date():
    assert long_date(date(2026, 6, 6)) == "6 June 2026"


def test_a_project_that_was_laid_to_rest_and_works_again():
    assert headline(facts(kind="risen", rested="12 December 2026", gap_days=60, name="Tea Shop")) == "Tea Shop Is Alive"
    risen = facts(kind="risen", rested="12 December 2026", gap_days=60)
    assert story_text(risen) == ("Vortex made 5 changes between 09:10 and 11:20. "
                                 "It was laid to rest on 12 December 2026 and has asked for its room back.")


def test_farewell_text():
    assert farewell_text("Northstar", date(2026, 3, 4), date(2026, 6, 6), 1014, date(2026, 6, 5), 9) == (
        "Northstar is at rest. It came to town on 4 March 2026 and was last seen on 6 June 2026, after 1,014 changes. "
        "Its busiest day was 5 June 2026, with nine.")


def test_farewell_to_a_project_that_never_had_a_busy_day():
    assert farewell_text("Northstar", date(2026, 3, 4), date(2026, 6, 6), 5, date(2026, 3, 4), 1) == (
        "Northstar is at rest. It came to town on 4 March 2026 and was last seen on 6 June 2026, after 5 changes.")


def test_a_lamp_in_the_night():
    assert story_text(facts(kind="night", night="03:12")) == (
        "Vortex made 5 changes between 09:10 and 11:20. A lamp was still burning at 03:12.")
