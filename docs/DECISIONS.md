# DECISIONS

- **2026-12-11 EvalPlus HumanEval+** as the v1 benchmark: smallest correctness-focused fit, stricter tests than HumanEval, unchanged upstream evaluator. See `docs/plans/benchmark-v1.md`.
- **Python + uv**, single package, no Node layer. Evaluator and dataset APIs are Python-native.
- **ruff + vulture** are the lint, format and unused-code checks in the fast gate.
- **No Docker Desktop on buildhost**: scoring uses a Linux container runtime on buildhost (the sandbox work stream owns the details); devpc never executes generated code.
- **Prompt**: one versioned template (`prompt-v1`) copied from upstream evalplus 0.3.1; sampling and thinking settings are fixed constants recorded in each manifest, no config file.
- **No retries, one request in flight**: gpubox is shared with the voice workload.
