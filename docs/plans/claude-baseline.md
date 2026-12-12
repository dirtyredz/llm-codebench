# Plan: Claude baseline (dk-980eb7e1)

Mode: prototype.

## Owner asks (verbatim)

| # | Owner's words | Source | Acceptance on real data | Status |
|---|---|---|---|---|
| 1 | "run the tests on claude for sonnet and opus so we can compare" | owner, 2026-12-12 (via Skippy brief) | Sonnet 5.5 and Opus 5.5 each scored on all 164 HumanEval+ tasks through the same buildhost scorer as full-1; comparison table with qwen in docs/results/2026-12-12-claude-baseline.md | met: 164/164 verdicts per run |
| 2 | Paid API run approved, then owner chose the subscription instead (Skippy, 2026-12-12) | Skippy relay | No API key, no paid spend; claude -p backend | met: no API call made |

## Chosen scope
- Build: `claude_cli.py` (`claude -p` backend, used), `claude.py` (API backend with budget guard, unit-tested only, not run live), backend selection in generate/cli/report, tests, run script.
- Follow-up fixes inside this scope (amendment, same goal): Windows temp-dir cleanup race (42d96bf, regression test), resume refuses a different provider/model (c7aa27f, tests).
- Out of scope: live API run, validating the spend cap against the real API, MBPP+, other models.

## Validation
Validation: none (no outcome-claiming code change: the deliverable is a measurement itself; the benchmark scores are produced by the unchanged EvalPlus evaluator on buildhost and are the evidence. The resume guard and cleanup fix are internal harness behavior covered by unit tests; no before/after outcome claim is made.)

## Fast gate
`uv run ruff check . && uv run ruff format --check . && uv run pytest tests/test_unit.py tests/test_claude.py -q`
