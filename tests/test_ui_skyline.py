"""src/static/skyline.js in a real browser."""
from playwright.sync_api import expect

DRAW = """async (buildings) => {
  const { drawSkyline } = await import('/static/skyline.js');
  document.querySelector('[data-testid="skyline"]').replaceChildren(drawSkyline(buildings));
}"""
TOPS = """(nodes) => nodes.map((n) => { const r = n.getBoundingClientRect(); return [r.left, r.height, r.width]; })"""


def draw(page, paper_site, buildings):
    paper_site(lambda path: (503, {"detail": "unused"}))
    page.goto("http://paper.test/blank")
    page.evaluate(DRAW, buildings)


def town(*changes):
    return [{"name": f"P{i}", "changes": n, "hours": [i]} for i, n in enumerate(changes)]


def test_one_building_each_with_24_windows(page, paper_site):
    draw(page, paper_site, [{"name": "Alpha", "changes": 9, "hours": [0, 13, 23]}, {"name": "Beta", "changes": 2, "hours": [5]}])
    buildings = page.get_by_test_id("building")
    expect(buildings).to_have_count(2)
    alpha = buildings.filter(has_text="Alpha")
    expect(alpha.get_by_test_id("window")).to_have_count(24)
    lit = alpha.get_by_test_id("window").evaluate_all("(ws) => ws.map((w, i) => w.dataset.lit === 'true' ? i : -1).filter((i) => i >= 0)")
    assert lit == [0, 13, 23]
    expect(buildings.filter(has_text="Beta").get_by_test_id("window")).to_have_count(24)


def test_hours_run_left_to_right_then_down(page, paper_site):
    draw(page, paper_site, town(5))
    spots = page.get_by_test_id("window").evaluate_all("(ws) => ws.map((w) => { const r = w.getBoundingClientRect(); return [r.left, r.top]; })")
    assert spots[0][0] < spots[1][0] < spots[2][0] < spots[3][0]
    assert abs(spots[4][0] - spots[0][0]) < 1 and spots[4][1] > spots[0][1]
    assert spots[23][1] == max(s[1] for s in spots)


def test_more_changes_make_a_taller_building(page, paper_site):
    draw(page, paper_site, town(100, 25, 1))
    heights = {}
    for name in ("P0", "P1", "P2"):
        wall = page.get_by_test_id("building").filter(has_text=name).get_by_test_id("wall")
        heights[name] = wall.bounding_box()["height"]
    assert heights["P0"] > heights["P1"] > heights["P2"] > 40


def test_the_busiest_stand_in_the_middle(page, paper_site):
    draw(page, paper_site, town(50, 40, 30, 20, 10))
    boxes = page.get_by_test_id("building").evaluate_all("(ns) => ns.map((n) => [n.textContent.match(/P\\d/)[0], n.getBoundingClientRect().left])")
    order = [name for name, _ in sorted(boxes, key=lambda b: b[1])]
    assert order == ["P3", "P1", "P0", "P2", "P4"]


def test_ten_buildings_never_touch(page, paper_site):
    draw(page, paper_site, town(*range(100, 0, -10)))
    walls = sorted(page.get_by_test_id("wall").evaluate_all(TOPS))
    assert len(walls) == 10
    for left, right in zip(walls, walls[1:]):
        assert left[0] + left[2] < right[0]


def test_long_names_stay_whole_and_apart(page, paper_site):
    names = ["Sw Dev Blueprint", "Trackpad Volume", "Three Wishes Inn", "Everything", "K App", "Observatory Report",
             "Developer Learner Site", "Vortex", "Bird Watch", "Masterlist Site"]
    draw(page, paper_site, [{"name": n, "changes": 3, "hours": []} for n in names])
    labels = page.get_by_test_id("building-name")
    expect(labels).to_have_count(10)
    shown = labels.evaluate_all("(ls) => ls.map((l) => [...l.children].map((c) => c.textContent).join(' ') || l.textContent)")
    assert sorted(shown) == sorted(names)
    boxes = sorted(labels.evaluate_all(TOPS))
    for left, right in zip(boxes, boxes[1:]):
        assert left[0] + left[2] <= right[0] + 1


def test_a_name_is_never_page_code(page, paper_site):
    draw(page, paper_site, [{"name": "<img src=x onerror=window.bad=1>", "changes": 1, "hours": []}])
    assert page.evaluate("window.bad") is None
    expect(page.get_by_test_id("building")).to_have_count(1)


def test_an_empty_town_still_has_a_street(page, paper_site):
    draw(page, paper_site, [])
    expect(page.get_by_test_id("street")).to_have_count(1)
    expect(page.get_by_test_id("building")).to_have_count(0)
