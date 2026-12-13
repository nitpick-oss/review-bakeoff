import subprocess

from bakeoff import drivers


def test_a_relative_checkout_is_given_to_the_tool_as_an_absolute_path(tmp_path, monkeypatch):
    seen = {}

    def fake_run(command, **kwargs):
        seen["command"], seen["cwd"] = command, kwargs["cwd"]
        return subprocess.CompletedProcess(command, 0, stdout='{"complete": true, "findings": []}', stderr="")

    monkeypatch.setattr(drivers.subprocess, "run", fake_run)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "work").mkdir()
    drivers.run_tool("nitpick", __import__("pathlib").Path("work"), "a", "b", {})
    given = seen["command"][seen["command"].index("-repo") + 1]
    assert given == str(tmp_path / "work")


def test_a_failed_run_keeps_the_whole_scrubbed_log_and_not_only_its_tail(tmp_path, monkeypatch):
    long = "x" * 5000 + "\nroot cause\n"

    def fake_run(command, **kwargs):
        return subprocess.CompletedProcess(command, 2, stdout=long, stderr="")

    monkeypatch.setattr(drivers.subprocess, "run", fake_run)
    try:
        drivers.run_tool("nitpick", tmp_path, "a", "b", {})
    except drivers.RunFailed as e:
        assert "root cause" in e.log and len(e.log) > 5000
    else:
        raise AssertionError("a tool that exited 2 must be a failed run")


def test_a_replayed_nitpick_report_is_a_failed_run_and_not_a_measurement():
    report = '{"complete": true, "findings": [], "notary": {"Mode": "replayed", "Replayed": 3, "Live": 0}}'
    try:
        drivers.parse_nitpick(report)
    except drivers.RunFailed as e:
        assert "replayed" in str(e)
    else:
        raise AssertionError("a stored answer must not be scored")


def test_a_live_nitpick_report_is_read_normally():
    report = '{"complete": true, "findings": [], "notary": {"Mode": "live", "Replayed": 0, "Live": 3}}'
    assert drivers.parse_nitpick(report) == []


def test_nitpick_is_always_asked_to_review_again_and_not_to_replay():
    from pathlib import Path

    assert "-fresh" in drivers.nitpick_command("a", "b", Path("."))


def test_a_run_whose_output_cannot_be_read_keeps_what_the_tool_printed(tmp_path, monkeypatch):
    def fake_run(command, **kwargs):
        return subprocess.CompletedProcess(command, 0, stdout="the agent rambled with no markers", stderr="")

    monkeypatch.setattr(drivers.subprocess, "run", fake_run)
    try:
        drivers.run_tool("openhands", tmp_path, "a", "b", {})
    except drivers.RunFailed as e:
        assert "rambled" in e.log
    else:
        raise AssertionError("output with no findings block is a failed run")


def _fake(monkeypatch, code, out):
    monkeypatch.setattr(
        drivers.subprocess,
        "run",
        lambda command, **kw: subprocess.CompletedProcess(command, code, stdout=out, stderr=""),
    )


def test_mira_exiting_1_with_a_report_is_a_finished_review_because_that_is_its_blocker_gate(tmp_path, monkeypatch):
    _fake(monkeypatch, 1, '{"comments": [{"path": "a.rb", "line": 3, "body": "crash"}]}')
    run = drivers.run_tool("mira", tmp_path, "a", "b", {})
    assert [f.path for f in run.findings] == ["a.rb"]


def test_mira_exiting_1_with_no_report_is_still_a_failed_run_and_not_an_empty_review(tmp_path, monkeypatch):
    _fake(monkeypatch, 1, "Traceback: boom")
    try:
        drivers.run_tool("mira", tmp_path, "a", "b", {})
    except drivers.RunFailed:
        return
    raise AssertionError("an exit 1 with nothing to read must not be scored as clean")


def test_only_mira_is_forgiven_an_exit_1(tmp_path, monkeypatch):
    _fake(monkeypatch, 1, '{"complete": true, "findings": []}')
    try:
        drivers.run_tool("nitpick", tmp_path, "a", "b", {})
    except drivers.RunFailed:
        return
    raise AssertionError("nitpick exiting 1 is a failure")


def test_mira_exiting_with_any_other_code_is_a_failed_run_even_if_it_printed_a_report(tmp_path, monkeypatch):
    _fake(monkeypatch, 2, '{"comments": []}')
    try:
        drivers.run_tool("mira", tmp_path, "a", "b", {})
    except drivers.RunFailed:
        return
    raise AssertionError("only the blocker gate's exit 1 is a finished review")


def test_the_deep_nitpick_tool_runs_deep_review_fresh_and_review_stays_the_fast_path():
    from pathlib import Path

    deep = drivers.TOOLS["nitpick-deep"][0]("a", "b", Path("."))
    assert deep[:2] == ["nitpick", "deep-review"] and "-fresh" in deep
    assert drivers.TOOLS["nitpick"][0]("a", "b", Path("."))[:2] == ["nitpick", "review"]


def test_the_deep_nitpick_report_is_read_and_a_replay_of_it_is_refused_like_the_fast_one():
    assert drivers.TOOLS["nitpick-deep"][1] is drivers.parse_nitpick
