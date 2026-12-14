"""Turn finished runs into numbers: one run's report.md, and paired comparisons across runs."""

import json
from itertools import combinations
from pathlib import Path
from statistics import median

from llm_codebench import statistics as st
from llm_codebench.runs import read_jsonl, read_manifest, trial_dirs

PASS = "pass"


def _med(rows: list[dict], group: str, key: str, fmt: str) -> str:
    vals = [r[group][key] for r in rows if r.get(group) and r[group].get(key) is not None]
    return format(median(vals), fmt) if vals else "n/a"


def _pct(x: float) -> str:
    return f"{100 * x:.1f}%"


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


def load_outcomes(run_dir: Path, stage: str = "final") -> tuple[dict, dict[str, list]]:
    """Manifest and {task_id: [outcome per trial]}; an outcome is True, False or None (no verdict).

    HumanEval+ outcome = base and plus tests pass. Polyglot `stage` is "final" (after the repair
    turn) or "first" (first turn only).
    """
    manifest = read_manifest(run_dir)
    if manifest.get("benchmark") == "everyday":
        raise SystemExit("everyday runs are compared with `codebench everyday-report`")
    trials = trial_dirs(run_dir, manifest)
    if manifest.get("benchmark") == "polyglot":
        from llm_codebench.polyglot import trial_outcomes

        per_trial = [trial_outcomes(d, stage) for d in trials]
    else:
        per_trial = [
            {t: v["plus"] for t, v in load_verdicts(d / "eval" / "eval_results.json").items()}
            for d in trials
        ]
    return manifest, {t: [o.get(t) for o in per_trial] for t in manifest["task_ids"]}


def _rate_summary(outcomes: dict[str, list], level: float = 0.95) -> str:
    """Single trial: k/n with Wilson interval. Several: mean per-task rate, task bootstrap."""
    clean = {t: [bool(x) for x in v] for t, v in outcomes.items()}
    n_trials = len(next(iter(clean.values())))
    if n_trials == 1:
        k, n = sum(v[0] for v in clean.values()), len(clean)
        lo, hi = st.wilson(k, n, level)
        return f"{k}/{n} = {_pct(k / n)} (Wilson {level:.0%} CI {_pct(lo)} to {_pct(hi)})"
    b = st.bootstrap_mean(clean, level)
    return (
        f"mean {_pct(b['mean'])} over {len(clean)} tasks x {n_trials} trials "
        f"(task bootstrap {level:.0%} CI {_pct(b['lo'])} to {_pct(b['hi'])}, SE {_pct(b['se'])})"
    )


def _humaneval_trial(trial_dir: Path, expected: list[str], model: str, suite_label: str):
    attempts = read_jsonl(trial_dir / "attempts.jsonl")
    verdicts = load_verdicts(trial_dir / "eval" / "eval_results.json")
    by_task: dict[str, list[dict]] = {}
    for a in attempts:
        by_task.setdefault(a["task_id"], []).append(a)
    final = {t: rows[-1] for t, rows in by_task.items()}
    total = len(expected)
    base = sum(verdicts[t]["base"] for t in expected if t in verdicts)
    plus = sum(verdicts[t]["plus"] for t in expected if t in verdicts)
    no_verdict = [t for t in expected if t not in verdicts]
    rows = [final[t] for t in expected if t in final]
    truncations = sum(r["status"] == "truncated" for r in rows)
    errors = sum(r["status"] == "error" for r in rows)
    row = (
        f"| {model} | {suite_label} | {total - len(no_verdict)}/{total} | {plus}/{total} "
        f"| {base / total:.3f} | {plus / total:.3f} "
        f"| {_med(rows, 'timings', 'ttft_ms', '.0f')} "
        f"| {_med(rows, 'timings', 'latency_s', '.1f')} "
        f"| {_med(rows, 'timings', 'output_tok_per_s', '.1f')} "
        f"| {_med(rows, 'timings', 'server_decode_tok_s', '.1f')} "
        f"| {truncations}/{errors} |"
    )
    notes = []
    if no_verdict:
        notes.append(
            f"INCOMPLETE: {len(no_verdict)} of {total} tasks have no verdict: "
            + ", ".join(no_verdict)
        )
    missing = [t for t in expected if t not in final]
    if missing:
        notes.append(f"Tasks never attempted: {', '.join(missing)}")
    duplicates = sorted(t for t, r in by_task.items() if len(r) > 1)
    if duplicates:
        notes.append(f"Tasks with multiple attempts (last one counted): {', '.join(duplicates)}")
    failed = [t for t in expected if t in final and final[t]["status"] == "error"]
    if failed:
        notes.append(f"Tasks whose last attempt was a transport error: {', '.join(failed)}")
    return row, notes, attempts, bool(no_verdict)


