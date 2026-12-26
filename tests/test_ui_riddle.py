"""static/riddle.js: the riddle in the paper."""
import json

from playwright.sync_api import expect

OPEN = {"text": "A frog that jumps over late tasks", "choices": ["Vortex", "Everything", "Testchat"],
        "guess": None, "answer": None, "origin": None, "right": 0, "asked": 0}
ORIGIN = {"day": "2026-06-01", "date_text": "1 June 2026"}


def day_of(path):
    return path.split("day=")[1] if "day=" in path else "2026-12-25"


def reply(route, body, status=200):
    route.fulfill(status=status, content_type="application/json", body=json.dumps(body))


def riddles(route_guess=None, answer=None, sent=None, missing=()):
    def extra(route, path):
        if path.startswith("/api/riddle"):
            if day_of(path) in missing:
                reply(route, {"detail": "There is no riddle in this paper."}, 404)
            else:
                reply(route, answer or OPEN)
        elif path == "/api/guesses":
            if sent is not None:
                sent.append((route.request.method, route.request.post_data_json))
            route_guess(route)
        else:
            reply(route, {"detail": "The columnist is out."}, 404)
    return extra


def test_a_right_guess(page, paper_site, edition):
    sent = []
    done = {**OPEN, "guess": "Everything", "answer": "Everything", "origin": ORIGIN, "right": 4, "asked": 6}
    paper_site(lambda path: edition(), riddles(lambda route: reply(route, done), sent=sent))
    page.goto("http://paper.test/")
    expect(page.get_by_test_id("riddle-text")).to_have_text("A frog that jumps over late tasks")
    choices = page.get_by_test_id("riddle-choices").get_by_test_id("riddle-choice")
    expect(choices).to_have_text(["Vortex", "Everything", "Testchat"])
    expect(page.get_by_test_id("riddle-verdict")).to_have_text("")
    expect(page.get_by_test_id("riddle-score")).to_have_text("")
    page.get_by_test_id("riddle-choice").filter(has_text="Everything").click()
    expect(page.get_by_test_id("riddle-verdict")).to_have_text("Right. It was Everything, on 1 June 2026.")
    expect(page.get_by_test_id("riddle-score")).to_have_text("4 of 6 right so far.")
    expect(page.get_by_test_id("riddle-origin")).to_have_attribute("href", "/?day=2026-06-01")
    assert sent == [("POST", {"day": "2026-12-25", "choice": "Everything"})]
    for n in range(3):
        expect(choices.nth(n)).to_be_disabled()
    expect(choices.nth(1)).to_have_class("right")


def test_an_answered_riddle_shows_a_wrong_guess(page, paper_site, edition):
    done = {**OPEN, "guess": "Vortex", "answer": "Testchat", "origin": {"day": "2024-10-18", "date_text": "18 October 2024"}, "right": 0, "asked": 1}
    paper_site(lambda path: edition(), riddles(answer=done))
    page.goto("http://paper.test/")
    expect(page.get_by_test_id("riddle-verdict")).to_have_text("No. It was Testchat, on 18 October 2024.")
    expect(page.get_by_test_id("riddle-score")).to_have_text("0 of 1 right so far.")
    expect(page.get_by_test_id("riddle-origin")).to_have_attribute("href", "/?day=2024-10-18")
    choices = page.get_by_test_id("riddle-choice")
    expect(choices.nth(0)).to_have_class("wrong")
    expect(choices.nth(2)).to_have_class("right")
    expect(choices.nth(1)).to_be_disabled()


def test_a_guess_that_is_not_saved_can_be_made_again(page, paper_site, edition):
    paper_site(lambda path: edition(), riddles(lambda route: reply(route, {"detail": "no"}, 500)))
    page.goto("http://paper.test/")
    page.get_by_test_id("riddle-choice").filter(has_text="Vortex").click()
    expect(page.get_by_test_id("riddle-verdict")).to_have_text("The answer was not saved. Try again.")
    expect(page.get_by_test_id("riddle-choice").filter(has_text="Vortex")).to_be_enabled()


def test_a_paper_without_a_riddle(page, paper_site, edition):
    paper_site(lambda path: edition(day=day_of(path), date_text=day_of(path)), riddles(missing=("2026-12-24",)))
    page.goto("http://paper.test/")
    expect(page.get_by_test_id("riddle")).to_be_visible()
    page.get_by_test_id("earlier").click()
    expect(page.get_by_test_id("issue-date")).to_have_text("2026-12-24")
    expect(page.get_by_test_id("riddle")).to_be_hidden()
    page.get_by_test_id("later").click()
    expect(page.get_by_test_id("riddle")).to_be_visible()


def test_words_from_a_project_are_never_page_code(page, paper_site, edition):
    paper_site(lambda path: edition(), riddles(answer={**OPEN, "text": "<b>bold</b>", "choices": ["<i>a</i>", "B", "C"]}))
    page.goto("http://paper.test/")
    expect(page.get_by_test_id("riddle-text")).to_have_text("<b>bold</b>")
    expect(page.get_by_test_id("riddle-choice").first).to_have_text("<i>a</i>")
