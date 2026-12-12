"""A working copy of one pull request: its head checked out and its base commit fetched."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from .corpus import PullRequest


def _run(args: list[str], cwd: Path | None = None) -> str:
    out = subprocess.run(args, cwd=cwd, capture_output=True, text=True, check=False, timeout=900)
    if out.returncode != 0:
        raise RuntimeError(f"{' '.join(args[:3])} failed: {out.stderr.strip()[-300:]}")
    return out.stdout


def prepare(pr: PullRequest, root: Path) -> tuple[Path, str, str]:
    """Check out the pull request's head and return (directory, base sha, head sha).

    The base and head commits come from the host, not from a branch name, so a branch that moved since
    the benchmark was made cannot change what is reviewed.
    """
    meta = json.loads(_run(["gh", "api", f"repos/{pr.owner}/{pr.repo}/pulls/{pr.number}"]))
    base, head = meta["base"]["sha"], meta["head"]["sha"]
    dest = root / pr.slug
    if not dest.exists():
        _run(["git", "clone", "--filter=blob:none", "--no-checkout", f"https://github.com/{pr.owner}/{pr.repo}.git", str(dest)])
    _run(["git", "fetch", "origin", base, f"pull/{pr.number}/head"], dest)
    _run(["git", "checkout", "--force", "--detach", head], dest)
    return dest, base, head
