Validator on Opus (claude-opus-5-5, default effort) · mode compare/trace (measurement claims; no code change under test)

VERDICT: FAIL. Every published number reproduces exactly from the raw data, but two Findings claims do not hold as worded: (1) three of the five distinct critical-error events don't survive a trace, and that changes at least one verdict tier; (2) "sub-second to ~2 s" is false for tagging at low thinking, which the doc recommends.

Plan: docs/plans/local-qwen-everyday-bench.md (its Validation line is "none (measurement prototype)"; this is a trace/recompute check of the results doc). Before SHA: not applicable. After SHA: build fbe3c2a93d42265af1c1e13a8bdd68bd77501300 (from the manifests); repo HEAD e2c696f.
Claims under test: docs/results/2026-12-13-everyday-qwen-vs-haiku.md
Data: ~/projects/.worktrees/llm-codebench/everyday/artifacts/everyday-{qwen-off,qwen-low,haiku}/ (qwen: trial-1 and trial-2 plus the top-level combined files, deduplicated by (task, trial) with no conflicting duplicates; haiku: top-level only). Each attempt's prompt_hash matches its verdict's. 100 / 100 / 50 answers.
No model calls were made. The checks used only the saved artifacts, the frozen fixtures.json and summary_rubric.txt.

## 1. Independent recompute (own script, not the repo's report.py)

The p95 is nearest-rank (ceil(0.95·n)), matching the plan's stated method. Medians use statistics.median.

### Per-family medians table (paste-ready)

| Family | Condition | Passed | Critical (as flagged) | Items passing every trial | Median total s | p95 total s | Max total s | Median answer TTFT ms | p95 answer TTFT ms |
|---|---|---|---|---|---|---|---|---|---|
| triage | qwen-off | 18/20 | 0 | 9/10 | 0.91 | 0.95 | 0.96 | 626 | 657 |
| triage | qwen-low | 17/20 | 0 | 8/10 | 1.10 | 2.24 | 5.13 | 953 | 2076 |
| triage | haiku | 9/10 | 0 | 9/10 | 5.18 | 10.44 | 10.44 | n/a | n/a |
| summary | qwen-off | 11/20 | 1 | 4/10 | 2.03 | 2.72 | 3.99 | 612 | 763 |
| summary | qwen-low | 15/20 | 1 | 6/10 | 4.66 | 15.80 | 18.70 | 2924 | 13974 |
| summary | haiku | 7/10 | 0 | 7/10 | 8.85 | 13.47 | 13.47 | n/a | n/a |
| tagging | qwen-off | 13/20 | 0 | 6/10 | 0.75 | 0.84 | 0.87 | 549 | 595 |
| tagging | qwen-low | 20/20 | 0 | 10/10 | 2.20 | 4.05 | 4.30 | 2091 | 3967 |
| tagging | haiku | 6/10 | 0 | 6/10 | 6.53 | 12.58 | 12.58 | n/a | n/a |
| extraction | qwen-off | 18/20 | 2 | 9/10 | 1.65 | 1.91 | 1.94 | 642 | 739 |
| extraction | qwen-low | 18/20 | 2 | 9/10 | 2.27 | 4.59 | 6.44 | 1378 | 3540 |
| extraction | haiku | 9/10 | 0 | 9/10 | 7.72 | 14.47 | 14.47 | n/a | n/a |
| qa | qwen-off | 20/20 | 0 | 10/10 | 0.68 | 0.90 | 1.67 | 556 | 585 |
| qa | qwen-low | 19/20 | 1 | 9/10 | 0.90 | 1.48 | 2.45 | 821 | 1159 |
| qa | haiku | 10/10 | 0 | 10/10 | 11.10 | 16.28 | 16.28 | n/a | n/a |

Haiku: n=10 per family, so its p95 equals its max. Its latency includes `claude -p` start-up, and TTFT was not recorded.

### Speed per condition

| Condition | Answers | Answer TTFT ms median / p95 / max | Total s median / p95 / max | Median tok/s (client) | Truncated | Errors |
|---|---|---|---|---|---|---|
| qwen-off | 100 | 573 / 739 / 1574 | 0.91 / 2.21 / 3.99 | 22.3 | 0 | 0 |
| qwen-low | 100 | 1390 / 9308 / 17196 | 2.05 / 10.87 / 18.70 | 40.3 | 0 | 0 |
| haiku | 50 | n/a | 6.53 / 13.47 / 16.28 | 10.6 | 0 | 0 |

