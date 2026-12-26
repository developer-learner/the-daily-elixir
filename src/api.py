"""FastAPI application for The Daily Elixir."""

from __future__ import annotations

import datetime as dt
import logging
import os
from pathlib import Path
import threading
from typing import Literal, Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from src.archive import records, shelf
from src.columnist import ask_model, write_column
from src.desk import compose, first_day
from src.ledger import (
    Answer,
    Guess,
    LedgerDamaged,
    read_answers,
    read_column,
    save_guess,
    read_guesses,
    save_answer,
    save_column,
)
from src.riddle import riddle_of
from src.repos import Commit, read_town

_LOG = logging.getLogger(__name__)

app = FastAPI(title="The Daily Elixir")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])
_column_lock = threading.Lock()


class AnswerRequest(BaseModel):
    project: str
    answer: Literal["rest", "search"] | None


class GuessRequest(BaseModel):
    day: dt.date
    choice: str


_STATIC_DIR = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=str(_STATIC_DIR)), name="static")


def _gazette_root() -> Path:
    """Return the projects folder from GAZETTE_ROOT or a sensible default."""
    raw = os.environ.get("GAZETTE_ROOT", "").strip()
    if raw:
        return Path(raw)
    return Path(__file__).resolve().parents[2]


def _gazette_ignore() -> list[str]:
    """Return the list of ignored folder names from GAZETTE_IGNORE."""
    raw = os.environ.get("GAZETTE_IGNORE", "")
    parts = [part.strip() for part in raw.split(",")]
    return [p for p in parts if p]


def _data_folder() -> Path:
    """Return the data folder from GAZETTE_DATA or a sensible default."""
    raw = os.environ.get("GAZETTE_DATA", "").strip()
    if raw:
        return Path(raw)
    return Path(__file__).resolve().parent.parent / "data"


def _read_town_data() -> tuple[dict[str, list[Commit]], list[str]]:
    """Read the town's commit histories and unreadable projects."""
    root = _gazette_root()
    ignore = _gazette_ignore()
    return read_town(root, ignore)


@app.exception_handler(LedgerDamaged)
async def ledger_damaged_handler(request: Request, exc: Exception) -> Response:
    """Handle LedgerDamaged with a 500 response."""
    return JSONResponse(
        status_code=500,
        content={"detail": "The ledger is damaged. Nothing was changed."},
    )


@app.get("/", response_class=HTMLResponse)
def serve_index() -> HTMLResponse:
    """Serve the front page."""
    index_path = _STATIC_DIR / "index.html"
    return HTMLResponse(content=index_path.read_text(encoding="utf-8"))


@app.get("/archive", response_class=HTMLResponse)
def serve_archive() -> HTMLResponse:
    """Serve the archive page."""
    archive_path = _STATIC_DIR / "archive.html"
    return HTMLResponse(content=archive_path.read_text(encoding="utf-8"))


@app.get("/api/archive")
def get_archive() -> dict[str, object]:
    """Return yearly summaries and project records for the archive."""
    histories, _ = _read_town_data()
    now = dt.datetime.now().astimezone()
    today = now.date()
    return {
        "years": shelf(histories, today),
        "records": records(histories, today),
    }


def _riddle_state(day: dt.date) -> dict[str, object]:
    """Return the public riddle state for *day*."""
    now = dt.datetime.now().astimezone()
    today = now.date()

    if day > today:
        raise HTTPException(
            status_code=404,
            detail="That paper has not been written yet.",
        )

    histories, _ = _read_town_data()
    riddle = riddle_of(histories, day)

    if riddle is None:
        raise HTTPException(
            status_code=404,
            detail="There is no riddle in this paper.",
        )

    folder = _data_folder()
    guesses = read_guesses(folder)
    stored = guesses.get(day)
    right_count = sum(1 for g in guesses.values() if g.right)

    state: dict[str, object] = {
        "text": riddle["text"],
        "choices": riddle["choices"],
        "guess": stored.choice if stored is not None else None,
        "answer": riddle["answer"] if stored is not None else None,
        "origin": {"day": riddle["day"], "date_text": riddle["date_text"]} if stored is not None else None,
        "right": right_count,
        "asked": len(guesses),
    }
    return state


@app.get("/api/riddle")
def get_riddle(day: dt.date) -> dict[str, object]:
    """Return the public riddle state for *day*."""
    return _riddle_state(day)


@app.post("/api/guesses")
def post_guess(body: GuessRequest) -> dict[str, object]:
    """Save a riddle guess for *body.day* and return its public riddle state."""
    now = dt.datetime.now().astimezone()
    today = now.date()

    if body.day > today:
        raise HTTPException(
            status_code=404,
            detail="That paper has not been written yet.",
        )

    histories, _ = _read_town_data()
    riddle = riddle_of(histories, body.day)

    if riddle is None:
        raise HTTPException(
            status_code=404,
            detail="There is no riddle in this paper.",
        )

    if body.choice not in riddle["choices"]:
        raise HTTPException(
            status_code=422,
            detail="That is not one of the choices.",
        )

    folder = _data_folder()
    save_guess(
        folder,
        body.day,
        Guess(choice=body.choice, right=body.choice == riddle["answer"]),
    )
    return _riddle_state(body.day)


@app.get("/api/edition")
def get_edition(day: Optional[dt.date] = None) -> dict[str, object]:
    """Return the composed newspaper edition for *day* (defaults to yesterday)."""
    histories, unreadable = _read_town_data()
    fd = first_day(histories)

    if fd is None:
        raise HTTPException(
            status_code=404,
            detail="No projects with any history were found.",
        )

    now = dt.datetime.now().astimezone()
    today = now.date()

    if day is None:
        yesterday = today - dt.timedelta(days=1)
        day = max(yesterday, fd)

    if day > today:
        raise HTTPException(
            status_code=404,
            detail="That paper has not been written yet.",
        )

    if day < fd:
        raise HTTPException(
            status_code=404,
            detail="There was no town yet.",
        )

    _LOG.info("Composing edition for %s", day)
    folder = _data_folder()
    answers = read_answers(folder)
    return compose(day, now, histories, unreadable, answers)


@app.post("/api/answers", status_code=204)
def post_answer(body: AnswerRequest) -> Response:
    """Save or retract an answer about a missing project."""
    histories, _ = _read_town_data()

    if body.project not in histories:
        raise HTTPException(status_code=404, detail="Nobody here knows that project.")

    folder = _data_folder()
    today = dt.datetime.now().astimezone().date()

    if body.answer is None:
        save_answer(folder, body.project, None)
    else:
        save_answer(folder, body.project, Answer(answer=body.answer, day=today))

    return Response(status_code=204)


@app.get("/api/column")
def get_column(day: dt.date) -> dict[str, object]:
    """Return the column for *day*, generating it if needed."""
    now = dt.datetime.now().astimezone()
    today = now.date()

    if day >= today:
        raise HTTPException(status_code=404, detail="The day is not over.")

    histories, unreadable = _read_town_data()
    fd = first_day(histories)

    if fd is None or day < fd:
        raise HTTPException(status_code=404, detail="There was no town yet.")

    folder = _data_folder()

    with _column_lock:
        cached = read_column(folder, day)
        if cached is not None:
            return cached

        answers = read_answers(folder)
        edition = compose(day, now, histories, unreadable, answers)
        column = write_column(edition, ask_model)

        if column is None:
            raise HTTPException(status_code=404, detail="The columnist is out.")

        column_dict = column.model_dump()
        save_column(folder, day, column_dict)
        return column_dict