"""Everyday report: per-family quality, critical errors, speed distributions and a verdict tier.

The verdict rubric was fixed before any measured run (docs/plans/local-qwen-everyday-bench.md, S4),
expressed as fractions so a one-trial run (Haiku) is judged on the same bar as a two-trial run.
"""

import math
from pathlib import Path
from statistics import median

from llm_codebench.everyday.run import final_attempts, latest_verdicts
from llm_codebench.everyday.tasks import FAMILIES, load_fixtures
from llm_codebench.runs import read_manifest, trial_dirs

# family -> (minimum pass fraction, extra metric floor or None, p95 total s, p95 answer TTFT ms)
RUBRIC = {
    "triage": (0.95, None, 5.0, None),
    "summary": (0.90, None, 12.0, None),
    "tagging": (0.90, 0.95, 5.0, None),
    "extraction": (0.95, 0.98, 5.0, None),
    "qa": (0.90, None, 8.0, 3000.0),
}
REVIEW_FLOOR = 0.80
STABLE_FRACTION = 0.9  # share of distinct items that must pass every trial
CRITICAL_MEANING = {
    "triage": "missed urgent",
    "summary": "invented claim",
    "tagging": "-",
    "extraction": "wrong amount/date",
    "qa": "unsupported answer",
}


def p95(vals: list[float]) -> float | None:
    """Nearest-rank 95th percentile."""
    if not vals:
        return None
    s = sorted(vals)
    return s[math.ceil(0.95 * len(s)) - 1]


def _fmt(x, spec: str) -> str:
    return "n/a" if x is None else format(x, spec)


def _stats(vals: list[float], spec: str) -> str:
    if not vals:
        return "n/a"
    return f"{format(median(vals), spec)} / {format(p95(vals), spec)} / {format(max(vals), spec)}"


def _f1(rows: list[dict]) -> float | None:
    tp = sum(v["metrics"].get("tp", 0) for v in rows)
    fp = sum(v["metrics"].get("fp", 0) for v in rows)
    fn = sum(v["metrics"].get("fn", 0) for v in rows)
    return 2 * tp / (2 * tp + fp + fn) if (tp + fp + fn) else None


def collect(run_dir: Path) -> dict:
    """Everything the report needs from one run: per-trial attempts and verdicts by task."""
    manifest = read_manifest(run_dir)
    trials = trial_dirs(run_dir, manifest)
    return {
        "manifest": manifest,
        "attempts": [final_attempts(d) for d in trials],
        "verdicts": [latest_verdicts(d) for d in trials],
    }


def family_result(run: dict, family: str, ids: list[str]) -> dict:
    expected = len(ids) * len(run["attempts"])
    attempts = [a[t] for a in run["attempts"] for t in ids if t in a]
    verdicts = [v[t] for v in run["verdicts"] for t in ids if t in v]
    current = [v for v in verdicts if v["pass"] is not None]
    passed = sum(v["pass"] for v in current)
    critical = sorted({f"{v['task_id']} (trial {v['trial']})" for v in current if v["critical"]})
    stable = sum(all(v.get(t, {}).get("pass") for v in run["verdicts"]) for t in ids)
    ok_attempts = [a for a in attempts if a["status"] != "error"]
    totals = [a["timings"]["latency_s"] for a in ok_attempts]
    ttfts = [
        a["timings"]["answer_ttft_ms"] for a in ok_attempts if a["timings"].get("answer_ttft_ms")
    ]
    return {
        "expected": expected,
        "passed": passed,
        "graded": len(current),
        "errors": len(attempts) - len(ok_attempts),
        "missing": expected - len(attempts),
        "critical": critical,
        "stable": stable,
        "items": len(ids),
        "f1": _f1(current) if family in ("tagging", "extraction") else None,
        "p95_total": p95(totals),
        "p95_ttft": p95(ttfts),
        "failed": sorted({v["task_id"] for v in current if not v["pass"]}),
    }


def verdict(family: str, r: dict, has_ttft: bool) -> str:
    """Tier per the plan's rubric: USE / USE WITH REVIEW / AVOID / INSUFFICIENT EVIDENCE."""
    if r["graded"] < r["expected"] or r["errors"] or not r["expected"]:
        return "INSUFFICIENT EVIDENCE"
    rate = r["passed"] / r["expected"]
    if r["critical"] or rate < REVIEW_FLOOR:
        return "AVOID"
    q, metric_floor, max_total, max_ttft = RUBRIC[family]
    quality = rate >= q and (metric_floor is None or (r["f1"] or 0) >= metric_floor)
    stable = r["stable"] >= STABLE_FRACTION * r["items"]
    fast = r["p95_total"] is not None and r["p95_total"] <= max_total
    if max_ttft is not None and has_ttft:
        fast = fast and r["p95_ttft"] is not None and r["p95_ttft"] <= max_ttft
    tier = "USE" if quality and stable else "USE WITH REVIEW"
    return tier if fast else f"{tier} (slow: background only)"


