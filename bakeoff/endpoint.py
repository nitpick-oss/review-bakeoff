"""One OpenAI-compatible endpoint and one model, handed to every tool.

A bakeoff compares tools, so they must not differ in the model behind them. Each tool takes an
endpoint in its own way; this module is the one place that knows how, and it returns the environment
and extra arguments for a run. The key is passed only through a variable named for it, so `scrub`
finds and removes it from everything a tool printed.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

KEY_VARIABLE = "BAKEOFF_API_KEY"


@dataclass(frozen=True)
class Endpoint:
    base_url: str
    model: str

    def environment(self, tool: str, base: dict[str, str], key: str) -> dict[str, str]:
        """The minimal environment for one tool: what it needs to run, and the key under one name."""
        env = {k: base[k] for k in ("PATH", "HOME", "LANG", "TERM") if k in base}
        env[KEY_VARIABLE] = key
        if tool == "openhands":
            # OpenHands pins a prompt_cache_key to every conversation and has no setting to omit it, so a
            # gateway that refuses fields a spend cap cannot see (nitpick's does) answers it with a 400.
            env.update(LLM_API_KEY=key, LLM_BASE_URL=self.base_url, LLM_MODEL=f"openai/{self.model}")
        if tool.startswith("nitpick") and "NITPICK_USER_CONFIG" in base:
            env["NITPICK_USER_CONFIG"] = base["NITPICK_USER_CONFIG"]
        return env

    def prepare(self, tool: str, scratch: Path, repo: Path) -> list[str]:
        """Write the tool's configuration where it will be read and return any arguments that point at it.

        The configuration goes to `scratch` or into the checkout as an untracked file, never into a
        commit, so it cannot appear in the diff that is reviewed.
        """
        if tool == "mira":
            path = scratch.resolve() / f"{repo.name}.mira.yaml"
            path.write_text(
                "llm:\n"
                "  provider: openai\n"
                f"  model: {json.dumps(self.model)}\n"
                f"  base_url: {json.dumps(self.base_url)}\n"
                f"  api_key_env: {KEY_VARIABLE}\n"
            )
            return ["--config", str(path), "--no-walkthrough"]
        if tool in ("nitpick", "nitpick-fast", "nitpick-deep"):
            roles = "".join(
                f"  {role}:\n    provider: nitpick\n    model: {json.dumps(self.model)}\n"
                for role in ("default", "review", "triage", "fix")
            )
            (repo / ".nitpick.yaml").write_text(f"models:\n{roles}")
        return []
