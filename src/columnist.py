"""Ask a local model for the daily column."""

import json
import logging
import os
import urllib.request
from collections.abc import Callable
from typing import Any

from src.checker import Column, check_column

logger = logging.getLogger(__name__)

_NON_PROSE_CHARS: str = "#*`_<>|"


def is_prose(text: str) -> bool:
    """Return True when *text* looks like plain prose and not markup."""
    if not text or not text.strip():
        return False
    if any(ch in text for ch in _NON_PROSE_CHARS):
        return False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("- ") or stripped.startswith("\u2022 "):
            return False
        parts = stripped.split(" ", 1)
        first = parts[0]
        if (first.endswith(".") or first.endswith(")")) and len(parts) > 1:
            return False
    if len(text.split()) > 150:
        return False
    last_char = text.rstrip()[-1]
    if last_char not in ".!?\u2026\u201d\"":
        return False
    return True

STYLE: str = (
    'You write the short daily column "The View from the Square" in the '
    "newspaper of a very small town. Every building is a software project, "
    "and the whole town is the work of one person. You are its long-serving "
    "columnist: dry, fond, observant, easily distracted by weather and "
    "pastry. You treat the buildings as neighbours. Write 3 to 5 plain "
    "sentences, under 90 words together. Look closely at one or two of the "
    "facts; never list them all. End on a small, concrete, funny "
    "observation. Never invent a number, a date or a time. No headline, no "
    "lists, no questions, no exclamation marks, no quotation marks."
)

_DEFAULT_MODELS: str = (
    "http://127.0.0.1:8301/v1,http://127.0.0.1:8000/v1"
)


def column_facts(edition: dict[str, Any]) -> list[str]:
    """Build the ordered fact list from an edition dict."""
    facts: list[str] = []

    facts.append(f"The day was {edition['date_text']}.")
    facts.append(f"The town made {edition['weather']['text']}.")

    skyline: list[dict[str, Any]] = edition["skyline"]
    if skyline:
        most = max(int(b["changes"]) for b in skyline)
        busiest = [str(b["name"]) for b in skyline if int(b["changes"]) == most]
        if len(busiest) == 1:
            facts.append(f"The busiest building was {busiest[0]}.")

    lead: dict[str, Any] = edition["lead"]
    if lead["project"] is None:
        facts.append("Nobody worked on anything.")

    all_stories: list[dict[str, Any]] = (
        [lead] if lead["project"] is not None else []
    ) + edition["stories"]

    for story in all_stories:
        facts.append(story["text"])
        for detail in story["details"][:3]:
            facts.append(f"A change at {story['name']}: {detail}")

    for brief in edition["briefs"]:
        facts.append(brief)

    for farewell in edition["farewells"]:
        facts.append(farewell["text"])

    missing = edition.get("missing")
    if missing is not None:
        facts.append(
            f"{missing['name']} is missing. {missing['text']}"
        )

    return facts


def write_column(
    edition: dict[str, object],
    ask: Callable[[list[dict[str, str]]], str | None],
) -> Column | None:
    """Ask for a column and verify it against the edition facts.

    Returns the best verified ``Column`` with at least two kept sentences,
    or *None* when every attempt fell short.
    """
    facts = column_facts(edition)
    user_message = "Facts for today:\n" + "\n".join(f"- {f}" for f in facts)
    messages: list[dict[str, str]] = [
        {"role": "system", "content": STYLE},
        {"role": "user", "content": user_message},
    ]

    best: Column | None = None
    for _attempt in range(2):
        answer = ask(messages)
        if answer is None:
            logger.warning("No answer received on attempt %d", _attempt + 1)
            continue
        if not is_prose(answer):
            logger.warning(
                "Answer on attempt %d is not prose, skipping", _attempt + 1
            )
            continue
        column = check_column(answer, facts)
        if best is None or len(column.sentences) > len(best.sentences):
            best = column
        if not column.struck:
            break

    if best is not None and len(best.sentences) >= 2:
        return best
    return None


def ask_model(messages: list[dict[str, str]]) -> str | None:
    """Try each configured model endpoint until one returns a response."""
    raw = os.environ.get("GAZETTE_MODELS", _DEFAULT_MODELS)
    addresses = [addr.strip() for addr in raw.split(",") if addr.strip()]

    for address in addresses:
        try:
            req = urllib.request.Request(f"{address}/models")
            with urllib.request.urlopen(req, timeout=3) as resp:
                models_data = json.loads(resp.read())
            model_id: str = models_data["data"][0]["id"]

            payload = json.dumps(
                {
                    "model": model_id,
                    "messages": messages,
                    "max_tokens": 400,
                    "temperature": 0.8,
                    "chat_template_kwargs": {"enable_thinking": False},
                }
            ).encode("utf-8")

            post_req = urllib.request.Request(
                f"{address}/chat/completions",
                data=payload,
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(post_req, timeout=90) as resp:
                result = json.loads(resp.read())

            content: str = result["choices"][0]["message"]["content"]
            stripped = content.strip()
            if stripped:
                return stripped
            logger.warning(
                "Empty response from %s, trying next address", address
            )
        except Exception as exc:
            logger.warning(
                "Failed to get column from %s: %s", address, exc
            )

    return None