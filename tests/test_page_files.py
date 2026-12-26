"""The empty page and its look, before any script runs."""
import re
from pathlib import Path

STATIC = Path(__file__).resolve().parent.parent / "src" / "static"
TESTIDS = ["earlier", "later", "weather", "issue-number", "issue-date", "paper", "skyline", "lead-headline",
           "lead-text", "lead-details", "stories", "missing", "missing-name", "missing-text", "briefs",
           "brief-list", "unreadable", "notice", "notice-text", "retry", "missing-answers", "let-rest", "keep-looking", "missing-reply", "take-back",
           "farewells", "farewell-list", "column", "column-text", "column-note", "corrections", "correction-list", "to-archive", "riddle",
           "riddle-text", "riddle-choices", "riddle-verdict", "riddle-score"]


def test_page_has_every_part_once():
    html = (STATIC / "index.html").read_text()
    for testid in TESTIDS:
        assert html.count(f'data-testid="{testid}"') == 1, testid


def test_parts_that_may_be_empty_start_hidden():
    html = (STATIC / "index.html").read_text()
    for testid in ["paper", "missing", "briefs", "unreadable", "notice", "missing-reply", "take-back", "farewells",
                   "column", "column-note", "corrections", "riddle"]:
        assert re.search(rf'<[^>]*data-testid="{testid}"[^>]*\bhidden\b[^>]*>', html), testid


def test_page_loads_only_its_own_files():
    html = (STATIC / "index.html").read_text()
    assert "http" not in html.replace("http-equiv", "")
    scripts = re.findall(r'<script type="module" src="/static/(\w+)\.js"></script>', html)
    assert scripts == ["notices", "column", "riddle", "paper"]


def test_look_covers_every_class_of_the_page():
    css = (STATIC / "paper.css").read_text()
    html = (STATIC / "index.html").read_text() + '<i class="year records record clue right wrong"></i>'
    for name in {c for group in re.findall(r'class="([^"]+)"', html) for c in group.split()} - {"body", "right"}:
        assert f".{name}" in css, name
    assert css.count("{") == css.count("}")
    for colour in ("#dde7d3", "#16211a", "#c5341c"):
        assert colour in css


def test_the_archive_page_has_every_part_once():
    html = (STATIC / "archive.html").read_text()
    for testid in ["to-paper", "readout", "archive", "years", "records", "notice", "retry"]:
        assert html.count(f'data-testid="{testid}"') == 1, testid
    for testid in ["archive", "notice"]:
        assert re.search(rf'<[^>]*data-testid="{testid}"[^>]*\bhidden\b[^>]*>', html), testid
    assert "http" not in html
    assert '<script type="module" src="/static/archive.js"></script>' in html
