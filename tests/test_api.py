"""src/api.py: the paper over HTTP."""
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from src.api import app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("GAZETTE_ROOT", str(tmp_path))
    monkeypatch.setenv("GAZETTE_IGNORE", "secret, other")
    monkeypatch.setenv("GAZETTE_DATA", str(tmp_path / "ledger"))
    return TestClient(app)


def days_ago(n):
    return (datetime.now(timezone.utc) - timedelta(days=n)).strftime("%Y-%m-%d")


def test_yesterday_is_the_default(client, tmp_path, make_project):
    make_project(tmp_path, "alpha", [(days_ago(3) + "T08:00:00", "one"), (days_ago(1) + "T08:00:00", "two")])
    body = client.get("/api/edition").json()
    assert body["day"] == days_ago(1)
    assert body["lead"]["project"] == "alpha"


def test_a_town_born_today_opens_on_today(client, tmp_path, make_project):
    make_project(tmp_path, "alpha", [(days_ago(0) + "T00:00:00", "one")])
    assert client.get("/api/edition").json()["day"] == days_ago(0)


def test_a_chosen_day(client, tmp_path, make_project):
    make_project(tmp_path, "alpha", [("2026-01-05T08:00:00", "one"), ("2026-01-07T08:00:00", "two")])
    body = client.get("/api/edition?day=2026-01-07").json()
    assert body["day"] == "2026-01-07"
    assert body["number"] == 3


def test_ignored_projects_stay_out(client, tmp_path, make_project):
    make_project(tmp_path, "alpha", [("2026-01-05T08:00:00", "one")])
    make_project(tmp_path, "secret", [("2026-01-05T08:00:00", "one")])
    make_project(tmp_path, "other", [("2026-01-05T08:00:00", "one")])
    body = client.get("/api/edition?day=2026-01-05").json()
    assert [b["name"] for b in body["skyline"]] == ["Alpha"]


def test_a_broken_project_does_not_stop_the_press(client, tmp_path, make_project):
    make_project(tmp_path, "alpha", [("2026-01-05T08:00:00", "one")])
    (make_project(tmp_path, "broken", [("2026-01-05T08:00:00", "one")]) / ".git" / "HEAD").write_text("nonsense")
    response = client.get("/api/edition?day=2026-01-05")
    assert response.status_code == 200
    assert response.json()["unreadable"] == ["Broken"]


@pytest.mark.parametrize("day,sentence", [
    ("2026-01-04", "There was no town yet."), ("2999-01-01", "That paper has not been written yet.")])
def test_days_without_a_paper(client, tmp_path, make_project, day, sentence):
    make_project(tmp_path, "alpha", [("2026-01-05T08:00:00", "one")])
    response = client.get(f"/api/edition?day={day}")
    assert response.status_code == 404
    assert response.json()["detail"] == sentence


def test_no_projects_at_all(client):
    response = client.get("/api/edition")
    assert response.status_code == 404
    assert response.json()["detail"] == "No projects with any history were found."


def test_a_day_that_is_not_a_date(client):
    assert client.get("/api/edition?day=soon").status_code == 422


def test_serves_the_page_and_its_files(client):
    page = client.get("/")
    assert page.status_code == 200
    assert "text/html" in page.headers["content-type"]
    assert "The Daily Elixir" in page.text
    assert client.get("/static/paper.css").status_code == 200


@pytest.fixture()
def missing_town(tmp_path, make_project):
    make_project(tmp_path, "gone", [(f"2026-01-0{n}T08:00:00", f"step {n}") for n in range(1, 6)])
    make_project(tmp_path, "alpha", [(days_ago(1) + "T08:00:00", "two")])


def answer(client, project="gone", choice="rest"):
    return client.post("/api/answers", json={"project": project, "answer": choice})


def test_letting_a_project_rest(client, missing_town):
    assert client.get("/api/edition").json()["missing"]["answer"] is None
    assert answer(client).status_code == 204
    assert client.get("/api/edition").json()["missing"]["answer"] == "rest"
    today = client.get("/api/edition?day=" + days_ago(0)).json()
    assert today["missing"] is None
    assert [f["project"] for f in today["farewells"]] == ["gone"]


def test_taking_an_answer_back(client, missing_town):
    answer(client)
    assert answer(client, choice=None).status_code == 204
    assert client.get("/api/edition").json()["missing"]["answer"] is None
    assert client.get("/api/edition?day=" + days_ago(0)).json()["farewells"] == []


@pytest.mark.parametrize("project,choice,status", [
    ("nobody", "rest", 404), ("../gone", "rest", 404), ("secret", "rest", 404), ("gone", "burn", 422)])
def test_answers_that_make_no_sense(client, missing_town, project, choice, status):
    assert answer(client, project, choice).status_code == status
    assert client.get("/api/edition").json()["missing"]["answer"] is None


def test_another_website_cannot_answer(client, missing_town):
    form = client.post("/api/answers", content='{"project": "gone", "answer": "rest"}', headers={"Content-Type": "text/plain"})
    assert form.status_code == 422
    assert client.get("/api/edition", headers={"Host": "evil.example"}).status_code == 400
    assert client.get("/api/edition").json()["missing"]["answer"] is None


