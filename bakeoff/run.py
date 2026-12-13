"""Run tools over the corpus and write what they said.

    python -m bakeoff.run --tool mira --tool nitpick --limit 2 --max-usd 2

A run refuses to start without a spend cap. The tools bill a key this process does not control, so the
cap is the only thing between a typo in --limit and a month of someone's budget.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import checkout, corpus, export, shim
from .drivers import TOOLS, run_tool
from .endpoint import Endpoint
from .findings import RunFailed
from .scrub import leaks, scrub


def plan(
    prs: list[corpus.PullRequest], tools: list[str], limit: int | None, per_repo: int | None = None, repo: str | None = None
) -> list[tuple[corpus.PullRequest, str]]:
    """The (pull request, tool) pairs a run will make, in a fixed order.

    `per_repo` takes the first N of each repository, so a small sample is not all one codebase.
    """
    if repo:
        prs = [pr for pr in prs if pr.repo == repo]
    if per_repo:
        taken: dict[str, int] = {}
        picked = []
        for pr in prs:
            if taken.get(pr.repo, 0) < per_repo:
                taken[pr.repo] = taken.get(pr.repo, 0) + 1
                picked.append(pr)
        prs = picked
    chosen = prs[:limit] if limit else prs
    return [(pr, tool) for pr in chosen for tool in tools]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="bakeoff.run")
    ap.add_argument("--tool", action="append", required=True, choices=sorted(TOOLS))
    ap.add_argument("--limit", type=int, help="only the first N pull requests")
    ap.add_argument(
        "--max-usd", type=float, required=True, help="the most this run may cost, in dollars; required"
    )
    ap.add_argument("--repo", help="only this repository, so runs for different ones can go side by side")
    ap.add_argument("--per-repo", type=int, help="the first N pull requests of each repository")
    ap.add_argument("--base-url", help="an OpenAI-compatible endpoint every tool is pointed at")
    ap.add_argument("--model", help="the one model every tool uses; required with --base-url")
    ap.add_argument("--key-env", help="the environment variable that holds the key for --base-url")
    ap.add_argument("--est-usd-per-review", type=float, default=0.25)
    ap.add_argument("--golden", type=Path, default=Path("work/golden"))
    ap.add_argument("--work", type=Path, default=Path("work/checkouts"))
    ap.add_argument("--out", type=Path, default=Path("results"))
    a = ap.parse_args(argv)

    endpoint = None
    if a.base_url:
        if not (a.model and a.key_env and os.environ.get(a.key_env)):
            print("--base-url needs --model and --key-env naming a variable that is set", file=sys.stderr)
            return 2
        endpoint = Endpoint(a.base_url, a.model)
    relayed = None
    if endpoint and "openhands" in a.tool:
        # See bakeoff/shim.py: the one field this tool always sends that a capped gateway refuses.
        _relay, url = shim.serve(a.base_url)
        relayed = Endpoint(url, a.model)
    pairs = plan(corpus.load(a.golden), a.tool, a.limit, a.per_repo, a.repo)
    worst = len(pairs) * a.est_usd_per_review
    if worst > a.max_usd:
        print(
            f"refusing to start: {len(pairs)} reviews at ${a.est_usd_per_review} is ${worst:.2f}, over --max-usd {a.max_usd}",
            file=sys.stderr,
        )
        return 2

    key = os.environ.get(a.key_env or "", "")
    scratch = a.out / "scratch"
    scratch.mkdir(parents=True, exist_ok=True)
    env = endpoint.environment("openhands", dict(os.environ), key) if endpoint else dict(os.environ)
    log_dir = a.out / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    records: dict[str, dict] = {}
    failed: list[str] = []
    for pr, tool in pairs:
        reviews = records.setdefault(pr.url, export.entry(pr, {}))
        try:
            repo, base, head = checkout.prepare(pr, a.work)
            used = relayed if (tool == "openhands" and relayed) else endpoint
            tool_env = used.environment(tool, dict(os.environ), key) if used else env
            extra = used.prepare(tool, scratch, repo) if used else []
            result = run_tool(tool, repo, base, head, tool_env, extra=extra)
            reviews["reviews"].append(
                {
                    "tool": tool,
                    "review_comments": [
                        {**f.to_comment(), "body": scrub(f.body, env)} for f in result.findings
                    ],
                    "seconds": round(result.seconds, 1),
                }
            )
            (log_dir / f"{pr.slug}.{tool}.log").write_text(scrub(result.log, env))
        except (RunFailed, RuntimeError) as e:
            failed.append(f"{pr.slug} {tool}: {scrub(str(e), env)}")
            (log_dir / f"{pr.slug}.{tool}.failed.log").write_text(scrub(getattr(e, "log", "") or str(e), env))
    export.write(a.out / "benchmark_data.json", list(records.values()))
    (a.out / "failed.json").write_text(json.dumps(failed, indent=2) + "\n")

    bad = leaks(a.out.rglob("*"), env)
    if bad:
        print(
            "a key reached the results; they are not safe to commit:\n  " + "\n  ".join(bad), file=sys.stderr
        )
        return 3
    print(f"{len(pairs) - len(failed)} reviews ok, {len(failed)} failed (see {a.out / 'failed.json'})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
