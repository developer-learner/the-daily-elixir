"""Print a fixed copy of the paper that needs no server: docs/, for GitHub Pages.

    python tools/build_demo.py --town <folder of projects> --columns <data folder> --last 2026-12-25

The pages and scripts are the app's own. demo/demo.js answers their requests from the
files written here, and keeps a visitor's guesses in the visitor's own browser.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

from src.archive import records, shelf  # noqa: E402
from src.desk import compose, first_day  # noqa: E402
from src.ledger import read_column  # noqa: E402
from src.repos import read_town  # noqa: E402
from src.riddle import riddle_of  # noqa: E402

# The app lives at the root of its own server; the copy lives in a folder of a site.
PATHS = [('from "/static/', 'from "./'), ('"/static/', '"./static/'), ('`/?day=', '`./?day='), ('href="/archive"', 'href="./archive.html"'), ('href="/"', 'href="./"'),
         (">Yesterday's paper<", ">Back to the paper<"), ("The farewell runs in the next paper.", "In the daily paper, its farewell would run tomorrow.")]


def write(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def page(name: str, about: str = "") -> str:
    text = (HERE / "src/static" / name).read_text(encoding="utf-8")
    text = text.replace("</head>", (HERE / "demo/head.html").read_text(encoding="utf-8") + "</head>", 1)
    text = text.replace("<body>", "<body>\n" + (HERE / "demo/top.html").read_text(encoding="utf-8"), 1)
    text = text.replace("Written on this Mac by a local model.", "Written by a local AI model.")
    if about:
        text = text.replace("</main>", "</main>\n" + (HERE / about).read_text(encoding="utf-8"), 1)
    return text


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--town", type=Path, required=True)
    parser.add_argument("--columns", type=Path, required=True)
    parser.add_argument("--last", type=dt.date.fromisoformat, required=True)
    args = parser.parse_args()

    histories, unreadable = read_town(args.town)
    now = dt.datetime.combine(args.last + dt.timedelta(days=1), dt.time(0, 1)).astimezone()
    start = first_day(histories)
    if start is None:
        raise SystemExit("No project with work in it.")

    out = HERE / "docs"
    shutil.rmtree(out, ignore_errors=True)
    shutil.copytree(HERE / "src/static", out / "static", ignore=shutil.ignore_patterns("*.html"))
    for name in ("demo.js", "demo.css", "preview.png"):
        shutil.copy(HERE / "demo" / name, out / name)
    (out / ".nojekyll").touch()
    files = {out / "index.html": page("index.html", "demo/about.html"), out / "archive.html": page("archive.html")}
    files |= {path: path.read_text(encoding="utf-8") for path in (out / "static").glob("*.js")}
    for path, text in files.items():
        for old, new in PATHS:
            text = text.replace(old, new)
        path.write_text(text, encoding="utf-8")

    papers, riddles, columns = {}, {}, {}
    day = start
    while day <= args.last:
        key = day.isoformat()
        papers[key] = compose(day, now, histories, unreadable, {})
        if riddle := riddle_of(histories, day):
            riddles[key] = riddle
        if column := read_column(args.columns, day):
            columns[key] = column
        day += dt.timedelta(days=1)
    papers[args.last.isoformat()]["later"] = False
    write(out / "data/papers.json", papers)
    write(out / "data/riddles.json", riddles)
    write(out / "data/columns.json", columns)
    write(out / "data/archive.json", {"years": shelf(histories, args.last), "records": records(histories, args.last)})
    print(f"{len(papers)} papers, {len(columns)} columns, {len(riddles)} riddles in {out}")


if __name__ == "__main__":
    main()
