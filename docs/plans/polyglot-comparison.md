# Plan: Aider Polyglot comparison + harness statistics

Mode: prototype. Draft by Astra (gpt-6.2-astra, account Lorelei); trimmed by plan-trimmer; scope chosen by the project lead 2026-12-12.

## Chosen scope
All three owner asks (table below) are kept as written; none narrowed.

Keep (build):
- Slice 1: `--effort` on the claude-cli backend (Medium for both Claude models; argv + CLI version recorded); n=5 trial directories with a config-fingerprint resume guard (in `generate.py`, no separate `trials.py`); `statistics.py` (Wilson CI, task-clustered paired bootstrap, exact McNemar, Bonferroni for the three Polyglot pairs, Opus-Sonnet predeclared primary); `compare` subcommand and discordance tables in `report.py` (no `compare.py`); qwen thinking profile on both suites; historical single-trial read path (needed for the 156/164 replay).
- Slice 2: pinned 225-exercise inventory; whole-file JSON prompt, one repair turn on first-turn failure; one `polyglot.py` module (split only if it passes ~400 lines); buildhost Dockerfile + grade.sh + one remote scoring script (offline, non-root, bounded); one known-pass and one known-fail sandbox check per language; infra failures never counted as model failures; persist both turns so a completed model call is never repeated.
- Slice 3: ~10-exercise Polyglot smoke + ~5-task HumanEval+ smoke; one measured forecast (plus one-line upper bound) before the full runs; Sonnet, then Opus, then qwen, serially; results doc; independent verdict counts (164x5, 225x5) and trace of one first-pass and one repaired candidate.

Cut: separate `trials.py`, `compare.py`, `polyglot/{tasks,edits,run}` split; all-repair scenario matrix; subscription-wait logic (resume covers exhaustion); `--limit` prefix-extension machinery; eleven-field config matcher (use a fingerprint hash); vulture/full-suite in the inline gate.
Defer: `backends.py` extraction (reuse the existing `_make_backend` seam); `-Phase Report/Full-preflight` script modes (use `cli report`); mid-batch buildhost recovery test; README/FEATURES/ARCHITECTURE/GOTCHAS edits (one DECISIONS entry + STRUCTURE.md + CLAUDE.md status fix + scripts/buildhost/README.md only).
Decision point (not decided now): if smoke shows qwen's full n=5 Polyglot would take > ~20 h, ask the owner whether to run qwen on all 225 (as asked) or a pre-registered stratified subset. Narrowing needs owner OK; default is the full set.

---

## Owner asks (verbatim)

| # | Owner's words (verbatim, with source) | Slice | Real-data acceptance check | Status |
|---|---|---|---|---|
| 1 | “Go: fix the llm-codebench harness (pin effort, 5 samples per problem, confidence intervals, paired comparisons), then add Aider Polyglot and run Opus, Sonnet and qwen on the subscription (no API spend). Plan first.” (owner, 2026-12-12 via Skippy) | 1–3 | For each model, recover 820 HumanEval+ verdicts and 1,125 final Polyglot verdicts from buildhost artifacts. Reproduce both results tables, their intervals and all three pairwise comparisons. | kept |
| 2 | “it measured opus and sonnet at the same level despite opus beign a stronger developr ... see how others are measuring ai coding ability” (owner, 2026-12-12) | 1–3 | Reproduce the historical 156/164 tie and its two disagreements in each direction. Use the new Medium-effort Polyglot runs to report the observed Opus–Sonnet gap, uncertainty and exercises that account for it. | kept |
| 3 | Standing rule: no paid-API runs without the owner's OK and a cost estimate (CLAUDE.md, owner rule 12-03). Claude runs use `claude -p` on the subscription only. | 1, 3 | Audit the real campaign’s provider manifests, Claude command arguments and subscription authentication. Confirm every Claude request used the subscription and the campaign incurred $0 in paid API usage. | kept |

## Goal

Measure how far apart Opus 5.5, Sonnet 5.5 and local `qwen4-35b-a3b` score on the 225 Aider Polyglot exercises under one documented two-turn protocol. Publish the paired differences alongside a five-sample HumanEval+ remeasurement. An interval that includes zero is a valid result.

Diagnosis: none (the historical tie is reproducible; the requested change is a new measurement design).

## Placement

Use **five indexed trial directories under one run manifest**. Each HumanEval+ trial remains a conventional EvalPlus run with one solution per task. The saved buildhost verdicts contain task ID and solution but no sample ID. Directory identity makes even five identical answers unambiguous and preserves the existing scorer.

