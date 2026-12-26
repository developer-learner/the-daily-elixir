"""static/archive.js: every day the town was awake."""
import json

import pytest
from playwright.sync_api import expect

ARCHIVE = {
    "years": [
        {"year": 2026, "changes": 1305, "days": [
            {"day": "2026-01-01", "changes": 1, "project": "Old App"},
            {"day": "2026-07-02", "changes": 304, "project": "Vortex"},
            {"day": "2026-12-25", "changes": 1000, "project": "Everything"}]},
        {"year": 2025, "changes": 0, "days": []}],
    "records": [{"title": "The busiest day", "text": "25 December 2026: 1,000 changes, mostly Everything.", "day": "2026-12-25"}],
}


@pytest.fixture()
def archive(page, paper_site, edition):
    def open_it(status=200, body=ARCHIVE):
        state = {"status": status, "body": body}

        def extra(route, path):
            if path == "/api/archive":
                route.fulfill(status=state["status"], content_type="application/json", body=json.dumps(state["body"]))
            else:
                route.fulfill(status=404, content_type="application/json", body="{}")
        paper_site(lambda path: edition(date_text="Opened " + path.split("day=")[-1]), extra)
        page.goto("http://paper.test/archive")
        return state
    return open_it


def point_at(page, part):
    box = page.get_by_test_id("year-lines").first.bounding_box()
    return {"x": box["width"] * part, "y": box["height"] / 2}


def test_a_row_for_every_year(page, archive):
    archive()
    rows = page.get_by_test_id("years").get_by_test_id("year")
    expect(rows).to_have_count(2)
    expect(rows.nth(0)).to_contain_text("2026")
    expect(rows.nth(0)).to_contain_text("1,305 changes")
    expect(rows.nth(0).get_by_test_id("day")).to_have_count(3)
    expect(rows.nth(1)).to_contain_text("Nobody was in town.")
    expect(page.get_by_test_id("notice")).to_be_hidden()


def test_days_stand_in_order_and_busier_days_are_taller(page, archive):
    archive()
    days = page.get_by_test_id("day")
    expect(days).to_have_count(3)
    boxes = [days.nth(n).bounding_box() for n in range(3)]
    row = page.get_by_test_id("year-lines").first.bounding_box()
    assert boxes[0]["x"] < boxes[1]["x"] < boxes[2]["x"]
    assert boxes[0]["height"] < boxes[1]["height"] < boxes[2]["height"]
    assert boxes[0]["height"] >= 4
    assert abs((boxes[1]["x"] - row["x"]) / row["width"] - 0.5) < 0.01
    assert max(b["y"] + b["height"] for b in boxes) - min(b["y"] + b["height"] for b in boxes) < 1


def test_pointing_reads_the_nearest_day_and_a_click_opens_it(page, archive):
    archive()
    lines = page.get_by_test_id("year-lines").first
    lines.hover(position=point_at(page, 0.55))
    expect(page.get_by_test_id("readout")).to_have_text("Thursday, 2 July 2026: 304 changes, mostly Vortex.")
    lines.click(position=point_at(page, 0.95))
    expect(page.get_by_test_id("issue-date")).to_have_text("Opened 2026-12-25")


def test_the_keyboard_reaches_every_day(page, archive):
    archive()
    page.get_by_test_id("year-lines").first.focus()
    page.keyboard.press("ArrowRight")
    expect(page.get_by_test_id("readout")).to_have_text("Thursday, 1 January 2026: one change, mostly Old App.")
    page.keyboard.press("End")
    expect(page.get_by_test_id("readout")).to_contain_text("Friday, 25 December 2026: 1,000 changes")
    page.keyboard.press("ArrowLeft")
    page.keyboard.press("Enter")
    expect(page.get_by_test_id("issue-date")).to_have_text("Opened 2026-07-02")


def test_records_lead_to_their_papers(page, archive):
    archive()
    record = page.get_by_test_id("records").get_by_test_id("record")
    expect(record).to_contain_text("25 December 2026: 1,000 changes, mostly Everything.")
    page.get_by_test_id("record-link").click()
    expect(page.get_by_test_id("issue-date")).to_have_text("Opened 2026-12-25")


def test_a_locked_archive_can_be_tried_again(page, archive):
    state = archive(status=500, body={})
    expect(page.get_by_test_id("notice")).to_be_visible()
    expect(page.get_by_test_id("archive")).to_be_hidden()
    state.update(status=200, body=ARCHIVE)
    page.get_by_test_id("retry").click()
    expect(page.get_by_test_id("archive")).to_be_visible()
    expect(page.get_by_test_id("notice")).to_be_hidden()


def test_the_two_pages_lead_to_each_other(page, archive):
    archive()
    page.get_by_test_id("to-paper").click()
    expect(page.get_by_test_id("paper")).to_be_visible()
    page.get_by_test_id("to-archive").click()
    expect(page.get_by_test_id("readout")).to_be_visible()


def test_an_empty_town_says_so(page, archive):
    archive(body={"years": [], "records": []})
    expect(page.get_by_test_id("readout")).to_have_text("No paper has been printed yet.")


def test_quiet_years_are_lower_on_the_same_scale(page, archive):
    quiet = {"year": 2024, "changes": 2, "days": [{"day": "2024-10-18", "changes": 1, "project": "K App"}, {"day": "2024-12-31", "changes": 1, "project": "K App"}]}
    archive(body={**ARCHIVE, "years": [ARCHIVE["years"][0], quiet]})
    rows = page.get_by_test_id("year-lines")
    expect(rows).to_have_count(2)
    busy, calm = rows.nth(0).bounding_box(), rows.nth(1).bounding_box()
    assert 40 <= calm["height"] < busy["height"] / 2
    days = page.get_by_test_id("day")
    first, last = days.nth(0).bounding_box(), days.nth(4).bounding_box()
    assert abs(first["height"] - last["height"]) < 1
    assert last["x"] + last["width"] <= calm["x"] + calm["width"] + 1
