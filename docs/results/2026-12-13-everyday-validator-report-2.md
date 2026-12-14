Validator on Opus (claude-opus-5-5, default effort) · mode compare (re-validation of the corrected claims; docs-only change, so no new runs or data)

VERDICT: PASS. Every number in the corrected doc still matches the raw data, all 7 earlier FAIL/INCONCLUSIVE points are fixed, and no claim in the doc is still unsupported. Two small wording issues remain (P2, listed at the end); neither blocks.

Plan: docs/plans/local-qwen-everyday-bench.md; Before SHA: e2c696ff1e3615a651dcd70cec42bfc0b78de047; After SHA: 6b08ff8cda90ed675d6c259cb48e0ada38421d5f
Claims under test: docs/results/2026-12-13-everyday-qwen-vs-haiku.md at 6b08ff8. `git diff e2c696f 6b08ff8` touches only docs: the results doc, the previous validator report, dk-100f5eae (scope addition) and the new dk-4c953395. No code or data changed.
Data: ~/projects/.worktrees/llm-codebench/everyday/artifacts/everyday-{qwen-off,qwen-low,haiku} (and everyday-smoke-* for the run window). No model calls were made.

## Numbers, recomputed (own scripts)

| Check | Doc value | My value | Result |
|---|---|---|---|
| Pass counts (triage, summary, tagging, extraction, Q&A for qwen-off / qwen-low / Haiku) | 18/17/9, 11/15/7, 13/20/6, 18/18/9, 20/19/10 | identical | PASS |
| Critical counts as flagged | qwen-off 3, qwen-low 4, Haiku 0 | 1+2 / 1+2+1 / 0 | PASS |
| Items passing every trial, p95 total, p95 TTFT (family table) | as published | identical (rounding only) | PASS |
| Speed per condition | 573/739/1574, 0.9/2.2/4.0; 1390/9308/17196, 2.1/10.9/18.7; Haiku 6.5/13.5/16.3; tok/s 22.3/40.3/10.6 | 0.91/2.21/3.99; 2.05/10.87/18.70; 6.53/13.47/16.28; rest identical | PASS |
| 15 per-family medians | 0.91 1.10 5.18 / 2.03 4.66 8.85 / 0.75 2.20 6.53 / 1.65 2.27 7.72 / 0.68 0.90 11.10 | identical, all 15 | PASS |
| qwen-low tagging p95 / max | 4.05 / 4.30 s | 4.05 / 4.30 | PASS |
| Failed-item and critical lists (Notes section) | as published | identical | PASS |
| Summary failures caused by the 60-word cap | 7 of 9 qwen-off, 2 of 5 qwen-low, 3 of 3 Haiku | qwen-off: 03 (75 words), 06 (61), 08 x2 (113, 68), 09 t1 (62), 10 x2 (61, 68) = 7; the other 2 are the 04 critical and a 09 t2 missing fact. qwen-low: 03 (71), 09 (61) = 2. Haiku: 61, 65, 61 = 3 | PASS |
| 8 of 11 tagging failures are one extra "scheduling" tag | 8/11 | qwen-off 02 x2, 04 x2, 06 = 5 + Haiku 03, 04, 06 = 3, so 8. The other 3 are qwen-off 09 x2 (vendor) and Haiku 02 (facilities) | PASS |
| "No amount was wrong in any condition" | claim | Extraction passes only when no field is wrong (scoring.py:153-154, `_verdict(not wrong, ...)`). The only wrong fields in any extraction attempt: due_date (extract-02, all 4 qwen runs) and currency (Haiku extract-09) | PASS |
| "qwen's only failed extraction fixture is extract-02" | claim | qwen-off and qwen-low both fail only extract-02 | PASS |
| Run window 6:11:54 to 6:40:08 PM CT | claim | First smoke attempt 00:11:57Z (6:11:57 PM CT); last full-run attempt 00:36:05Z; last artifact write (haiku/verdicts.jsonl mtime) 6:40:06 PM CT. Consistent to within seconds | PASS |

## Corrected claims, re-judged

| Claim at 6b08ff8 | Verdict | Evidence |
|---|---|---|
| Speed bullet (Findings 1) | PASS | Matches. |
| Quality bullet: pass counts and criticals as flagged | PASS | The arithmetic matches. The flags themselves are qualified in "Independent validation" and in the Practical reading. |
| Verdict tiers "as computed by the report" plus Validator corrections | PASS | The as-computed list matches the report. qwen-low Q&A without qa-10: 19/20 = 0.95 >= 0.90; 9/10 items = 90% >= 90%; p95 total 1.48 <= 8 s; p95 TTFT 1159 <= 3000 ms, so USE is correct. Haiku Q&A: TTFT was not measured and p95 total 16.28 > 8 s, so "USE WITH REVIEW (slow) at best" is correct. |
| Per-family medians table | PASS | All 15 cells match. |
| Practical reading: "about 0.7-2 s median" (off), "0.9-4.7 s" (low), "p95 up to 10.9 s pooled", "sub-second to about 2 s holds for thinking-off only" | PASS | Off medians run 0.68-2.03 s and low medians 0.90-4.66 s; pooled low p95 is 10.87 s. Off triage, tagging and Q&A have p95 <= 0.95 s. |
| "Not worse on this sample" vs Haiku for Q&A, triage and low tagging; Haiku failed extract-09; both providers fail summaries | PASS | Q&A 100/95/100%, triage 90/85/90%, tagging-low 100% vs 60%. The doc keeps the n=10 qualifier. |
| Amounts and extract-02 statement | PASS | See the table above. |
| Summaries: "mostly the 60-word limit ... inconclusive" | PASS | 7/9, 2/5 and 3/3 verified. |
| Independent validation section | PASS | It accurately summarises my first report. "Agreed with the grader on all 8" is true for outcomes; I disagreed with one fact call (summary-10 go-live), and that did not change the outcome. |
| SUPERSEDED labels on the qwen-low Q&A and Haiku Q&A rows | PASS | Both labels match the Validator corrections. |
| Suspect-fixture list, with qa-10 added | PASS | Membership matches the failed-item sets. qa-10 has also been added to the scope of dk-100f5eae, together with the null-due-date rule and the 60-word cap. |

