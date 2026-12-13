# GOTCHAS

- **Public-task contamination.** HumanEval/HumanEval+ are widely exposed; a high score does not show generalisation. Smoke (10 tasks) is an integration check, never a score to quote.
- **Shared GPU.** gpubox serves other workloads; keep one request in flight and never restart or reconfigure it from here. Timings vary with its load.
- **Smoke subset override.** EvalPlus scores whatever dataset `HUMANEVAL_OVERRIDE_PATH` points at, so the smoke run writes `dataset-override.jsonl` with exactly its tasks; the scorer must set that variable or it expects all 164.
- **Null timings.** Missing usage or server `timings` are stored as null and shown as `n/a`, never 0. The first request after idle includes prompt-load time in TTFT.
- **The 180 s deadline is total**, checked as stream chunks arrive; a stalled connection is bounded by the SDK read timeout.
- **HumanEval/32 ceiling.** EvalPlus's unchanged evaluator fails the canonical solution of HumanEval/32 (`find_zero`), even unrestricted, so a perfect model scores 163/164 (evidence: the `-Full` self-test in scripts/buildhost/setup-sandbox.ps1).
- **Claude CLI priority.** `claude -p` at BelowNormal priority starves on a loaded devpc and hits the 180 s timeout. Run benchmark campaigns at normal priority (`run-comparison.ps1` does).
