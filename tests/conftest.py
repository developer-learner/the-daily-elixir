"""Shared fixtures: a town of throwaway git projects and the page served from files."""
import json
import os
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import pytest

os.environ["TZ"] = "UTC"
time.tzset()

STATIC = Path(__file__).resolve().parent.parent / "src" / "static"
BLANK = """<!DOCTYPE html><html lang="en"><link rel="stylesheet" href="/static/paper.css">
<body><main><div data-testid="skyline"></div></main></body></html>"""
TYPES = {".html": "text/html", ".css": "text/css", ".js": "text/javascript"}


def utc(text):
    return datetime.fromisoformat(text).replace(tzinfo=timezone.utc)


@pytest.fixture()
def make_project():
    def make(root, name, changes, branch="main"):
        folder = Path(root) / name
        folder.mkdir(parents=True, exist_ok=True)
        if not (folder / ".git").exists():
            subprocess.run(["git", "init", "-q", "-b", branch, str(folder)], check=True)
        for when, subject in changes:
            stamp = utc(when).isoformat()
            env = {**os.environ, "GIT_AUTHOR_DATE": stamp, "GIT_COMMITTER_DATE": stamp,
                   "GIT_AUTHOR_NAME": "T", "GIT_AUTHOR_EMAIL": "t@example.com",
                   "GIT_COMMITTER_NAME": "T", "GIT_COMMITTER_EMAIL": "t@example.com"}
            subprocess.run(["git", "-C", str(folder), "commit", "-q", "--allow-empty",
                            "--no-gpg-sign", "-m", subject], check=True, env=env)
        return folder
    return make


def sample_edition(**changes):
    edition = {
        "day": "2026-12-25", "date_text": "Friday, 25 December 2026", "complete": True,
        "number": 2599, "earlier": True, "later": True,
        "weather": {"word": "Storm", "text": "264 changes in 9 projects"},
        "lead": {"project": "everything", "name": "Everything", "headline": "Long Day at Everything",
                 "text": "Everything made 125 changes.", "changes": 125,
                 "details": ["First detail", "Second detail"]},
        "stories": [{"project": "vortex", "name": "Vortex", "headline": "Vortex Passes Inspection",
                     "text": "Vortex made 27 changes.", "changes": 27, "details": []}],
        "briefs": ["Songbook: one change, at 09:14."],
        "missing": {"project": "northstar", "name": "Northstar", "text": "Last seen 6 June 2026.", "answer": None},
        "farewells": [],
        "skyline": [{"name": "Everything", "changes": 125, "hours": [0, 9, 23]},
                    {"name": "Vortex", "changes": 27, "hours": [14]}],
        "unreadable": ["Milestone"],
    }
    edition.update(changes)
    return edition


@pytest.fixture()
def edition():
    return sample_edition


@pytest.fixture()
def paper_site(page):
    """The page from the source files, with a scripted answer for each paper request."""
    page.set_viewport_size({"width": 1280, "height": 900})
    asked = []

    def no_columnist(route, path):
        route.fulfill(status=404, content_type="application/json", body=json.dumps({"detail": "The columnist is out."}))

    def install(answer, extra=no_columnist):
        def handle(route):
            path = route.request.url.split("paper.test", 1)[1]
            if path.startswith("/api/") and not path.startswith("/api/edition"):
                extra(route, path)
                return
            if path.startswith("/api/edition"):
                asked.append(path)
                result = answer(path)
                if result is None:
                    route.abort()
                elif isinstance(result, tuple):
                    route.fulfill(status=result[0], content_type="application/json", body=json.dumps(result[1]))
                else:
                    route.fulfill(status=200, content_type="application/json", body=json.dumps(result))
                return
            if path == "/blank":
                route.fulfill(status=200, content_type="text/html", body=BLANK)
                return
            name = path.split("?")[0].removeprefix("/static/").strip("/") or "index.html"
            name = {"archive": "archive.html"}.get(name, name)
            target = STATIC / name
            if target.is_file():
                route.fulfill(status=200, content_type=TYPES[target.suffix], body=target.read_text())
            else:
                route.fulfill(status=404, body="")
        page.route("http://paper.test/**", handle)
        return asked
    return install
