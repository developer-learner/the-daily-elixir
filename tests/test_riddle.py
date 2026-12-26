"""src/riddle.py: whose work was this?"""
from datetime import date, datetime, timedelta, timezone

from src.repos import Commit
from src.riddle import riddle_of

DAY = date(2026, 12, 25)


def did(*subjects, day="2026-06-01"):
    start = datetime.fromisoformat(day + "T08:00:00").replace(tzinfo=timezone.utc)
    return [Commit(start + timedelta(minutes=i), s) for i, s in enumerate(subjects)]


TOWN = {
    "vortex": did("feat: show the queue beside every model", "fix: the row blinks until the unload ends"),
    "song-room": did("feat: rain on a tin roof in the afternoon"),
    "everything": did("feat: a frog that jumps over late tasks", "feat: keep the list when the phone is offline"),
    "testchat": did("feat: a copied chat shows where it came from"),
}


def test_a_riddle_has_three_different_choices_and_a_true_answer():
    for n in range(60):
        riddle = riddle_of(TOWN, DAY + timedelta(days=n))
        assert len(set(riddle["choices"])) == 3
        assert riddle["answer"] in riddle["choices"]
        assert set(riddle) == {"text", "choices", "answer", "day", "date_text"}
        assert riddle["day"] == "2026-06-01" and riddle["date_text"] == "1 June 2026"


def test_the_riddle_of_a_day_never_changes_and_days_differ():
    assert riddle_of(TOWN, DAY) == riddle_of(dict(reversed(TOWN.items())), DAY)
    many = [riddle_of(TOWN, DAY + timedelta(days=n)) for n in range(40)]
    assert len({r["text"] for r in many}) >= 5
    assert {r["choices"].index(r["answer"]) for r in many} == {0, 1, 2}


def test_only_work_from_before_the_day_is_asked():
    later = {**TOWN, "vortex": did("feat: show the queue beside every model", day="2026-12-25")}
    assert "Vortex" not in riddle_of(later, DAY)["choices"]
    assert riddle_of({k: v for k, v in later.items() if k != "testchat"}, DAY) is None


def test_work_that_gives_itself_away_or_says_nothing_is_not_asked():
    town = {**TOWN, "testchat": did("feat: testchat opens the last chat again", "fix: typo", "docs: describe the whole build"),
            "song-room": did("feat: make the Song Room quieter at night")}
    assert riddle_of(town, DAY) is None


def test_the_same_words_in_two_projects_cannot_both_be_offered():
    same = "feat: add the first version of the page"
    town = {"a1": did(same), "b1": did(same), "c1": did(same), "d1": did("feat: something else that is long enough")}
    for n in range(20):
        riddle = riddle_of(town, DAY + timedelta(days=n))
        assert riddle is None or riddle["text"] == "Something else that is long enough"


def test_only_plain_language_is_asked():
    for odd in ("feat: set MAX_TURNS for the whole tool loop", "feat: wire Sidebar into App.tsx at last", "feat: step 5 of the big spring cleaning",
                "feat: call `load` before the page opens", "feat: narrow the mypyGuard for every scan", "feat: remove api/routes and the old cloud sync",
                "feat: " + "a very long story " * 6):
        town = {**TOWN, "vortex": did(odd), "testchat": []}
        assert riddle_of(town, DAY) is None, odd


def test_too_few_projects_make_no_riddle():
    assert riddle_of({}, DAY) is None
    assert riddle_of({"vortex": TOWN["vortex"], "everything": TOWN["everything"]}, DAY) is None


FIRST = ("quiet", "early", "second", "little", "broken", "honest", "narrow", "golden", "wooden", "simple")
LAST = ("window", "garden", "ladder", "station", "harbour", "kitchen", "market", "bridge", "lantern", "letter")


def big_town():
    town = {name: did(*[f"feat: {name[0]} builder paints the {a} {b} again" for a in FIRST for b in LAST])
            for name in ("vortex", "everything", "testchat", "lighthouse", "bookshelf", "portfolio")}
    return {**town, "spark": did("feat: a single thing that was ever said here")}


def test_no_work_is_asked_again_within_sixty_days():
    town = big_town()
    asked = [riddle_of(town, DAY + timedelta(days=n))["text"] for n in range(180)]
    for n in range(len(asked)):
        assert asked[n] not in asked[max(0, n - 59):n], n


def test_a_small_project_has_its_turn_and_every_big_one_too():
    town = big_town()
    answers = [riddle_of(town, DAY + timedelta(days=n))["answer"] for n in range(120)]
    assert answers.count("Spark") <= 2
    assert set(answers) >= {"Vortex", "Everything", "Testchat", "Lighthouse", "Bookshelf", "Portfolio"}


def test_new_work_does_not_bring_an_old_riddle_back():
    town = big_town()
    asked = []
    for n in range(90):
        day = DAY + timedelta(days=n)
        town["vortex"] = town["vortex"] + did(f"feat: another {FIRST[n % 10]} {LAST[n // 10]} for the evening", day=(day - timedelta(days=1)).isoformat())
        text = riddle_of(town, day)["text"]
        assert text not in asked[-59:], n
        asked.append(text)
