# ARCHITECTURE

Two sides with one hand-off, the run directory.

1. **Generation (devpc).** `codebench generate` loads HumanEval+ through the EvalPlus data API, sends the task prompt only (never the canonical solution or tests) to gpubox's llama-server over HTTP with the OpenAI SDK (streaming), sanitizes the reply with EvalPlus's sanitizer and writes `artifacts/<run-id>/` (`--provider local` default, thinking off at temperature 0, or `--thinking`: Qwen card thinking sampling, 16384 max tokens, 900 s deadline; `claude` = Anthropic API with a hard USD budget cap, not run live; `claude-cli` = `claude -p` on the subscription, used for the 2026-12-12 baseline; same prompt, sanitizer and artifact layout for all) (`manifest.json`, `attempts.jsonl`, `samples.jsonl`, and for smoke `dataset-override.jsonl`).
2. **Scoring (buildhost sandbox).** `codebench score` runs `scripts/buildhost/score-remote.ps1`, which copies the run dir to buildhost, runs the unchanged `evalplus.evaluate` in a no-network Linux container and copies `eval_results.json` and logs to `<run-dir>/eval/`. Generated code never runs on devpc or gpubox.
3. **Report.** `codebench report` joins `attempts.jsonl` with `eval/eval_results.json` by task id and writes `report.md`. Attempts are never rewritten.
