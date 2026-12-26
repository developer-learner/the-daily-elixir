"""Answering the Missing notice and the farewells, in a real browser."""
import json

import pytest
from playwright.sync_api import expect


class Desk:
    """A scripted server that remembers the last answer."""

    def __init__(self, edition, status=204):
        self.edition, self.status, self.answer, self.posts = edition, status, None, []

    def paper(self, path):
        return self.edition(missing={"project": "north-star", "name": "North Star", "text": "Last seen.", "answer": self.answer})

    def extra(self, route, path):
        if path == "/api/answers" and route.request.method == "POST":
            body = json.loads(route.request.post_data)
            self.posts.append(body)
            if self.status == 204:
                self.answer = body["answer"]
                route.fulfill(status=204)
            else:
                route.fulfill(status=self.status, content_type="application/json",
                              body=json.dumps({"detail": "The ledger is damaged. Nothing was changed."}))
            return
        route.fulfill(status=404, content_type="application/json", body="{}")


@pytest.fixture()
def desk(edition):
    return Desk(edition)


def open_paper(page, paper_site, desk):
    paper_site(desk.paper, desk.extra)
    page.goto("http://paper.test/")
    expect(page.get_by_test_id("missing")).to_be_visible()


def test_an_open_notice_offers_two_answers(page, paper_site, desk):
    open_paper(page, paper_site, desk)
    expect(page.get_by_test_id("let-rest")).to_be_visible()
    expect(page.get_by_test_id("keep-looking")).to_be_visible()
    expect(page.get_by_test_id("missing-reply")).to_be_hidden()
    expect(page.get_by_test_id("take-back")).to_be_hidden()


def test_letting_it_rest_and_taking_it_back(page, paper_site, desk):
    open_paper(page, paper_site, desk)
    page.get_by_test_id("let-rest").click()
    expect(page.get_by_test_id("missing-reply")).to_have_text("The farewell runs in the next paper.")
    expect(page.get_by_test_id("missing-answers")).to_be_hidden()
    expect(page.get_by_test_id("take-back")).to_be_focused()
    page.get_by_test_id("take-back").click()
    expect(page.get_by_test_id("missing-answers")).to_be_visible()
    expect(page.get_by_test_id("missing-reply")).to_be_hidden()
    expect(page.get_by_test_id("let-rest")).to_be_focused()
    assert desk.posts == [{"project": "north-star", "answer": "rest"}, {"project": "north-star", "answer": None}]


def test_keep_looking(page, paper_site, desk):
    open_paper(page, paper_site, desk)
    page.get_by_test_id("keep-looking").click()
    expect(page.get_by_test_id("missing-reply")).to_have_text("The search goes on. We will ask again in two weeks.")
    assert desk.posts == [{"project": "north-star", "answer": "search"}]


def test_an_earlier_answer_is_shown_again(page, paper_site, desk):
    desk.answer = "rest"
    open_paper(page, paper_site, desk)
    expect(page.get_by_test_id("missing-reply")).to_have_text("The farewell runs in the next paper.")
    expect(page.get_by_test_id("take-back")).to_be_visible()
    expect(page.get_by_test_id("missing-answers")).to_be_hidden()


def test_an_answer_that_was_not_saved_says_so(page, paper_site, desk):
    desk.status = 500
    open_paper(page, paper_site, desk)
    page.get_by_test_id("let-rest").click()
    expect(page.get_by_test_id("missing-reply")).to_have_text("The ledger is damaged. Nothing was changed.")
    expect(page.get_by_test_id("missing-answers")).to_be_visible()
    expect(page.get_by_test_id("let-rest")).to_be_enabled()
    expect(page.get_by_test_id("take-back")).to_be_hidden()


def test_farewells_are_printed(page, paper_site, edition):
    farewells = [
        {"project": "a", "name": "Old <b>App</b>", "text": "Old App is at rest.", "last_words": "Add the login page"},
        {"project": "b", "name": "Quiet", "text": "Quiet is at rest.", "last_words": None}]
    paper_site(lambda path: edition(farewells=farewells))
    page.goto("http://paper.test/")
    expect(page.get_by_test_id("farewells")).to_be_visible()
    expect(page.get_by_test_id("farewell-list").get_by_test_id("farewell")).to_have_count(2)
    expect(page.get_by_test_id("farewell").first).to_contain_text("Old <b>App</b>")
    expect(page.get_by_test_id("last-words")).to_have_text(["Its last words: Add the login page"])


def test_no_farewells_no_section(page, paper_site, edition):
    paper_site(lambda path: edition())
    page.goto("http://paper.test/")
    expect(page.get_by_test_id("paper")).to_be_visible()
    expect(page.get_by_test_id("farewells")).to_be_hidden()
