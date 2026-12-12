"""The pull requests under test and what a human reviewer found in each.

The corpus is the offline set of the Martian Code Review Bench (MIT), pinned to one commit so a result
names the exact set it was measured on. Nothing from it is copied into this repository: it is fetched.
"""

from __future__ import annotations

import json
import re
import urllib.request
from dataclasses import dataclass
from pathlib import Path

# The commit Mira's published numbers cite, so a result here and there are about the same 50 pull requests.
PINNED_SHA = "e616e849755441da38f18bf3adba2c9583b03803"
RAW = "https://raw.githubusercontent.com/withmartian/code-review-benchmark/{sha}/offline/golden_comments/{name}"
FILES = ("cal_dot_com.json", "discourse.json", "grafana.json", "keycloak.json", "sentry.json")
URL = re.compile(r"^https://github\.com/([^/]+)/([^/]+)/pull/(\d+)$")


@dataclass(frozen=True)
class PullRequest:
    url: str
    owner: str
    repo: str
    number: int
    title: str
    golden: tuple[dict, ...]

    @property
    def slug(self) -> str:
        return f"{self.owner}__{self.repo}__{self.number}"


def parse(items: list[dict]) -> list[PullRequest]:
    """Pull requests from one golden file. A URL that is not a pull request is an error, not a skip."""
    out = []
    for item in items:
        m = URL.match(item["url"])
        if not m:
            raise ValueError(f"not a pull request URL: {item['url']!r}")
        out.append(
            PullRequest(item["url"], m[1], m[2], int(m[3]), item.get("pr_title", ""), tuple(item["comments"]))
        )
    return out


def fetch(dest: Path, sha: str = PINNED_SHA) -> list[Path]:
    """Download the golden files at the pinned commit into dest."""
    dest.mkdir(parents=True, exist_ok=True)
    paths = []
    for name in FILES:
        target = dest / name
        with urllib.request.urlopen(RAW.format(sha=sha, name=name), timeout=60) as r:
            target.write_bytes(r.read())
        paths.append(target)
    return paths


def load(directory: Path) -> list[PullRequest]:
    """Every pull request in the golden files in directory. Fewer than 50 is an error: a partial corpus
    would be scored as though it were the whole one."""
    prs: list[PullRequest] = []
    for name in FILES:
        prs += parse(json.loads((directory / name).read_text()))
    if len(prs) != 50:
        raise ValueError(f"the corpus has {len(prs)} pull requests, want 50")
    return prs
