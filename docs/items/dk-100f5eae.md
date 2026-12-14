---
id: dk-100f5eae
type: task
created: 2026-12-13
status: todo
since: 2026-12-13
area:
priority: P2
rank: y
parent:
fixes: []
blocked_by: []
relates: []
---
# Audit suspect everyday-bench fixtures

Audit the everyday-bench fixtures that fail across conditions (docs/results/2026-12-13-everyday-qwen-vs-haiku.md, Suspect fixtures): summary-10 (all 3 conditions); extract-02, triage-04, summary-03, summary-09 (both qwen); summary-06, tagging-02/04/06 (qwen-off and Haiku). For each, check the frozen reference and the strict rule (exact string match for extraction, exact tag set), fix fixture/grader strictness, add a rerun of affected items, and only then quote percentages. Also consider a second Haiku trial (n=10 per family is wide). Fixtures: src/llm_codebench/everyday/fixtures.json, scoring in everyday/scoring.py. Run data: artifacts/everyday-* in the work/everyday worktree.
