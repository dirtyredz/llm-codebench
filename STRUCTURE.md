# STRUCTURE

Where things live.

## Layout
- `CLAUDE.md`, `AGENTS.md` - agent instructions (AGENTS.md carries the Docket snippet)
- `pyproject.toml`, `uv.lock`, `.python-version` - Python 3.12 + uv project, ruff and vulture config
- `src/llm_codebench/` - the harness: `cli.py` (argparse dispatch), `generate.py` (task selection, prompt, run loop, artifacts), `stream.py` (streaming call and TTFT/usage capture), `claude.py` (Anthropic API backend: per-model settings, prices, budget guard), `claude_cli.py` (`claude -p` subscription backend), `score.py` (calls the buildhost scoring script), `report.py` (attempts + eval results -> report.md)
- `tests/` - `test_unit.py` (fast, no network), `test_claude.py` (Claude backends, fake clients), `test_sandbox.py` (integration, `CODEBENCH_SANDBOX=1`)
- `scripts/owner/` - owner-run script standard (owner-run.ps1 1.0.0 from ~/.claude/templates/scripts, example step, test)
- `scripts/run-claude-cli.sh` - reproduces the Claude subscription baseline (generate, score, report for Sonnet then Opus)
- `scripts/buildhost/` - buildhost sandbox scoring scripts (Docker, no network); owned by the sandbox work stream
- `artifacts/` - gitignored run output (`<run-id>/`: manifest, attempts, samples, eval/, report.md)
- `docs/` - ARCHITECTURE, DECISIONS, FEATURES, ROADMAP, GOTCHAS, BACKLOG (pointer to Docket)
- `docs/plans/` - plans (one file per piece of work)
- `docs/results/` - checked-in benchmark result summaries (one file per model/date; raw evidence stays in artifacts/)
- `docs/items/` - Docket work items (use `dk`, never hand-edit)

Last full review: none yet.
