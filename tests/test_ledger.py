"""src/ledger.py: what the reader answered and the columns already printed."""
from datetime import date

import pytest

from src.ledger import (Answer, Guess, LedgerDamaged, read_answers, read_column, read_guesses, save_answer,
                        save_column, save_guess)

DAY = date(2026, 12, 26)


def test_an_empty_ledger(tmp_path):
    assert read_answers(tmp_path / "not-there") == {}


def test_answers_are_kept_and_replaced(tmp_path):
    folder = tmp_path / "data"
    save_answer(folder, "northstar", Answer(answer="search", day=DAY))
    save_answer(folder, "old app", Answer(answer="rest", day=DAY))
    save_answer(folder, "northstar", Answer(answer="rest", day=date(2026, 12, 27)))
    answers = read_answers(folder)
    assert sorted(answers) == ["northstar", "old app"]
    assert answers["northstar"].answer == "rest"
    assert answers["northstar"].day == date(2026, 12, 27)


def test_an_answer_can_be_taken_back(tmp_path):
    save_answer(tmp_path, "northstar", Answer(answer="rest", day=DAY))
    save_answer(tmp_path, "northstar", None)
    save_answer(tmp_path, "never-answered", None)
    assert read_answers(tmp_path) == {}


@pytest.mark.parametrize("damage", ["", "{\"northstar\": ", "[]", "{\"northstar\": {\"answer\": \"maybe\", \"day\": \"2026-12-26\"}}"])
def test_a_damaged_ledger_is_never_written_over(tmp_path, damage):
    save_answer(tmp_path, "northstar", Answer(answer="rest", day=DAY))
    book = tmp_path / "answers.json"
    book.write_text(damage)
    with pytest.raises(LedgerDamaged):
        read_answers(tmp_path)
    with pytest.raises(LedgerDamaged):
        save_answer(tmp_path, "vortex", Answer(answer="rest", day=DAY))
    assert book.read_text() == damage


def test_saving_leaves_no_loose_files(tmp_path):
    save_answer(tmp_path, "northstar", Answer(answer="rest", day=DAY))
    save_column(tmp_path, DAY, {"sentences": ["A."], "struck": []})
    assert sorted(p.name for p in tmp_path.rglob("*") if p.is_file()) == ["2026-12-26.json", "answers.json"]


def test_a_printed_column_stays(tmp_path):
    assert read_column(tmp_path, DAY) is None
    save_column(tmp_path, DAY, {"sentences": ["Café at 08:00."], "struck": []})
    assert read_column(tmp_path, DAY) == {"sentences": ["Café at 08:00."], "struck": []}
    assert read_column(tmp_path, date(2026, 12, 25)) is None


def test_a_damaged_column_can_be_written_again(tmp_path):
    save_column(tmp_path, DAY, {"sentences": ["A."], "struck": []})
    (tmp_path / "columns" / "2026-12-26.json").write_text("{")
    assert read_column(tmp_path, DAY) is None


def test_the_first_guess_counts(tmp_path):
    assert read_guesses(tmp_path) == {}
    save_guess(tmp_path, DAY, Guess(choice="Vortex", right=False))
    save_guess(tmp_path, DAY, Guess(choice="Everything", right=True))
    save_guess(tmp_path, date(2026, 12, 25), Guess(choice="Testchat", right=True))
    guesses = read_guesses(tmp_path)
    assert guesses[DAY] == Guess(choice="Vortex", right=False)
    assert guesses[date(2026, 12, 25)].right is True


@pytest.mark.parametrize("damage", ["", "[]", "{\"soon\": {\"choice\": \"A\", \"right\": true}}"])
def test_damaged_guesses_are_never_written_over(tmp_path, damage):
    book = tmp_path / "guesses.json"
    book.write_text(damage)
    with pytest.raises(LedgerDamaged):
        read_guesses(tmp_path)
    with pytest.raises(LedgerDamaged):
        save_guess(tmp_path, DAY, Guess(choice="Vortex", right=False))
    assert book.read_text() == damage
