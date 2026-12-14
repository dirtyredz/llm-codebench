# llm-codebench

Benchmark of local LLM Python programming ability (EvalPlus HumanEval+), with a Claude baseline gated on owner approval. The local model runs on gpubox; this repo only calls its HTTP endpoint.

## Setup
```
uv sync
```
Fast gate: `uv run ruff check . && uv run ruff format --check . && uv run vulture && uv run pytest -m "not sandbox"`

## Commands
```
uv run codebench generate --suite smoke [--limit N] [--run-id ID] [--dry-run]   # smoke = HumanEval/0..9, full = 164
uv run codebench score artifacts/<run-id>      # runs scripts/buildhost/score-remote.ps1 (buildhost sandbox)
uv run codebench report artifacts/<run-id>     # writes artifacts/<run-id>/report.md
```
`generate` sends one request at a time (2 s gap, 2048 max tokens, temperature 0, thinking off, 180 s deadline, no retries) to `http://192.0.2.10:8080/v1`, model `qwen4-35b-a3b`. A transport failure aborts the run and keeps completed attempts; rerun with the same `--run-id` to resume. Generated code is never executed here: `score` runs it in a no-network container on buildhost.
Integration test (needs buildhost): `CODEBENCH_SANDBOX=1 uv run pytest -m sandbox`.

## Reading report.md
One row per run: coverage (tasks with a verdict / expected tasks), passed/total (HumanEval+), base and HumanEval+ pass@1, median TTFT (ms), latency (s), client output tok/s, server decode tok/s. `n/a` means not measured, never zero. Rates use the full task list as denominator: a task with no verdict counts as not passed and the run is labelled **INCOMPLETE**. The smoke suite is a 10-task SUBSET, not a HumanEval score. Evidence links: `attempts.jsonl` (raw responses, timings), `eval/` (untouched evaluator output).

## Claude baseline (paid gate)
`codebench generate --provider claude-cli --model claude-sonnet-5-5|claude-opus-5-5` runs through `claude -p` on the subscription (no API key; `--effort` is required, e.g. `--effort medium`, and `--model` is `claude-sonnet-5-5` or `claude-opus-5-5`; see docs/results/2026-12-12-claude-baseline.md for method differences). Fresh run: `uv run codebench generate --suite full --provider claude-cli --model claude-sonnet-5-5 --effort medium --run-id <new-id>`, then `score` and `report`. Polyglot: `codebench polyglot`; paired comparison of finished runs: `codebench compare artifacts/<run-a> artifacts/<run-b>`; the campaign driver is `scripts/bench/run-comparison.ps1` (launch detached with `scripts/bench/run-detached.ps1`). `--provider claude` is an Anthropic API backend with a `--budget-usd` guard (default 15). It is unit-tested with fake clients only and has never been run live (no validated spend-cap claim); it needs `ANTHROPIC_API_KEY` and the owner's OK for any paid run.

## Everyday office tasks (qwen local vs Haiku)
50 frozen synthetic fixtures (triage, summary, tagging, extraction, Q&A; 10 each; no real mailbox content) in `src/llm_codebench/everyday/fixtures.json`. Conditions: `qwen-off`, `qwen-low` (local, thinking off / low, temperature 0.7, 2048 tokens incl. reasoning, 60 s deadline) and `haiku` (`claude -p` on the subscription, effort low).
```
uv run codebench everyday --suite smoke|full --condition qwen-off|qwen-low|haiku [--samples N] [--run-id ID] [--dry-run]
uv run codebench everyday-grade artifacts/<run-id>       # deterministic graders + Sonnet rubric grader for summaries (claude -p)
uv run codebench everyday-report artifacts/<run-a> [artifacts/<run-b> ...] [--out file.md]
```
Smoke = the first fixture of each family. `--dry-run` sends nothing: it prints prompt sizes, settings and the request count, then runs generate, grade and report end to end with fake clients in a temp dir. Rerun with the same `--run-id` to resume; a changed condition, prompt, fixture file or scoring revision is refused, and a finished run sends zero requests. Grading is resumable too and records the grader's rubric/prompt hash in the manifest. Answer TTFT is the first non-whitespace answer text (reasoning excluded); Claude TTFT is `n/a` (buffered `claude -p`).
