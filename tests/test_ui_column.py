"""The column by the local model, in a real browser."""
import json

import pytest
from playwright.sync_api import expect

COLUMN = {"sentences": ["Vortex watched.", "The <i>bakery</i> sold out."],
          "struck": [{"text": "Seventy cats came.", "reason": "The record does not show Seventy."}]}


def day_of(path):
    return path.split("day=")[1] if "day=" in path else "2026-12-25"


@pytest.fixture(autouse=True)
def stopped_clock(page):
    """The page's clock stands still until a test moves it."""
    page.clock.install(time=0)
    page.clock.pause_at(1000)


def pass_time(page, milliseconds=1000):
    expect(page.get_by_test_id("paper")).to_be_visible()
    page.clock.run_for(milliseconds)


def columns(answers, asked=None, held=None):
    """Answer each day's column from a table; days in `held` are kept waiting."""
    def extra(route, path):
        if not path.startswith("/api/column"):
            route.fulfill(status=404, content_type="application/json", body="{}")
            return
        if asked is not None:
            asked.append(path)
        if held is not None and day_of(path) in held:
            held[day_of(path)] = route
            return
        body = answers.get(day_of(path))
        route.fulfill(status=200 if body else 404, content_type="application/json",
                      body=json.dumps(body or {"detail": "The columnist is out."}))
    return extra


def test_the_column_is_printed_with_its_corrections(page, paper_site, edition):
    asked = []
    paper_site(lambda path: edition(), columns({"2026-12-25": COLUMN}, asked))
    page.goto("http://paper.test/")
    pass_time(page)
    expect(page.get_by_test_id("column-text")).to_have_text("Vortex watched. The <i>bakery</i> sold out.")
    expect(page.get_by_test_id("column-note")).to_be_visible()
    expect(page.get_by_test_id("corrections")).to_be_visible()
    expect(page.get_by_test_id("correction-list").get_by_test_id("correction")).to_have_text(["Our columnist wrote: “Seventy cats came.” The record does not show Seventy."])
    assert asked == ["/api/column?day=2026-12-25"]


def test_a_column_without_corrections(page, paper_site, edition):
    paper_site(lambda path: edition(), columns({"2026-12-25": {**COLUMN, "struck": []}}))
    page.goto("http://paper.test/")
    pass_time(page)
    expect(page.get_by_test_id("column-note")).to_be_visible()
    expect(page.get_by_test_id("corrections")).to_be_hidden()


def test_the_reader_sees_that_it_is_being_written(page, paper_site, edition):
    held = {"2026-12-25": None}
    paper_site(lambda path: edition(), columns({}, held=held))
    page.goto("http://paper.test/")
    expect(page.get_by_test_id("column-text")).to_have_text("The columnist is still writing.")
    expect(page.get_by_test_id("column-note")).to_be_hidden()
    expect(page.get_by_test_id("lead-headline")).to_have_text("Long Day at Everything")


def test_no_columnist_no_column(page, paper_site, edition):
    asked = []
    paper_site(lambda path: edition(), columns({}, asked))
    page.goto("http://paper.test/")
    expect(page.get_by_test_id("column")).to_be_visible()
    pass_time(page)
    expect(page.get_by_test_id("column")).to_be_hidden()
    assert asked == ["/api/column?day=2026-12-25"]


def test_a_day_that_is_not_over_has_no_column(page, paper_site, edition):
    asked = []
    paper_site(lambda path: edition(complete=False), columns({"2026-12-25": COLUMN}, asked))
    page.goto("http://paper.test/")
    pass_time(page, 5000)
    expect(page.get_by_test_id("column")).to_be_hidden()
    assert asked == []


def test_leafing_through_does_not_wake_the_columnist(page, paper_site, edition):
    asked = []
    paper_site(lambda path: edition(day=day_of(path), date_text=day_of(path)), columns({"2026-12-23": COLUMN}, asked))
    page.goto("http://paper.test/")
    for day in ("2026-12-24", "2026-12-23"):
        page.get_by_test_id("earlier").click()
        expect(page.get_by_test_id("issue-date")).to_have_text(day)
        page.clock.run_for(700)
    assert asked == []
    page.clock.run_for(200)
    expect(page.get_by_test_id("column-note")).to_be_visible()
    assert asked == ["/api/column?day=2026-12-23"]


def test_a_late_column_never_lands_in_another_paper(page, paper_site, edition):
    held = {"2026-12-25": None}
    paper_site(lambda path: edition(day=day_of(path), date_text=day_of(path)), columns({"2026-12-24": {**COLUMN, "sentences": ["Of the 24th."]}}, held=held))
    page.goto("http://paper.test/")
    expect(page.get_by_test_id("column-text")).to_have_text("The columnist is still writing.")
    with page.expect_request("**/api/column?day=2026-12-25"):
        pass_time(page)
    page.get_by_test_id("earlier").click()
    expect(page.get_by_test_id("issue-date")).to_have_text("2026-12-24")
    page.clock.run_for(1000)
    expect(page.get_by_test_id("column-text")).to_have_text("Of the 24th.")
    with page.expect_response("**/api/column?day=2026-12-25") as late:
        held["2026-12-25"].fulfill(status=200, content_type="application/json", body=json.dumps({**COLUMN, "sentences": ["Of the 25th."]}))
    late.value.finished()
    page.evaluate("() => Promise.resolve()")
    expect(page.get_by_test_id("column-text")).to_have_text("Of the 24th.")
