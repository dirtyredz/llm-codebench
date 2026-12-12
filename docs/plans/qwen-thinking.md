# Plan: qwen thinking-on re-run (comparison to Sonnet/Opus)

Mode: prototype.

## Owner asks (verbatim)

| # | Owner's words | Source | Acceptance on real data | Status |
|---|---|---|---|---|
| 1 | "lets check qwen again with thinking on" | owner, 2026-12-12 (via Skippy brief) | qwen4-35b-a3b scored on all 164 HumanEval+ tasks with thinking on, same prompt and buildhost scorer as full-1; four-way table vs thinking off, Sonnet, Opus in docs/results/2026-12-12-qwen-thinking.md | met: full-2-thinking 164/164 verdicts |

## Chosen scope
- `--thinking` flag on the local provider (Qwen card thinking sampling, 16384 max tokens, 900 s deadline); default path unchanged; one unit test.
- Run full-2-thinking, score, write the results doc with cap hits and avg tokens.
- Out of scope: repeated samples to measure noise, other sampling settings, MBPP+.

## Validation
Validation: none (benchmark run; results come from the unchanged EvalPlus evaluator on buildhost).

## Fast gate
`uv run ruff check . && uv run ruff format --check . && uv run vulture && uv run pytest tests/test_unit.py tests/test_claude.py -q`

## Validation (amended 2026-12-12 per Skippy; replaces the earlier `Validation: none`)
- Metric: resume and flag behaviour of `codebench generate` (local provider), plus published numbers matching saved evidence.
- Method: the independent `validator` runs one scripted check (stub OpenAI client, no GPU box, no network, temp artifacts dir) on the before SHA 16716ac and the after SHA 8c2f671 (via git worktrees), same driver both times. Report goes to `.tmp/validator-report.md`.
- Legs: (a) resuming a run id with a different thinking mode is rejected before any request or artifact write; (b) resuming with the same mode continues; (c) `--thinking` with provider claude/claude-cli is rejected; (d) the 4 rows of docs/results/2026-12-12-qwen-thinking.md equal the saved buildhost verdicts in artifacts/*/eval/eval_results.json.
- Target: all four legs pass on 8c2f671, with (a) failing on 16716ac (the before; (a) and (c) cannot even be expressed before, so a rejection missing there is the expected FAIL).
- Baseline: measured on 16716ac by the validator before judging the after.
