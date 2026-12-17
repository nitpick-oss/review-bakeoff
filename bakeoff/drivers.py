"""How each tool is run on one pull request, and how its answer is read.

Every driver is given a checkout of the pull request's head with the base commit fetched, runs one
tool as that tool documents, and returns findings. The command and the parsing are separate pure
functions so each can be tested without a model.

The rule that matters most is in `RunFailed`: a tool that did not finish is a failed run, never an
empty review.
"""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .findings import Finding, RunFailed
from .scrub import scrub

# The one instruction an agent that is not a reviewer is given. It is part of the protocol and is
# published with every result: a different prompt is a different measurement.
AGENT_PROMPT = (
    "Review the change between {base} and {head} in this repository (git diff {base}...{head}). "
    "Report only real defects the change introduces: bugs, security problems, concurrency errors, data "
    "loss, broken API contracts. Do not report style. Do not edit any file. When done, print the "
    "findings as one JSON array of objects with keys path, line, body, between the markers "
    "FINDINGS_BEGIN and FINDINGS_END, and nothing else between them. An empty array means you found nothing."
)
MARKERS = re.compile(r"FINDINGS_BEGIN\s*(.*?)\s*FINDINGS_END", re.DOTALL)


@dataclass(frozen=True)
class Run:
    findings: list[Finding]
    seconds: float
    log: str


def parse_nitpick(out: str) -> list[Finding]:
    """The findings of `nitpick review -format json`. An incomplete report is a failed run."""
    try:
        report = json.loads(out)
    except json.JSONDecodeError as e:
        raise RunFailed(f"nitpick printed no JSON report: {e}") from e
    if not report.get("complete"):
        raise RunFailed(
            f"nitpick did not finish: {report.get('incomplete_reasons')} {report.get('failed_stages')}"
        )
    # A signed-in nitpick answers from the server's record of an earlier review of the same inputs. That
    # is a stored answer and not a model run, so it measures nothing about the model and is refused.
    replayed = (report.get("notary") or {}).get("Replayed", 0)
    if replayed:
        raise RunFailed(f"nitpick replayed {replayed} recorded answers instead of calling a model")
    return [
        Finding(f["path"], int(f.get("line", 0)), f"{f.get('title', '')}\n{f.get('rationale', '')}".strip())
        for f in report.get("findings", [])
    ]


def parse_mira(out: str) -> list[Finding]:
    """The findings of `mira review --output json`. Mira's JSON is read for `comments`, or `findings`."""
    try:
        doc = json.loads(out)
    except json.JSONDecodeError as e:
        raise RunFailed(f"mira printed no JSON: {e}") from e
    items = doc if isinstance(doc, list) else doc.get("comments", doc.get("findings"))
    if items is None:
        raise RunFailed(
            f"mira's JSON has neither comments nor findings: keys {sorted(doc) if isinstance(doc, dict) else '?'}"
        )
    found = []
    for c in items:
        body = c.get("body") or c.get("message") or c.get("comment") or ""
        found.append(Finding(c.get("path") or c.get("file", ""), int(c.get("line") or 0), body.strip()))
    return found


def parse_agent(out: str) -> list[Finding]:
    """The findings an agent printed between the markers. No markers is a failed run: an agent that was
    cut short and one that found nothing both print nothing, and only the markers tell them apart."""
    blocks = MARKERS.findall(out)
    if not blocks:
        raise RunFailed("the agent never printed its findings between the markers")
    try:
        items = json.loads(blocks[-1])
    except json.JSONDecodeError as e:
        raise RunFailed(f"the agent's findings are not JSON: {e}") from e
    if not isinstance(items, list):
        raise RunFailed("the agent's findings are not a list")
    return [
        Finding(str(i.get("path", "")), int(i.get("line") or 0), str(i.get("body", "")).strip())
        for i in items
    ]


def nitpick_command(base: str, head: str, repo: Path, extra: list[str] | None = None) -> list[str]:
    return ["nitpick", "review", "-repo", str(repo), "-base", base, "-format", "json", "-fresh"]


def nitpick_fast_command(base: str, head: str, repo: Path, extra: list[str] | None = None) -> list[str]:
    """Bounded first-pass review: diff-only, reasoning off, no critique, capped at ten findings."""
    return ["nitpick", "fast-review", "-repo", str(repo), "-base", base, "-format", "json", "-fresh"]


def nitpick_deep_command(base: str, head: str, repo: Path, extra: list[str] | None = None) -> list[str]:
    """The agent-loop review: full turns, whole-repository reads and Mira's prompts, which is its default.

    `review` is nitpick's fast path and was never meant to compete with Mira. This is the command that does.
    """
    return ["nitpick", "deep-review", "-repo", str(repo), "-base", base, "-format", "json", "-fresh"]


def mira_command(base: str, head: str, repo: Path, extra: list[str] | None = None) -> list[str]:
    return ["mira", "review", "--base", base, "--output", "json", *(extra or [])]


def openhands_command(base: str, head: str, repo: Path, extra: list[str] | None = None) -> list[str]:
    return [
        "openhands",
        "--headless",
        "--override-with-envs",
        "--json",
        "-t",
        AGENT_PROMPT.format(base=base, head=head),
    ]


TOOLS = {
    "nitpick": (nitpick_command, parse_nitpick),
    "nitpick-fast": (nitpick_fast_command, parse_nitpick),
    "nitpick-deep": (nitpick_deep_command, parse_nitpick),
    "mira": (mira_command, parse_mira),
    "openhands": (openhands_command, parse_agent),
}


def run_tool(
    tool: str,
    repo: Path,
    base: str,
    head: str,
    env: dict[str, str],
    timeout: int = 3600,
    extra: list[str] | None = None,
) -> Run:
    """Run one tool on one checkout. Everything it printed is scrubbed before it is returned."""
    import time

    command, parse = TOOLS[tool]
    # The tool runs with this directory as its cwd, so a relative path to it would be resolved twice.
    repo = repo.resolve()
    start = time.monotonic()
    try:
        proc = subprocess.run(
            command(base, head, repo, extra),
            cwd=repo,
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as e:
        raise RunFailed(f"{tool} did not finish in {timeout}s") from e
    except FileNotFoundError as e:
        raise RunFailed(f"{tool} is not installed: {e}") from e
    log = scrub(proc.stdout + "\n--- stderr ---\n" + proc.stderr, env)
    # Mira exits 1 when a finding is a BLOCKER (mira/cli.py), as a CI gate. That is a finished review: it is
    # accepted only because its report still has to parse, so an exit 1 with no report stays a failed run.
    finished_with_findings = tool == "mira" and proc.returncode == 1
    if proc.returncode != 0 and not finished_with_findings:
        raise RunFailed(f"{tool} exited {proc.returncode}: {log[-400:]}", log)
    try:
        findings = parse(proc.stdout)
    except RunFailed as e:
        raise RunFailed(str(e), log) from e
    return Run(findings, time.monotonic() - start, log)
