## Chosen scope (orchestrator, 2026-12-13; trimmer report weighed against the Astra draft)

**Owner approval 2026-12-13 (via Skippy):** scope approved as above ($0; qwen off+low x2, Haiku x1) with ONE change: the human summary review is replaced by an agent grader (Sonnet via `claude -p`, subscription, fixed rubric, scored against the frozen references, blind to which model answered, temperature-free/one call per response, rubric + grader prompt hash recorded in the manifest). Voice family and voice-load are out (owned by the local-llm lead). Build now; run inference ONLY after Skippy gives a GPU-box window (do not start the qwen phases before then). Deterministic graders stay for triage/tagging/extraction/Q&A; the Sonnet grader covers summaries (and any free-text answer without an exact reference). Grader calls add about 100 Sonnet calls (about +0.2-0.5 pp weekly pool).

Mode: prototype. Validation: none (measurement; the deliverable is the numbers). Owner asks table below is unchanged. Three trims narrow owner row 3 and are marked **needs owner OK**; nothing is built or run until the owner OKs this scope and the cost/time estimate.

| Item | Decision | Reason |
|---|---|---|
| S1: 60 synthetic fixtures (6 families x 10), frozen references, deterministic grading, smoke = first item per family | KEEP | core; no real mailbox content |
| No LLM judge; human review sheet only for summaries and voice (~100-120 responses) | KEEP | no model arbiter of its own comparison, $0 |
| Conditions qwen-off, qwen-low, Haiku (subscription `claude -p`); qwen 2 trials, Haiku 1 | KEEP | owner: thinking off/low, cheap Claude baseline |
| Condition qwen-high (about 120 calls, 34-39 min) | CUT (**needs owner OK**) | owner asked off/low; add later if wanted |
| Condition Sonnet | DEFER (**needs owner OK**) | owner said "Haiku/Sonnet"; one cheap baseline answers it; Sonnet can be added after if Haiku quality is the issue |
| Claude stream-json TTFT module | DEFER (**needs owner OK**) | speed doubt is about qwen; report Claude total latency, TTFT n/a with the reason |
| Qwen answer-TTFT in stream.py (first non-whitespace answer text) | KEEP | TTFT is meaningless under thinking without it |
| Import LocalBackend/attempt helpers from generate.py as is; no local.py/attempts.py refactor; coding paths untouched | KEEP/CUT as stated | no regression risk to coding benchmark |
| Voice-style replies family and voice-load test | CUT (Skippy, 2026-12-13: separate local-llm lead owns the voice speed comparison incl. Gemma-4-31B-Persona-Voice; **owner-row-3 narrowing, relayed by Skippy**) | scope is mail triage, summaries, tagging, field extraction, doc Q&A: 5 families x 10 = 50 fixtures |
| Bootstrap CIs, Bonferroni, compare reuse, per-label F1, rubric hashing, reasoning-TTFT/server-decode metrics, extra fingerprint/hardening tests | CUT/DEFER | 10 items/family cannot support them; prototype |
| Standalone everyday_report.py: per-family pass counts, critical errors, median/p95/max TTFT and latency, tok/s, idle-vs-paired delta, verdict tier | KEEP | the deliverable |
| ARCHITECTURE/FEATURES/GOTCHAS edits | DEFER to a Docket item; keep results doc, STRUCTURE.md entry, README command note | |
| Cost and time estimate to owner before any run | KEEP (blocking) | owner rule |

**Amendment 2026-12-13:** voice replies and the voice-load test are out, so drop the "Voice load" row below (about 30 calls, 3-6 min) and 1 fixture family (60 -> 50 fixtures; calls scale by 5/6: about 270 total, about 30-40 min inference). GPU-box timing: do NOT run while the voice-speed lead is measuring; the run window is arranged through Skippy.

### Revised estimate (replaces the draft's summary table; assumptions as in the draft: 64.1 tok/s off with 556 ms TTFT, ~57 tok/s with thinking, 250 completion tokens/item low)

