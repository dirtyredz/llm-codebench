# Everyday-task benchmark: local qwen4-35b-a3b vs Haiku 5.5 (2026-12-13)

Question (owner): how far can the local model be relied on for everyday work, "especially speed". Scope: 50 synthetic fixtures (5 families x 10; no real mailbox content), frozen references. Conditions: qwen thinking-off x2 trials, qwen thinking-low x2 trials (gpubox, per-request flags, 2048-token cap incl. reasoning, temp 0.7), Haiku 5.5 via `claude -p` x1 (subscription, $0 API). Summaries graded by a fixed-rubric Sonnet 5.5 grader (blind, one call per answer, hash in manifest); other families graded deterministically. Plan: docs/plans/local-qwen-everyday-bench.md. Raw runs: artifacts/everyday-{qwen-off,qwen-low,haiku}.

## Findings (read with the caveats)

- **Speed is not the problem for qwen on short tasks; it is the opposite of the coding result.** Thinking off: median 0.9 s total, answer TTFT 573 ms median / 739 ms p95, p95 total 2.2 s, no truncations. Thinking low: median 2.1 s but p95 10.9 s and max 18.7 s (answer TTFT p95 9.3 s): occasional long reasoning. Haiku through `claude -p`: median 6.5 s, p95 13.5 s (includes CLI start-up; TTFT not measured).
- **Quality (pass counts; qwen out of 20 = 10 items x 2 trials, Haiku out of 10):** triage 18 / 17 / 9; summary 11 / 15 / 7; tagging 13 / 20 / 6; extraction 18 / 18 / 9; Q&A 20 / 19 / 10 (qwen-off / qwen-low / Haiku). Critical errors: qwen-off 3 (1 invented summary claim, 2 flagged "wrong amount/date" on extract-02 (a derived due date, not a wrong amount), same item both trials), qwen-low 4 (1 summary, 2 extract-02, 1 unsupported Q&A answer qa-10), Haiku 0.
- **Verdict tiers (fixed rubric, as computed by the report):** qwen-off USE for Q&A, USE WITH REVIEW for triage, AVOID for summary, tagging and extraction; qwen-low USE for tagging, USE WITH REVIEW for triage, AVOID for summary, extraction and Q&A; Haiku USE for Q&A, USE WITH REVIEW for triage and extraction, AVOID for summary and tagging. **Validator corrections (see below):** qwen-low Q&A is AVOID only because of one critical flag (qa-10) the validator judged unjustified; without it it meets every USE condition (19/20, 9/10 items passing both trials, p95 1.5 s). Haiku Q&A "USE" is not supportable under the rubric: Haiku answer TTFT was never measured and its p95 total 16.3 s exceeds the 8 s limit, so read it as USE WITH REVIEW (slow) at best.
- **Per-family median total latency (s), recomputed independently:**

| Family | qwen-off | qwen-low | Haiku |
|---|---|---|---|
| triage | 0.91 | 1.10 | 5.18 |
| summary | 2.03 | 4.66 | 8.85 |
| tagging | 0.75 | 2.20 | 6.53 |
| extraction | 1.65 | 2.27 | 7.72 |
| Q&A | 0.68 | 0.90 | 11.10 |

(p95 per family is in the full report below; qwen-low tagging p95 4.05 s, max 4.30 s.)
- **Practical reading (corrected after validation):** with thinking off, qwen answers short tasks in about 0.7-2 s median; with thinking low the median is 0.9-4.7 s and the tail is longer (p95 up to 10.9 s pooled), so "sub-second to about 2 s" holds for thinking-off only. Against Haiku it is "not worse on this sample" for short Q&A, triage and low-thinking tagging (Haiku n=10 per family; Haiku also failed extract-09 and both providers fail summaries), free and private. The data does not show qwen is untrustworthy on amounts: no amount was wrong in any condition; qwen's only failed extraction fixture (extract-02) is a due date qwen inferred from "Net 30" where the frozen reference says null. Summary failures (all conditions) are mostly the 60-word limit (7 of 9 qwen-off, 2 of 5 qwen-low, 3 of 3 Haiku), not wrong content; whether qwen summaries are reliable is inconclusive.

## Independent validation (Opus validator, 2026-12-13; report docs/results/2026-12-13-everyday-validator-report.md, no model calls)

