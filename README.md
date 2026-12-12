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
The Claude row reads "pending owner approval". There is no Claude client in this repo. A paid run needs the owner's separate approval of a cost estimate; see `docs/plans/benchmark-v1.md` S4.