| Condition | Calls (incl. smoke) | Elapsed | Paid API spend / weekly pool |
|---|---:|---:|---|
| qwen off, 2 trials | ~126 | 7-9 min | $0 |
| qwen low, 2 trials | ~126 | 14-17 min | $0 |
| Haiku via claude -p, 1 trial | ~66 | 7-11 min | $0 / about 0.1-0.25 pp |
| Voice load (10 idle + 10 paired) | ~30 | 3-6 min plus idle-window wait | $0 |
| **Total** | **~350** | **about 35-45 min inference (budget 60)** | **$0 API; about 0.1-0.25 pp weekly pool** |
| Human review | 0 | about 30-60 min at 15-30 s each for ~100-120 responses | owner or reviewer time |

No paid API is used at all. If the owner wants Sonnet and qwen-high added back: +~126 Sonnet calls (about +13-21 min, +0.2-0.5 pp) and +~120 calls (+34-39 min).

---

## Owner asks (verbatim)

| # | Owner's words (verbatim, with source) | Slice | Real-data acceptance check | Status |
|---|---|---|---|---|
| 1 | “i wanted to know how well we could rely on it for work but im having doubts especially speed” — owner, brief §1 | S2–S4 | Actual gpubox responses produce a reliability verdict, median and p95 latency for each task family and thinking setting. | kept |
| 2 | “Yeah focus on tasks that we can use it for.” — owner, brief §2 | S1, S4 | Six everyday workloads receive separate recommendations supported by scored model responses and inspected failures. | kept |
| 3 | Benchmark qwen (local, gpubox, llama-server at http://192.0.2.10:8080, qwen4-35b-a3b UD-IQ4_NL, 4 slots sharing a 32768 pool, MTP) on light everyday tasks where local/private/free matters: email triage/sorting, summarising mail or docs, tagging/classification, extracting fields (dates, amounts), short Q&A over a doc, voice-style short replies. Compare against a cheap Claude baseline (Haiku/Sonnet). Measure quality AND speed (time to first token, total latency per item, tok/s), plus behaviour under voice load (gpubox also serves a voice assistant sharing the slot pool). Try thinking off/low since speed matters. Use realistic synthetic or owner-safe fixtures, NEVER real mailbox content. No paid-API runs without a cost estimate to the owner first. No qwen coding rerun (owner decided). — Skippy relay of owner, brief §3 | S1–S4 | Five complete conditions against frozen synthetic inputs, actual subscription and local inference, independently reviewed responses, measured concurrent overlap and matched idle timings. Audit manifests, request counts and billing path. | kept |

## Goal

Determine which everyday tasks the owner can reasonably entrust to Qwen, which thinking setting each needs, and whether it responds quickly enough while sharing gpubox with voice. Deliver a small reproducible benchmark and a decision table with measured quality, speed, failures and Claude alternatives.

Diagnosis: none (new measurement work, no reported software defect). The Polyglot diagnosis supplies serving evidence only. Its proposed coding changes and reruns are outside scope.

## Placement

All Python paths below are relative to `src/llm_codebench/`.

| File | Responsibility and placement |
|---|---|
| `everyday_fixtures.json` — new | Versioned, hand-authored synthetic inputs, stable IDs, reference answers and review criteria. Follow the committed `polyglot_subset75.json` precedent. |
| `everyday_tasks.py` — new | Fixture validation, suite selection, prompt construction and dataset digest. Keep answer keys outside prompt construction. |
| `everyday_scoring.py` — new | Deterministic grading, review-sheet export/import, binary verdicts and diagnostic measurements. |
| `everyday.py` — new | Single-answer trial orchestration, manifest construction, resume and persisted evidence. No coding sanitizer or buildhost dependency. |
| `everyday_load.py` — new | gpubox occupancy checks, bounded paired requests and overlap evidence. Isolate the sole concurrency exception here. |
| `everyday_report.py` — new | Family-level quality, timing distributions, failure breakdowns, load comparison and recommendation rules. |
| `local.py` — new | Extract `LocalBackend` and local request constants from `generate.py`. Accept explicit everyday profiles while preserving existing coding defaults and manifest shapes. |
| `attempts.py` — new | Extract `_attempt_fields` and common attempt metadata from `generate.py`. Share response serialization across three benchmarks. |
| `generate.py`, `polyglot.py` | Import extracted helpers. Retain their existing protocol, provider factory and selection behaviour. Avoid a general-purpose benchmark framework. |
| `claude_cli.py`, `claude_stream.py` — latter new | Keep subscription authentication, argv construction and completion parsing in the existing backend. Isolate optional live event consumption and timing in the new module. |
| `stream.py` | Support first non-whitespace answer timing for everyday requests, independently of reasoning. Preserve legacy timing semantics elsewhere. |
| `cli.py` | Register `everyday` and `everyday-review`, with restricted condition choices and explicit load opt-in. |
| `report.py`, `score.py` | Dispatch everyday evidence to its reporter and comparison loader. Refuse everyday runs in the buildhost scoring command. |
| `tests/test_everyday.py`, `tests/test_everyday_load.py`, `tests/test_claude_stream.py` — new | Protocol/scoring/reporting, shared-service safety, and live CLI event tests respectively. |
| `tests/test_unit.py`, `tests/test_claude.py` | Adjust extraction imports and preserve existing provider contracts. |
| `README.md`, `STRUCTURE.md`, `docs/ARCHITECTURE.md`, `docs/DECISIONS.md`, `docs/FEATURES.md`, `docs/GOTCHAS.md` | Document the new execution path and its limitations. |
| `docs/results/YYYY-MM-DD-everyday.md` — new after measurement | Owner-facing findings. Raw responses, review sheets and manifests remain under gitignored `artifacts/`. |

Reuse `runs.py` and `statistics.py` unchanged. Keep the existing `report.py` comparison machinery for binary outcomes. The deliberate tradeoff is a small benchmark-specific loop and reporter, avoiding changes to either coding protocol. Keep each code file below approximately 800 lines.

## Sequence

### S1 — Freeze the everyday workload and scoring — essential

Commit **60 distinct fixtures, ten per family**, plus six separate smoke fixtures, one per family. Freeze the reference answers before inference. Use synthetic names, plausible dates, fictional organisations, reserved domains and invented amounts. No mailbox connector, mailbox export, private documents or real voice transcripts.

Include straightforward cases, distractors, missing information, corrections, ambiguous requests and instructions embedded in source material. Keep inputs predominantly 100–600 tokens, with some longer documents up to approximately 1,500 tokens. Include explicit reference dates and time zones where interpretation depends on them.

| Family | Ten measured items | Primary pass rule | Additional measurement |
|---|---|---|---|
| Email triage | Urgent requests, routine action, FYI, automated notices, unwanted mail | Exact folder and priority from a frozen taxonomy | Label accuracy, missed urgent items |
| Summarisation | Five mail threads and five short documents | At most 60 words, all mandatory facts, correct action and deadline, no invented claims | Fact coverage, unsupported claims |
| Tagging | Ten messages or notes requiring one or more topical tags | Exact unordered tag set | Micro-F1 and per-label errors |
| Extraction | Invoices, appointments, receipts, changed dates, missing fields | Valid schema and exact normalized values, including explicit nulls | Field precision, recall and F1 |
| Document Q&A | Seven answerable and three deliberately unanswerable questions | Accepted normalized answer or correct abstention | Unsupported-answer rate |
| Voice replies | Short contextual requests, confirmations, corrections and clarification | At most 25 words, correct intent and essential fact, no invented action | Brevity, unnecessary elaboration, false confirmations |

Normalize case and whitespace where semantically harmless. Specify ISO dates, decimal amounts and currency explicitly. Reject malformed structures, duplicate keys and unexpected fields. A truncated or empty answer fails even if some fields are recoverable.

For summaries and voice, automate length and required literal checks. Export remaining responses with source and frozen rubric in shuffled, model-blind order for a human reviewer. Record individual criterion decisions and a brief failure reason. Bind imported reviews to response hashes. Missing reviews remain incomplete.

**No LLM judge.** The initial human review costs no model calls and avoids making Claude the arbiter of its own comparison. The tradeoff is reviewer time and some subjective judgment. Keep review decisions as replayable evidence.

### S2 — Add five comparable inference conditions — essential

Extract the existing local backend and attempt serialization first. Update `generate.py` and `polyglot.py` callers without changing their request parameters, then add `codebench everyday`.

Use identical user prompts, one response per item, no repairs, tools or conversational carry-over. Require short, task-appropriate outputs. Use a neutral everyday system instruction on Claude in place of the current programming-specific instruction.

| Condition | Provider and request settings | Measured calls |
|---|---|---:|
| `qwen-off` | Local, `enable_thinking=false`, `reasoning_effort=off` | 120 |
| `qwen-low` | Local, `enable_thinking=true`, `reasoning_effort=low` | 120 |
| `qwen-high` | Local, `enable_thinking=true`, `reasoning_effort=high` | 120 |
| `haiku` | Subscription `claude -p`, `claude-haiku-5-5`, effort low | 120 |
| `sonnet` | Subscription `claude -p`, `claude-sonnet-5-5`, effort low | 120 |

Run **two independent trials per item**. Ten distinct items per family is intentionally a screening sample. Two trials expose obvious instability without substantially increasing subscription use. Never select the better output.

For Qwen, send both controls inside `chat_template_kwargs` on every request. The saved gpubox template in the polyglot worktree confirms these compatible pairs. Hold sampling constant across all three conditions at temperature 0.7, top-p 0.8, top-k 20, min-p 0, presence penalty 0 and repetition penalty 1.0. Use a shared 2,048-token completion limit including reasoning, a 60-second deadline and zero retries.

This measures practical short-task performance within a common budget. High effort may truncate, and that is a meaningful finding for this use case. It does leave the vendor's preferred high-effort sampling unexplored.

Use the existing two-second gap and one request in flight. Run conditions serially at normal process priority. Use a frozen shuffled order per trial shared across conditions, reversing condition order between trials where practical. Record actual timestamps and idle intervals.

For Claude, preserve `subscription_env`, isolated temporary working directory, disabled tools and session persistence, process-tree timeout and paid-variable removal. Verify the pinned models and effort in smoke. Both models support low effort according to [Claude Code model configuration](https://code.claude.com/docs/en/model-config). Refuse substitution or paid fallback.

Add opt-in `--output-format stream-json --verbose --include-partial-messages` for everyday Claude requests, following [Claude Code streaming documentation](https://code.claude.com/docs/en/headless). Consume events while the process runs, drain stderr safely, and time the first main-response non-whitespace `text_delta`. Parse the final `result` through the existing usage and cost conversion. Preserve the buffered JSON path and two-argument `build_command` behaviour for existing callers, including `claude_debug.py`.

If live partial events are unavailable, retain null TTFT and explicitly identify the missing comparison. Never estimate it from total latency.

**Evidence and resume.** Use `open_run`, `trial_dirs`, append-only `attempts.jsonl` and per-trial `verdicts.jsonl`. Save raw final text, status, prompt hash, provider and served identity, token usage, finish reason, timings and review reference. No reasoning text or raw CLI event stream is needed.

Include fixture digest, scoring revision, ordered selection digest, prompt revision, sampling, load settings, endpoint, provider version and requested effort in fingerprinted fields. `runs.py` excludes top-level task IDs and scorer metadata from its fingerprint, so put protocol-critical information inside `dataset`, `prompt_template` or `params`.

Abort on transport failure, preserve earlier attempts and resume missing work under the same fingerprint. Keep infrastructure errors separate from wrong answers and expose both.

### S3 — Measure voice contention safely — essential

Add a dedicated `voice-load` suite using the ten voice and ten summary fixtures, with two trials each. Test **Qwen off only** under two matched conditions.

| Condition | Requests per trial | Purpose |
|---|---:|---|
| `idle` | 20, serial | Establish the same-window control |
| `paired` | Ten pairs of one summary and one synthetic voice request | Measure contention in both directions |

This adds 80 local requests. Use the same inputs, settings and pairing in both conditions. Alternate control and loaded order across trials. Start the summary first and issue the voice request during its generation. Record monotonic request start/end times, overlap duration and observed active-slot counts. An unobserved overlap is inconclusive and cannot support a loaded result.

**Service protection**

- Arrange an idle window with Skippy, away from the 06:00 CT restart. The owner's voice service stays available.
- Read `/health` and `/slots` before starting and between pairs. Use `is_processing` for activity. The saved slot snapshot retains task IDs and prompt counts when idle.
- Proceed only when all four slots are idle. Bound benchmark concurrency to **two total**, leaving two slots available. No sustained background generator.
- Restrict each concurrent request to approximately 1,500 input tokens and 2,048 generated tokens. The aggregate planned demand remains below 8,000 tokens in the shared 32,768 pool.
- Poll occupancy conservatively during each pair. Stop issuing work on unexpected activity, unavailable telemetry, queueing, context errors, operator request or a voice TTFT above five seconds. Cancel only benchmark-owned streams where possible.
- Leave at least two seconds between completed pairs. Store only timestamps and numeric occupancy, never other clients' prompts or slot dumps.
- Never restart, reconfigure, reserve or clear slots. No requests through the actual voice assistant.

`docs/DECISIONS.md` currently mandates one in-flight request. Record this narrowly scoped exception for the explicitly selected load suite. All other paths remain serial. If a coordinated window is unavailable, report the contention test as pending and retain the idle results.

Occupancy checks cannot guarantee that real voice traffic will stay absent. The bounded experiment measures synthetic contention and cannot establish a production service guarantee.

### S4 — Produce the reliability and speed decision table — essential

Extend `report.py` dispatch, including `load_outcomes`, `build_report`, `_describe` and matching checks. `score.py` must refuse everyday manifests before invoking buildhost. Retain legacy HumanEval+ handling.

Use the existing `codebench compare` with **Qwen off minus Haiku** as the predeclared primary contrast. Keep the other conditions in the comparison and existing Bonferroni-adjusted intervals. Reject mismatched fixtures, suites, protocol revisions, scoring revisions, trial counts and incomplete verdicts. Compare the two load runs separately.

For each family and condition report:

- Coverage, correct/attempted, mean per-item pass rate, 95% task-clustered bootstrap CI using the existing 10,000 resamples, and items passing both trials.
- Format errors, truncations, infrastructure failures, critical errors and representative failed fixture IDs.
- Primary binary outcomes for paired comparison. Keep field and label F1 separate from binary bootstrap inputs.
- Timing medians and nearest-rank p95 with observation counts. Report cold first requests and missing measurements explicitly.

| Metric | Definition |
|---|---|
| Answer TTFT, ms | Monotonic request start to the first non-whitespace answer text received by the client. Include CLI startup for Claude. |
| Reasoning TTFT, ms | Start to first reasoning delta where available. Never substitute this for answer TTFT. |
| Total latency, s/item | Request start to completed usable response or terminal outcome, including queueing and CLI overhead, excluding campaign gaps and scoring. |
| Client tok/s | Provider-reported completion tokens divided by total request latency. Includes reasoning tokens when reported. |
| Server decode tok/s | llama-server `predicted_per_second` when supplied. Missing values remain `n/a`. |
| Load effect | Loaded versus idle median and p95 TTFT and total latency, absolute difference and ratio, separately for voice and summaries. |

Include latency distributions for completed calls and separately expose deadlines and responses with no visible answer. Count those as missed latency targets. Different tokenizers, hidden reasoning and CLI startup make wall-clock responsiveness the primary comparison.

**Predeclare the verdict rubric before running.**

| Family | Minimum quality | Speed requirement |
|---|---|---|
| Triage | 19/20, zero missed urgent items | p95 total ≤5 s |
| Summarisation | 18/20, zero invented material facts | p95 total ≤12 s |
| Tagging | 18/20, micro-F1 ≥0.95 | p95 total ≤5 s |
| Extraction | 19/20, field F1 ≥0.98, zero incorrect amounts or dates | p95 total ≤5 s |
| Document Q&A | 18/20, zero unsupported answers on unanswerable items | p95 TTFT ≤3 s and total ≤8 s |
| Voice | 19/20, zero false confirmations | p95 answer TTFT <3 s and total ≤5 s, both idle and paired |

- **Use locally** when quality and speed pass, at least nine distinct items pass both trials, and no critical error or unresolved infrastructure failure occurs.
- **Use with review** when at least 80% pass and no critical error occurs, but the family misses its quality or stability target. Flag slow results separately as suitable only for background work.
- **Prefer Claude or manual handling** below 80%, on a critical error, or where interaction deadlines cannot be met. Recommend Claude only where its own measured evidence supports that recommendation.
- **Insufficient evidence** for incomplete conditions, missing required timing measurements or unverified load overlap.

Choose the fastest qualifying Qwen profile per family. Show its paired quality difference against Haiku and Sonnet. If no local profile qualifies, say so. Small samples support provisional routing decisions, never unattended financial actions, automatic sending or a population-level reliability claim.

## Tests

| Location | Required coverage |
|---|---|
| `tests/test_everyday.py` | Fixture counts and unique IDs, stable selection, answer-key exclusion, malformed output, date/currency normalization, null handling, tag F1, correct abstention, critical failures, review hash binding and missing reviews. |
| `tests/test_everyday.py` | Dry-run isolation, five-condition restrictions, exact request controls, fingerprint mismatch before writes, partial-trial resume, completed-run idempotence, no repairs and no buildhost dispatch. |
| `tests/test_everyday.py` | Distinct condition labels, paired matching, task-clustered outcomes, fractional metrics kept separate, p95 boundaries, null timings, incomplete evidence and verdict thresholds. |
| `tests/test_everyday_load.py` | Busy, unavailable and malformed slot telemetry, stale idle task IDs, two-request maximum, aggregate context bounds, foreign activity, cancellation, actual overlap detection and safety stop. |
| `tests/test_claude_stream.py` | Timed incremental event consumption, reasoning and whitespace ignored, final usage and attribution, no partial events, failed CLI, stderr pressure, timeout and descendant cleanup. |
| `tests/test_unit.py`, `tests/test_claude.py` | Existing coding request kwargs, legacy manifest compatibility, subscription environment stripping and unchanged buffered CLI behaviour. |

Use simulated clients and clocks for unit tests only. Acceptance evidence comes from actual model responses to the frozen synthetic benchmark.

## Verification

The implementer must run the documented fast gate from the repository root.

1. `uv sync`
2. `uv run ruff check .`
3. `uv run ruff format --check .`
4. `uv run vulture`
5. `uv run pytest -m "not sandbox"`

Verify the proposed CLI with `uv run codebench everyday --suite full --condition qwen-off --samples 2 --dry-run`. It must print the chosen IDs, prompt sizes, settings and request count without contacting either provider.

Run six smoke fixtures once per condition in separate run directories. Inspect actual served identities, thinking behaviour, event timing, prompt isolation and usage before estimating the remaining campaign again. Record Claude weekly-pool readings immediately before and after its runs.

For the measured campaign, use `uv run codebench everyday --suite full --condition qwen-off --samples 2 --run-id everyday-qwen-off` and repeat with the other four condition names. Run the separate load suite only in the coordinated window using `--suite voice-load --condition qwen-off --load idle` and `--load paired`, with two samples and distinct run IDs.

Export, complete and import the blinded reviews through `codebench everyday-review`. Regenerate each `codebench report` and run `uv run codebench compare artifacts/everyday-qwen-off artifacts/everyday-haiku artifacts/everyday-qwen-low artifacts/everyday-qwen-high artifacts/everyday-sonnet --out artifacts/everyday-comparison.md`.

**Acceptance**

- Five complete primary runs, 600 scored responses, all six families and all actual timing observations accounted for.
- Two matched load runs, 80 local responses, with 20 verified concurrent pairs or an explicit incomplete load finding.
- Every recommendation traces to fixture IDs, persisted responses, verdicts and timings. Independently inspect representative passes and every critical failure.
- Repeating a finished invocation sends zero requests. Changing effort, prompt, fixture digest, scoring revision or load condition refuses resume.
- Confirm no real mailbox content, paid API requests, gpubox changes, coding reruns or buildhost scoring jobs.
- Regenerate an existing archived coding report and comparison offline to check compatibility. Do not use `run-comparison.ps1`, which launches coding workloads.

No build, test or benchmark was performed during planning.

## Validation

Validation: none (measurement prototype with no claimed improvement or regression fix). The independent reviewer grades blinded qualitative outputs. The published results must distinguish measured outcomes from the planning estimates below.

## Docs

| File | Update |
|---|---|
| `STRUCTURE.md` | Register the new modules, fixtures, tests and everyday trial artifacts under the existing layout. |
| `docs/ARCHITECTURE.md` | Describe the local text-only scoring path, review hand-off, streaming subscription backend and guarded load experiment. Correct the current implication that comparison checks suite identity universally. |
| `docs/DECISIONS.md` | Freeze the two-trial protocol, common sampling, binary rubric, primary comparison and narrowly bounded concurrency exception. |
| `docs/FEATURES.md` | Add everyday screening and the recommendation report. Remove the stale statement that thinking support is pending. |
| `docs/GOTCHAS.md` | Explain the shared KV pool, residual race with voice, CLI startup, synthetic-data limitations, small-sample p95 and missing timings. |
| `README.md` | Document the new command, review workflow, smoke, resume, comparison and safe load procedure separately from coding campaigns. |
| `docs/results/YYYY-MM-DD-everyday.md` | Publish the six recommendations, confidence intervals, measured load degradation, failure examples, usage and run IDs. |

The December 12 thinking result describes an earlier one-slot configuration. Use the December 13 polyglot worktree diagnosis and saved chat template for the current four-slot unified pool. The historical Polyglot decision describes five trials, while the measured subset used three. Preserve that distinction when citing prior results.

## Open questions / assumptions

**Owner decisions**

1. **Reliability thresholds.** Assume the proposed thresholds are acceptable for a provisional screen. Freeze any changes before measured inference.
2. **Voice window.** Assume Skippy can coordinate an idle window and the bounded two-request exception. Without one, leave the shared-load verdict pending.
3. **Review effort.** Assume a human reviewer can grade the blinded summaries and voice replies. No paid or model-based judge is proposed.
4. **Subscription allocation.** Assume approximately one percentage point of weekly capacity is acceptable for planning. Reforecast after smoke and stop before consuming materially more without reviewing the evidence with the owner.

**Risks and limits.** Ten distinct cases per family cannot establish rare-error rates. With twenty observations, nearest-rank p95 is the nineteenth observation and remains unstable. Synthetic fixtures may underrepresent real inbox complexity. The common completion cap may disproportionately penalize high effort. Claude subscription routing and queueing can change independently of model quality. Synthetic overlap does not measure end-to-end speech recognition or speech synthesis.

Docket's filtered read returned `DOCKET_NOT_A_REPO` despite Git recognizing the worktree. No work item was modified or claimed during this plan-only pass. The implementer should restore Docket access and follow the repository's claim and release procedure.

**Summary.** Run 60 everyday tasks twice across three Qwen settings and two inexpensive Claude conditions, then measure the fastest local setting while a synthetic voice request shares gpubox. The deliverable is a six-row recommendation table showing where local processing is useful, how long the owner waits, what can go wrong and when Claude earns its subscription usage. Budget approximately **1½–2 hours of serial inference**, plus human review, with **$0 paid API spend**. The estimates use the existing [thinking-off measurements](docs/results/2026-12-11-qwen4-35b-a3b.md) of 64.1 server tok/s and 556 ms median TTFT, and the [Polyglot measurements](docs/results/2026-12-13-polyglot-subset75.md) of approximately 57 tok/s with thinking. Everyday output lengths remain assumptions until smoke. The prior Claude campaign used 515 calls and approximately 1.536M total tokens while the weekly pool fell two percentage points. Scaling by projected tokens gives approximately 0.36 percentage points and scaling by calls gives 0.98. Neither is a guaranteed subscription conversion.

| Cost/time estimate | Calls including smoke | Estimated input / output tokens | Estimated elapsed time including gaps | Paid API spend / weekly pool |
|---|---:|---:|---:|---|
| Qwen off, expected 55–65 decode tok/s | 126 | 63k / 7.6k | 7–9 min | $0 |
| Qwen low, assumed 250 completion tokens/item at 57 tok/s | 126 | 63k / 31.5k | 14–17 min | $0 |
| Qwen high, assumed 800 completion tokens/item at 57 tok/s | 126 | 63k / 100.8k | 34–39 min | $0 |
| Qwen idle and paired voice experiment | 80 | 40k / 4.8k | 5–10 min, excluding idle-window waits | $0 |
| Haiku 5.5 low, subscription | 126 | 126k / 12.6k | 13–21 min | $0 / approximately 0.18–0.49 pp |
| Sonnet 5.5 low, subscription | 126 | 126k / 12.6k | 13–21 min | $0 / approximately 0.18–0.49 pp |
| **Claude subtotal** | **252** | **252k / 25.2k** | **26–42 min** | **$0 / approximately 0.36–0.98 pp** |
| **Total inference** | **710** | **481k / 169.9k** | **86–117 min** | **$0 / approximately 0.36–0.98 pp** |
| Human review, up to 280 measured prose responses | 0 | 0 | 70–140 min at 15–30 s each | $0 model spend |