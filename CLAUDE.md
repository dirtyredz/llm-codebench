# llm-codebench

Benchmark for the owner's local LLMs' programming ability (gpubox GPU box, llama-server; see the local-llm project), compared against a Claude baseline.

- Status: harness built (HumanEval+ and Aider Polyglot, buildhost scoring); the Claude vs qwen comparison is run via `scripts/bench/run-comparison.ps1` per `docs/plans/polyglot-comparison.md`. Docs: STRUCTURE.md.
- Local models run on gpubox (gpubox-os, 192.0.2.10, box dir C:/local-llm); the local-llm project owns that box. Never restart or reconfigure gpubox from here; ask Skippy.
- No paid-API runs without the owner's OK and a cost estimate (owner rule 12-03).
- Work items: Docket (`dk`).
