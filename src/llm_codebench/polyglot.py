# The prompt text in this file comes from Aider, under the Apache License 2.0 (see NOTICE).
"""Aider Polyglot exercises, codebench whole-file protocol, two tries.

Per trial and exercise: a first-turn request (instructions + editable starter files; reply = one
JSON object mapping each editable path to its full new text), scored on buildhost; on any first-turn
failure, exactly one repair request (current files + bounded test output, or the format
diagnostic and the unchanged starters), scored once. Every model call and verdict is persisted,
so a restart never repeats a completed call and an infrastructure failure never becomes a model
failure.
"""

import hashlib
import json
import subprocess
import tarfile
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from statistics import median

from llm_codebench import statistics as st
from llm_codebench.generate import _attempt_fields, check_provider_flags, make_backend
from llm_codebench.runs import (
    ARTIFACTS,
    append_jsonl,
    fingerprint,
    git_sha,
    open_run,
    read_jsonl,
    trial_dirs,
)
from llm_codebench.score import SCRIPT, score_remote

POLYGLOT_REPO = "https://github.com/Aider-AI/polyglot-benchmark"
POLYGLOT_SHA = "7e0611e77b54e2dea774cdc0aa00cf9f7ed6144f"
CHECKOUT = (
    Path(__file__).resolve().parents[2] / ".cache" / f"polyglot-benchmark-{POLYGLOT_SHA[:12]}"
)
LANGUAGES = ("cpp", "go", "java", "javascript", "python", "rust")
EXPECTED_EXERCISES = 225
PROTOCOL = "polyglot-wholefile-v1"
LABEL = "Aider Polyglot exercises, codebench whole-file protocol, two tries"
# Fixed smoke set: all six languages, multi-file exercises (cpp .h/.cpp, java hangman).
SMOKE_IDS = [
    "cpp/bank-account",
    "cpp/clock",
    "go/bowling",
    "java/hangman",
    "java/bowling",
    "javascript/bowling",
    "javascript/list-ops",
    "python/bowling",
    "python/list-ops",
    "rust/bowling",
]
SUBSET75_FILE = Path(__file__).with_name("polyglot_subset75.json")
CLAUDE_DEADLINE_S = 600.0
CAND_TIMEOUT_S = 180  # upstream aider run_unit_tests timeout
SCORE_PARALLEL = 3
SCORE_BATCH_TIMEOUT_S = 6 * 3600
FEEDBACK_HEAD, FEEDBACK_TAIL = 2000, 6000
GAP_S = 2.0

# Upstream aider benchmark prompts (benchmark/prompts.py), naming relative paths.
ADDENDUM = """
####

Use the above instructions to modify the supplied files: {file_list}
Don't change the names of existing functions or classes, as they may be referenced from other code like unit tests, etc.
Only use standard libraries, don't suggest installing any packages.
"""  # noqa: E501
TEST_FAILURES = """
####

See the testing errors above.
The tests are correct, don't try and change them.
Fix the code in {file_list} to resolve the errors.
"""
REPLY_FORMAT = """
Reply with one JSON object and nothing else. Its keys must be exactly these file paths: {paths}.
Each value is the complete new contents of that file as a string.
"""


class FormatError(ValueError):
    pass


@dataclass(frozen=True)
class Exercise:
    task_id: str
    language: str
    name: str
    root: Path
    editable: tuple[str, ...]


def ensure_checkout(path: Path = CHECKOUT) -> Path:
    """The pinned exercise repository on this machine (prompts only; nothing in it runs here)."""
    if not (path / ".git").exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "-q", POLYGLOT_REPO, str(path)], check=True)
        subprocess.run(["git", "-C", str(path), "checkout", "-q", POLYGLOT_SHA], check=True)
    head = subprocess.run(
        ["git", "-C", str(path), "rev-parse", "HEAD"], capture_output=True, text=True, check=True
    ).stdout.strip()
    if head != POLYGLOT_SHA:
        raise SystemExit(f"{path} is at {head}, not the pinned {POLYGLOT_SHA}")
    return path


