# First run: nitpick's fast review and Mira on 10 pull requests

**This is the wrong comparison for nitpick.** It ran `nitpick review`, the fast path, which was never meant to
compete with Mira. The command built to compete is `nitpick deep-review`, and it is not in this run. The run with it is the
second section below. Everything in the first section says nothing about `deep-review`.

**This run does not separate the two tools.** Read the interval, not the point estimates.

## What was run

- Corpus: Martian's offline set at e616e84 (2 pull requests from each of cal.com, discourse, grafana, keycloak, sentry).
- Tools: nitpick 3.8.0 (`nitpick review -fresh`) and Mira (from git, `--no-walkthrough`). OpenHands is not in this run:
  it ran past 25 minutes on one pull request without finishing and was stopped.
- One model for both tools: `deepseek-flash-latest` through one gateway. The judge is the same model.
- Judge: Martian's steps 2, 2.5 and 3, run three times over the same candidates.
- Who made this: the nitpick authors. The judge, the model and the harness are all things the author chose.

## Which pull requests count

| | nitpick | Mira |
|---|---|---|
| Finished | 7 of 10 | 10 of 10 |
| Failed | 3 (see below) | 0 |

The comparison uses the 7 pull requests both tools finished. A tool that did not finish is a failed run and is
left out; it is not scored as an empty review. The three nitpick failures:

- discourse-graphite 1 and 2: the working tree on this machine was missing a tracked file, so nitpick read a bogus
  52-line deletion and git then failed reading it. The harness now refuses such a tree (`require_clean`). The cause of
  the missing file was not found.
- keycloak 32918: the provider connection failed mid-response (`INTERNAL_ERROR` after 6,923 chunks).

## Numbers (7 pull requests, 27 golden comments)

| | F1 | precision | recall |
|---|---|---|---|
| Mira | 46.7 | 71.8 | 34.6 |
| nitpick | 37.3 | 59.5 | 27.2 |

Mean of three judge passes. Per pass, F1 for Mira / nitpick was 50.0 / 35.9, 45.0 / 40.0 and 45.0 / 35.9, so the judge
alone moves a tool by about 5 points.

Resampling the 7 pull requests 10,000 times (seed 1), 95% intervals:

- Mira F1: 21.6 to 64.0
- nitpick F1: 11.4 to 60.2
- gap (Mira minus nitpick): **-13.4 to +31.8**. Mira was ahead in 77% of resamples.

By pull request, nitpick scored higher on 3, Mira on 3, and one tied. Two pull requests scored 0 for both tools.

## What this does not show

- It does not show that either tool is better. The gap interval includes zero.
- It has not been replicated: one run per tool, and one judge model.
- The corpus is public and old; neither tool's training data was checked for it.
- The judge saw 13 candidate findings from Mira and 12 from nitpick on the 7 shared pull requests. Counts that
  small say little about precision, and neither tool's output is a severity score.
- Time: across every pull request each tool finished, Mira's median was 82 s (10 pull requests) and nitpick's was
  450 s (7), while other sessions were using the same gateway. That is not a clean speed comparison.

## Raw outputs

`results-first-run/`: each tool's comments (`*/benchmark_data.json`), what failed and why (`*/failed.json`),
Martian's candidates, dedup groups and the three judge passes. Logs are not committed: OpenHands logs echo its key, and
the others were not checked line by line.

# Second run: nitpick deep-review and Mira on the same pull requests