| New or changed path | Responsibility |
|---|---|
| `src/llm_codebench/backends.py`, `claude_cli.py` | Extract the existing local adapter and backend selection from `generate.py` so both benchmarks use the same request path. `claude_cli.py` owns effort, the actual subprocess arguments and subscription usage capture. Reuse `stream.py` and its `Completion` type. |
| `src/llm_codebench/trials.py`, `generate.py` | `trials.py` owns the run manifest, indexed trial paths, configuration matching and resume. `generate.py` retains one HumanEval+ trial’s prompt, sanitizer, attempts and EvalPlus export. |
| `src/llm_codebench/polyglot/tasks.py`, `edits.py`, `run.py` | Own, respectively, pinned exercise discovery and prompt inputs, the whole-file response format, and the generate–score–repair sequence. Keep Polyglot out of the Python sanitizer and HumanEval+ loop. |
| `src/llm_codebench/score.py`, `cli.py` | Dispatch by benchmark and trial. Preserve the existing `generate`, `score` and `report` entry points. Add a Polyglot run command and a cross-run `compare` command. |
| `src/llm_codebench/statistics.py`, `report.py`, `compare.py` | Put estimators in `statistics.py`, single-run evidence and coverage in `report.py`, and matched-run checks, differences and discordant-exercise tables in `compare.py`. |
| `scripts/buildhost/polyglot/{Dockerfile,grade.sh}`, `scripts/buildhost/remote/{cb-polyglot-image.sh,cb-polyglot-score.sh}` | Build the pinned six-language image, run the trusted language-specific test command and collect each candidate’s outcome on buildhost. Keep the existing EvalPlus image independent. |
| `scripts/buildhost/{buildhost-common.ps1,setup-sandbox.ps1,score-remote.ps1}` | Stage the additional build context, support opt-in Polyglot setup in the existing `codebench` distro, and transfer identified scoring batches and results. |
| `scripts/bench/run-comparison.ps1` | Owner entry point for dry run, smoke, forecast, full runs and report regeneration. Follow the sequential precedent in `scripts/run-claude-cli.sh` and use fresh run IDs. |
| `tests/{test_unit.py,test_claude.py,test_polyglot.py,test_sandbox.py}` | Cover trial identity, statistics, subscription arguments, the edit/repair protocol and real offline scoring. |
| `docs/results/<run-date>-polyglot-and-humaneval.md` | One checked-in three-model comparison. Put raw prompts, responses, verdicts, forecasts and detailed discordance tables under `artifacts/`. Living-doc changes are listed below. |

## Sequence

1. **essential — Slice 1, pin the experiment.** Use `--effort medium` for both Claude models on both benchmarks. Expose `low`, `medium`, `high`, `xhigh` and `max` on the subscription backend. Record the actual argument vector, CLI version, requested model and returned model identity where available. The repository research identifies Medium as the default where the larger gap is plausible. Max would answer a different and more expensive question. For qwen use the existing stochastic thinking profile on both suites: temperature 1.0, top-p 0.95, top-k 20, presence penalty 0, 16,384 output tokens including reasoning and a 900 s deadline. This removes the old 2,048-token constraint and gives repeated draws meaning. Record Claude’s provider-managed cap, qwen cap hits and context failures. Size both Polyglot prompts against qwen’s 32,768-token context, including framing and output reserve, before freezing the common input policy.

2. **essential — Slice 1, carry five samples through the existing callers.** Have the campaign explicitly request `--samples 5`. Each trial starts from the same original task with a fresh request and no prior trial’s answer. Keep append-only transport attempts within their trial. A resumed transport error fills the same slot. A completed or truncated answer occupies it exactly once. `generate`, `score` and `report` must also read historical single-trial directories. Historical Claude effort is `unknown`. Before sending a request or changing an artifact, compare benchmark, dataset revision, task selection, sample count, prompt/protocol version, provider, model, effort, sampling and cap. Preserve same-configuration `--limit` prefix extension, updating expected coverage atomically. Require fresh IDs for this campaign. Score each HumanEval+ trial separately with the unchanged evaluator and exact subset override where needed.

3. **essential — Slice 1, implement inference before collecting scores.** For each task, divide its successful trials by five, then average those rates over tasks. Give each fixed trial’s binary score a 95% Wilson interval over distinct tasks. For the five-trial headline, use a fixed-seed, 10,000-resample problem-cluster bootstrap, keeping all five outcomes together. For each pair, resample the **same task IDs** on both sides and report the mean difference in percentage points, bootstrap standard error and interval. List every task with unequal pass counts, showing both counts out of five and the direction. Use two-sided exact McNemar only for matched single-trial binary data, including the historical check. Predeclare Polyglot final Opus–Sonnet as the primary 95% contrast. For a claim that all three models separate, also report simultaneous intervals for the three Polyglot pairs using Bonferroni-adjusted confidence levels. Block final comparisons on incomplete coverage, mismatched tasks, protocol or scorer revisions. Record deliberate provider differences in the comparison.

