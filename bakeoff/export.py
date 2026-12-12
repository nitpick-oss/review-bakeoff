"""Write the reviews in the shape the Martian benchmark's judge reads.

Its steps 2.5 to 4 read `results/benchmark_data.json`: each pull request's golden comments and, per
tool, the review comments it left. Writing that file lets the judge every other reviewer was scored
by score this one too, with no scoring code of ours in between.
"""

from __future__ import annotations

import json
from pathlib import Path

from .corpus import PullRequest
from .findings import Finding


def entry(pr: PullRequest, reviews: dict[str, list[Finding] | None]) -> dict:
    """One pull request's record. A tool whose run failed has None and gets no review entry at all, so
    the judge cannot score a failure as a clean review."""
    return {
        "pr_title": pr.title,
        "url": pr.url,
        "golden_comments": list(pr.golden),
        "reviews": [
            {"tool": tool, "review_comments": [f.to_comment() for f in found]}
            for tool, found in reviews.items()
            if found is not None
        ],
    }


def write(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({r["url"]: r for r in records}, indent=2, sort_keys=True) + "\n")