def test_a_damaged_ledger_stops_the_press_and_stays_as_it_is(client, missing_town, tmp_path):
    answer(client)
    book = tmp_path / "ledger" / "answers.json"
    book.write_text("{")
    for response in (client.get("/api/edition"), answer(client)):
        assert response.status_code == 500
        assert response.json()["detail"] == "The ledger is damaged. Nothing was changed."
    assert book.read_text() == "{"


def test_the_column_is_written_once(client, missing_town, monkeypatch):
    asked = []

    def model(messages):
        asked.append(messages)
        return "Alpha was busy. The kettle sang. Seventy cats came."
    monkeypatch.setattr("src.api.ask_model", model)
    first = client.get("/api/column?day=" + days_ago(1))
    assert first.status_code == 200
    assert first.json()["sentences"] == ["Alpha was busy.", "The kettle sang."]
    assert first.json()["struck"] == [{"text": "Seventy cats came.", "reason": "The record does not show Seventy."}]
    calls = len(asked)
    assert client.get("/api/column?day=" + days_ago(1)).json() == first.json()
    assert len(asked) == calls


def test_no_column_without_a_model(client, missing_town, monkeypatch):
    monkeypatch.setattr("src.api.ask_model", lambda messages: None)
    response = client.get("/api/column?day=" + days_ago(1))
    assert response.status_code == 404
    assert response.json()["detail"] == "The columnist is out."


@pytest.mark.parametrize("offset", [0, -1])
def test_no_column_before_the_day_is_over(client, missing_town, monkeypatch, offset):
    monkeypatch.setattr("src.api.ask_model", lambda messages: "Alpha was busy. The kettle sang.")
    assert client.get("/api/column?day=" + days_ago(offset)).status_code == 404


@pytest.fixture()
def riddle_town(tmp_path, make_project):
    for name, subject in (("vortex", "show the queue beside every model"), ("sound", "rain on a tin roof in the afternoon"),
                          ("frogs", "a frog that jumps over late tasks")):
        make_project(tmp_path, name, [("2026-01-05T08:00:00", "feat: " + subject)])


def test_the_archive(client, riddle_town):
    body = client.get("/api/archive").json()
    first = body["years"][-1]
    assert first["year"] == 2026 and first["days"][0] == {"day": "2026-01-05", "changes": 3, "project": "Frogs"}
    assert body["records"][0]["title"] == "The busiest day"
    page = client.get("/archive")
    assert page.status_code == 200 and "text/html" in page.headers["content-type"]


def test_an_open_riddle_keeps_its_answer(client, riddle_town):
    body = client.get("/api/riddle?day=2026-01-06").json()
    assert set(body["choices"]) == {"Vortex", "Sound", "Frogs"}
    assert (body["guess"], body["answer"], body["origin"], body["right"], body["asked"]) == (None, None, None, 0, 0)


def test_guessing(client, riddle_town):
    texts = {"Show the queue beside every model": "Vortex", "Rain on a tin roof in the afternoon": "Sound", "A frog that jumps over late tasks": "Frogs"}
    right = texts[client.get("/api/riddle?day=2026-01-06").json()["text"]]
    body = client.post("/api/guesses", json={"day": "2026-01-06", "choice": right}).json()
    assert body["guess"] == body["answer"] == right
    assert body["origin"] == {"day": "2026-01-05", "date_text": "5 January 2026"}
    assert (body["right"], body["asked"]) == (1, 1)
    right = texts[client.get("/api/riddle?day=2026-01-07").json()["text"]]
    wrong = next(name for name in texts.values() if name != right)
    body = client.post("/api/guesses", json={"day": "2026-01-07", "choice": wrong}).json()
    assert (body["guess"], body["answer"], body["right"], body["asked"]) == (wrong, right, 1, 2)
    again = client.post("/api/guesses", json={"day": "2026-01-07", "choice": right}).json()
    assert (again["guess"], again["right"]) == (wrong, 1)
    assert client.get("/api/riddle?day=2026-01-07").json() == again


def test_guesses_that_make_no_sense(client, riddle_town):
    assert client.post("/api/guesses", json={"day": "2026-01-06", "choice": "Atlantis"}).status_code == 422
    assert client.post("/api/guesses", json={"day": "2999-01-01", "choice": "Vortex"}).status_code == 404
    assert client.get("/api/riddle?day=2026-01-05").status_code == 404
    assert client.get("/api/riddle?day=2026-01-06").json()["asked"] == 0


def test_no_column_from_before_the_town(client, riddle_town, monkeypatch):
    asked = []
    monkeypatch.setattr("src.api.ask_model", lambda messages: asked.append(messages))
    answer = client.get("/api/column?day=2026-01-04")
    assert answer.status_code == 404 and answer.json()["detail"] == "There was no town yet."
    assert asked == []
    client.get("/api/column?day=2026-01-05")
    assert asked != []