## Earlier FAIL points: are they fixed?

1. "sub-second to ~2 s" including tagging at low thinking: **FIXED.** The doc now says it holds for thinking-off only and gives the low-thinking medians and tail.
2. "not trustworthy unattended for extraction of amounts/dates": **FIXED.** The doc now says no amount was wrong and that extract-02 is an inferred Net-30 due date against a null reference.
3. "...or summaries" (was INCONCLUSIVE): **FIXED.** The doc now says failures are mostly the length cap and calls reliability inconclusive.
4. qwen-low Q&A AVOID rests only on the unjustified qa-10: **FIXED.** The row is labelled SUPERSEDED and the correction is stated.
5. Haiku Q&A "USE (slow)" contradicts the rubric: **FIXED.** The row is labelled SUPERSEDED and reads USE WITH REVIEW (slow) at best.
6. The three critical flags are false positives: **FIXED (qualified).** "Independent validation" states that summary-04, summary-02 and qa-10 are not justified criticals, and that extract-02 is critical only by the letter of the rule. See P2 note (a).
7. Add qa-10 to the audit: **FIXED.** It is in the Suspect-fixtures list and in the dk-100f5eae scope.
8. No per-family medians: **FIXED.** The table has been added.

## Residual wording (P2, not blocking)
- (a) Findings line 8 ("2 wrong amount/date") and the Suspect-fixtures line ("extract-02 (critical wrong amount/date ...)") still use the grader's category label with no inline "as flagged". Read alone, these lines conflict with the Practical reading's "no amount was wrong". The tables use the same text as a category name (e.g. "0 (wrong amount/date)"), and the correction is in the same Findings section, so I do not count it as an unsupported claim. Suggested fix: "2 flagged wrong amount/date (a derived due date; see Independent validation)".
- (b) qa-10 sits in the Suspect-fixtures section, whose heading says "failures that repeat across conditions". qa-10 failed in qwen-low only. The parenthetical says so, but the item is really an audit addition, not a repeated failure.

Drift: none. The data is unchanged, and every number matches my first report exactly.
Not measured: the Sonnet condition, voice and load (out of scope); Haiku TTFT; how well the grader agrees with a human beyond the earlier 8-item blinded check. I did not re-trace the per-response judgments from my first report. Neither the data nor those claims changed, so I re-checked only how the corrected doc reports them.
Ignored input: none. I was not given a developer report. The orchestrator's description of its corrections was treated as a pointer, not as evidence.

## Commands (in order) and observed output
1. `git log --oneline -3; git diff --stat e2c696f 6b08ff8`: 4 files, all docs (results doc +28/-5, validator report +128, dk-100f5eae +2, dk-4c953395 +17).
2. `git diff e2c696f 6b08ff8 -- docs/results/2026-12-13-everyday-qwen-vs-haiku.md docs/items/`: I read the full corrected text.
3. `<worktree>/.venv/Scripts/python.exe -I .tmp/review/recompute.py <worktree>/artifacts`: the family table, the speed table and the failed/critical lists, with the values shown above (identical to the first report).
4. `<worktree>/.venv/Scripts/python.exe -I -X utf8 .tmp/review/recheck2.py artifacts src/llm_codebench/everyday/fixtures.json` (new script): every summary failure reason with word counts, every tagging failure as got/want, the extraction wrong fields, and the attempt start window 00:14:18Z-00:36:05Z.
5. Grep of src/llm_codebench/everyday/scoring.py for the extraction pass rule (lines 139-154: pass = no wrong field; critical when a date, datetime or amount field is wrong and not null).
6. `grep started_utc` over the smoke and full attempts and verdicts: first 00:11:57Z, last 00:36:05Z. `ls --time-style=full-iso` gave artifact mtimes from 18:12:16 to 18:40:06 CT.

Environment: devpc, read-only on the saved artifacts, worktree venv Python. I started no long-running processes (each script exited when it finished), made no model calls and edited no tracked files. Scratch files: ~/projects/llm-codebench/.tmp/review/recheck2.py (new) and recompute.py (reused).