- All published pass counts, critical counts, p95 latencies and the speed table reproduce from the raw attempts and verdicts (rounding only).
- Critical flags traced to responses: qwen-off summary-04, qwen-low summary-02 and qwen-low qa-10 are NOT justified criticals (correct date inferred from context; minor phrasing; "Not yet decided - no trainer has been chosen" is supported by the document but missed the exact "NOT IN DOCUMENT" wording: a plain fail at most). extract-02 (4 qwen runs) is critical only by the letter of the rule. So the critical-error counts above overstate real hallucinations: effectively 0 genuine wrong-amount or invented-fact errors were found.
- 8 passes and 11 failures spot-checked by hand across all families and conditions: every grading verdict is right against its reference, though some references are arguable (triage-04, triage-06). 8 of 11 tagging failures are one extra "scheduling" tag. Blinded read of 8 summaries: agreed with the grader on all 8.
- Add qa-10 to the fixture audit (dk-100f5eae).

## Caveats (important: do not over-read)

- Haiku was run once (10 items per family), qwen twice: Haiku pass counts are out of 10 and its intervals are wide; Haiku tagging 6/10 and qwen-off tagging 13/20 vs qwen-low 20/20 are suspiciously inconsistent and suggest the tag-set exact-match rule and some fixtures are strict (the build notes already flagged strict string matching); the same items fail across conditions (extract-02, triage-04, summary-03/06/10, tagging-02/04/06), so a share of the failures is likely fixture/reference strictness, not model weakness. A fixture audit of those items should come before quoting percentages.
- Fixtures are short (longest about 450 words); no long-document cases. Haiku latency includes CLI start-up and is not comparable to qwen's streamed answer TTFT; tok/s (client) is crude for short outputs.
- The Sonnet grader is one model grading others' summaries with an effort-low rubric; not validated against a human.
- Voice replies / voice load were dropped from scope (separate local-llm lead).
- Run 6:11:54 PM to 6:40:08 PM CT on 2026-12-13 (log timestamps; smoke 6:11-6:14, full runs and grading to 6:40), in a window Skippy cleared with the voice comparison cancelled; all runs completed with no errors or truncations.

## Suspect fixtures (failures that repeat across conditions, plus qa-10 which failed in qwen-low only; audit pending)

- Failed in all three conditions: summary-10.
- Failed in both qwen conditions (and qa-10 for qwen-low): extract-02 (grader-flagged critical "wrong amount/date": an inferred due date, not a wrong amount; 2 of 2 trials each), triage-04, summary-03, summary-09.
- Failed in qwen-off and Haiku: summary-06, tagging-02, tagging-04, tagging-06.
These are the first candidates for an over-strict or wrong frozen reference (e.g. exact whole-string match for extraction, exact tag-set match). Filed as a Docket audit item; no percentages from this run should be quoted until it is done.

## Full report


- qwen-off [everyday-qwen-off]: local qwen4-35b-a3b, suite full, 2 trial(s), dataset everyday-fixtures@aa140b53d7ee, prompt everyday-prompt-v1/everyday-scoring-v1, grader claude-sonnet-5-5 eacc2e323588
- qwen-low [everyday-qwen-low]: local qwen4-35b-a3b, suite full, 2 trial(s), dataset everyday-fixtures@aa140b53d7ee, prompt everyday-prompt-v1/everyday-scoring-v1, grader claude-sonnet-5-5 eacc2e323588
- haiku [everyday-haiku]: claude-cli claude-haiku-5-5, suite full, 1 trial(s), dataset everyday-fixtures@aa140b53d7ee, prompt everyday-prompt-v1/everyday-scoring-v1, grader claude-sonnet-5-5 eacc2e323588

## Quality and verdict per family

