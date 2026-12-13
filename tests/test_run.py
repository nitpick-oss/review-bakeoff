import json
from pathlib import Path

import pytest

from bakeoff import corpus, run

ITEM = {"pr_title": "t", "url": "https://github.com/o/r/pull/1", "comments": []}


def prs(n: int) -> list[corpus.PullRequest]:
    return [corpus.parse([{**ITEM, "url": f"https://github.com/o/r/pull/{i}"}])[0] for i in range(1, n + 1)]


def test_the_plan_is_every_pull_request_by_every_tool_in_a_fixed_order():
    got = run.plan(prs(2), ["a", "b"], None)
    assert [(p.number, t) for p, t in got] == [(1, "a"), (1, "b"), (2, "a"), (2, "b")]


def test_limit_takes_the_first_pull_requests():
    assert len(run.plan(prs(5), ["a"], 2)) == 2


def test_a_run_with_no_spend_cap_does_not_start():
    with pytest.raises(SystemExit):
        run.main(["--tool", "mira"])


def test_a_run_that_could_cost_more_than_its_cap_does_not_start(tmp_path: Path, capsys):
    gold = tmp_path / "golden"
    gold.mkdir()
    items = [{**ITEM, "url": f"https://github.com/o/r/pull/{i}"} for i in range(1, 11)]
    for name in corpus.FILES:
        (gold / name).write_text(json.dumps(items))
    code = run.main(["--tool", "mira", "--max-usd", "1", "--golden", str(gold), "--out", str(tmp_path / "o")])
    assert code == 2
    assert "refusing to start" in capsys.readouterr().err
    assert not (tmp_path / "o" / "benchmark_data.json").exists()


KEY = "sk-or-v1-" + "a1b2c3d4e5" * 4


def _golden(tmp_path: Path) -> Path:
    gold = tmp_path / "golden"
    gold.mkdir()
    for name in corpus.FILES:
        (gold / name).write_text(json.dumps([{**ITEM, "url": f"https://github.com/o/r/pull/{i}"} for i in range(1, 11)]))
    return gold


def _fake(monkeypatch, body: str):
    from bakeoff.drivers import Run
    from bakeoff.findings import Finding

    monkeypatch.setattr(run.checkout, "prepare", lambda pr, root: (root, "base", "head"))
    monkeypatch.setattr(run, "run_tool", lambda *a, **k: Run([Finding("a.py", 1, body)], 1.0, "log"))


def _go(tmp_path: Path) -> tuple[int, Path]:
    out = tmp_path / "o"
    code = run.main(["--tool", "mira", "--limit", "1", "--max-usd", "5", "--golden", str(_golden(tmp_path)), "--out", str(out)])
    return code, out


def test_a_key_an_agent_echoes_into_a_finding_is_redacted_before_it_is_written(tmp_path: Path, monkeypatch):
    _fake(monkeypatch, f"the key is {KEY}")
    code, out = _go(tmp_path)
    assert code == 0
    assert KEY not in (out / "benchmark_data.json").read_text()


def test_results_that_still_hold_a_key_make_the_run_fail_so_they_are_not_committed(tmp_path: Path, monkeypatch):
    # With scrubbing broken, the gate after the run is what is left between a key and a commit.
    _fake(monkeypatch, f"the key is {KEY}")
    monkeypatch.setattr(run, "scrub", lambda text, env=None: text)
    code, _ = _go(tmp_path)
    assert code == 3


def test_a_per_repo_sample_takes_the_first_of_each_repository_and_not_the_first_of_the_corpus():
    corpus_ = [
        run.corpus.PullRequest(f"u{i}", "o", repo, i, "t", ()) for i, repo in enumerate(["a", "a", "a", "b", "b", "c"])
    ]
    got = [(pr.repo, pr.number) for pr, _ in run.plan(corpus_, ["t"], None, per_repo=1)]
    assert got == [("a", 0), ("b", 3), ("c", 5)]


def test_a_repo_filter_keeps_only_that_repository_before_the_per_repo_sample_is_taken():
    corpus_ = [run.corpus.PullRequest(f"u{i}", "o", repo, i, "t", ()) for i, repo in enumerate(["a", "b", "b", "b"])]
    got = [pr.number for pr, _ in run.plan(corpus_, ["t"], None, per_repo=2, repo="b")]
    assert got == [1, 2]
