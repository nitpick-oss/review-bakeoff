import json

import pytest

from bakeoff.drivers import MARKERS, parse_agent, parse_mira, parse_nitpick
from bakeoff.findings import Finding, RunFailed


def nitpick_report(**over):
    base = {"result": "ok", "complete": True, "failed_stages": [], "incomplete_reasons": [], "findings": []}
    base.update(over)
    return json.dumps(base)


def test_nitpick_findings_are_read_with_their_title_and_rationale():
    out = nitpick_report(findings=[{"path": "a.go", "line": 7, "title": "Leak", "rationale": "closed twice"}])
    assert parse_nitpick(out) == [Finding("a.go", 7, "Leak\nclosed twice")]


def test_an_incomplete_nitpick_report_is_a_failed_run_and_not_an_empty_review():
    with pytest.raises(RunFailed):
        parse_nitpick(nitpick_report(complete=False, failed_stages=["judge"]))


def test_a_complete_nitpick_report_with_no_findings_is_an_empty_review():
    assert parse_nitpick(nitpick_report()) == []


def test_nitpick_output_that_is_not_json_is_a_failed_run():
    with pytest.raises(RunFailed):
        parse_nitpick("panic: something")


def test_mira_comments_are_read_whichever_names_it_uses():
    out = json.dumps({"comments": [{"path": "a.py", "line": 3, "body": "bad"}, {"file": "b.py", "message": "worse"}]})
    assert parse_mira(out) == [Finding("a.py", 3, "bad"), Finding("b.py", 0, "worse")]


def test_mira_json_with_no_comment_list_is_a_failed_run():
    with pytest.raises(RunFailed):
        parse_mira(json.dumps({"summary": "done"}))


def test_an_agent_that_printed_its_findings_between_the_markers_is_read():
    out = 'noise\nFINDINGS_BEGIN\n[{"path":"a","line":2,"body":" x "}]\nFINDINGS_END\ntail'
    assert parse_agent(out) == [Finding("a", 2, "x")]


def test_the_last_findings_block_wins_when_an_agent_prints_two():
    out = "FINDINGS_BEGIN [] FINDINGS_END and then FINDINGS_BEGIN [{\"path\":\"a\",\"line\":1,\"body\":\"y\"}] FINDINGS_END"
    assert len(parse_agent(out)) == 1


def test_an_agent_with_no_markers_is_a_failed_run_and_not_a_clean_review():
    with pytest.raises(RunFailed):
        parse_agent("I reviewed the change and it looks fine")


def test_an_agent_that_printed_an_empty_list_found_nothing():
    assert parse_agent("FINDINGS_BEGIN\n[]\nFINDINGS_END") == []


def test_an_agent_whose_findings_are_not_a_list_is_a_failed_run():
    with pytest.raises(RunFailed):
        parse_agent('FINDINGS_BEGIN {"path": "a"} FINDINGS_END')


def test_the_marker_pattern_does_not_run_across_two_blocks():
    assert len(MARKERS.findall("FINDINGS_BEGIN a FINDINGS_END x FINDINGS_BEGIN b FINDINGS_END")) == 2
