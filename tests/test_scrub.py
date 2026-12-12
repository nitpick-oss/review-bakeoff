from pathlib import Path

from bakeoff.scrub import REDACTED, leaks, scrub

OR = "sk-or-v1-" + "a1b2c3d4e5" * 4


def test_a_key_shaped_string_is_replaced():
    assert OR not in scrub(f"LLM_API_KEY={OR} ok", {})
    assert REDACTED in scrub(f"x {OR} y", {})


def test_an_environment_secret_is_replaced_whatever_it_looks_like():
    env = {"OPENROUTER_API_KEY": "plainvalue-123456", "HOME": "/home/x"}
    out = scrub("token plainvalue-123456 in /home/x", env)
    assert "plainvalue-123456" not in out
    assert "/home/x" in out  # a non-secret variable is not touched


def test_the_longer_secret_is_removed_before_one_inside_it():
    env = {"A_TOKEN": "abcdefgh", "B_TOKEN": "abcdefghijklmnop"}
    assert scrub("abcdefghijklmnop", env) == REDACTED


def test_a_short_value_is_not_treated_as_a_secret():
    assert scrub("true yes 1", {"DEBUG_TOKEN": "yes"}) == "true yes 1"


def test_a_file_with_a_key_is_reported_and_a_clean_one_is_not(tmp_path: Path):
    bad, good = tmp_path / "bad.log", tmp_path / "good.log"
    bad.write_text(f"event {OR}")
    good.write_text("nothing here")
    found = leaks([bad, good], env={})
    assert len(found) == 1 and "bad.log" in found[0]


def test_a_file_holding_an_environment_secret_is_reported(tmp_path: Path):
    f = tmp_path / "e.log"
    f.write_text("the value was plainvalue-123456")
    assert leaks([f], env={"X_SECRET": "plainvalue-123456"})


def test_a_missing_path_is_skipped_and_not_an_error(tmp_path: Path):
    assert leaks([tmp_path / "gone"], env={}) == []
