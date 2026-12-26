"""Ledger module for reading and writing answer data."""

import json
import logging
import os
import tempfile
import threading
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

logger = logging.getLogger(__name__)

_lock = threading.Lock()


class Answer(BaseModel):
    """Represents an answer with a type and associated day."""

    answer: Literal["rest", "search"]
    day: date


class Guess(BaseModel):
    """Represents a guess with a choice and whether it was right."""

    choice: str
    right: bool


class LedgerDamaged(Exception):
    """Raised when the ledger data is damaged or invalid."""

    pass


def _atomic_write(folder: Path, filename: str, data: dict) -> None:
    """Atomically write data to a JSON file using temporary file and os.replace.

    Args:
        folder: Directory where the file should be written.
        filename: Name of the file to write.
        data: Dictionary to serialize as JSON.

    Raises:
        OSError: If writing fails after cleanup attempt.
    """
    target_path = folder / filename
    temp_path = None

    try:
        # Create temporary file in the same folder
        fd, temp_path_str = tempfile.mkstemp(
            dir=folder, prefix=f".{filename}.", suffix=".tmp"
        )
        temp_path = Path(temp_path_str)

        # Write data to temporary file
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        # Atomically replace the old file
        os.replace(temp_path, target_path)
        logger.debug(f"Successfully wrote {target_path}")

    except Exception:
        # Clean up temporary file if it exists and writing failed
        if temp_path is not None and temp_path.exists():
            try:
                temp_path.unlink()
                logger.debug(f"Cleaned up temporary file {temp_path}")
            except OSError as cleanup_error:
                # Log cleanup failure but don't suppress the original error
                logger.warning(
                    f"Failed to clean up temporary file {temp_path}: {cleanup_error}"
                )
        # Re-raise the original exception
        raise


def read_answers(folder: Path) -> dict[str, Answer]:
    """Read answers from answers.json in the specified folder.

    Args:
        folder: Directory containing answers.json.

    Returns:
        Dictionary mapping project names to Answer objects.

    Raises:
        LedgerDamaged: If the file doesn't exist, is empty, contains invalid JSON,
                      or has incorrect structure.
    """
    answers_path = folder / "answers.json"

    # Return empty dict if file doesn't exist
    if not answers_path.exists():
        return {}

    try:
        with open(answers_path, "r", encoding="utf-8") as f:
            content = f.read().strip()

        # Empty file raises LedgerDamaged
        if not content:
            raise LedgerDamaged("answers.json is empty")

        data = json.loads(content)

        # Must be a dictionary (not a list or other type)
        if not isinstance(data, dict):
            raise LedgerDamaged(
                f"answers.json must contain an object, got {type(data).__name__}"
            )

        # Validate each entry can be parsed as an Answer
        answers = {}
        for project_name, answer_data in data.items():
            try:
                answers[project_name] = Answer.model_validate(answer_data)
            except Exception as e:
                raise LedgerDamaged(
                    f"Invalid answer for project '{project_name}': {e}"
                ) from e

        return answers

    except json.JSONDecodeError as e:
        raise LedgerDamaged(f"answers.json contains invalid JSON: {e}") from e
    except OSError as e:
        raise LedgerDamaged(f"Failed to read answers.json: {e}") from e


def save_answer(folder: Path, project: str, answer: Answer | None) -> None:
    """Save or remove an answer for a project.

    This function reads the current answers, updates them with the provided
    answer (or removes the entry if answer is None), and writes them back
    atomically. The operation is protected by a module-level lock to prevent
    concurrent modifications.

    Args:
        folder: Directory containing answers.json.
        project: Name of the project.
        answer: Answer object to save, or None to remove the entry.

    Raises:
        LedgerDamaged: If the existing answers.json is damaged.
        OSError: If writing fails.
    """
    with _lock:
        # Read current answers (will raise LedgerDamaged if corrupted)
        answers = read_answers(folder)

        # Update or remove the project's answer
        if answer is None:
            if project in answers:
                del answers[project]
                logger.info(f"Removed answer for project '{project}'")
        else:
            answers[project] = answer
            logger.info(f"Saved answer for project '{project}'")

        # Convert Answer objects to dicts for JSON serialization
        data_to_write = {
            project_name: answer_obj.model_dump(mode="json")
            for project_name, answer_obj in answers.items()
        }

        # Ensure folder exists before writing
        folder.mkdir(parents=True, exist_ok=True)

        # Write atomically
        _atomic_write(folder, "answers.json", data_to_write)


