# GOTCHAS

- **Public-task contamination.** HumanEval/HumanEval+ are widely exposed; a high score does not show generalisation. Smoke (10 tasks) is an integration check, never a score to quote.
- **Shared GPU.** gpubox serves other workloads; keep one request in flight and never restart or reconfigure it from here. Timings vary with its load.
- **Smoke subset override.** EvalPlus scores whatever dataset `HUMANEVAL_OVERRIDE_PATH` points at, so the smoke run writes `dataset-override.jsonl.gz` with exactly its tasks; the scorer must set that variable or it expects all 164.
- **Null timings.** Missing usage or server `timings` are stored as null and shown as `n/a`, never 0. The first request after idle includes prompt-load time in TTFT.
- **The 180 s deadline is total**, checked as stream chunks arrive; a stalled connection is bounded by the SDK read timeout.
