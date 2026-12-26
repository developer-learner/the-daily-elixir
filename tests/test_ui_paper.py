"""src/static/paper.js in a real browser, with scripted papers."""
from playwright.sync_api import expect


def open_paper(page, paper_site, answer, address="/"):
    asked = paper_site(answer)
    page.goto("http://paper.test" + address)
    return asked


def test_every_part_is_filled(page, paper_site, edition):
    asked = open_paper(page, paper_site, lambda path: edition())
    expect(page.get_by_test_id("paper")).to_be_visible()
    expect(page.get_by_test_id("issue-date")).to_have_text("Friday, 25 December 2026")
    expect(page.get_by_test_id("issue-number")).to_contain_text("No. 2,599")
    expect(page.get_by_test_id("weather")).to_contain_text("Storm")
    expect(page.get_by_test_id("weather")).to_contain_text("264 changes in 9 projects")
    expect(page.get_by_test_id("lead-headline")).to_have_text("Long Day at Everything")
    expect(page.get_by_test_id("lead-text")).to_have_text("Everything made 125 changes.")
    expect(page.get_by_test_id("lead-detail")).to_have_text(["First detail", "Second detail"])
    expect(page.get_by_test_id("story")).to_have_count(1)
    expect(page.get_by_test_id("story")).to_contain_text("Vortex Passes Inspection")
    expect(page.get_by_test_id("story")).to_contain_text("Vortex made 27 changes.")
    expect(page.get_by_test_id("briefs")).to_be_visible()
    expect(page.get_by_test_id("brief")).to_have_text(["Songbook: one change, at 09:14."])
    expect(page.get_by_test_id("missing-name")).to_have_text("Northstar")
    expect(page.get_by_test_id("missing-text")).to_have_text("Last seen 6 June 2026.")
    expect(page.get_by_test_id("unreadable")).to_have_text("No word reached us from Milestone.")
    expect(page.get_by_test_id("building")).to_have_count(2)
    expect(page.get_by_test_id("notice")).to_be_hidden()
    assert asked == ["/api/edition"]


def test_several_unreadable_projects_are_listed(page, paper_site, edition):
    open_paper(page, paper_site, lambda path: edition(unreadable=["A", "B", "C"]))
    expect(page.get_by_test_id("unreadable")).to_have_text("No word reached us from A, B, C.")


def test_empty_parts_are_hidden(page, paper_site, edition):
    quiet = {"project": None, "name": None, "headline": "Nothing Happened", "text": "Lovely.", "changes": 0, "details": []}
    open_paper(page, paper_site, lambda path: edition(lead=quiet, stories=[], briefs=[], missing=None, skyline=[], unreadable=[]))
    expect(page.get_by_test_id("lead-headline")).to_have_text("Nothing Happened")
    expect(page.get_by_test_id("briefs")).to_be_hidden()
    expect(page.get_by_test_id("missing")).to_be_hidden()
    expect(page.get_by_test_id("unreadable")).to_be_hidden()
    expect(page.get_by_test_id("lead-detail")).to_have_count(0)


def test_an_unfinished_day_is_a_late_edition(page, paper_site, edition):
    open_paper(page, paper_site, lambda path: edition(complete=False))
    expect(page.get_by_test_id("issue-date")).to_have_text("Friday, 25 December 2026. Late edition: the day is not over.")


def day_of(path):
    return path.split("day=")[1] if "day=" in path else "2026-12-25"


def test_turning_pages(page, paper_site, edition):
    asked = open_paper(page, paper_site, lambda path: edition(day=day_of(path), date_text=day_of(path)))
    expect(page.get_by_test_id("issue-date")).to_have_text("2026-12-25")
    page.get_by_test_id("earlier").click()
    expect(page.get_by_test_id("issue-date")).to_have_text("2026-12-24")
    assert page.url.endswith("/?day=2026-12-24")
    page.get_by_test_id("later").click()
    expect(page.get_by_test_id("issue-date")).to_have_text("2026-12-25")
    page.keyboard.press("ArrowLeft")
    expect(page.get_by_test_id("issue-date")).to_have_text("2026-12-24")
    page.keyboard.press("ArrowRight")
    expect(page.get_by_test_id("issue-date")).to_have_text("2026-12-25")
    page.go_back()
    expect(page.get_by_test_id("issue-date")).to_have_text("2026-12-24")
    assert len(asked) == 6