def _label(m: dict) -> str:
    return f"{m.get('condition', '?')} [{m['run_id']}]"


def build_everyday_report(run_dirs: list[Path]) -> str:
    fixtures = load_fixtures()
    runs = [collect(d) for d in run_dirs]
    lines = ["# Everyday benchmark report", ""]
    for run in runs:
        m = run["manifest"]
        lines.append(
            f"- {_label(m)}: {m['provider']} {m['model']}, suite {m['suite']}, "
            f"{m['samples']} trial(s), dataset {m['dataset'][:30]}, prompt {m['prompt_template']}"
            + (
                f", grader {m['grader']['model']} {m['grader']['grader_sha256'][:12]}"
                if m.get("grader")
                else ""
            )
        )
    if any(r["manifest"]["suite"] == "smoke" for r in runs):
        lines.append("- SMOKE runs are wiring checks (one fixture per family), not scores.")
    lines += [
        "",
        "## Quality and verdict per family",
        "",
        "| Family | Condition | Passed | Critical | Items passing every trial | F1 "
        "| p95 total s | p95 answer TTFT ms | Verdict |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    notes = []
    for fam in FAMILIES:
        for run in runs:
            ids = [t for t in run["manifest"]["task_ids"] if fixtures[t]["family"] == fam]
            if not ids:
                continue
            r = family_result(run, fam, ids)
            has_ttft = run["manifest"]["provider"] == "local"
            lines.append(
                f"| {fam} | {_label(run['manifest'])} | {r['passed']}/{r['expected']} "
                f"| {len(r['critical'])} ({CRITICAL_MEANING[fam]}) | {r['stable']}/{r['items']} "
                f"| {_fmt(r['f1'], '.3f')} | {_fmt(r['p95_total'], '.1f')} "
                f"| {_fmt(r['p95_ttft'], '.0f')} | {verdict(fam, r, has_ttft)} |"
            )
            label = f"{fam} / {_label(run['manifest'])}"
            if r["critical"]:
                notes.append(f"Critical in {label}: {', '.join(r['critical'])}")
            if r["failed"]:
                notes.append(f"Failed items in {label}: {', '.join(r['failed'])}")
            gaps = r["expected"] - r["graded"]
            if gaps:
                notes.append(
                    f"INCOMPLETE {label}: {gaps} of {r['expected']} without a verdict "
                    f"({r['missing']} never attempted, {r['errors']} transport errors)"
                )
    lines += [
        "",
        "## Speed per condition (all families)",
        "",
        "| Condition | Answers | Answer TTFT ms median / p95 / max "
        "| Total latency s median / p95 / max | Median tok/s (client) | Truncated | Errors |",
        "|---|---|---|---|---|---|---|",
    ]
    for run in runs:
        rows = [a for trial in run["attempts"] for a in trial.values()]
        ok = [a for a in rows if a["status"] != "error"]
        ttft = [a["timings"]["answer_ttft_ms"] for a in ok if a["timings"].get("answer_ttft_ms")]
        total = [a["timings"]["latency_s"] for a in ok]
        tps = [a["timings"]["output_tok_per_s"] for a in ok if a["timings"].get("output_tok_per_s")]
        lines.append(
            f"| {_label(run['manifest'])} | {len(ok)} | {_stats(ttft, '.0f')} "
            f"| {_stats(total, '.1f')} | {_fmt(median(tps) if tps else None, '.1f')} "
            f"| {sum(a['status'] == 'truncated' for a in ok)} | {len(rows) - len(ok)} |"
        )
        if run["manifest"]["provider"] != "local":
            notes.append(
                f"{_label(run['manifest'])}: answer TTFT n/a (claude -p returns the buffered "
                "answer; live-event timing was deferred), so its Q&A verdict uses total latency "
                "only. Total latency includes CLI start-up."
            )
    lines += ["", "## Notes", ""] + [f"- {n}" for n in notes or ["none"]]
    lines += [
        "",
        "Verdict rubric (fixed before measurement): minimum pass fraction triage 0.95, summary "
        "0.90, tagging 0.90 (micro-F1 >= 0.95), extraction 0.95 (field F1 >= 0.98), Q&A 0.90; "
        "p95 total <= 5 s (12 s summaries, 8 s Q&A, Q&A p95 answer TTFT <= 3 s); USE also needs "
        "90% of items passing every trial; any critical error or < 80% pass = AVOID.",
    ]
    return "\n".join(lines) + "\n"
