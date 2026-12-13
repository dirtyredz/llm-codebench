# ARCHITECTURE

Two sides with one hand-off, the run directory.

1. **Generation (devpc).** `codebench generate` loads HumanEval+ through the EvalPlus data API, sends the task prompt only (never the canonical solution or tests) to gpubox's llama-server over HTTP with the OpenAI SDK (streaming), sanitizes the reply with EvalPlus's sanitizer and writes `artifacts/<run-id>/` (`--provider local` default, thinking off at temperature 0, or `--thinking`: Qwen card thinking sampling, 16384 max tokens, 900 s deadline; `claude` = Anthropic API with a hard USD budget cap, not run live; `claude-cli` = `claude -p` on the subscription, used for the 2026-12-12 baseline; same prompt, sanitizer and artifact layout for all) (`manifest.json`, `attempts.jsonl`, `samples.jsonl`, and for smoke `dataset-override.jsonl`).
2. **Scoring (buildhost sandbox).** `codebench score` runs `scripts/buildhost/score-remote.ps1`, which copies the run dir to buildhost, runs the unchanged `evalplus.evaluate` in a no-network Linux container and copies `eval_results.json` and logs to `<run-dir>/eval/`. Generated code never runs on devpc or gpubox.
3. **Report.** `codebench report` joins `attempts.jsonl` with `eval/eval_results.json` by task id and writes `report.md`. Attempts are never rewritten.

## Polyglot (`codebench polyglot`)
Same two sides, different protocol (`polyglot.py`). Each exercise from the pinned Aider polyglot checkout is sent as a request (instructions plus starter files, never tests or examples); the reply is a JSON map of whole files. Stage 1 scores every first answer in one batch on buildhost (`cb-polyglot-*.sh`, `grade.sh` per candidate); each failure, whether test or reply-format, gets one repair request carrying the bounded failure output, and stage 2 rescores the repairs. Infra failures (candidate not scored) are never counted as model failures and are rescored on resume.

Trial layout: `--samples n` > 1 gives `trial-1/` .. `trial-n/` under the run dir, each a complete single-sample run with `attempts.jsonl` and `verdicts.jsonl`; `manifest.json` stays at the root. `codebench compare` pairs runs task by task on the shared exercises and reads these verdicts as evidence (task-clustered paired bootstrap, exact McNemar, Bonferroni; first-try or final stage via `--stage`), and refuses to compare runs on different suites or benchmarks.