def test_turning_crosses_months_and_years(page, paper_site, edition):
    open_paper(page, paper_site, lambda path: edition(day=day_of(path), date_text=day_of(path)), "/?day=2026-03-01")
    expect(page.get_by_test_id("issue-date")).to_have_text("2026-03-01")
    page.get_by_test_id("earlier").click()
    expect(page.get_by_test_id("issue-date")).to_have_text("2026-02-28")


def test_no_paper_in_that_direction(page, paper_site, edition):
    asked = open_paper(page, paper_site, lambda path: edition(earlier=False, later=False))
    expect(page.get_by_test_id("paper")).to_be_visible()
    expect(page.get_by_test_id("earlier")).to_be_disabled()
    expect(page.get_by_test_id("later")).to_be_disabled()
    page.keyboard.press("ArrowLeft")
    page.keyboard.press("ArrowRight")
    assert len(asked) == 1


def test_buttons_wait_for_the_paper(page, paper_site, edition):
    paper_site(lambda path: edition())
    page.goto("http://paper.test/")
    expect(page.get_by_test_id("earlier")).to_be_enabled()
    held = []
    page.route("**/api/edition?day=2026-12-24", lambda route: held.append(route))
    page.get_by_test_id("earlier").click()
    expect(page.get_by_test_id("earlier")).to_be_disabled()
    expect(page.get_by_test_id("later")).to_be_disabled()
    page.keyboard.press("ArrowLeft")
    held[0].fallback()
    expect(page.get_by_test_id("earlier")).to_be_enabled()
    assert len(held) == 1


def test_a_refusal_is_shown_and_can_be_retried(page, paper_site, edition):
    answers = [(404, {"detail": "There was no town yet."}), edition()]
    calls = []

    def answer(path):
        calls.append(path)
        return answers[min(len(calls), 2) - 1]
    open_paper(page, paper_site, answer, "/?day=2001-01-01")
    expect(page.get_by_test_id("notice-text")).to_have_text("There was no town yet.")
    expect(page.get_by_test_id("paper")).to_be_hidden()
    page.get_by_test_id("retry").click()
    expect(page.get_by_test_id("paper")).to_be_visible()
    expect(page.get_by_test_id("notice")).to_be_hidden()
    assert calls == ["/api/edition?day=2001-01-01"] * 2


def test_no_answer_at_all(page, paper_site):
    open_paper(page, paper_site, lambda path: None)
    expect(page.get_by_test_id("notice-text")).to_have_text("The presses are down.")


def test_a_refusal_without_a_sentence(page, paper_site):
    open_paper(page, paper_site, lambda path: (422, {"detail": [{"msg": "bad"}]}), "/?day=soon")
    expect(page.get_by_test_id("notice-text")).to_have_text("The presses are down.")


def test_text_from_projects_is_never_page_code(page, paper_site, edition):
    bad = "<img src=x onerror=window.bad=1>"
    story = {"project": "x", "name": bad, "headline": bad, "text": bad, "changes": 1, "details": [bad]}
    open_paper(page, paper_site, lambda path: edition(lead=story, stories=[story], briefs=[bad], unreadable=[bad],
                                                      missing={"project": "x", "name": bad, "text": bad}))
    expect(page.get_by_test_id("lead-headline")).to_have_text(bad)
    expect(page.get_by_test_id("lead-detail")).to_have_text([bad])
    expect(page.get_by_test_id("brief")).to_have_text([bad])
    assert page.evaluate("window.bad") is None


def test_fits_a_phone(page, paper_site, edition):
    paper_site(lambda path: edition())
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto("http://paper.test/")
    expect(page.get_by_test_id("paper")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth") <= 390


def test_every_paper_is_announced_to_the_other_parts(page, paper_site, edition):
    page.add_init_script("window.papers = []; document.addEventListener('paper', (e) => window.papers.push(e.detail.day));")
    open_paper(page, paper_site, lambda path: edition(day=day_of(path), date_text=day_of(path)))
    expect(page.get_by_test_id("issue-date")).to_have_text("2026-12-25")
    page.get_by_test_id("earlier").click()
    expect(page.get_by_test_id("issue-date")).to_have_text("2026-12-24")
    assert page.evaluate("window.papers") == ["2026-12-25", "2026-12-24"]