def read_column(folder: Path, day: date) -> dict | None:
    """Read column data for a specific day.

    Args:
        folder: Directory containing columns subdirectory.
        day: The date for which to read column data.

    Returns:
        Dictionary containing column data, or None if the file doesn't exist,
        is unreadable, or contains invalid data.
    """
    iso_day = day.isoformat()
    column_path = folder / "columns" / f"{iso_day}.json"

    # Return None if file doesn't exist
    if not column_path.exists():
        return None

    try:
        with open(column_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        # Must be a dictionary (object)
        if not isinstance(data, dict):
            logger.warning(
                f"Column file {column_path} does not contain an object, "
                f"got {type(data).__name__}"
            )
            return None

        return data

    except (json.JSONDecodeError, OSError) as e:
        # Log the error but return None as per specification
        logger.warning(f"Failed to read column file {column_path}: {e}")
        return None


def read_guesses(folder: Path) -> dict[date, Guess]:
    """Read guesses from guesses.json in the specified folder.

    Args:
        folder: Directory containing guesses.json.

    Returns:
        Dictionary mapping dates to Guess objects. Empty dict if file doesn't exist.

    Raises:
        LedgerDamaged: If the file contains invalid JSON, has incorrect structure,
                      or entries cannot be parsed as Guess objects.
    """
    guesses_path = folder / "guesses.json"

    if not guesses_path.exists():
        return {}

    try:
        with open(guesses_path, "r", encoding="utf-8") as f:
            content = f.read().strip()

        if not content:
            raise LedgerDamaged("guesses.json is empty")

        data = json.loads(content)

        if not isinstance(data, dict):
            raise LedgerDamaged(
                f"guesses.json must contain an object, got {type(data).__name__}"
            )

        guesses: dict[date, Guess] = {}
        for day_str, guess_data in data.items():
            try:
                day_key = date.fromisoformat(day_str)
            except (ValueError, TypeError) as e:
                raise LedgerDamaged(
                    f"Invalid date key '{day_str}' in guesses.json: {e}"
                ) from e
            try:
                guesses[day_key] = Guess.model_validate(guess_data)
            except Exception as e:
                raise LedgerDamaged(
                    f"Invalid guess for day '{day_str}': {e}"
                ) from e

        return guesses

    except json.JSONDecodeError as e:
        raise LedgerDamaged(f"guesses.json contains invalid JSON: {e}") from e
    except OSError as e:
        raise LedgerDamaged(f"Failed to read guesses.json: {e}") from e


def save_guess(folder: Path, day: date, guess: Guess) -> None:
    """Save a guess for a specific day. First guess counts; subsequent ones are ignored.

    Reads current guesses, adds the guess only if no guess exists for that day yet,
    and writes atomically. Protected by the module-level lock.

    Args:
        folder: Directory containing guesses.json.
        day: The date for which to save the guess.
        guess: Guess object to save.

    Raises:
        LedgerDamaged: If the existing guesses.json is damaged.
        OSError: If writing fails.
    """
    with _lock:
        guesses = read_guesses(folder)

        if day in guesses:
            logger.info(f"Guess already exists for {day.isoformat()}, keeping first guess")
            return

        guesses[day] = guess
        logger.info(f"Saved guess for day {day.isoformat()}")

        data_to_write = {
            day_key.isoformat(): guess_obj.model_dump(mode="json")
            for day_key, guess_obj in guesses.items()
        }

        folder.mkdir(parents=True, exist_ok=True)

        _atomic_write(folder, "guesses.json", data_to_write)


def save_column(folder: Path, day: date, column: dict) -> None:
    """Save column data for a specific day.

    Creates the columns directory if it doesn't exist, then atomically writes
    the column data to a JSON file named with the ISO format date.

    Args:
        folder: Directory where columns should be stored.
        day: The date for which to save column data.
        column: Dictionary containing column data to save.

    Raises:
        OSError: If writing fails.
    """
    iso_day = day.isoformat()
    columns_folder = folder / "columns"

    # Ensure the columns directory exists
    columns_folder.mkdir(parents=True, exist_ok=True)

    # Write atomically
    _atomic_write(columns_folder, f"{iso_day}.json", column)