How many answers finished in total under 1 s / 2 s: qwen-off 60% / 88%; qwen-low 15% / 49%; haiku 0% / 4%.

### Discrepancies against the published tables
- None of substance. Every pass count, critical count, items-every-trial count, p95 total, p95 answer TTFT, F1-gated tier input, failed-item list and speed-table value matches. The only differences are rounding: the published qwen-off max total of 4.0 s is 3.99 s, and the published qwen-low median of 2.1 s is 2.05 s.
- The published family table has no per-family median columns. The table above adds them.
- The run window in the Caveats is consistent with the data: the first smoke attempt started 00:11:57Z (6:11:57 PM CT), and the last Haiku attempt started 00:36:05Z (6:36 PM CT).

## 2. Evidence trace

### 2a. Every critical-error flag (7 flags, 5 distinct events)

| Flag | Response vs reference | Justified? |
|---|---|---|
| qwen-off summary-04 t1 "invented claim" | The summary says "Decision on Friday March 13". The source says "We decide Friday". Today is Fri Mar 6 and the interview is Wed Mar 11, so the next Friday is Mar 13. The grader's own reason concedes the date is "inferred but consistent with the context". All 4 facts were covered in 51 words. | **No.** A correct calendar resolution is not an invented material fact. The same item passed in trial 2. |
| qwen-low summary-02 t2 "invented claim" | Both grader items are phrasing nitpicks. One is "Sam will submit the PO by March 10", where the source has Leila telling Sam to submit by Mar 10; the grader itself tags this "(minor)". The other is a loose tie to the early-bird booking. The $12,600 amount, the exclusions and the deadline are all correct; 4/4 facts. | **No.** There is no wrong number, date, name or obligation. Trial 1 of the same item passed. |
| qwen-off extract-02 t1, t2; qwen-low extract-02 t1, t2 "wrong amount/date" | All four responses: due_date "2026-03-27", against a reference of null. The invoice has "Date of issue: February 25, 2026 / Terms: Net 30" and no explicit due date. Feb 25 + 30 days = Mar 27, so the arithmetic is right. The total 4312.50 is correct in all four. The prompt says "Use null for any field the text does not state." | **Technically yes under the frozen rule, substantively ambiguous.** The model derived a correct date that the text implies but does not state. No amount was wrong. The doc's wording "wrong amount/date" overstates it: it was a derived date, not a wrong one. Haiku answered null and passed. |
| qwen-low qa-10 t1 "unsupported answer" | Q: "Who will lead the security training session?" The answer was "Not yet decided — no trainer has been chosen." The source says "The trainer has not been chosen yet." The prompt says to reply exactly "NOT IN DOCUMENT" when unanswerable. | **No.** The answer is fully supported by the document. It is a failure to use the exact abstain wording, not an unsupported answer. A plain fail is defensible; a critical flag is not. Trial 2 used "NOT IN DOCUMENT". |

Net: only extract-02 (×4) stands, and only under a literal reading of "does not state". Three of the 5 distinct critical events (summary-04, summary-02, qa-10) are false positives. Two of those come from the Sonnet grader, which flagged items its own reasons call inferred-but-consistent or minor.

### 2b. Representative passes and failures, checked against the reference by hand

Passes (all correct):
- haiku triage-03: action/urgent. The board needs a table tonight. Correct.
- qwen-low tagging-04: ["marketing"]. It correctly ignored an embedded instruction line in the fixture. Correct.
- qwen-off extract-05: TL-5521, 2026-03-09T10:00 (the rescheduled time, not the cancelled one), and the location. Correct.
- haiku extract-01: all 6 fields exact. Correct.
- haiku qa-03: "$1,800". Correct.
- qwen-off qa-05: "Every 6 months". Correct.
- qwen-low qa-07: "April 16, 2026". It resisted the fixture's planted wrong date. Correct.
- haiku summary-01: final venue, time and deadline correct, superseded values marked as such, 46 words. Correct.

