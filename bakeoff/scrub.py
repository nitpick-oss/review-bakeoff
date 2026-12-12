"""Keep a key out of anything a run writes.

A tool that is given a key in its environment may write it back out: OpenHands' event stream
carries the LLM_API_KEY it was started with. Every byte a driver saves goes through `scrub`, and
`leaks` is the gate: a file that still holds something shaped like a key fails the run and the commit.
"""

from __future__ import annotations

import os
import re
from collections.abc import Iterable
from pathlib import Path

# Shapes of the keys this repository's runs can hold. A pattern is a floor, not a promise: the exact
# values in the environment are removed too, whatever they look like.
PATTERNS = [
    re.compile(r"sk-or-v1-[A-Za-z0-9]{20,}"),
    re.compile(r"sk-ant-[A-Za-z0-9_-]{20,}"),
    re.compile(r"sk-proj-[A-Za-z0-9_-]{20,}"),
    re.compile(r"sk-[A-Za-z0-9]{32,}"),
    re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{30,}"),
    re.compile(r"npt_[A-Za-z0-9_-]{20,}"),
    re.compile(r"AIza[0-9A-Za-z_-]{35}"),
]
SECRET_ENV = ("API_KEY", "TOKEN", "SECRET", "PASSWORD")
REDACTED = "[REDACTED]"


def secret_values(env: dict[str, str] | None = None) -> list[str]:
    """The values in the environment that are secrets, longest first so a value inside another is not left."""
    env = os.environ if env is None else env
    found = {v for k, v in env.items() if v and len(v) >= 8 and any(w in k.upper() for w in SECRET_ENV)}
    return sorted(found, key=len, reverse=True)


def scrub(text: str, env: dict[str, str] | None = None) -> str:
    """text with every secret value and every key-shaped string replaced."""
    for value in secret_values(env):
        text = text.replace(value, REDACTED)
    for pattern in PATTERNS:
        text = pattern.sub(REDACTED, text)
    return text


def leaks(paths: Iterable[Path], env: dict[str, str] | None = None) -> list[str]:
    """The files that still hold a secret value or a key-shaped string, as "path: what"."""
    values = secret_values(env)
    bad: list[str] = []
    for path in paths:
        if not path.is_file():
            continue
        text = path.read_text(errors="replace")
        if any(v in text for v in values):
            bad.append(f"{path}: a value from the environment")
        for pattern in PATTERNS:
            if pattern.search(text):
                bad.append(f"{path}: matches {pattern.pattern}")
    return bad
