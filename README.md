# review-bakeoff

A bakeoff of open-source AI pull request reviewers, run on a public corpus so anyone can rerun it.

**Three small runs (9 to 10 pull requests) are in [RESULTS.md](RESULTS.md); none yet clears a 95% two-sided interval against Mira at that sample size.** Numbers are added only by
a run that follows the protocol below, with the raw outputs committed beside them.

## Tools

| Tool | Run as | Licence |
|---|---|---|
| [nitpick](https://github.com/nitpick-oss/nitpick) | `nitpick review -base BASE -format json` | Apache-2.0 |
| [Mira](https://github.com/miracodeai/mira) | `mira review --base BASE --output json` | Apache-2.0 |
| [OpenHands](https://github.com/OpenHands/OpenHands-CLI) | `openhands --headless --json -t PROMPT` | MIT |

nitpick's authors run this repository. Read its numbers for nitpick with that in mind, and check the
harness: every tool is run the way its own documentation says to run it, and the raw outputs are published.

## Corpus and judge

The 50 pull requests and their human-written golden comments are the offline set of the
[Martian Code Review Bench](https://github.com/withmartian/code-review-benchmark) (MIT), pinned to commit
`e616e849755441da38f18bf3adba2c9583b03803`, the commit Mira's published results cite. Nothing from it is
copied here; `bakeoff.corpus.fetch` downloads it.

Every tool is scored by **Martian's own judge** (steps 2.5 to 4 of its pipeline) over the same
`benchmark_data.json`, so there is no scoring code of ours between a tool and its number. This harness only
runs the tools and writes their comments in the shape the judge reads (`bakeoff.export`).

## Protocol

1. One model for every tool, set by the operator and recorded with the results. A bakeoff that gives
   one tool a stronger model measures the model.
2. Each tool runs as its documentation says, on a checkout of the pull request's head with its base commit
   fetched. The base and head come from the host, not from a branch name.
3. OpenHands is an agent and not a reviewer, so it is given one fixed instruction
   (`bakeoff.drivers.AGENT_PROMPT`). That prompt is part of the measurement, and a result with a different
   one is a different measurement.
4. **A tool that did not finish is a failed run, not an empty review.** An incomplete nitpick report, a Mira
   run with no comment list, or an agent that never printed its findings is recorded in `failed.json` and
   given no review entry, so the judge cannot score it as a clean one. Failed runs are reported next to the
   score. A score over fewer than 50 pull requests says how many.
5. A run needs a spend cap (`--max-usd`) and refuses to start without one.
6. Everything a tool writes passes through `bakeoff.scrub`, and a run exits non-zero if a key-shaped string
   is still in `results/`. `scripts/check-secrets.sh` is the same gate for a commit and for CI.
   OpenHands writes its environment, including its API key, into its event stream; that is why.
7. **A replayed answer is not a measurement.** nitpick answers from a server's record when it is signed in
   to one. The driver passes `-fresh` and refuses any report whose notary says it replayed answers.
8. **One endpoint for every tool** (`--base-url`, `--model`, `--key-env`, `bakeoff/endpoint.py`). Each tool
   gets a minimal environment, Mira a `.mira.yaml` written outside the checkout, nitpick an untracked
   `.nitpick.yaml`, and Mira runs with `--no-walkthrough` (the summary is not findings).
9. **OpenHands goes through `bakeoff/shim.py`.** It pins a `prompt_cache_key` to every conversation and has no
   setting to omit it, and a gateway that enforces a spend cap refuses a field it cannot price. The relay
   removes `prompt_cache_key` and `prompt_cache_retention` and nothing else.

## Limits

- **The corpus is public and old.** Tools and models may have seen these pull requests in training. Martian
  publishes an online benchmark that avoids this; this repository does not yet use it.
- **One judge model.** Different judges score differently. The judge model is recorded with every result.
- **50 pull requests is small.** Report the interval, not only the point. A difference of a few F1 points
  between two tools on 50 pull requests is inside the noise.
- **Golden comments are one human's list.** A real defect that a tool finds and the list does not contain
  counts against the tool.

## Smoke run (not a result)

One pull request (calcom/cal.com#8087), one model (`deepseek-flash-latest` through a nitpick gateway),
2 golden comments. nitpick finished in 249s with 3 findings and Mira in 90s with 4 comments; both flag
the golden `forEach`-with-async-callback defect and neither the speculative try-catch one. That is one
pull request read by hand, not scored by the judge, and it says nothing about quality. OpenHands ran 25
minutes and was stopped by the run's own time limit with no output; it has no result. The harness found
and fixed four bugs of its own on this run, each with a test that fails without the fix.

## Run it

```
uv sync
uv run python -c "from pathlib import Path; from bakeoff import corpus; corpus.fetch(Path('work/golden'))"
export BENCH_KEY=...                   # the key for the endpoint; each tool's own setup: see its README
uv run python -m bakeoff.run --tool nitpick --tool mira --limit 2 --max-usd 2 \
  --base-url https://example/v1 --model MODEL --key-env BENCH_KEY
```

Then score `results/benchmark_data.json` with Martian's `offline/` pipeline.

## Tests

`uv run pytest` runs offline with no model. `uv run ruff check .` lints.
The tests are held to the rule that a guard fails when what it guards is broken: each is checked by
breaking the code and watching it go red.