def build_report(run_dir: Path) -> str:
    manifest = read_manifest(run_dir)
    if manifest.get("benchmark") == "everyday":
        from llm_codebench.everyday.report import build_everyday_report

        return build_everyday_report([run_dir])
    if manifest.get("benchmark") == "polyglot":
        from llm_codebench.polyglot import build_polyglot_report

        return build_polyglot_report(run_dir, manifest)
    expected = manifest["task_ids"]
    trials = trial_dirs(run_dir, manifest)
    is_claude = manifest.get("provider") in ("claude", "claude-cli")
    total = len(expected)
    suite_label = f"smoke (SUBSET, {total} of 164)" if manifest["suite"] == "smoke" else "full"
    sections = [_humaneval_trial(d, expected, manifest["model"], suite_label) for d in trials]
    incomplete = any(s[3] for s in sections)
    header = (
        "| Model | Suite | Coverage | Passed/Total | Base pass@1 | HumanEval+ pass@1 "
        "| Median TTFT ms | Median latency s | Median out tok/s (client) "
        "| Median decode tok/s (server) | Truncations/Errors |"
    )
    lines = [
        f"# Report: {manifest['run_id']}{' **INCOMPLETE**' if incomplete else ''}",
        "",
        ("| Trial " if len(trials) > 1 else "") + header,
        "|" + "---|" * (11 + (len(trials) > 1)),
        *[(f"| {k} " if len(trials) > 1 else "") + s[0] for k, s in enumerate(sections, 1)],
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
    if not incomplete:
        lines += [f"HumanEval+ pass@1: {_rate_summary(load_outcomes(run_dir)[1])}", ""]
    if is_claude:
        attempts = [a for s in sections for a in s[2]]
        cost = sum(a.get("cost_usd") or 0.0 for a in attempts)
        wall = sum((a.get("timings") or {}).get("latency_s") or 0.0 for a in attempts)
        effort = manifest.get("params", {}).get("effort", "unknown (not recorded)")
        lines += [
            f"Total cost: ${cost:.4f} ({manifest['provider']}). Wall time: {wall:.0f}s "
            f"(sum of request latencies). Effort: {effort}.",
            "",
        ]
    for k, s in enumerate(sections, 1):
        prefix = f"Trial {k}: " if len(trials) > 1 else ""
        lines += [prefix + note for note in s[1]] + ([""] if s[1] else [])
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


def _describe(m: dict) -> str:
    p = m.get("params", {})
    if m.get("provider") == "claude-cli":
        setting = f"effort {p.get('effort', 'unknown')}"
    elif m.get("provider", "local") == "local":
        setting = "thinking" if p.get("thinking") else "thinking off"
    else:
        setting = f"effort {p.get('effort', 'n/a')}"
    return f"{m.get('provider', 'local')} {m['model']}, {setting}, {m.get('samples', 1)} trial(s)"


def _check_matched(runs: list[tuple[dict, dict]]) -> None:
    """Refuse comparisons that would not be paired on identical, complete evidence."""
    (m0, o0) = runs[0]
    for m, o in runs:
        missing = sorted(t for t, v in o.items() if any(x is None for x in v))
        if missing:
            raise SystemExit(f"{m['run_id']} is incomplete; no verdict for: {', '.join(missing)}")
        for key in ("benchmark", "samples"):
            if m.get(key, m0.get(key)) != m0.get(key):
                raise SystemExit(f"{m['run_id']}: {key} differs from {m0['run_id']}")
        if set(o) != set(o0):
            raise SystemExit(f"{m['run_id']}: task ids differ from {m0['run_id']}")
        if (m.get("dataset") or m.get("dataset_hash")) != (
            m0.get("dataset") or m0.get("dataset_hash")
        ):
            raise SystemExit(
                f"{m['run_id']}: dataset or scorer revision differs from {m0['run_id']}"
            )
        if m.get("benchmark") == "polyglot":
            if m.get("prompt_template") != m0.get("prompt_template"):
                raise SystemExit(f"{m['run_id']}: protocol differs from {m0['run_id']}")
            if m.get("scorer_images") != m0.get("scorer_images"):
                raise SystemExit(f"{m['run_id']}: scorer image differs from {m0['run_id']}")


def _pair_section(ma, oa, mb, ob, level: float, simultaneous: float | None, primary: bool):
    a, b = ma["run_id"], mb["run_id"]
    clean_a = {t: [bool(x) for x in v] for t, v in oa.items()}
    clean_b = {t: [bool(x) for x in v] for t, v in ob.items()}
    d = st.paired_difference(clean_a, clean_b, level)
    tag = " (predeclared primary contrast)" if primary else ""
    lines = [
        f"### {a} minus {b}{tag}",
        "",
        f"Paired difference: {100 * d['diff']:+.1f} pp, SE {100 * d['se']:.1f} pp, "
        f"{level:.0%} CI {100 * d['lo']:+.1f} to {100 * d['hi']:+.1f} pp "
        f"(task bootstrap, {st.B_RESAMPLES} resamples, same task ids both sides).",
    ]
    if simultaneous:
        s = st.paired_difference(clean_a, clean_b, simultaneous)
        lines.append(
            f"Bonferroni simultaneous interval (per-pair level {simultaneous:.4f}): "
            f"{100 * s['lo']:+.1f} to {100 * s['hi']:+.1f} pp."
        )
    unequal = sorted((t for t in clean_a if sum(clean_a[t]) != sum(clean_b[t])), key=_task_sort_key)
    n_trials = len(next(iter(clean_a.values())))
    if n_trials == 1:
        a_only = [t for t in unequal if clean_a[t][0]]
        b_only = [t for t in unequal if clean_b[t][0]]
        p = st.mcnemar_exact(len(a_only), len(b_only))
        lines += [
            f"Exact McNemar (two-sided): {a}-only {len(a_only)}, {b}-only {len(b_only)}, "
            f"p = {p:.4g}.",
            f"{a}-only passes: {', '.join(a_only) or 'none'}",
            f"{b}-only passes: {', '.join(b_only) or 'none'}",
        ]
    else:
        lines += ["", f"| Task | {a} | {b} | Favours |", "|---|---|---|---|"]
        lines += [
            f"| {t} | {sum(clean_a[t])}/{n_trials} | {sum(clean_b[t])}/{n_trials} "
            f"| {a if sum(clean_a[t]) > sum(clean_b[t]) else b} |"
            for t in unequal
        ]
        lines.append(f"{len(unequal)} tasks with unequal pass counts.")
    return lines + [""]


def _task_sort_key(t: str):
    head, _, tail = t.rpartition("/")
    return (head, int(tail)) if tail.isdigit() else (head, 0, tail)


def compare(run_dirs: list[Path], stage: str = "final", level: float = 0.95) -> str:
    """Markdown comparison. The first pair given is the predeclared primary contrast; with more
    than one pair every pair also gets a Bonferroni simultaneous interval."""
    runs = [load_outcomes(d, stage) for d in run_dirs]
    for d, (m, _) in zip(run_dirs, runs, strict=True):
        if m.get("benchmark") == "polyglot":
            from llm_codebench.polyglot import scorer_images

            m["scorer_images"] = scorer_images(d, m)
    _check_matched(runs)
    pairs = list(combinations(range(len(runs)), 2))
    simultaneous = st.bonferroni_level(level, len(pairs)) if len(pairs) > 1 else None
    bench = runs[0][0].get("benchmark", "humaneval+")
    lines = [f"# Comparison ({bench}{', ' + stage + ' stage' if bench == 'polyglot' else ''})", ""]
    for m, o in runs:
        lines.append(f"- **{m['run_id']}** ({_describe(m)}): {_rate_summary(o, level)}")
    lines.append("")
    for i, (x, y) in enumerate(pairs):
        lines += _pair_section(*runs[x], *runs[y], level, simultaneous, primary=i == 0)
    return "\n".join(lines)
