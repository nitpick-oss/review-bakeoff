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