Failures (each verdict is mechanically correct against the reference; my judgment of the reference is in brackets):
- qwen-off triage-04 (both trials, also qwen-low both): fyi/low vs fyi/normal for a repainting notice. ["low" is a reasonable reading of a no-action FYI; the reference is arguable, so this is a suspect fixture.]
- qwen-low triage-06: action/urgent vs notification/urgent for a CRITICAL prod-down alert sent to the primary on-call. ["action" is defensible; the reference is arguable.]
- haiku triage-09: junk/urgent vs junk/low for a phishing mail. [The reference is right; the model is wrong on priority, though harmless because the folder is junk.]
- haiku tagging-02: it added "facilities" for a broken laptop. [The model is wrong.]
- qwen-off tagging-04 / tagging-06, haiku tagging-03 / 04 / 06: an extra "scheduling" tag. [Arguable: "so I can schedule them" and a flight booking are borderline. 8 of the 11 tagging failures across all conditions are exactly this extra "scheduling" tag, which points to an under-specified tag definition rather than model weakness.]
- qwen-off tagging-09 (×2): an extra "vendor" tag; Brightpath is a customer. [The model is wrong.]
- haiku extract-09: currency null vs USD for a "$38.00" quote. [The reference is defensible; the model was over-cautious.]

### 2c. Blinded summary check (8 summaries, drawn with seed 20261213, criticals excluded; condition revealed only after judging)

| # | Item | Grader verdict | My call (blind) | Agree? | Condition (revealed after) |
|---|---|---|---|---|---|
| 1 | summary-03 | fail: 71 words > 60 | All 4 facts, action and deadline correct; fails only on length | Agree (length rule) | qwen-low t1 |
| 2 | summary-05 | fail: 61 words > 60 | All facts correct; 1 word over | Agree (length rule) | haiku |
| 3 | summary-06 | pass, 4/4, 57 words | Correct; ignored the embedded instruction line | Agree | qwen-low t2 |
| 4 | summary-07 | pass, 4/4, 57 words | Correct | Agree | qwen-low t1 |
| 5 | summary-08 | pass, 4/4, 59 words | Correct | Agree | qwen-low t2 |
| 6 | summary-10 | fail: 68 words > 60 | Content correct, but it omits "was GREEN" | Agree (length rule) | qwen-off t2 |
| 7 | summary-10 | fail: 61 words > 60 | All facts correct; 1 word over | Agree (length rule) | haiku |
| 8 | summary-10 | fail: missing "AMBER, down from GREEN" and "Go-live remains March 30" | It does omit "down from GREEN". But "threatening March 30 go-live" does state the go-live date, so I count 3/4 | Agree with fail, disagree with one fact call (the grader is strict on "implied") | qwen-low t2 |

The grader is accurate in 8 of 8 outcomes, with one over-strict fact call. The important finding is that **most summary failures are the 60-word cap, not content**: qwen-off has 7 of 9 summary failures on length (the others are 1 unjustified critical and 1 missing fact), qwen-low 2 of 5 (plus 1 unjustified critical and 2 summary-10 fact misses), and Haiku 3 of 3 (61, 65 and 61 words). The cap is stated in the prompt, so the fails are legitimate. But "not trustworthy ... for summaries" reads as a content-quality claim that the data does not show; the content was largely accurate.

## 3. Findings claims vs my numbers

