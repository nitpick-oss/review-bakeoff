import json
from pathlib import Path

import pytest

from bakeoff import corpus, export
from bakeoff.findings import Finding

ITEM = {
    "pr_title": "Fix it",
    "url": "https://github.com/calcom/cal.com/pull/8087",
    "comments": [{"comment": "bug", "severity": "High", "category": "bug"}],
}


def test_a_pull_request_url_is_split_into_owner_repo_and_number():
    pr = corpus.parse([ITEM])[0]
    assert (pr.owner, pr.repo, pr.number, pr.slug) == ("calcom", "cal.com", 8087, "calcom__cal.com__8087")


def test_a_url_that_is_not_a_pull_request_is_an_error_and_not_skipped():
    with pytest.raises(ValueError):
        corpus.parse([{**ITEM, "url": "https://github.com/calcom/cal.com/issues/1"}])


def test_a_partial_corpus_is_refused(tmp_path: Path):
    for name in corpus.FILES:
        (tmp_path / name).write_text(json.dumps([ITEM]))
    with pytest.raises(ValueError, match="want 50"):
        corpus.load(tmp_path)


def test_the_corpus_is_pinned_to_one_commit():
    assert len(corpus.PINNED_SHA) == 40


def test_a_failed_run_gets_no_review_entry_so_the_judge_cannot_score_it_clean():
    pr = corpus.parse([ITEM])[0]
    rec = export.entry(pr, {"a": [Finding("x", 1, "b")], "b": None, "c": []})
    tools = {r["tool"]: r["review_comments"] for r in rec["reviews"]}
    assert set(tools) == {"a", "c"}  # b failed and is absent; c ran and found nothing
    assert tools["c"] == [] and tools["a"][0]["body"] == "b"


def test_the_export_is_keyed_by_the_pull_request_url(tmp_path: Path):
    pr = corpus.parse([ITEM])[0]
    out = tmp_path / "r" / "benchmark_data.json"
    export.write(out, [export.entry(pr, {"a": []})])
    assert list(json.loads(out.read_text())) == [pr.url]
