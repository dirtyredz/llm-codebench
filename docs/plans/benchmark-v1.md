## Owner asks (verbatim)

| # | Owner's words (verbatim, with source) | Slice | Real-data acceptance check | Status |
|---|---|---|---|---|
| 1 | "i want a project created speicifally for testing locall llms programming abilities" (owner, 12-11) | S1–S4 | Actual gpubox completions pass through sandboxed benchmark tests; report shows measured correctness and timing, with Claude comparison after approval. | kept |

**Needs owner OK:** implementation approval required by `CLAUDE.md`; paid Claude requests require separate approval of the estimate and budget below.

## Chosen scope

Mode: prototype. Weighed Astra's draft against the Astra trimmer's cut list (.tmp, 2026-12-11). Everything below the Sequence section is the draft; where it conflicts with this section, this section wins.

**Build (v1):**
- S1 kept, narrowed: Python + `uv` + unchanged EvalPlus HumanEval+. First check that Linux Docker works on devpc, else buildhost; if neither does, stop and tell the owner (installing Docker/WSL2 is a machine change, needs OK). Check whether EvalPlus's upstream Docker image meets the offline, no-network, non-root run before writing a custom Dockerfile. Keep the isolation settings and their tests (the trimmer shows plain EvalPlus subprocess execution is not a sandbox).
- S2 kept: one thin official-SDK call to gpubox (one in flight, 2 s gap, 2048 output tokens, temperature 0, thinking off, no retries), with TTFT, latency and tok/s capture. No provider abstraction.
- S3 kept: 10-task smoke (labelled a subset), then all 164 tasks. Artifacts: `manifest.json`, `attempts.jsonl`, `samples.jsonl`, untouched evaluator output, `report.md` joined by task ID. Full-denominator accounting and incomplete-run labelling stay.
- Layout: about 3 modules (generate+CLI, sandbox score, report) and 2 test files (unit, sandbox integration), not the draft's 8 modules and 4 test files.
- S4 reduced: report shows Claude as "pending owner approval", plus the matching protocol, a cost estimate and the approval gate. No runnable Claude adapter.

**Cut:** `configs/benchmark.toml` (explicit recorded defaults and CLI args), `summary.json`, rewriting verdicts into attempt records, provider interface, further benchmark survey.

**Deferred to Docket (follow-ups, not v1):** runnable Claude adapter with budget enforcement (after owner approval), local thinking off/on variant, MBPP+, agent/repo bug-fix and multi-file tasks (Aider polyglot or Inspect), other models/quantizations (needs the local-llm project to serve them), resource-profile tuning and other hardening, living-doc expansion beyond README and STRUCTURE.

**Owner asks:** row 1 is served unchanged: the benchmark, the local model's measured result, and the Claude comparison once the owner approves the paid run. Nothing narrowed.

**Needs owner OK before building:** (1) this plan; (2) installing Docker/WSL2 if neither host has it; (3) separately, the paid Claude baseline. The draft's model (`claude-sonnet-5-5`), prices ($2/$10 per million tokens) and total (about $3.77, proposed $5 ceiling) are unverified and must be re-checked before the owner sees a final number.

## Goal

Create a small, repeatable benchmark of the currently served local model’s Python programming ability, using existing tests and scoring, with an explicitly approved Claude baseline. First deliver a scored 10-task smoke test, then the full 164-task suite.

Diagnosis: none (new benchmark project; no reported regression).

## Placement

Use Python with `uv` and **EvalPlus**, avoiding a second Node orchestration layer. Existing repository documents describe planning accurately; architecture, decisions, and gotchas are placeholders. No application callers or extractions exist.

| New or changed path | Responsibility and placement |
|---|---|
| `pyproject.toml`, `uv.lock`, `.gitignore` | Package, locked dependencies, console entry point, exclusion of credentials and generated artifacts. |
| `src/llm_codebench/cli.py` | Argument parsing and command dispatch only. |
| `src/llm_codebench/tasks.py` | Pinned dataset loading, fixed subsets, task prompt preparation and provenance. |
| `src/llm_codebench/providers/local.py` | Official OpenAI SDK transport to llama-server, streaming measurements and request-level thinking setting. |
| `src/llm_codebench/providers/claude.py` | Official Anthropic SDK transport and approved request/cost limits. |
| `src/llm_codebench/generate.py` | Sequential attempts, bounded requests, raw responses and attempt journal; invokes upstream sanitization. |
| `src/llm_codebench/score.py` | Launch isolated Docker scoring using unchanged EvalPlus evaluator. |
| `src/llm_codebench/report.py` | Join attempts with evaluator results; produce summary JSON and one Markdown comparison table. |
| `configs/benchmark.toml` | Endpoint, model, generation limits, suite IDs and resource settings. |
| `sandbox/Dockerfile` | Pinned Linux scoring environment with dependencies and benchmark data available offline. |
| `tests/test_tasks.py`, `tests/test_generation.py`, `tests/test_scoring.py`, `tests/test_report.py` | Dataset separation, request controls, isolation and reporting integrity. |
| `artifacts/<run-id>/` | Ignored runtime artifacts: manifest, attempts, samples, evaluator output, summary and report. |
| `docs/plans/benchmark-v1.md`, `README.md`, living docs below | Plan, operating instructions and architectural record. |