def editable_files(config: dict) -> tuple[str, ...]:
    """Solution files minus upstream's ignore set (same rule as scripts/buildhost/polyglot/grade.sh)."""
    files = config["files"]
    ignore = {"CMakeLists.txt", "Cargo.toml", *files.get("test", []), *files.get("example", [])}
    return tuple(
        p
        for p in files.get("solution", [])
        if p not in ignore and not p.startswith((".meta/", ".docs/"))
    )


def inventory(root: Path) -> dict[str, Exercise]:
    out = {}
    for lang in LANGUAGES:
        for d in sorted((root / lang / "exercises" / "practice").iterdir()):
            config = json.loads((d / ".meta" / "config.json").read_text(encoding="utf-8"))
            tid = f"{lang}/{d.name}"
            out[tid] = Exercise(tid, lang, d.name, d, editable_files(config))
    return out


def instructions(ex: Exercise) -> str:
    docs = ex.root / ".docs"
    parts = [docs / "introduction.md", docs / "instructions.md", docs / "instructions.append.md"]
    text = "".join(p.read_text(encoding="utf-8") for p in parts if p.exists())
    return text + ADDENDUM.format(file_list=" ".join(ex.editable))


def starters(ex: Exercise) -> dict[str, str]:
    return {p: (ex.root / p).read_text(encoding="utf-8") for p in ex.editable}


def _files_block(files: dict[str, str]) -> str:
    return "\n".join(f"{p}\n```\n{text}\n```\n" for p, text in files.items())


def build_prompt(ex: Exercise, files: dict[str, str]) -> str:
    return (
        instructions(ex)
        + "\nCurrent files:\n\n"
        + _files_block(files)
        + REPLY_FORMAT.format(paths=json.dumps(list(ex.editable)))
    )


def build_repair_prompt(ex: Exercise, files: dict[str, str], feedback: str) -> str:
    return (
        instructions(ex)
        + "\nCurrent files:\n\n"
        + _files_block(files)
        + "\n"
        + feedback
        + TEST_FAILURES.format(file_list=" ".join(ex.editable))
        + REPLY_FORMAT.format(paths=json.dumps(list(ex.editable)))
    )


def bounded_feedback(output: str) -> str:
    if len(output) <= FEEDBACK_HEAD + FEEDBACK_TAIL:
        return output
    return output[:FEEDBACK_HEAD] + "\n...[output truncated]...\n" + output[-FEEDBACK_TAIL:]


def parse_reply(text: str, allowed: tuple[str, ...]) -> dict[str, str]:
    """The reply's JSON object; any deviation from exactly the allowed paths is a format failure."""
    body = text.strip()
    start, end = body.find("{"), body.rfind("}")
    if start < 0 or end < start:
        raise FormatError("no JSON object found in the reply")

    def no_duplicates(pairs):
        keys = [k for k, _ in pairs]
        dupes = sorted({k for k in keys if keys.count(k) > 1})
        if dupes:
            raise FormatError(f"duplicate paths: {', '.join(dupes)}")
        return dict(pairs)

    try:
        data = json.loads(body[start : end + 1], object_pairs_hook=no_duplicates)
    except json.JSONDecodeError as exc:
        raise FormatError(f"reply is not valid JSON: {exc}") from exc
    if not isinstance(data, dict) or not all(isinstance(v, str) for v in data.values()):
        raise FormatError("reply must be one object mapping paths to file contents (strings)")
    extra = sorted(set(data) - set(allowed))
    missing = sorted(set(allowed) - set(data))
    if extra:
        raise FormatError(f"paths not allowed: {', '.join(extra)}")
    if missing:
        raise FormatError(f"missing paths: {', '.join(missing)}")
    return {p: data[p] for p in allowed}


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _now() -> str:
    return f"{datetime.now(UTC):%Y-%m-%dT%H:%M:%SZ}"


def _last(rows: list[dict], task_id: str, stage: int, ok_only: bool = False) -> dict | None:
    hits = [
        r
        for r in rows
        if r["task_id"] == task_id
        and r["stage"] == stage
        and not (ok_only and r.get("status") == "error")
    ]
    return hits[-1] if hits else None


