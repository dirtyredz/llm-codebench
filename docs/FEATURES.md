# FEATURES

- **Python function synthesis on EvalPlus HumanEval+** (164 tasks; `--suite smoke` = HumanEval/0..9 subset). `codebench generate` queries the local llama-server endpoint (one request in flight, temp 0, thinking off) and records TTFT, latency, token usage and tok/s.
- **Sandboxed scoring on buildhost**: `codebench score` runs the unchanged EvalPlus evaluator in a no-network, non-root Docker container (scripts/buildhost/).
- **Report**: `codebench report` writes report.md (coverage, base and HumanEval+ pass@1, timing medians) with a Claude row that stays "pending owner approval".
- **Not yet** (Docket): paid Claude baseline, thinking on/off variant, MBPP+, bug-fix and multi-file agent tasks, other models. Results: docs/results/.
