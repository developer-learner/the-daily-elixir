"""src/columnist.py: the local model writes, the checker decides."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from src.columnist import ask_model, column_facts, is_prose, write_column


def test_facts_come_from_the_paper(edition):
    facts = column_facts(edition())
    joined = "\n".join(facts)
    assert facts[0] == "The day was Friday, 25 December 2026."
    assert "264 changes in 9 projects" in joined
    assert "Everything made 125 changes." in facts
    assert "A change at Everything: First detail" in facts
    assert "Vortex made 27 changes." in facts
    assert "Songbook: one change, at 09:14." in facts
    assert "Northstar is missing. Last seen 6 June 2026." in facts


def test_facts_of_a_quiet_day(edition):
    quiet = {"project": None, "name": None, "headline": "Nothing Happened", "text": "Lovely.", "changes": 0, "details": []}
    facts = column_facts(edition(lead=quiet, stories=[], briefs=[], missing=None))
    assert "Nobody worked on anything." in facts
    assert "missing" not in "\n".join(facts)


def test_a_farewell_is_a_fact(edition):
    farewell = {"project": "old", "name": "Old", "text": "Old is at rest.", "last_words": "Add login"}
    assert "Old is at rest." in column_facts(edition(farewells=[farewell]))


def replies(*texts):
    asked = []

    def ask(messages):
        asked.append(messages)
        return texts[len(asked) - 1] if len(asked) <= len(texts) else None
    return ask, asked


def test_a_clean_column_needs_one_try(edition):
    ask, asked = replies("Everything was loud. Vortex watched. The bakery sold out.")
    column = write_column(edition(), ask)
    assert column.sentences == ["Everything was loud.", "Vortex watched.", "The bakery sold out."]
    assert column.struck == [] and len(asked) == 1
    assert [m["role"] for m in asked[0]] == ["system", "user"]
    assert "Everything made 125 changes." in asked[0][1]["content"]


def test_the_better_of_two_tries_is_printed(edition):
    ask, asked = replies("Seventy men came. Eighty left. Vortex watched.", "Everything was loud. Ninety cats came. Vortex watched.")
    column = write_column(edition(), ask)
    assert len(asked) == 2
    assert column.sentences == ["Everything was loud.", "Vortex watched."]
    assert [s.reason for s in column.struck] == ["The record does not show Ninety."]


def test_too_little_left_is_no_column(edition):
    ask, asked = replies("Seventy men came. Vortex watched.", "Eighty men came. Vortex watched.")
    assert write_column(edition(), ask) is None
    assert len(asked) == 2


def test_a_silent_model_is_no_column(edition):
    ask, asked = replies()
    assert write_column(edition(), ask) is None


class Model(BaseHTTPRequestHandler):
    answer: object = "Good evening."
    seen: list = []

    def reply(self, body, status=200):
        data = json.dumps(body).encode() if not isinstance(body, bytes) else body
        self.send_response(status)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.reply({"data": [{"id": "little-model"}]})

    def do_POST(self):
        Model.seen.append((self.path, json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
        if isinstance(Model.answer, str):
            self.reply({"choices": [{"message": {"content": Model.answer}}]})
        elif isinstance(Model.answer, int):
            self.reply({"error": "no"}, Model.answer)
        else:
            self.reply(Model.answer)

    def log_message(self, *args):
        """Keep the test output quiet."""


@pytest.fixture()
def server():
    Model.answer, Model.seen = "Good evening.", []
    http = HTTPServer(("127.0.0.1", 0), Model)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{http.server_port}/v1"
    http.shutdown()
    http.server_close()


MESSAGES = [{"role": "user", "content": "Hello"}]


def test_the_first_model_that_answers_is_used(server, monkeypatch):
    monkeypatch.setenv("GAZETTE_MODELS", f"http://127.0.0.1:9/v1, {server}")
    assert ask_model(MESSAGES) == "Good evening."
    path, body = Model.seen[0]
    assert path == "/v1/chat/completions"
    assert body["model"] == "little-model"
    assert body["messages"] == MESSAGES
    assert body["chat_template_kwargs"] == {"enable_thinking": False}


@pytest.mark.parametrize("answer", [500, b"not json", {"choices": []}, {"choices": [{"message": {"content": None}}]}, "  "])
def test_a_broken_answer_is_no_answer(server, monkeypatch, answer):
    Model.answer = answer
    monkeypatch.setenv("GAZETTE_MODELS", server)
    assert ask_model(MESSAGES) is None


def test_no_model_at_all(monkeypatch):
    monkeypatch.setenv("GAZETTE_MODELS", "http://127.0.0.1:9/v1")
    assert ask_model(MESSAGES) is None


@pytest.mark.parametrize("text", [
    "# Friday\nA quiet day.", "**Everything** was loud.", "A day.\n- Vortex watched.", "A day.\n1. Vortex watched.",
    "It served `load` all day.", "Everything was loud and then", "", "Loud. " * 151])
def test_a_report_is_not_a_column(text):
    assert not is_prose(text)


@pytest.mark.parametrize("text", ["Everything was loud.\n\nVortex - as ever - watched.", "It sold out\u2026", "The sign read \u201cclosed.\u201d"])
def test_plain_sentences_are_a_column(text):
    assert is_prose(text)


def test_a_report_is_asked_for_again(edition):
    ask, asked = replies("# Friday\nEverything was loud. Vortex watched.", "Everything was loud. Vortex watched.")
    assert write_column(edition(), ask).sentences == ["Everything was loud.", "Vortex watched."]
    assert len(asked) == 2
    ask, asked = replies("# Friday\nIt was loud. Vortex watched.", "- It was loud. Vortex watched.")
    assert write_column(edition(), ask) is None and len(asked) == 2


def test_the_busiest_building_is_a_fact_when_there_is_one(edition):
    assert "The busiest building was Everything." in column_facts(edition())
    level = [{"name": "A", "changes": 2, "hours": [1]}, {"name": "B", "changes": 2, "hours": [2]}]
    assert "busiest" not in "\n".join(column_facts(edition(skyline=level)))
    assert "busiest" not in "\n".join(column_facts(edition(skyline=[])))