def trial_outcomes(trial_dir: Path, stage: str = "final") -> dict[str, bool]:
    """Scored outcomes of one trial; tasks without a decisive verdict are absent (incomplete)."""
    verdicts = read_jsonl(trial_dir / "verdicts.jsonl")
    out = {}
    for t in {v["task_id"] for v in verdicts}:
        first, second = _last(verdicts, t, 1), _last(verdicts, t, 2)
        if first is None:
            continue
        if first["status"] == "pass" or stage == "first":
            out[t] = first["status"] == "pass"
        elif second is not None:
            out[t] = second["status"] == "pass"
    return out


def scorer_images(run_dir: Path, manifest: dict) -> list[str]:
    return sorted(
        {
            v["image_id"]
            for d in trial_dirs(run_dir, manifest)
            for v in read_jsonl(d / "verdicts.jsonl")
            if v.get("image_id")
        }
    )


def remote_scorer(batch_dir: Path) -> int:
    extra = ("-TimeoutSec", str(SCORE_BATCH_TIMEOUT_S), "-Parallel", str(SCORE_PARALLEL))
    return score_remote(batch_dir, "polyglot", SCRIPT, *extra)


def _score(run_dir, trials, exercises, stage, candidates, scorer) -> None:
    """Score {(trial, task_id): files} in one buildhost batch; record every verdict that came back."""
    if not candidates:
        return
    score_dir = run_dir / "score"
    score_dir.mkdir(exist_ok=True)
    n = len(list(score_dir.iterdir())) + 1
    batch = score_dir / f"{n:03d}-s{stage}-{datetime.now(UTC):%Y%m%dT%H%M%S}"
    batch.mkdir()
    keys = {}
    with tarfile.open(batch / "batch.tar", "w") as tar:
        index = []
        for (trial, tid), files in candidates.items():
            ex = exercises[tid]
            key = f"t{trial}-s{stage}-{ex.language}-{ex.name}"
            keys[key] = (trial, tid, files)
            index.append(f"{key}\t{ex.language}\t{ex.name}\n")
            for rel, text in files.items():
                _add(tar, f"cands/{key}/{rel}", text)
        _add(tar, "index.tsv", "".join(index))
    code = scorer(batch)
    eval_dir = batch / "eval"
    image = (
        (eval_dir / "image-id").read_text().strip() if (eval_dir / "image-id").exists() else None
    )
    scored = 0
    for key, (trial, tid, files) in keys.items():
        res = eval_dir / "results" / f"{key}.json"
        if not res.exists():
            continue
        r = json.loads(res.read_text(encoding="utf-8"))
        if r["status"] not in ("pass", "fail", "timeout"):
            continue
        log = eval_dir / "logs" / f"{key}.log"
        output = log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""
        row = {
            "task_id": tid,
            "stage": stage,
            "status": r["status"],
            "exit_code": r["exit_code"],
            "seconds": r.get("seconds"),
            "candidate_hash": _sha(json.dumps(files, sort_keys=True)),
            "output": output,
            "batch": batch.name,
            "image_id": image,
            "scored_utc": _now(),
        }
        append_jsonl(trials[trial - 1] / "verdicts.jsonl", row)
        scored += 1
    if scored < len(keys):
        raise SystemExit(
            f"scoring incomplete: {scored}/{len(keys)} stage-{stage} candidates have a verdict "
            f"(scorer exit {code}; see {batch}); re-run the same command to resume"
        )


def _add(tar: tarfile.TarFile, name: str, text: str) -> None:
    import io

    data = text.encode("utf-8")
    info = tarfile.TarInfo(name)
    info.size, info.mode = len(data), 0o644
    tar.addfile(info, io.BytesIO(data))


