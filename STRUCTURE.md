# STRUCTURE

Where things live.

## Layout
- `CLAUDE.md`, `AGENTS.md` - agent instructions (AGENTS.md carries the Docket snippet)
- `pyproject.toml`, `uv.lock`, `.python-version` - Python 3.12 + uv project, ruff and vulture config
- `src/llm_codebench/` - the harness: `cli.py` (argparse dispatch), `generate.py` (task selection, prompt, run loop, artifacts), `stream.py` (streaming call and TTFT/usage capture), `claude.py` (Anthropic API backend: per-model settings, prices, budget guard), `claude_cli.py` (`claude -p` subscription backend), `score.py` (calls the buildhost scoring script), `report.py` (attempts + eval results -> report.md; `compare` tables), `runs.py` (run manifest, config-fingerprint resume guard, trial directories, JSONL helpers), `statistics.py` (Wilson CI, task-clustered paired bootstrap, exact McNemar, Bonferroni), `polyglot.py` (Aider Polyglot: pinned exercise checkout, whole-file two-try protocol, batch scoring on buildhost), `polyglot_subset75.json` (committed seeded 75-exercise stratified subset; regenerate with `scripts/bench/make_subset75.py`)
- `src/llm_codebench/everyday/` - everyday office-task benchmark (qwen local vs Haiku): `fixtures.json` (50 frozen synthetic fixtures with references), `tasks.py` (fixture validation, suite selection, prompts), `scoring.py` (deterministic graders, critical-error flags), `grader.py` + `summary_rubric.txt` (Sonnet rubric grader for summaries via `claude -p`), `run.py` (conditions, run loop with resume, grading pass, dry run with fakes), `report.py` (per-family pass counts, critical errors, speed distributions, verdict tiers). Run artifacts: `artifacts/<run-id>/[trial-k/]attempts.jsonl` and `verdicts.jsonl`
- `tests/` - `test_unit.py` (fast, no network), `test_claude.py` (Claude backends, fake clients), `test_everyday.py` (everyday scoring, resume, grader wiring, report; fakes only), `test_sandbox.py` (integration, `CODEBENCH_SANDBOX=1`)
- `scripts/owner/` - owner-run script standard (owner-run.ps1 1.0.0 from ~/.claude/templates/scripts, example step, test)
- `scripts/buildhost/` - buildhost sandbox scoring scripts (Docker, no network); owned by the sandbox work stream
- `scripts/buildhost/polyglot/` - Polyglot scoring image (Dockerfile pins exercises and six toolchains; `grade.sh` is the trusted per-candidate grader); `scripts/buildhost/remote/cb-polyglot-*.sh` build and run it
- `scripts/bench/run-comparison.ps1` - the Sonnet, Opus, qwen comparison campaign (`-Phase Smoke|Subset|Full`, `-Models claude|qwen` for Subset, `-DryRun`), serial, normal priority; report regeneration is `codebench report` / `codebench compare` on the run dirs
- `scripts/bench/run-detached.ps1` - launches run-comparison.ps1 hidden and detached (log in `.tmp/logs`, pid and done marker in `.tmp/done`, refuses a duplicate launch of the same phase; Subset jobs are keyed by `-Models`)
- `artifacts/` - gitignored run output (`<run-id>/`: manifest, attempts, samples, eval/, report.md)
  - Trial layout: one sample = the run dir itself (legacy runs); n > 1 = `trial-1/` .. `trial-n/`, each a complete single-sample run (`verdicts.jsonl` for Polyglot, EvalPlus files for HumanEval+); `manifest.json` at the run root
- `docs/` - ARCHITECTURE, DECISIONS, FEATURES, ROADMAP, GOTCHAS, BACKLOG (pointer to Docket)
- `docs/plans/` - plans (one file per piece of work)
- `docs/results/` - checked-in benchmark result summaries (one file per model/date; raw evidence stays in artifacts/)
- `docs/items/` - Docket work items (use `dk`, never hand-edit)

Last full review: none yet.
