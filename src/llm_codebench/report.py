"""Join attempts.jsonl with the evaluator's eval_results.json into report.md."""

import json
from pathlib import Path
from statistics import median

from llm_codebench.generate import read_attempts

PASS = "pass"


def _med(rows: list[dict], group: str, key: str, fmt: str) -> str:
    vals = [r[group][key] for r in rows if r.get(group) and r[group].get(key) is not None]
    return format(median(vals), fmt) if vals else "n/a"


def load_verdicts(eval_path: Path) -> dict[str, dict]:
    """task_id -> {"base": bool, "plus": bool}, taken from upstream eval_results.json."""
    if not eval_path.exists():
        return {}
    data = json.loads(eval_path.read_text(encoding="utf-8"))
    out = {}
    for task_id, results in data.get("eval", {}).items():
        if results:
            r = results[0]
            out[task_id] = {
                "base": r["base_status"] == PASS,
                "plus": r["base_status"] == PASS and r["plus_status"] == PASS,
            }
    return out


def build_report(run_dir: Path) -> str:
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    expected = manifest["task_ids"]
    attempts = read_attempts(run_dir / "attempts.jsonl")
    verdicts = load_verdicts(run_dir / "eval" / "eval_results.json")

    by_task: dict[str, list[dict]] = {}
    for a in attempts:
        by_task.setdefault(a["task_id"], []).append(a)
    final = {t: rows[-1] for t, rows in by_task.items()}
    duplicates = sorted(t for t, rows in by_task.items() if len(rows) > 1)
    missing_attempt = [t for t in expected if t not in final]
    no_verdict = [t for t in expected if t not in verdicts]

    total = len(expected)
    base = sum(verdicts[t]["base"] for t in expected if t in verdicts)
    plus = sum(verdicts[t]["plus"] for t in expected if t in verdicts)
    incomplete = bool(no_verdict)
    scored = total - len(no_verdict)
    rows = [final[t] for t in expected if t in final]
    truncations = sum(r["status"] == "truncated" for r in rows)
    errors = sum(r["status"] == "error" for r in rows)

    is_claude = manifest.get("provider") in ("claude", "claude-cli")
    suite = manifest["suite"]
    suite_label = f"smoke (SUBSET, {total} of 164)" if suite == "smoke" else suite
    status = " **INCOMPLETE**" if incomplete else ""
    header = (
        "| Model | Suite | Coverage | Passed/Total | Base pass@1 | HumanEval+ pass@1 "
        "| Median TTFT ms | Median latency s | Median out tok/s (client) "
        "| Median decode tok/s (server) | Truncations/Errors |"
    )
    lines = [
        f"# Report: {manifest['run_id']}{status}",
        "",
        header,
        "|" + "---|" * 11,
        f"| {manifest['model']} | {suite_label} | {scored}/{total} | {plus}/{total} "
        f"| {base / total:.3f} | {plus / total:.3f} "
        f"| {_med(rows, 'timings', 'ttft_ms', '.0f')} "
        f"| {_med(rows, 'timings', 'latency_s', '.1f')} "
        f"| {_med(rows, 'timings', 'output_tok_per_s', '.1f')} "
        f"| {_med(rows, 'timings', 'server_decode_tok_s', '.1f')} "
        f"| {truncations}/{errors} |",
        *(
            []
            if is_claude
            else [f"| Claude (baseline) | {suite_label} | pending owner approval |" + " |" * 8]
        ),
        "",
        "Pass rates use the full task list as denominator; a task with no verdict counts as "
        "not passed. n/a = not measured (never 0).",
        "",
    ]
    if is_claude:
        cost = sum(a.get("cost_usd") or 0.0 for a in attempts)
        wall = sum((a.get("timings") or {}).get("latency_s") or 0.0 for a in attempts)
        lines += [
            f"Total cost: ${cost:.4f} ({manifest['provider']}). Wall time: {wall:.0f}s "
            "(sum of request latencies).",
            "",
        ]
    if incomplete:
        lines += [
            f"INCOMPLETE: {len(no_verdict)} of {total} tasks have no verdict: "
            + ", ".join(no_verdict),
            "",
        ]
    if missing_attempt:
        lines += [f"Tasks never attempted: {', '.join(missing_attempt)}", ""]
    if duplicates:
        lines += [f"Tasks with multiple attempts (last one counted): {', '.join(duplicates)}", ""]
    failed = [t for t in expected if t in final and final[t]["status"] == "error"]
    if failed:
        lines += [f"Tasks whose last attempt was a transport error: {', '.join(failed)}", ""]
    lines += [
        "Evidence: [attempts.jsonl](attempts.jsonl), [eval output](eval/), "
        "[manifest.json](manifest.json)",
        "",
    ]
    return "\n".join(lines)


def report(run_dir: Path) -> Path:
    out = run_dir / "report.md"
    out.write_text(build_report(run_dir), encoding="utf-8")
    return out
