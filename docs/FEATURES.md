# FEATURES

- **Python function synthesis on EvalPlus HumanEval+** (164 tasks; `--suite smoke` = HumanEval/0..9 subset). `codebench generate` queries the local llama-server endpoint (one request in flight, temp 0, thinking off) and records TTFT, latency, token usage and tok/s.
- **Sandboxed scoring on buildhost**: `codebench score` runs the unchanged EvalPlus evaluator in a no-network, non-root Docker container (scripts/buildhost/).
- **Report**: `codebench report` writes report.md (coverage, base and HumanEval+ pass@1, timing medians) (Claude runs report their own row, total cost and wall time).
- **Claude baseline**: `--provider claude-cli` (subscription, run) and `--provider claude` (API + budget cap, built, not run). See docs/results/2026-12-12-claude-baseline.md.
- **Not yet** (Docket): thinking on/off variant, MBPP+, bug-fix and multi-file agent tasks, other models. Results: docs/results/.
- **Aider Polyglot** (`codebench polyglot --suite smoke|subset75|full`): pinned exercises in six languages, whole-file answers, two tries (the second sees the failure output), graded in a no-network container on buildhost. `subset75` is a committed seeded stratified 75-exercise subset. Reports first-try and final pass rates.
- **Paired comparison**: `codebench compare <run dirs>` tables for HumanEval+ and Polyglot runs (Wilson intervals, paired bootstrap on task rates, exact McNemar, Bonferroni across pairs); `scripts/bench/run-comparison.ps1` runs the Sonnet, Opus and qwen campaign.
