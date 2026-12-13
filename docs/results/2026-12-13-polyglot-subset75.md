# Aider Polyglot 75-exercise subset: Opus 5.5 vs Sonnet 5.5 vs qwen4-35b-a3b (2026-12-12/13)

Protocol: "Aider Polyglot exercises, codebench whole-file protocol, two tries" (NOT comparable to the published Aider leaderboard: Aider's own coder and edit formats are not used). 75 exercises, stratified sample of the 225 (seed 20261212, `src/llm_codebench/polyglot_subset75.json`), 3 independent trials per model, `claude -p` on the subscription (no API spend), effort pinned to **medium** for both, no tools, normal priority. Scoring: unchanged upstream test commands in the buildhost Docker sandbox. qwen4-35b-a3b runs locally on gpubox (llama-server, thinking profile, `--provider local --thinking`). Run ids `cmp-subset75-{sonnet,opus,qwen}-polyglot`; raw evidence in gitignored `artifacts/`.

| Model | Effort | Final pass (2 tries) | Bootstrap 95% CI | First-turn pass | Bootstrap 95% CI | Trials (final) | Format failures |
|---|---|---|---|---|---|---|---|
| claude-opus-5-5 | medium | 100.0% | 100.0 to 100.0 | 96.0% | 92.0 to 99.1 | 75, 75, 75 | 0 |
| claude-sonnet-5-5 | medium | 97.3% | 94.7 to 99.6 | 75.1% | 66.2 to 83.6 | 71, 74, 74 | 0 |
| qwen4-35b-a3b (thinking, local) | n/a | 47.1% | 37.8 to 56.4 | 17.8% | 12.0 to 24.4 | 36, 33, 37 | 100 of 410 generations (93 truncated at the length limit, 7 unparseable); 28/35/37 per trial |

Paired Opus minus Sonnet (predeclared primary contrast, final pass): **+2.7 pp, SE 1.2, 95% CI +0.4 to +5.3** (task-clustered bootstrap, 10,000 resamples, same task ids). Five exercises differ, all favouring Opus: go/hexadecimal, go/matrix, java/wordy, javascript/forth, python/dot-dsl (python/dot-dsl 3/3 vs 1/3).

Reading: Opus is clearly ahead on first-try correctness (about 21 pp, intervals do not overlap); the two-try final score is near its ceiling for both (above the plan's 88% flag), so the final-pass gap is small and only just significant. A harder benchmark or a lower effort level would be needed to widen it. A paired interval on first-turn pass is not yet computed.

Usage: weekly Claude pool 70% -> 68% over both runs (the two Claude jobs together); equivalent cost not billed.

Caveats: one Opus scoring batch was delayed by the shared buildhost resource gate and resumed (no model failure counted). The earlier HumanEval+ smoke/baseline results are in `2026-12-12-claude-baseline.md`; HumanEval+ was skipped in this campaign by owner decision.

## Three-way comparison (final pass, task-clustered bootstrap, Bonferroni for 3 pairs)

- Opus minus Sonnet (primary): +2.7 pp, 95% CI +0.4 to +5.3 (Bonferroni +0.4 to +5.8).
- Opus minus qwen: +52.9 pp, 95% CI +43.6 to +62.2 (Bonferroni +41.8 to +64.0).
- Sonnet minus qwen is in `artifacts/cmp-subset75-polyglot-comparison.md` (about +50 pp by the means).
- qwen's gap is mostly failure to deliver a parseable answer: 93 of 410 generations hit the token limit while thinking (cut off), 7 were malformed. Per-exercise tables are in the comparison file.

## Timing (from `timings`/`usage` in each run's attempts.jsonl)

| Model | Calls | Generation time, all calls | Mean / median seconds per call | Seconds per exercise per trial | Output tok/s (median) | Completion tokens |
|---|---|---|---|---|---|---|
| Opus 5.5 (medium) | 234 | 0.93 h | 14.3 / 13.4 | about 14.9 | 78 | 260k |
| Sonnet 5.5 (medium) | 281 | 0.91 h | 11.6 / 11.2 | about 14.4 | 94 | 304k |
| qwen4-35b-a3b (thinking) | 411 | 16.3 h | 143 / 119 | about 260 | 57 (server decode about 58) | 3.30M |

Notes: "generation time" is the sum of per-call model latency (excludes buildhost test scoring). Per exercise = generation time / 75 exercises, covering both tries. The three trials ran concurrently, so wall clock is lower than the sums. Claude wall clock: Opus about 1.5 h, Sonnet about 1.3 h from first to last call, including scoring waits. qwen wall clock: launched 7:23 PM CT 12-12, finished about 2:50 PM CT 12-13 (about 19.5 h elapsed, of which about 6.6 h was idle after a network drop, see below). Claude timings include subscription queueing but no tokens/s for first-token (ttft is null for `claude -p`); no per-call cost is billed.

Operational note: the qwen run stopped at 6:00 AM CT 12-13 on a connection reset from gpubox (1 call recorded as error) and was resumed manually at 12:34 PM CT; no completed call was repeated.

## Why qwen scores below published claims (diagnosis, 2026-12-13; no reruns)

Report: diagnosis by an Opus agent, read-only; evidence from the run logs and read-only gpubox queries.
- No Aider Polyglot number is published for this model (Aider's leaderboard has no Qwen 3.5+ entries). Vendor claims are agentic benchmarks (tools, full precision, up to 262k reasoning tokens). On the benchmark we share, HumanEval+, our 150/164 matches a third-party Q4 result.
- **16k-cap caveat:** our output cap was 16,384 tokens. 93 of 410 generations (22.7%) stopped exactly there, 85 mid-thinking; truncation touched 64 of 225 final failures. Estimated effect of removing the cap: about +10 to +14 pp (+5 to +8 at 24,576); inferred, not measured. The 47.1% is therefore a floor for this protocol and an expected 52-61% with a bigger cap. Completed first-try answers pass only 40 of 183, so most of the gap to Claude is real capability on this task.
- Smaller factors: retry wording after a cut-off 1-3 pp, JSON reply format at most 3.1 pp, 4-bit quantization 0-3 pp (inferred); sampling, chat template, reasoning parsing and context verified correct.
- The owner decided not to rerun qwen on coding; the follow-up is the everyday-task benchmark (docs/plans/local-qwen-everyday-bench.md).