`nitpick deep-review` (full agent turns, whole-repository reads, Mira's prompts as its default) and Mira, run in one
invocation on the same 10 pull requests, one model, one gateway, judged by Martian's pipeline three times with the same
model. Same limits as the first run: the author chose the model, the judge and the harness, and it has not been
replicated.

**It does not separate them, and it does not show deep-review beating Mira.**

| 9 shared pull requests, 33 golden comments | F1 | precision | recall | candidates |
|---|---|---|---|---|
| Mira | 42.1 | 50.0 | 36.4 | 24 |
| nitpick deep-review | 38.7 | 35.0 | 43.4 | 41 |

- Gap (Mira minus deep-review), resampling pull requests 10,000 times (seed 1): **-11.4 to +17.5**, Mira ahead in 66%.
  Intervals: Mira 28.1 to 53.6, deep-review 25.6 to 55.0.
- Judge passes: deep-review 35.1, 40.5, 40.5. Mira scored 42.1 in all three, so the judge moved one tool and not the other.
- Shape: deep-review found more of the golden comments (recall +7 points) and posted more candidates (41 against 24, about
  4.6 against 2.7 a pull request), so its precision is 15 points lower. That is the same shape as in November, at lower levels.
- Finished: both tools finished 9 of 10. Mira printed no JSON on keycloak 32918, so that pull request is left out for both.
- Time: deep-review's median was 280 s a pull request and Mira's 96 s, while other sessions shared the gateway.

## Against the November numbers (`nitpick/docs/findings.md`)

November: deep-review with Mira's prompts F1 0.555, Mira 0.512, over 25 pull requests, a Sonnet judge, a different
model snapshot, interval -0.034 to +0.147. That was level, not ahead. Here both tools score lower (Mira 0.421 against
0.512, deep-review 0.387 against 0.555), and the order has flipped inside the noise. The nitpick docs measure
0.06 F1 between two runs of one pipeline. This run cannot say whether anything regressed. What differs from November
is the judge model, the model snapshot (`deepseek-flash-latest` through a gateway, streamed), 9 pull requests instead of
25, and one run instead of three. Re-judging November's outputs with this judge, or this run's with Sonnet, would separate
those; neither was done.

## Harness notes

- discourse-graphite: a tracked file, `config/initializers/logster.rb`, is deleted from any checkout under this machine's
  `~/Code` path within seconds, and is stable under `/tmp`. The cause was not found. That run used `--work /tmp/...`.
- A `git fetch` on keycloak timed out after 900 s and killed the runner; it is now a failed pull request. Keycloak was rerun.

Raw outputs: `results-deep-run/`.

## Re-judge with OpenAI judges (same 9 pull requests, same outputs)

The author chose these judges. Only the judge changed: extraction, dedup and three judge passes were rerun through
OpenRouter with `openai/gpt-6.1-terra` and `openai/gpt-6.2-sol`. Gap = Mira minus deep-review, 10,000 resamples of pull
requests, seed 1.

| Judge | Mira F1 (P / R) | deep-review F1 (P / R) | Gap 95% interval | Mira ahead |
|---|---|---|---|---|
| deepseek-flash-latest | 42.1 (50.0 / 36.4) | 38.7 (35.0 / 43.4) | -11.4 to +17.5 | 66% |
| gpt-6.1-terra | 41.5 (55.0 / 33.3) | 35.1 (31.7 / 39.4) | -7.3 to +20.5 | 81% |
| gpt-6.2-sol | 42.1 (50.0 / 36.4) | 36.8 (32.6 / 42.4) | -7.5 to +18.5 | 79% |

- All three judges keep the shape: deep-review has higher recall and lower precision, and Mira's F1 is 41.5 to 42.1.
- Every interval contains zero, so no judge separates the tools. The point estimates favour Mira by 3.4 to 6.4 points.
- The three passes of each OpenAI judge were identical, so pass spread says nothing about judge noise here.
- This does not restore the November result (deep-review ahead). It also does not show a regression: 9 pull requests,
  one run, one model snapshot.

Raw outputs: `results-deep-run/rejudge/`.

# Third run: nitpick v3.13.1 (`fast-review`, `review`, `deep-review`) against Mira

All three nitpick modes (`nitpick fast-review`, `nitpick review`, `nitpick deep-review`) from `v3.13.1` were run across
all 10 pull requests with `deepseek/deepseek-flash-latest` through the same gateway, then scored alongside the Mira
baseline from the second run on the 9 shared pull requests (33 golden comments). Extraction, dedup and three judge
passes were run through OpenRouter with `openai/gpt-6.1-terra` and `openai/gpt-6.2-sol` (0 judge errors).

**Point estimates put `nitpick-deep` ahead of Mira by 9.3 to 12.2 F1 points, but both 95% two-sided bootstrap intervals
still cross zero slightly on 9 pull requests.**

## Numbers (9 shared pull requests, 33 golden comments)

Mean across 3 judge passes. Gap = tool minus Mira, resampling pull requests 10,000 times (seed 1).

### `openai/gpt-6.1-terra`

| Tool | F1 (95% CI) | precision | recall | TP / candidates | Gap vs Mira (95% CI) | Tool ahead |
|---|---|---|---|---|---|---|
| `nitpick-deep` | 52.2 (40.0 to 65.9) | 50.0 | 54.5 | 18.0 / 36.0 | +12.2 (-1.6 to +26.7) | 95.5% |
| `mira` | 40.0 (26.7 to 50.8) | 50.0 | 33.3 | 11.0 / 22.0 | — | — |
| `nitpick` | 32.3 (16.2 to 49.4) | 33.3 | 31.3 | 10.3 / 31.0 | -7.7 (-20.3 to +6.8) | 14.8% |
| `nitpick-fast` | 23.8 (12.9 to 37.3) | 29.0 | 20.2 | 6.7 / 23.0 | -16.2 (-27.8 to -2.2) | 1.2% |

### `openai/gpt-6.2-sol`

| Tool | F1 (95% CI) | precision | recall | TP / candidates | Gap vs Mira (95% CI) | Tool ahead |
|---|---|---|---|---|---|---|
| `nitpick-deep` | 52.2 (39.5 to 66.7) | 50.0 | 54.5 | 18.0 / 36.0 | +9.3 (-8.1 to +25.4) | 85.3% |
| `mira` | 42.9 (28.1 to 57.7) | 52.2 | 36.4 | 12.0 / 23.0 | — | — |
| `nitpick` | 29.5 (14.4 to 45.9) | 29.7 | 29.3 | 9.7 / 32.7 | -13.4 (-27.0 to +0.7) | 3.1% |
| `nitpick-fast` | 25.0 (11.8 to 39.0) | 30.4 | 21.2 | 7.0 / 23.0 | -17.9 (-30.0 to -5.8) | 0.3% |

## Notes

- **Completion:** all three nitpick modes finished 10 of 10 pull requests (30/30, 0 failures), including `keycloak#32918`
  where Mira produced no JSON (left out of the 9-PR comparison).
- **Shape change for `nitpick-deep`:** compared to the second run (`v3.8`), `nitpick-deep` rose from 35.1 / 36.8 F1 to
  52.2 / 52.2 F1 (+17.1 on Terra, +15.4 on Sol). Precision rose from 31.7–32.6% to 50.0% (matching Mira) while recall
  rose from 39.4–42.4% to 54.5% (18 of 33 golden comments, up from 13–14), with fewer candidates (36 against 41–43).
- **Per pull request:** on both judges, `nitpick-deep` scored higher than Mira on 5 pull requests, tied on 2, and scored
  lower on 2 (hitting 5/5 golden comments on `sentry#93824` and 2 each on `cal.com#10600` and `sentry#67876` where Mira
  scored 0).
- **Judge stability:** `nitpick-deep` and `mira` were identical across all three passes on both judges (52.2 and 40.0 /
  42.9). Mira's point estimates shifted slightly from the second run's re-judge (41.5 / 42.1 to 40.0 / 42.9) because
  `step2` extraction and `step2.5` dedup were rerun fresh on the same Mira comments.
- **Latency (median):** `nitpick-fast` 4.4 s (10 PRs; 4.3 s on 9 shared), `mira` 83.8 s (9 shared), `nitpick-deep`
  116.7 s (10 PRs; 114.0 s on 9 shared, down from 280 s in the second run), `nitpick` 122.8 s (10 PRs; 130.6 s on 9
  shared).
- **Limits:** Mira was not rerun in this invocation (the second run's outputs were reused alongside the fresh `v3.13.1`
  runs), the corpus is still 9 shared pull requests and one run per mode, and both `nitpick-deep` gap intervals still
  include zero.

Raw outputs: `results-v3131/` and `results-v3131/rejudge/`.