class _Caller:
    """Sends one request, persists the attempt row, keeps the request gap between calls."""

    def __init__(self, run_id, backend, provider, sleep):
        self.run_id, self.backend, self.provider, self.sleep = run_id, backend, provider, sleep
        self.first = True

    def __call__(self, trial_dir, trial, ex, stage, prompt):
        if not self.first:
            self.sleep(GAP_S)
        self.first = False
        path = trial_dir / "attempts.jsonl"
        row = {
            "run_id": self.run_id,
            "trial": trial,
            "task_id": ex.task_id,
            "stage": stage,
            "input_hash": _sha(prompt),
            "started_utc": _now(),
        }
        self.backend.before(prompt)
        try:
            c = self.backend.call(prompt)
        except Exception as exc:
            append_jsonl(path, {**row, "status": "error", "error": repr(exc)})
            raise SystemExit(f"transport failure on {ex.task_id}: {exc!r}; run aborted") from exc
        row |= _attempt_fields(c, self.provider)
        try:
            row |= {"files": parse_reply(c.text, ex.editable), "format_error": None}
        except FormatError as exc:
            row |= {"files": None, "format_error": str(exc)}
        append_jsonl(path, row)
        print(f"trial {trial} stage {stage} {ex.task_id}: {c.latency_s:.1f}s", flush=True)


def _format_verdict(trial_dir: Path, tid: str, stage: int, error: str) -> None:
    row = {"task_id": tid, "stage": stage, "status": "format", "format_error": error}
    append_jsonl(trial_dir / "verdicts.jsonl", row | {"scored_utc": _now()})


def _stage(run_dir, trials, exercises, task_ids, stage, call, scorer) -> None:
    """Request every missing stage-N answer, then score the unscored ones in one batch."""
    for trial, d in enumerate(trials, start=1):
        attempts, verdicts = read_jsonl(d / "attempts.jsonl"), read_jsonl(d / "verdicts.jsonl")
        for tid in task_ids:
            if _last(attempts, tid, stage, ok_only=True):
                continue
            ex = exercises[tid]
            if stage == 1:
                call(d, trial, ex, 1, build_prompt(ex, starters(ex)))
                continue
            first_v = _last(verdicts, tid, 1)
            if first_v is None or first_v["status"] == "pass":
                continue
            first_a = _last(attempts, tid, 1, ok_only=True)
            if first_v["status"] == "format":
                files = starters(ex)
                feedback = f"Your previous reply could not be used: {first_a['format_error']}\n"
            else:
                files, feedback = first_a["files"], bounded_feedback(first_v["output"])
            call(d, trial, ex, 2, build_repair_prompt(ex, files, feedback))
    pending = {}
    for trial, d in enumerate(trials, start=1):
        attempts, verdicts = read_jsonl(d / "attempts.jsonl"), read_jsonl(d / "verdicts.jsonl")
        for tid in task_ids:
            a = _last(attempts, tid, stage, ok_only=True)
            if a is None or _last(verdicts, tid, stage):
                continue
            if a["files"] is None:
                _format_verdict(d, tid, stage, a["format_error"])
            else:
                pending[(trial, tid)] = a["files"]
    _score(run_dir, trials, exercises, stage, pending, scorer)


def subset75_ids() -> list[str]:
    """The committed seeded stratified sample (see scripts/bench/make_subset75.py)."""
    return json.loads(SUBSET75_FILE.read_text(encoding="utf-8"))["task_ids"]


def select_ids(exercises: dict[str, Exercise], suite: str, limit: int | None) -> list[str]:
    if suite == "full" and len(exercises) != EXPECTED_EXERCISES:
        raise SystemExit(f"inventory has {len(exercises)} exercises, expected {EXPECTED_EXERCISES}")
    if suite == "smoke":
        ids = SMOKE_IDS
    elif suite == "subset75":
        ids = subset75_ids()
        if missing := [i for i in ids if i not in exercises]:
            raise SystemExit(f"subset75 ids not in the inventory: {missing[:3]}")
    else:
        ids = sorted(exercises)
    return ids[:limit] if limit else list(ids)


