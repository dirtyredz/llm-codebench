# Aider Polyglot 75-exercise subset: Opus 5.5 vs Sonnet 5.5 (2026-12-12), qwen pending

Protocol: "Aider Polyglot exercises, codebench whole-file protocol, two tries" (NOT comparable to the published Aider leaderboard: Aider's own coder and edit formats are not used). 75 exercises, stratified sample of the 225 (seed 20261212, `src/llm_codebench/polyglot_subset75.json`), 3 independent trials per model, `claude -p` on the subscription (no API spend), effort pinned to **medium** for both, no tools, normal priority. Scoring: unchanged upstream test commands in the buildhost Docker sandbox. Run ids `cmp-subset75-{sonnet,opus}-polyglot`; raw evidence in gitignored `artifacts/`.

| Model | Effort | Final pass (2 tries) | Bootstrap 95% CI | First-turn pass | Bootstrap 95% CI | Trials (final) | Format failures |
|---|---|---|---|---|---|---|---|
| claude-opus-5-5 | medium | 100.0% | 100.0 to 100.0 | 96.0% | 92.0 to 99.1 | 75, 75, 75 | 0 |
| claude-sonnet-5-5 | medium | 97.3% | 94.7 to 99.6 | 75.1% | 66.2 to 83.6 | 71, 74, 74 | 0 |

Paired Opus minus Sonnet (predeclared primary contrast, final pass): **+2.7 pp, SE 1.2, 95% CI +0.4 to +5.3** (task-clustered bootstrap, 10,000 resamples, same task ids). Five exercises differ, all favouring Opus: go/hexadecimal, go/matrix, java/wordy, javascript/forth, python/dot-dsl (python/dot-dsl 3/3 vs 1/3).

Reading: Opus is clearly ahead on first-try correctness (about 21 pp, intervals do not overlap); the two-try final score is near its ceiling for both (above the plan's 88% flag), so the final-pass gap is small and only just significant. A harder benchmark or a lower effort level would be needed to widen it. A paired interval on first-turn pass is not yet computed.

Usage: weekly Claude pool 70% -> 68% over both runs (the two Claude jobs together); equivalent cost not billed.

Caveats: one Opus scoring batch was delayed by the shared buildhost resource gate and resumed (no model failure counted). The earlier HumanEval+ smoke/baseline results are in `2026-12-12-claude-baseline.md`; HumanEval+ was skipped in this campaign by owner decision.

qwen4-35b-a3b (thinking, local, gpubox) is still running on the same subset, n=3; this doc gets a qwen row and the three-way comparison when it finishes.
