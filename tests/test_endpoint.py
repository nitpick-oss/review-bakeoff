import pytest

from bakeoff.endpoint import KEY_VARIABLE, Endpoint
from bakeoff.scrub import scrub

EP = Endpoint("https://gw.example/v1", "flash")
KEY = "k-1234567890abcdef"
BASE = {"PATH": "/bin", "HOME": "/h", "OPENROUTER_API_KEY": "other-secret-value", "GITHUB_TOKEN": "ghp_other"}


def test_a_tool_is_given_only_what_it_needs_and_the_key_under_one_name():
    env = EP.environment("mira", BASE, KEY)
    assert env == {"PATH": "/bin", "HOME": "/h", KEY_VARIABLE: KEY}


def test_openhands_is_pointed_at_the_endpoint_with_the_openai_prefix_on_the_model():
    env = EP.environment("openhands", BASE, KEY)
    assert (env["LLM_BASE_URL"], env["LLM_MODEL"], env["LLM_API_KEY"]) == (
        "https://gw.example/v1",
        "openai/flash",
        KEY,
    )


def test_the_key_in_a_tool_environment_is_scrubbed_from_what_the_tool_printed():
    env = EP.environment("openhands", BASE, KEY)
    assert KEY not in scrub(f"LLM_API_KEY={KEY}", env)


def test_mira_is_configured_outside_the_checkout_and_told_where(tmp_path):
    repo = tmp_path / "work" / "r"
    repo.mkdir(parents=True)
    scratch = tmp_path / "s"
    scratch.mkdir()
    args = EP.prepare("mira", scratch, repo)
    path = scratch / "r.mira.yaml"
    assert args[:2] == ["--config", str(path)] and "--no-walkthrough" in args
    text = path.read_text()
    assert 'base_url: "https://gw.example/v1"' in text and f"api_key_env: {KEY_VARIABLE}" in text
    assert KEY not in text
    assert not any(repo.iterdir())


def test_nitpick_is_configured_by_an_untracked_file_for_every_role_it_calls(tmp_path):
    repo = tmp_path / "r"
    repo.mkdir()
    assert EP.prepare("nitpick", tmp_path, repo) == []
    text = (repo / ".nitpick.yaml").read_text()
    for role in ("default", "review", "triage", "fix"):
        assert f'  {role}:\n    provider: nitpick\n    model: "flash"' in text


@pytest.mark.parametrize("tool", ["openhands"])
def test_a_tool_that_needs_no_file_gets_none(tmp_path, tool):
    repo = tmp_path / "r"
    repo.mkdir()
    assert EP.prepare(tool, tmp_path, repo) == [] and not any(repo.iterdir())


def test_the_path_handed_to_a_tool_is_absolute_because_the_tool_runs_in_another_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "s").mkdir()
    repo = tmp_path / "r"
    repo.mkdir()
    args = EP.prepare("mira", __import__("pathlib").Path("s"), repo)
    given = args[args.index("--config") + 1]
    assert given == str(tmp_path / "s" / "r.mira.yaml")



def test_the_deep_nitpick_tool_gets_the_same_untracked_config_as_the_fast_one(tmp_path):
    repo = tmp_path / "r"
    repo.mkdir()
    assert EP.prepare("nitpick-deep", tmp_path, repo) == []
    assert 'model: "flash"' in (repo / ".nitpick.yaml").read_text()