def _dry_run(exercises, task_ids, samples) -> None:
    sizes: dict[str, list[int]] = {}
    for tid in task_ids:
        ex = exercises[tid]
        sizes.setdefault(ex.language, []).append(len(build_prompt(ex, starters(ex))))
    for lang, s in sorted(sizes.items()):
        print(
            f"{lang}: {len(s)} exercises, first-turn prompt chars median {median(s):.0f} "
            f"max {max(s)} (~{max(s) // 4} tokens)"
        )
    print(f"dry run: {len(task_ids)} exercises x {samples} samples, no requests sent")


def run_polyglot(
    suite: str,
    limit: int | None = None,
    run_id: str | None = None,
    dry_run: bool = False,
    provider: str = "local",
    model: str | None = None,
    thinking: bool = False,
    effort: str | None = None,
    samples: int = 1,
    client=None,
    sleep=time.sleep,
    scorer=remote_scorer,
    root: Path | None = None,
) -> Path | None:
    check_provider_flags(provider, thinking, effort)
    if provider == "claude":
        raise SystemExit("polyglot runs use claude-cli (subscription) or local, not the paid API")
    exercises = inventory(root or ensure_checkout())
    task_ids = select_ids(exercises, suite, limit)
    if dry_run:
        _dry_run(exercises, task_ids, samples)
        return None
    run_id = run_id or f"{datetime.now(UTC):%Y%m%dT%H%M%SZ}-polyglot-{suite}"
    run_dir = ARTIFACTS / run_id
    backend = make_backend(
        provider, model, client, 0.0, 0.0, thinking, effort, deadline_s=CLAUDE_DEADLINE_S
    )
    manifest = {
        "run_id": run_id,
        "benchmark": "polyglot",
        "label": LABEL,
        "git_sha": git_sha(),
        "dataset": f"polyglot-benchmark@{POLYGLOT_SHA}",
        "suite": suite,
        "samples": samples,
        "task_ids": task_ids,
        **backend.manifest,
        "prompt_template": PROTOCOL,
        "scoring": {"cand_timeout_s": CAND_TIMEOUT_S, "image": "codebench-polyglot:1"},
        "created_utc": _now(),
    }
    manifest["fingerprint"] = fingerprint(manifest)
    manifest = open_run(run_dir, manifest)
    trials = trial_dirs(run_dir, manifest)
    for d in trials:
        d.mkdir(parents=True, exist_ok=True)
    call = _Caller(run_id, backend, provider, sleep)
    for stage in (1, 2):
        _stage(run_dir, trials, exercises, task_ids, stage, call, scorer)
    return run_dir


def build_polyglot_report(run_dir: Path, manifest: dict) -> str:
    trials = trial_dirs(run_dir, manifest)
    expected = manifest["task_ids"]
    lines = [f"# Report: {manifest['run_id']}", "", f"{LABEL}. Model {manifest['model']}.", ""]
    lines += [
        "| Trial | First-turn pass | Final pass | Format failures | Unscored |",
        "|---|---|---|---|---|",
    ]
    per_stage = {"first": [], "final": []}
    for k, d in enumerate(trials, start=1):
        first, final = trial_outcomes(d, "first"), trial_outcomes(d, "final")
        per_stage["first"].append(first)
        per_stage["final"].append(final)
        fmt = sum(v["status"] == "format" for v in read_jsonl(d / "verdicts.jsonl"))
        unscored = sum(t not in final for t in expected)
        lines.append(
            f"| {k} | {sum(first.get(t, False) for t in expected)}/{len(expected)} "
            f"| {sum(final.get(t, False) for t in expected)}/{len(expected)} | {fmt} | {unscored} |"
        )
    lines.append("")
    for stage, rows in per_stage.items():
        if all(t in r for r in rows for t in expected):
            outcomes = {t: [r[t] for r in rows] for t in expected}
            b = st.bootstrap_mean(outcomes)
            lines.append(
                f"{stage} pass rate: {100 * b['mean']:.1f}% "
                f"(task bootstrap 95% CI {100 * b['lo']:.1f} to {100 * b['hi']:.1f})"
            )
        else:
            lines.append(f"{stage} pass rate: INCOMPLETE (some exercises have no verdict)")
    lines += ["", "Trials are never pooled into a best-of-n score.", ""]
    return "\n".join(lines)
