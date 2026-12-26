"""Read git repositories from a directory of projects.

This module only ever runs read-only git commands; it never writes to the
projects it inspects.
"""

from __future__ import annotations

import datetime as dt
import logging
import subprocess
from collections.abc import Collection, Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

_LOG = logging.getLogger(__name__)

_GIT_TIMEOUT_SECONDS = 20
_FIELD_SEPARATOR = "\x1f"
_FORMAT = "--format=%at%x1f%s"


@dataclass(frozen=True)
class Commit:
    """A single change in a project's history."""

    at: dt.datetime
    subject: str


class ProjectUnreadable(Exception):
    """Raised when a project's history cannot be read."""

    def __init__(self, name: str, detail: str) -> None:
        super().__init__(f"{name}: {detail}")
        self.name = name
        self.detail = detail


class _CommitRecord(BaseModel):
    """Wire shape of one ``git log`` line, before it is parsed."""

    model_config = ConfigDict(frozen=True)

    seconds: int = Field(ge=0)
    subject: str


def find_projects(root: Path, ignore: Collection[str] = ()) -> list[Path]:
    """Return the readable git projects directly inside *root*, sorted by name."""
    ignored = frozenset(ignore)
    found: list[Path] = []
    for candidate in root.iterdir():
        if not candidate.is_dir() or candidate.name in ignored:
            continue
        if (candidate / ".git").is_dir():
            found.append(candidate)
    return sorted(found, key=lambda project: project.name)


def _run_git_log(project: Path) -> str:
    """Run ``git log --branches`` once and return its standard output."""
    command = ["git", "-C", str(project), "log", "--branches", _FORMAT]
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=_GIT_TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        raise ProjectUnreadable(
            project.name, f"git timed out after {_GIT_TIMEOUT_SECONDS}s"
        ) from error
    except OSError as error:
        raise ProjectUnreadable(project.name, "git could not be started") from error
    if completed.returncode != 0:
        raise ProjectUnreadable(
            project.name,
            f"git exited with code {completed.returncode}: {completed.stderr.strip()}",
        )
    return completed.stdout


def _parse_line(line: str) -> Optional[_CommitRecord]:
    """Split one ``git log`` line at the first separator only."""
    seconds, separator, subject = line.partition(_FIELD_SEPARATOR)
    if not separator:
        _LOG.warning("skipping malformed git log line: %r", line)
        return None
    try:
        epoch = int(seconds)
    except ValueError:
        _LOG.warning("skipping git log line with unreadable timestamp: %r", line)
        return None
    return _CommitRecord(seconds=epoch, subject=subject)


def read_commits(project: Path) -> list[Commit]:
    """Return every commit reachable from any local branch, oldest first."""
    output = _run_git_log(project)
    commits: list[Commit] = []
    for line in output.splitlines():
        if not line.strip():
            continue
        record = _parse_line(line)
        if record is None:
            continue
        moment = dt.datetime.fromtimestamp(record.seconds, tz=dt.timezone.utc)
        commits.append(Commit(at=moment.astimezone(), subject=record.subject))
    commits.sort(key=lambda commit: commit.at)
    return commits


def _commits_or_none(project: Path) -> tuple[Optional[list[Commit]], Optional[str]]:
    """Read one project, reporting failure instead of raising it."""
    try:
        return read_commits(project), None
    except ProjectUnreadable as error:
        _LOG.warning("project %s is unreadable: %s", project.name, error)
        return None, error.name


def read_town(
    root: Path, ignore: Collection[str] = ()
) -> tuple[dict[str, list[Commit]], list[str]]:
    """Read every project under *root*; collect the names that could not be read."""
    commits_by_name: dict[str, list[Commit]] = {}
    unreadable: list[str] = []
    projects = find_projects(root, ignore)
    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(executor.map(_commits_or_none, projects))
    for project, (commits, failed) in zip(projects, results):
        if failed is None and commits is not None:
            commits_by_name[project.name] = commits
        elif failed is not None:
            unreadable.append(failed)
    return dict(sorted(commits_by_name.items())), sorted(unreadable)


def iter_project_names(
    town: dict[str, list[Commit]],
) -> Iterator[str]:
    """Yield the project folder names held by *town*, in name order."""
    yield from town