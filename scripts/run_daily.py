"""Run Horizon from the project root with optional GitHub Pages publishing.

Orca: python -m scripts.run_daily --hours 24 --publish
Check Git access and the configured model without publishing: add --check.
"""

import os
import re
import shutil
import subprocess
import sys
import traceback
from datetime import datetime
from pathlib import Path


REPOSITORY = "https://github.com/songseungyul/thinkdiff-ai-news.git"


def git_executable() -> str:
    """Find standalone Git even when Orca inherited an older PATH."""
    if sys.platform == "win32":
        for variable, directory in (
            ("LOCALAPPDATA", "Programs/PortableGit"),
            ("LOCALAPPDATA", "Programs/Git"),
            ("ProgramFiles", "Git"),
        ):
            root = os.environ.get(variable)
            if root and Path(root).is_absolute():
                candidate = Path(root) / directory / "cmd" / "git.exe"
                if candidate.is_file():
                    return str(candidate)
    executable = shutil.which("git")
    if not executable:
        raise FileNotFoundError(
            "Git not found. Install Git for Windows, extract PortableGit to "
            "%LOCALAPPDATA%/Programs/PortableGit or add git to PATH."
        )
    return executable


def git(*args):
    result = subprocess.run(
        [git_executable(), "-c", "credential.helper=", "-c", "credential.helper=manager",
         "-c", "credential.username=songseungyul", *args],
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"},
        stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", errors="replace",
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        timeout=120,
    )
    if result.stderr:
        print(result.stderr.strip())
    result.check_returncode()
    return result.stdout.strip()


def check_repository():
    if git("branch", "--show-current") != "main":
        raise RuntimeError("Automatic publishing requires the main branch.")
    if (git("remote", "get-url", "origin") != REPOSITORY or
            git("remote", "get-url", "--push", "--all", "origin") != REPOSITORY):
        raise RuntimeError("Unexpected GitHub repository.")


def push_post(commit):
    check_repository()
    git("push", "origin", f"{commit}:refs/heads/main")
    print("Pushed daily post to origin/main:", commit)


def prepare_post(day):
    check_repository()
    git("fetch", "origin", "refs/heads/main:refs/remotes/origin/main")
    remote = git("rev-parse", "origin/main")
    head = git("rev-parse", "HEAD")
    if head != remote:
        # Retry only a single automatic post whose parent is the remote tip.
        pending = re.fullmatch(r"docs: scheduled briefing (\d{4}-\d{2}-\d{2})",
                               git("log", "-1", "--format=%s", head))
        if (pending and git("log", "-1", "--format=%P", head) == remote
                and git("diff", "--name-only", remote, head) ==
                f"docs/_posts/{pending[1]}-summary-ko.md"):
            push_post(head)
        else:
            git("merge-base", "--is-ancestor", head, remote)
            git("merge", "--ff-only", remote)
    post = Path(f"docs/_posts/{day}-summary-ko.md")
    if git("ls-tree", "--name-only", "HEAD", "--", post.as_posix()):
        print("Already published:", post)
        return None
    if post.exists() or post.is_symlink():
        raise RuntimeError(f"Preserving existing unpublished file: {post}")
    return post, git("rev-parse", "HEAD")


def publish_post(day, post, base):
    check_repository()
    if git("rev-parse", "HEAD") != base:
        raise RuntimeError("Branch changed during generation.")
    text = post.read_text(encoding="utf-8")
    if (post.is_symlink() or f"date: {day}\nlang: ko\n" not in text
            or '<a id="item-' not in text or not text.rstrip().endswith("{% endraw %}")):
        raise RuntimeError("Incomplete or empty Korean briefing. Skipping publication.")
    path = post.as_posix()
    git("add", "--", path)
    git("-c", "user.name=ThinkDiff AI News",
        "-c", "user.email=songseungyul@users.noreply.github.com",
        "commit", "--only", "-m", f"docs: scheduled briefing {day}", "--", path)
    commit = git("rev-parse", "HEAD")
    if git("diff", "--name-only", base, commit) != path:
        raise RuntimeError("Unexpected changes in briefing commit.")
    push_post(commit)


def run():
    publish = "--publish" in sys.argv
    check = "--check" in sys.argv
    if publish:
        sys.argv.remove("--publish")
        print("Git executable:", git_executable(), git("--version"))
        if check:
            check_repository()
            git("push", "--dry-run", "origin", "HEAD:refs/heads/main")
            print("GitHub push dry run passed.")
        else:
            day = datetime.now().date().isoformat()
            target = prepare_post(day)
            if target is None:
                return

    import httpx
    from dotenv import load_dotenv
    from src.storage.manager import StorageManager

    load_dotenv(Path(".env"))
    config = StorageManager().load_config()
    if getattr(config.ai, "provider", None) == "ollama":
        from src.ai.client import OpenAIClient

        url = OpenAIClient._resolve_base_url(config.ai)
        if not url or "$" in url or httpx.URL(url).host in {"localhost", "127.0.0.1", "::1"}:
            raise RuntimeError("Set HORIZON_OLLAMA_BASE_URL in .env to the MacBook Ollama URL.")
        response = httpx.get(url + "/models", timeout=10)
        response.raise_for_status()
        models = {entry["id"] for entry in response.json()["data"]}
        if not models.intersection({config.ai.model, config.ai.model + ":latest"}):
            raise RuntimeError(f"Model unavailable on MacBook: {config.ai.model}")
        print("Ollama model available:", config.ai.model)
    if not check:
        from src.main import main

        main()
        if publish:
            publish_post(day, *target)


if __name__ == "__main__":
    Path("logs").mkdir(exist_ok=True)
    now = datetime.now()
    with open(f"logs/horizon-{now.date()}.log", "a", encoding="utf-8", buffering=1) as log:
        sys.stdout = sys.stderr = log
        print("Horizon start", now, *sys.argv[1:])
        try:
            run()
        except Exception:
            traceback.print_exc()
            sys.exit(1)
        print("Horizon finished", datetime.now())
