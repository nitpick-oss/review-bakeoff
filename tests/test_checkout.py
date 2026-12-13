import subprocess

import pytest

from bakeoff.checkout import require_clean


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), "-c", "user.email=t@t", "-c", "user.name=t", *args], check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-q")
    (tmp_path / "a.rb").write_text("x = 1\n")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-q", "-m", "c")
    return tmp_path


def test_a_tree_that_is_the_commit_is_accepted(repo):
    require_clean(repo)


def test_an_untracked_file_is_accepted_because_the_harness_writes_its_own_config(repo):
    (repo / ".nitpick.yaml").write_text("models: {}\n")
    require_clean(repo)


def test_a_tracked_file_that_is_missing_is_refused_with_its_name(repo):
    (repo / "a.rb").unlink()
    with pytest.raises(RuntimeError, match="a.rb"):
        require_clean(repo)


def test_a_tracked_file_that_was_edited_is_refused(repo):
    (repo / "a.rb").write_text("x = 2\n")
    with pytest.raises(RuntimeError, match="1 tracked files differ"):
        require_clean(repo)


def test_prepare_refuses_a_checkout_that_is_not_the_commit_and_never_hands_it_to_a_tool(tmp_path, monkeypatch):
    from bakeoff import checkout
    from bakeoff.corpus import PullRequest

    calls = []

    def fake_run(args, cwd=None):
        calls.append(args[:3])
        if args[:2] == ["gh", "api"]:
            return '{"base": {"sha": "b"}, "head": {"sha": "h"}}'
        if args[:2] == ["git", "status"]:
            return " D config/a.rb\n"
        return ""

    monkeypatch.setattr(checkout, "_run", fake_run)
    pr = PullRequest("u", "o", "r", 1, "t", ())
    with pytest.raises(RuntimeError, match="not the commit"):
        checkout.prepare(pr, tmp_path)


def test_a_git_command_that_times_out_is_a_failed_pull_request_and_does_not_end_the_run(monkeypatch):
    from bakeoff import checkout

    def slow(*a, **kw):
        raise subprocess.TimeoutExpired(a[0], 900)

    monkeypatch.setattr(checkout.subprocess, "run", slow)
    with pytest.raises(RuntimeError, match="did not finish in 900s"):
        checkout._run(["git", "fetch", "origin"])