| Family | Condition | Passed | Critical | Items passing every trial | F1 | p95 total s | p95 answer TTFT ms | Verdict |
|---|---|---|---|---|---|---|---|---|
| triage | qwen-off [everyday-qwen-off] | 18/20 | 0 (missed urgent) | 9/10 | n/a | 0.9 | 657 | USE WITH REVIEW |
| triage | qwen-low [everyday-qwen-low] | 17/20 | 0 (missed urgent) | 8/10 | n/a | 2.2 | 2076 | USE WITH REVIEW |
| triage | haiku [everyday-haiku] | 9/10 | 0 (missed urgent) | 9/10 | n/a | 10.4 | n/a | USE WITH REVIEW (slow: background only) |
| summary | qwen-off [everyday-qwen-off] | 11/20 | 1 (invented claim) | 4/10 | n/a | 2.7 | 763 | AVOID |
| summary | qwen-low [everyday-qwen-low] | 15/20 | 1 (invented claim) | 6/10 | n/a | 15.8 | 13974 | AVOID |
| summary | haiku [everyday-haiku] | 7/10 | 0 (invented claim) | 7/10 | n/a | 13.5 | n/a | AVOID |
| tagging | qwen-off [everyday-qwen-off] | 13/20 | 0 (-) | 6/10 | 0.911 | 0.8 | 595 | AVOID |
| tagging | qwen-low [everyday-qwen-low] | 20/20 | 0 (-) | 10/10 | 1.000 | 4.0 | 3967 | USE |
| tagging | haiku [everyday-haiku] | 6/10 | 0 (-) | 6/10 | 0.900 | 12.6 | n/a | AVOID |
| extraction | qwen-off [everyday-qwen-off] | 18/20 | 2 (wrong amount/date) | 9/10 | 0.988 | 1.9 | 739 | AVOID |
| extraction | qwen-low [everyday-qwen-low] | 18/20 | 2 (wrong amount/date) | 9/10 | 0.988 | 4.6 | 3540 | AVOID |
| extraction | haiku [everyday-haiku] | 9/10 | 0 (wrong amount/date) | 9/10 | 0.987 | 14.5 | n/a | USE WITH REVIEW (slow: background only) |
| qa | qwen-off [everyday-qwen-off] | 20/20 | 0 (unsupported answer) | 10/10 | n/a | 0.9 | 585 | USE |
| qa | qwen-low [everyday-qwen-low] | 19/20 | 1 (unsupported answer) | 9/10 | n/a | 1.5 | 1159 | AVOID [SUPERSEDED: only because of the qa-10 flag the validator judged unjustified; otherwise meets USE] |
| qa | haiku [everyday-haiku] | 10/10 | 0 (unsupported answer) | 10/10 | n/a | 16.3 | n/a | USE (slow: background only) [SUPERSEDED: not supportable under the rubric, read as USE WITH REVIEW (slow); see Validator corrections] |

## Speed per condition (all families)

| Condition | Answers | Answer TTFT ms median / p95 / max | Total latency s median / p95 / max | Median tok/s (client) | Truncated | Errors |
|---|---|---|---|---|---|---|
| qwen-off [everyday-qwen-off] | 100 | 573 / 739 / 1574 | 0.9 / 2.2 / 4.0 | 22.3 | 0 | 0 |
| qwen-low [everyday-qwen-low] | 100 | 1390 / 9308 / 17196 | 2.1 / 10.9 / 18.7 | 40.3 | 0 | 0 |
| haiku [everyday-haiku] | 50 | n/a | 6.5 / 13.5 / 16.3 | 10.6 | 0 | 0 |

## Notes

- Failed items in triage / qwen-off [everyday-qwen-off]: triage-04
- Failed items in triage / qwen-low [everyday-qwen-low]: triage-04, triage-06
- Failed items in triage / haiku [everyday-haiku]: triage-09
- Critical in summary / qwen-off [everyday-qwen-off]: summary-04 (trial 1)
- Failed items in summary / qwen-off [everyday-qwen-off]: summary-03, summary-04, summary-06, summary-08, summary-09, summary-10
- Critical in summary / qwen-low [everyday-qwen-low]: summary-02 (trial 2)
- Failed items in summary / qwen-low [everyday-qwen-low]: summary-02, summary-03, summary-09, summary-10
- Failed items in summary / haiku [everyday-haiku]: summary-05, summary-06, summary-10
- Failed items in tagging / qwen-off [everyday-qwen-off]: tagging-02, tagging-04, tagging-06, tagging-09
- Failed items in tagging / haiku [everyday-haiku]: tagging-02, tagging-03, tagging-04, tagging-06
- Critical in extraction / qwen-off [everyday-qwen-off]: extract-02 (trial 1), extract-02 (trial 2)
- Failed items in extraction / qwen-off [everyday-qwen-off]: extract-02
- Critical in extraction / qwen-low [everyday-qwen-low]: extract-02 (trial 1), extract-02 (trial 2)
- Failed items in extraction / qwen-low [everyday-qwen-low]: extract-02
- Failed items in extraction / haiku [everyday-haiku]: extract-09
- Critical in qa / qwen-low [everyday-qwen-low]: qa-10 (trial 1)
- Failed items in qa / qwen-low [everyday-qwen-low]: qa-10
- haiku [everyday-haiku]: answer TTFT n/a (claude -p returns the buffered answer; live-event timing was deferred), so its Q&A verdict uses total latency only. Total latency includes CLI start-up.

Verdict rubric (fixed before measurement): minimum pass fraction triage 0.95, summary 0.90, tagging 0.90 (micro-F1 >= 0.95), extraction 0.95 (field F1 >= 0.98), Q&A 0.90; p95 total <= 5 s (12 s summaries, 8 s Q&A, Q&A p95 answer TTFT <= 3 s); USE also needs 90% of items passing every trial; any critical error or < 80% pass = AVOID.