Add these homes to `STRUCTURE.md` before implementation. Keep each code file below approximately 800 lines; split by responsibility if necessary. No dashboard, database, plugin registry or generalized agent framework.

## Sequence

1. **S1 — essential: establish dependencies, task source and execution boundary.**
   - After plan approval, establish the Git worktree; run `docket guide` before the first item write, then use `dk` to create/claim implementation work. Do not invent item IDs.
   - Choose EvalPlus’s **HumanEval+**: fixed tasks `HumanEval/0` through `HumanEval/9` for smoke; all 164 for full evaluation. Smoke measures integration and must be labeled a subset.
   - Pin the harness revision, dependency lock, dataset bytes/hash and scoring image digest. Keep source licenses and attribution.
   - Survey and adoption decision:

   | Source | Size and license | Setup / execution needs | Exposure risk and disposition |
   |---|---|---|---|
   | [HumanEval](https://github.com/openai/human-eval) / [HumanEval+](https://huggingface.co/datasets/evalplus/humanevalplus) | 164 Python tasks; original MIT, Plus dataset Apache-2.0 | Low; Python and Linux Docker | Widely exposed; expanded tests improve checking, not contamination resistance. **V1.** |
   | [MBPP+](https://huggingface.co/datasets/evalplus/mbppplus) | 378; Apache-2.0 dataset, retain upstream notices | Low; same evaluator | Widely exposed elementary tasks. Later breadth. |
   | [LiveCodeBench](https://github.com/LiveCodeBench/LiveCodeBench) | Versioned; v1 400, v6 1,055; MIT harness; [dataset licensing metadata](https://huggingface.co/datasets/livecodebench/code_generation_lite) is inconsistent | Medium; pinned Python dependencies and isolated test runner | Date windows help only with known training cutoffs. Resolve dataset terms before adoption. |
   | [BigCodeBench](https://github.com/bigcode-project/bigcodebench) | 1,140; Hard subset 148; Apache-2.0 harness and dataset | Medium/high; many libraries; explicitly choose local container evaluation | Static public tasks. Later library-use coverage. |
   | [Aider polyglot](https://aider.chat/docs/leaderboards/) | 225 exercises, six languages; Apache-2.0 harness; [exercise licenses](https://github.com/Aider-AI/polyglot-benchmark) follow upstream tracks | High; Docker, six toolchains, pinned agent and turn limits | Public exercises; measures agent plus model. Later editing coverage; distinguish first-attempt from repair scores. |
   | [SWE-bench Lite / Verified](https://www.swebench.com/SWE-bench/faq/) | 300 / 500 issues; MIT harness, individual repository licenses | Highest; repository images, storage, agent and patch execution | Public historical issues/fixes; “Verified” does not mean uncontaminated. Later repository bug fixing. |

   - [EvalPlus](https://github.com/evalplus/evalplus) provides the smallest correctness-focused fit. [Inspect AI](https://inspect.aisi.org.uk/providers.html) is a later option for agent workflows; its existing HumanEval integration would need additional work for Plus tests. [lm-eval-harness](https://github.com/EleutherAI/lm-evaluation-harness) and [BigCode’s harness](https://github.com/bigcode-project/bigcode-evaluation-harness) provide broader infrastructure than this prototype needs.
   - Prefer devpc if Linux Docker already works; otherwise inspect buildhost through `ssh buildhost`. Windows alone does not establish readiness: verify WSL2, virtualization and Docker prerequisites. WSL alone is not the sandbox. If neither host qualifies, stop before executing generated code. [Docker Windows requirements](https://docs.docker.com/desktop/setup/install/windows-install/)
   - Scoring container: no network, credentials, Docker socket or repository mount; non-root, dropped capabilities, read-only root, writable temporary/cache space and dedicated output directory. Start with 2 CPUs, 4 GiB RAM, 128 PIDs, one evaluator worker and a bounded outer timeout.
   - Acceptance: pinned real tasks load; isolated EvalPlus executes its upstream reference checks successfully. No model requests yet.

2. **S2 — essential: complete the local 10-task vertical slice.**
   - Available now, per brief: `qwen4-35b-a3b`, UD-IQ4_NL, 35B MoE/A3B, context 32,768, at `http://192.0.2.10:8080/v1/chat/completions`. Four server slots do not authorize four concurrent benchmark requests.
   - Use one in-flight request, two seconds between requests, 2,048 output tokens, local temperature zero, thinking explicitly off, 180-second request deadline and no automatic retries. Abort on transport failure; preserve completed attempts.
   - Never restart, reconfigure or execute code on gpubox. Host orchestration only calls its HTTP endpoint. Record shared voice-workload conditions; do not schedule concurrent stress traffic.
   - Import EvalPlus dataset and sanitizer APIs; retain its evaluator. Use one shared, versioned prompt template for local and Claude. Copy only the small upstream instruction template with provenance, since it has no exported formatter. A thin SDK adapter is justified because the stock provider omits streaming telemetry and thinking kwargs. [Generation source](https://github.com/evalplus/evalplus/blob/master/evalplus/codegen.py), [provider source](https://github.com/evalplus/evalplus/blob/master/evalplus/provider/openai.py)
   - Send task prompts only: never canonical solutions or withheld tests. “Hidden” means withheld from this request; benchmark tests remain publicly available.
   - For smoke scoring, write the exact 10-task dataset subset and set `HUMANEVAL_OVERRIDE_PATH` before starting the evaluator. Its loaded task set must match samples; do not bypass completeness checks or pad missing tasks. Hash actual dataset bytes rather than trusting the version flag alone. [Dataset loader](https://github.com/evalplus/evalplus/blob/master/evalplus/data/humaneval.py)
   - Preserve the existing `local-llm/scripts/benchmark/coding-probe.mjs` unchanged. It supplies protocol context, not scored benchmark tasks; its host file-reading tool is not a sandbox.
   - Acceptance: ten real model responses become ten scored attempts and an owner-readable table, traceable to raw responses and evaluator output.

3. **S3 — essential: full-suite scoring and reproducible reporting.**
   - Run all 164 tasks once after smoke succeeds. No test feedback, repair turns or best-of-N selection. Keep the smoke run separate.
   - Primary score: HumanEval+ pass@1, requiring both original and expanded tests. Also show original-test pass@1 and exact passed/total counts.
   - Invalid code, failed assertions and evaluator task timeouts fail. HTTP failures, missing tasks or scorer crashes make the run **incomplete**; show coverage and suppress a complete-suite comparison. Never silently remove failures from the denominator.
   - Record TTFT in milliseconds from request start to first nonempty answer delta; separately record first reasoning delta when present. Record request latency in seconds, provider token counts, output tokens/request-second, and server decode tokens/second when supplied. Missing measurements are `null`, never zero.
   - Keep server decode speed distinct from client throughput. Provider tokenizers differ; tokens/second is contextual, not a normalized cross-model speed ranking.
   - `attempts.jsonl`: schema version, run/task/attempt IDs, model and settings, prompt hash, raw response, sanitized solution, completion/error status, token usage and timings. `samples.jsonl`: upstream `{task_id, solution}` format.
   - `manifest.json`: repository SHA, package/data/image hashes, task IDs, host, endpoint, model/quantization, parameters, UTC times and workload notes. Preserve upstream evaluator output; merge verdicts into final attempt records without erasing raw evidence.
   - `summary.json` and `report.md`: one row per model/variant/suite showing coverage, passed/total, base/Plus pass@1, median TTFT, median latency, throughput, truncations/errors and cost. Claude initially reads **pending owner approval**.
   - Acceptance: all 164 real attempts are accounted for; independently recomputing counts from evaluator output reproduces the report. No minimum model score is required.

4. **S4 — essential: prepare the Claude comparison; paid execution remains gated.**
   - Recommend `claude-sonnet-5-5`, currently $2 per million input tokens and $10 per million output tokens. Use `thinking: between_tools`, effort `high`, no tools; omit unsupported temperature/top-p/top-k settings. Record the provider-setting difference rather than claiming identical sampling. [Official Sonnet documentation](https://platform.claude.com/docs/en/models/sonnet-5-5/overview)
   - At an assumed 600 input and capped 2,048 output tokens/request: 10 smoke requests ≈ **$0.22**; 164 full requests ≈ **$3.56**; separate smoke plus full, 174 requests ≈ **$3.77**, excluding tax.
   - Request owner approval for a **$5 ceiling**. Before sending, refresh pricing and count actual prompt tokens; include maximum remaining output cost in the budget check. Disable automatic retries and stop before exceeding approved request or cost limits.
   - Use identical task IDs, prompt text, output cap, sanitizer and scoring image. Record returned model identity and settings.
   - Acceptance before approval: credentials cannot trigger a paid request without recorded authorization. Acceptance after approval: real Claude completions produce a comparable full-suite row. Budget exhaustion yields an incomplete row.

5. **S5 — optional: thinking variant and later abilities.**
   - First compare local thinking off/on on the same ten tasks using request-level `chat_template_kwargs.enable_thinking`, identical limits and separate rows. Confirm actual protocol behavior; flag unsupported or uncertain activation. Reasoning consumes the output budget; record truncation.
   - Later extend to MBPP+, then agent-driven small-repository bug fixes and multi-file edits. Use existing Aider or Inspect infrastructure with explicit tool/turn budgets and withheld acceptance tests; do not invent an agent loop in v1.
   - Wishlist: owner-selected coder models and alternative quantizations when the local-llm owner makes them available. This project neither assumes additional installed models nor changes gpubox’s loaded model.
   - Tradeoff: v1 measures Python function synthesis; it does not establish repository maintenance, multilingual editing or autonomous tool competence. Public-task contamination limits generalization claims.

## Tests

- `test_tasks.py`: fixed subset membership, dataset hashes and outgoing prompts exclude canonical solutions and expanded test inputs.
- `test_generation.py`: split streaming events, reasoning versus answer timing, missing usage, truncation, bounded failures, one-request concurrency and paid-budget rejection before network activity.
- `test_scoring.py`: genuine Docker checks for disabled networking, denied host access and timeout cleanup; real upstream tasks score through the unchanged evaluator.
- `test_report.py`: missing/duplicate task detection, full-denominator accounting, incomplete-run labeling and agreement with saved evaluator results.
- Protocol fixtures are suitable for unit tests; acceptance requires actual gpubox outputs, and actual Claude outputs only after approval.

## Verification

No builds, model calls or benchmark tests were performed during planning. No repository build/test commands currently exist; implementation must document these proposed commands:

- `uv sync --frozen` and `uv run pytest`.
- `docker version` and `docker info`; verify Linux containers on the selected host.
- `uv run codebench prepare --suite smoke`.
- `uv run codebench generate --provider local --suite smoke --thinking off`.
- `uv run codebench score <run-dir>` and `uv run codebench report <run-dir>`.
- Repeat generation/scoring/reporting with `--suite full` after smoke succeeds.
- Inside the restricted container, use upstream `evalplus.evaluate --dataset humaneval --samples /input/samples.jsonl --parallel 1`, with the matching dataset override and fresh output path.
- Confirm the Markdown table links to evidence and displays Claude as pending until approved. Verify failure handling without extra paid calls.
- Release Docket claims when finished; run `dk check` before any push.

## Validation

Validation: none (new measurement tooling with no claimed model-quality or performance improvement; real-data functional acceptance is specified above).

## Docs

- `STRUCTURE.md`: add source, configuration, sandbox, tests and artifact homes.
- `docs/ARCHITECTURE.md`: HTTP generation outside the isolated EvalPlus execution boundary.
- `docs/DECISIONS.md`: EvalPlus selection, Python stack, pinned data and provider-setting tradeoffs.
- `docs/FEATURES.md`: measured abilities, metrics and explicitly deferred repository/agent capabilities.
- `docs/GOTCHAS.md`: public-task contamination, Windows prerequisites, subset override, missing timing fields, shared GPU and paid-run limits.
- `README.md`: setup, commands, result interpretation and Claude approval procedure.
- `docs/ROADMAP.md`: smoke → full suite → approved baseline → optional broader abilities.

## Open questions / assumptions

- Approve this plan before implementation; approve paid Claude execution separately. Until then, assume no implementation or paid requests are authorized.
- Assume devpc is preferred if Docker is ready; otherwise use buildhost after checking it. Neither machine’s sandbox readiness was established.
- Assume Python-only function evaluation is the first prototype; broader abilities remain later scope.
- Docket listing returned `DOCKET_NOT_A_REPO`; work items could not be inspected or claimed. Establish the Git worktree before implementation tracking.
- Delivery target is `docs/plans/benchmark-v1.md`. This session is read-only, so the file was not written; the orchestrator must save this content.