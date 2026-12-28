"""Regression tests for the Orca launcher. Git remotes in these tests are local."""

import os
import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from scripts import run_daily as daily


@pytest.mark.parametrize("root,folder", [
    ("LOCALAPPDATA", "Programs/PortableGit"),
    ("LOCALAPPDATA", "Programs/Git"),
    ("ProgramFiles", "Git"),
])
def test_windows_git_without_path(tmp_path, monkeypatch, root, folder):
    monkeypatch.setattr(daily.sys, "platform", "win32")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    monkeypatch.setenv("ProgramFiles", str(tmp_path / "system"))
    monkeypatch.setenv("PATH", "")
    exe = Path(os.environ[root]) / folder / "cmd/git.exe"
    exe.parent.mkdir(parents=True)
    exe.touch()
    with patch.object(daily.subprocess, "run") as run:
        daily.git("branch", "--show-current")
    assert run.call_args.args[0][0] == str(exe)
    assert run.call_args.kwargs["env"]["GIT_TERMINAL_PROMPT"] == "0"


def test_git_fallback_and_missing_installation(monkeypatch):
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    monkeypatch.delenv("ProgramFiles", raising=False)
    with patch.object(daily.shutil, "which", return_value="/custom/git"):
        assert daily.git_executable() == "/custom/git"
    with patch.object(daily.shutil, "which", return_value=None):
        with pytest.raises(FileNotFoundError, match="Git not found"):
            daily.git("branch", "--show-current")


@pytest.fixture
def repository(tmp_path, monkeypatch):
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.chdir(tmp_path)
    remote = (tmp_path / "remote.git").as_posix()
    monkeypatch.setattr(daily, "REPOSITORY", remote)
    daily.git("init", "--bare", "-b", "main", remote)
    daily.git("init", "-b", "main", "project")
    monkeypatch.chdir(tmp_path / "project")
    daily.git("remote", "add", "origin", remote)
    daily.git("config", "user.name", "Test")
    daily.git("config", "user.email", "test@example.invalid")
    daily.git("commit", "--allow-empty", "-m", "initial")
    daily.git("push", "-u", "origin", "main")


def test_publish_and_retry_only_the_daily_post(repository):
    day = "2026-12-28"
    Path("unrelated.txt").write_text("local work", encoding="utf-8")
    daily.git("add", "unrelated.txt")
    post, base = daily.prepare_post(day)
    post.parent.mkdir(parents=True)
    post.write_text(
        f'---\ndate: {day}\nlang: ko\n---\n{{% raw %}}\n<a id="item-1"></a>\n{{% endraw %}}\n',
        encoding="utf-8",
    )
    with patch.object(daily, "push_post", side_effect=ConnectionError):
        with pytest.raises(ConnectionError):
            daily.publish_post(day, post, base)
    commit = daily.git("rev-parse", "HEAD")
    assert daily.git("rev-parse", "origin/main") == base
    assert daily.prepare_post(day) is None
    assert daily.prepare_post(day) is None
    assert daily.git("rev-parse", "origin/main") == commit == daily.git("rev-parse", "HEAD")
    assert daily.git("diff", "--name-only", base, commit) == post.as_posix()
    assert daily.git("diff", "--cached", "--name-only") == "unrelated.txt"


def test_never_push_an_unrelated_local_commit(repository):
    base = daily.git("rev-parse", "HEAD")
    daily.git("commit", "--allow-empty", "-m", "unrelated")
    with pytest.raises(subprocess.CalledProcessError):
        daily.prepare_post("2026-12-28")
    assert daily.git("rev-parse", "origin/main") == base