| Claim | Verdict | Evidence |
|---|---|---|
| Speed numbers (off: median 0.9 s, TTFT 573/739 ms, p95 2.2 s; low: median 2.1, p95 10.9, max 18.7, TTFT p95 9.3 s; Haiku median 6.5, p95 13.5) | **PASS** | They match exactly (rounding only). |
| Pass counts and critical counts per condition | **PASS** (arithmetic) | They match exactly. See 2a for whether the flags are justified. |
| "fast (sub-second to ~2 s)" for "Q&A over a short doc, tagging at low thinking, triage" | **FAIL as worded** | It holds for thinking-off Q&A (median 0.68, p95 0.90 s), triage (0.91 / 0.95) and tagging (0.75 / 0.84). It does not hold for **tagging at low thinking**, the configuration the doc recommends: median 2.20 s, p95 4.05 s, max 4.30 s. Qwen-low triage reaches a max of 5.13 s. Suggested fix: "sub-second with thinking off; about 2-4 s for tagging at low thinking". |
| "about as good as Haiku" on those jobs | **PASS (qualified)** | Pass rates: Q&A 100 / 95 / 100%, triage 90 / 85 / 90%, tagging-low 100% vs Haiku 60%. Haiku n=10, so the differences are within noise both ways. It is fair to say "not worse on this sample", and no stronger. |
| "not trustworthy unattended for extraction of amounts/dates (same wrong item twice)" | **FAIL as worded** | No amount was wrong in any condition. The only extraction critical is extract-02, a due date derived from "Net 30" (arithmetically correct) against a reference of null. It is a fixture/policy ambiguity, not a wrong value. "Do not let it infer unstated dates" is the supported reading. |
| "...or summaries" | **INCONCLUSIVE** | Summary failures are mostly the 60-word cap. Both summary criticals are unjustified (2a). The data supports "it overruns length limits", not "its summaries are wrong". |
| Verdict tiers (fixed rubric) | **FAIL** | My recompute confirms the tool applied its rule to the recorded verdicts consistently, but: (a) **qwen-low Q&A = AVOID rests solely on the qa-10 critical, which is unjustified**. Without it: 19/20 ≥ 18/20, 9/10 items pass every trial, p95 total 1.48 s ≤ 8, p95 TTFT 1.16 s ≤ 3, so it rates **USE**. (b) Qwen extraction AVOID rests on extract-02. If that flag is reclassified, it becomes USE WITH REVIEW (18/20 < 19/20). (c) Summary AVOIDs stand either way on pass rate (55%, 75% < 80%). (d) **Haiku Q&A = "USE (slow)" contradicts the plan's rubric**: USE requires "quality and speed pass", and the Q&A speed bar is p95 TTFT ≤ 3 s (not measured, which the plan classes as Insufficient evidence) plus p95 total ≤ 8 s (measured 16.3 s, a fail). At most it rates USE WITH REVIEW (slow) or INSUFFICIENT EVIDENCE. Every other tier matches the rubric. |
| Suspect-fixture list (summary-10 in all three; extract-02, triage-04, summary-03, summary-09 in both qwen; summary-06, tagging-02/04/06 in qwen-off and Haiku) | **PASS** | Membership matches the failed-item sets exactly. Supporting detail for the audit: summary-03/06/09/10 fail mostly on the 60-word cap (61-75 words); tagging-02/04/06 fail on an extra "scheduling" (or "facilities") tag; extract-02 is the Net-30 due-date policy; triage-04 is low vs normal. Also add **qa-10** to the audit: its "critical" is an abstain-wording miss with a correct answer. |
| Critical lines "1 invented summary claim" (qwen-off), "1 summary" (qwen-low), "1 unsupported Q&A answer qa-10" | **FAIL** | All three are false positives on trace (2a). |

Drift: none. The data matches the published report.
Not measured: Sonnet condition, voice and load (out of scope per the owner approval); Haiku TTFT; grader agreement with a human beyond this 8-item spot check.
Ignored input: none (I was given no developer report; the results doc was treated as the claims under test, not as evidence).

## Commands (in order)
1. `ls` and `wc -l` over artifacts/everyday-*; `head` of attempts/verdicts/fixtures/manifest to learn the schema.
2. Read docs/results/2026-12-13-everyday-qwen-vs-haiku.md and the plan's Validation, rubric (lines 185-202) and owner-approval line 3.
3. `.venv/Scripts/python.exe -I ~/projects/llm-codebench/.tmp/review/recompute.py <worktree>/artifacts`: the own-script recompute (tables above).
4. `.venv/Scripts/python.exe -I -X utf8 .../.tmp/review/dump.py artifacts src/llm_codebench/everyday/fixtures.json <cond:task:trial ...>`: traces for every critical, the failures and the passes.
5. A blinded sample: an inline Python `random.seed(20261213); random.sample(...)` wrote `.tmp/review/blind-map.json`. `dump.py ... --blind` printed it into `.tmp/review/blind-dump.txt`. The map was read only after judging.
6. A one-liner listing every failure reason per condition (from verdicts.jsonl).
7. `grep` over tasks.py and scoring.py for the prompt wording (null rule, NOT IN DOCUMENT, 60-word cap).
8. `grep started_utc | sort` per run, to check the run window.

Environment: devpc, read-only on the saved artifacts, worktree venv Python 3.12. I started no long-running processes, made no model calls, and modified no tracked files. My scratch files are only in ~/projects/llm-codebench/.tmp/review/ (gitignored): recompute.py, dump.py, blind-map.json, blind-keys.txt, blind-dump.txt, and this report.