4. **essential — Slice 2, obtain edits through the existing backends.** Pin the exercise repository and upstream test-wrapper revisions. Inventory exactly 225 unique `language/exercise` IDs across C++, Go, Java, JavaScript, Python and Rust. Build the first prompt from the exercise introduction, instructions, optional appended instructions, editable relative paths and their starter contents. Derive the path allowlist from upstream metadata. Keep tests, examples and reference solutions out of the prompt. Ask both backends for one JSON mapping of allowed paths to complete replacement text. Reject malformed, duplicate, missing or out-of-scope paths as a format failure. Each Claude call uses the existing isolated, tool-disabled `claude -p` runner. Each qwen call uses the existing local stream. Label the result **“Aider Polyglot exercises, codebench whole-file protocol, two tries.”** Aider’s published scores use its coder, model-specific edit formats and conversation handling. This study supports comparisons within the recorded protocol. [Exercise repository](https://github.com/Aider-AI/polyglot-benchmark) · [Upstream benchmark implementation](https://github.com/Aider-AI/aider/blob/main/benchmark/benchmark.py) · [Aider leaderboard](https://aider.chat/docs/leaderboards/)

5. **essential — Slice 2, score and repair on buildhost.** Preinstall the pinned exercises, six toolchains and dependency caches during image setup. Match upstream test activation, including ignored Rust tests, disabled Java tests, skipped JavaScript tests and the C++ all-tests setting. Batch first-turn candidates through the existing buildhost resource gate and Docker session. Run each candidate in a fresh, non-root, network-disabled container with bounded time, memory, processes, writable scratch and output. The trusted outer runner records status and exit code. For each first-turn failure only, make one fresh model call with the instructions, current editable files and bounded test output, or the format diagnostic and unchanged starters. Score its replacement files once. A first-turn pass is final. Candidate compile errors, test failures and candidate timeouts are scored outcomes. Missing dependencies, transfer failures and outer job timeouts leave the run incomplete and resumable. Persist both turns by trial, task, stage and input hash so a failed copy or restart cannot erase feedback or trigger another completed model call. Report first-turn success and final two-turn success separately. The five trials are never pooled into a best-of-five score. [Upstream test commands and activation](https://github.com/Aider-AI/aider/tree/main/benchmark)

6. **essential — Slice 3, smoke and forecast before any full run.** The script runs Sonnet, then Opus, then qwen, serially. Use ten fixed real Polyglot exercises covering all six languages and a multi-file exercise, plus a HumanEval+ subset exercising repeated trials. Keep smoke IDs separate. Check subscription authentication and disable paid credential routes and billable fallback before the first Claude request. On subscription exhaustion, checkpoint and wait for subscription availability. Preserve gpubox’s existing server configuration, one slot, one request in flight and the request gap.

   | Work per model | Initial usage and serial generation estimate |
   |---|---|
   | HumanEval+, Sonnet | 820 requests. About 690k input and 292k output tokens. Measured request time scales to 99 min, about **126 min** with the existing gaps. |
   | HumanEval+, Opus | 820 requests. About 687k input and 313k output tokens. Measured request time scales to 109 min, about **137 min** with gaps. |
   | HumanEval+, qwen thinking | 820 requests, about 825k output tokens and **4¼ hours** with gaps, based on the actual thinking run. |
   | Polyglot, each Claude | 1,125 initial requests plus 0–1,125 repairs. At the old HumanEval+ call sizes alone, roughly **0.94–1.89M input tokens per model**, **0.40–0.80M output for Sonnet** and **0.43–0.86M for Opus**. At the old latencies including gaps, about **2.9–5.8 h for Sonnet** and **3.1–6.3 h for Opus**, before buildhost time. Whole-file responses and repair prompts can exceed these reference rates. |
   | Polyglot, qwen thinking | The research estimate of 3–6 h per 225-exercise pass gives **15–30 h** for five. Replace it with local smoke timings at the observed load. |

   Before full execution, print and save a replacement forecast for each model: 1,125 first calls plus 1,125 times its smoke repair fraction, multiplied separately by observed first-call and repair input tokens, output tokens and elapsed time. Add measured score, container startup, transfer and request-gap time. Show an all-repair scenario if the smoke observes few or no repairs. Report quota-reset waits separately and retain the measured usage even if the CLI reports a dollar equivalent. Paid API spend for the proposed campaign is **$0**.

7. **essential — Slice 3, run and publish.** After the smoke gate passes, finish Sonnet’s two full benchmarks, then Opus’s, then qwen’s. Run one heavy job at a time. Regenerate all tables from completed artifacts. Publish model, backend, effort or qwen thinking profile, task and trial counts, first-turn and final Polyglot rates, HumanEval+ pass@1, intervals, all paired differences, truncations, usage, elapsed time, run IDs and scorer revisions. If **both Claude final Polyglot rates exceed 88%**, flag the ceiling, finish the required qwen comparison and stop additional effort sweeps. State the range of gaps the paired interval still allows. The research estimates that 225 paired exercises can resolve roughly an 8–10-point gap under its discordance assumptions. Five samples improve per-exercise estimates while the suite still contains only 225 exercises.

## Tests

- `tests/test_unit.py` — five indexed trials, identical solution text in different trials, transport-error resume, prefix extension, legacy single-trial reads, stable estimates under reordered task IDs, incomplete coverage and mismatched comparison inputs. Check Wilson endpoints, a zero paired difference and known exact McNemar values.
- `tests/test_claude.py` — assert the actual subprocess receives the recorded effort for both models. Changing effort must refuse resume before a request or file mutation. Exercise unknown legacy effort, subscription-only campaign routing and the existing API budget-guard regressions with fake clients.
- `tests/test_polyglot.py` — verify prompt exclusion, multi-file edits, path validation, first-pass short-circuit, exactly one repair, bounded feedback, format failures and resume across both scoring boundaries. Check that an infrastructure failure cannot become a model failure.
- `tests/test_sandbox.py` — retain the EvalPlus integration check. On buildhost, exercise known passing and failing submissions from real pinned exercises in every language, verify active test discovery offline, and recover an interrupted batch without losing first-turn evidence. These scorer checks are separate from model acceptance data.

## Verification

1. Run `uv sync`, then the required fast gate: `uv run ruff check . && uv run ruff format --check . && uv run pytest tests/test_unit.py tests/test_claude.py -q`. Run `uv run vulture` and `uv run pytest -m "not sandbox"` to include the new Polyglot tests.
2. Replay the archived `claude-cli-sonnet-full-1` and `claude-cli-opus-full-1` verdicts through `compare`. Require **156/164 each**, Sonnet-only passes on **124 and 125**, Opus-only passes on **76 and 116**, and exact McNemar **p = 1.0**. Keep HumanEval/32 in the denominator and disclose the documented evaluator defect.
3. Run `scripts/buildhost/setup-sandbox.ps1 -Polyglot -DryRun`, then its setup mode against the existing distro. Run `CODEBENCH_SANDBOX=1 uv run pytest -m sandbox` from Bash. Verify the scorer image ID, all six offline language checks and serial execution.
4. Run `scripts/bench/run-comparison.ps1 -Phase Smoke -DryRun`, then `-Phase Smoke`. Require complete smoke verdicts, correct trial joins, a verified repair path, valid context budgets and the saved three-model forecast. `-Phase Full` must check those artifacts before issuing requests. `-Phase Report` must regenerate the published numbers without model calls.
5. Independently count **164 × 5** and **225 × 5** final verdicts per model. Trace one first-turn pass and one repaired candidate from prompt through buildhost verdict to the final table. Match every comparison row to identical exercise IDs on both sides.

## Validation

Validation: none (the deliverable is the measurement itself. Real model responses, independent buildhost test verdicts and reproducible paired calculations supply the evidence. There is no pre-change performance or bug-fix claim for a validator to baseline).

## Docs

- `STRUCTURE.md` and `docs/ARCHITECTURE.md` — record module placement, trial directories, Polyglot’s two scoring rounds and the devpc–buildhost handoff.
- `README.md`, `docs/FEATURES.md` and `scripts/buildhost/README.md` — document commands, offline image setup, smoke gating, resume and the two score definitions. Correct the stale feature entry that lists qwen thinking as future work.
- `docs/DECISIONS.md` and `docs/GOTCHAS.md` — record Medium effort, qwen’s sampling and cap, problem-level inference, public-exercise contamination, HumanEval/32, and the whole-file protocol’s limits on leaderboard comparisons.
- `CLAUDE.md` — correct the stale “no harness built” status while preserving the owner’s spending and gpubox rules.
- `docs/results/<run-date>-polyglot-and-humaneval.md` — lead with the primary paired gap and interval, then give the three-model results, methods, ceiling assessment and artifact references.

## Open questions / assumptions

- **Five samples** means five fresh trials per problem on both benchmarks. A Polyglot repair is part of one trial. Smoke observations stay outside the published estimates.
- **Effort choice** is Medium for both Claude models. Qwen uses its documented thinking profile. These settings define the comparison; token budgets and sampling controls still differ by provider.
- **Decision after a ceiling or an unresolved gap** is to publish the measured result. Max-effort sweeps and Terminal-Bench are deferred. A harder benchmark would require its own scope and usage estimate.