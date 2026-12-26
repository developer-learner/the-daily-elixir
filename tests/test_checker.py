"""src/checker.py: every number, month and weekday in a column must be in the record."""
import pytest

from src.checker import check_column, numbers_in, split_sentences

FACTS = [
    "The day was Friday, 25 December 2026.",
    "Everything made 124 changes between 10:18 and 23:11. The inspector signed the book nine times.",
    "Project Repl is missing. Last seen 6 April 2020, after 5 changes. Gone 2454 days.",
]


@pytest.mark.parametrize("text,found", [
    ("Nothing to count here.", []),
    ("It made 1,002 changes.", ["1002"]),
    ("Between 10:18 and 9:05 it rained.", ["10:18", "9:05"]),
    ("Nine lamps and twelve cats.", ["9", "12"]),
    ("Twenty-one lamps, forty cats.", ["21", "40"]),
    ("Gone two thousand four hundred and fifty-four days.", ["2454"]),
    ("A hundred and twenty-four changes.", ["124"]),
    ("One would think no one cared.", []),
    ("A dozen buns.", ["12"]),
    ("Seventeen windows and 3 doors.", ["17", "3"]),
])
def test_numbers_are_read_in_digits_and_words(text, found):
    assert numbers_in(text) == found


def test_sentences_are_split():
    text = "Vortex slept. The clock said 10:18. Nobody asked!  Fine."
    assert split_sentences(text) == ["Vortex slept.", "The clock said 10:18.", "Nobody asked!", "Fine."]


def test_a_true_column_is_kept_whole():
    text = ("Everything worked from 10:18 on Friday. A hundred and twenty-four changes is a lot of hammering. "
            "Project Repl has been gone since April 2020, two thousand four hundred and fifty-four days.")
    column = check_column(text, FACTS)
    assert len(column.sentences) == 3
    assert column.struck == []


@pytest.mark.parametrize("bad,word", [
    ("It made 125 changes before supper.", "125"),
    ("Forty neighbours complained.", "Forty"),
    ("The lights went out at 23:12.", "23:12"),
    ("It has been quiet since March.", "March"),
    ("Everyone remembers last Tuesday.", "Tuesday"),
])
def test_what_the_record_does_not_show_is_struck(bad, word):
    column = check_column(f"Everything was busy. {bad} The kettle was on.", FACTS)
    assert column.sentences == ["Everything was busy.", "The kettle was on."]
    assert [(s.text, s.reason) for s in column.struck] == [(bad, f"The record does not show {word}.")]


def test_digits_and_words_mean_the_same():
    assert check_column("The inspector signed 9 times.", FACTS).struck == []
    assert check_column("Five changes, then silence.", FACTS).struck == []


def test_may_and_march_as_ordinary_words():
    assert check_column("You may march past it.", FACTS).struck == []


def test_line_breaks_do_not_matter():
    column = check_column("Vortex slept.\n\nThe town\nwatched.", FACTS)
    assert column.sentences == ["Vortex slept.", "The town watched."]


def test_days_may_be_written_in_words():
    assert numbers_in("on the twenty-fourth, the thirty-first and the Fortieth") == ["24", "31"]
    facts = ["The day was Thursday, 24 December 2026."]
    assert check_column("Not a soul on the twenty-fourth.", facts).struck == []
    assert check_column("Not a soul on the twenty-third.", facts).struck[0].reason == "The record does not show twenty-third."


def test_the_wrong_number_is_named_as_it_is_written():
    assert check_column("Two hundred and thirty-five cats came.", ["No cats."]).struck[0].reason == "The record does not show Two hundred and thirty-five."


def test_a_dozen_and_a_scale_make_one_number():
    assert numbers_in("Two dozen ducks, one thousand and two geese") == ["24", "1002"]
    assert check_column("Nine-hundred ducks came.", ["None."]).struck[0].reason == "The record does not show Nine-hundred."
