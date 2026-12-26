"""src/repos.py: reading the projects."""
import time
from datetime import timedelta

import pytest

import src.repos as repos
from src.repos import Commit, ProjectUnreadable, find_projects, read_commits, read_town


def test_finds_only_direct_folders_with_their_own_git_folder(tmp_path, make_project):
    make_project(tmp_path, "beta", [])
    make_project(tmp_path, "alpha", [])
    make_project(tmp_path / "group", "nested", [])
    (tmp_path / "plain").mkdir()
    (tmp_path / "linked").mkdir()
    (tmp_path / "linked" / ".git").write_text("gitdir: elsewhere\n")
    assert [p.name for p in find_projects(tmp_path)] == ["alpha", "beta"]


def test_ignored_projects_are_left_out(tmp_path, make_project):
    make_project(tmp_path, "alpha", [])
    make_project(tmp_path, "beta", [])
    assert [p.name for p in find_projects(tmp_path, {"alpha"})] == ["beta"]


def test_commits_are_oldest_first_and_carry_local_time(tmp_path, make_project):
    folder = make_project(tmp_path, "alpha", [("2026-01-02T03:04:05", "one: a | b"), ("2026-01-03T10:00:00", "two")])
    commits = read_commits(folder)
    assert [c.subject for c in commits] == ["one: a | b", "two"]
    assert isinstance(commits[0], Commit)
    assert commits[0].at.isoformat() == "2026-01-02T03:04:05+00:00"
    assert commits[1].at - commits[0].at == timedelta(hours=30, minutes=55, seconds=55)


def test_commits_on_every_local_branch_are_counted_once(tmp_path, make_project):
    import subprocess
    folder = make_project(tmp_path, "alpha", [("2026-01-02T03:00:00", "one")])
    subprocess.run(["git", "-C", str(folder), "checkout", "-q", "-b", "side"], check=True)
    make_project(tmp_path, "alpha", [("2026-01-02T04:00:00", "two")])
    subprocess.run(["git", "-C", str(folder), "checkout", "-q", "main"], check=True)
    make_project(tmp_path, "alpha", [("2026-01-02T05:00:00", "three")])
    assert [c.subject for c in read_commits(folder)] == ["one", "two", "three"]


def test_a_project_without_changes_has_no_commits(tmp_path, make_project):
    assert read_commits(make_project(tmp_path, "empty", [])) == []


def test_a_broken_project_is_reported(tmp_path, make_project):
    folder = make_project(tmp_path, "broken", [("2026-01-02T03:00:00", "one")])
    (folder / ".git" / "HEAD").write_text("nonsense")
    with pytest.raises(ProjectUnreadable):
        read_commits(folder)


def test_town_keeps_going_past_a_broken_project(tmp_path, make_project):
    make_project(tmp_path, "alpha", [("2026-01-02T03:00:00", "one")])
    make_project(tmp_path, "skipped", [("2026-01-02T03:00:00", "one")])
    broken = make_project(tmp_path, "broken", [("2026-01-02T03:00:00", "one")])
    (broken / ".git" / "HEAD").write_text("nonsense")
    histories, unreadable = read_town(tmp_path, {"skipped"})
    assert list(histories) == ["alpha"]
    assert [c.subject for c in histories["alpha"]] == ["one"]
    assert unreadable == ["broken"]


def test_projects_are_read_side_by_side(tmp_path, make_project, monkeypatch):
    names = [f"p{n:02}" for n in range(12)]
    for name in names:
        (tmp_path / name / ".git").mkdir(parents=True)

    def slow(project):
        time.sleep(0.1)
        if project.name == "p05":
            raise repos.ProjectUnreadable(project.name, "broken")
        return []
    monkeypatch.setattr(repos, "read_commits", slow)
    started = time.monotonic()
    town, unreadable = repos.read_town(tmp_path)
    assert time.monotonic() - started < 0.6
    assert list(town) == [name for name in names if name != "p05"]
    assert unreadable == ["p05"]


def test_a_change_with_broken_letters_is_still_read(tmp_path, monkeypatch):
    (tmp_path / "odd" / ".git").mkdir(parents=True)
    fake = tmp_path / "bin"
    fake.mkdir()
    (fake / "git").write_text("#!/bin/sh\nprintf '1700000000\\037caf\\351 opened\\n'\n")
    (fake / "git").chmod(0o755)
    monkeypatch.setenv("PATH", f"{fake}:/usr/bin:/bin")
    town, unreadable = repos.read_town(tmp_path, {"bin"})
    assert unreadable == []
    assert town["odd"][0].subject.endswith("opened")
