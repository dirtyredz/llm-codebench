"""Everyday runs: one answer per fixture per trial for a condition, then a separate grading pass.

Layout and resume reuse `runs.py`: `manifest.json` at the run root, `attempts.jsonl` and
`verdicts.jsonl` per trial. A resume with a different configuration is refused before any request;
a finished invocation sends nothing. Transport failures abort and keep earlier attempts.
"""

import json
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

from openai import OpenAI

from llm_codebench.claude_cli import ClaudeCli
from llm_codebench.everyday import scoring
from llm_codebench.everyday.grader import SummaryGrader
from llm_codebench.everyday.tasks import (
    PROMPT_VERSION,
    SYSTEM_PROMPT,
    build_prompt,
    digest,
    load_fixtures,
    select,
)
from llm_codebench.generate import ENDPOINT, GAP_S, MODEL, _attempt_fields, _attempt_row
from llm_codebench.runs import (
    ARTIFACTS,
    append_jsonl,
    fingerprint,
    git_sha,
    open_run,
    read_jsonl,
    read_manifest,
    trial_dirs,
    write_json_atomic,
)
from llm_codebench.stream import Completion, stream_completion

BENCHMARK = "everyday"
MAX_TOKENS = 2048  # shared by answer and reasoning
LOCAL_DEADLINE_S = 60.0
CLAUDE_DEADLINE_S = 120.0  # includes CLI start-up
SAMPLING = {"temperature": 0.7, "top_p": 0.8, "presence_penalty": 0.0}
EXTRA_SAMPLING = {"top_k": 20, "min_p": 0.0, "repeat_penalty": 1.0}
CONDITIONS = {
    "qwen-off": {"provider": "local", "enable_thinking": False, "reasoning_effort": "off"},
    "qwen-low": {"provider": "local", "enable_thinking": True, "reasoning_effort": "low"},
    "haiku": {"provider": "claude-cli", "model": "claude-haiku-5-5", "effort": "low"},
}


class EverydayLocal:
    """llama-server on gpubox with the everyday sampling and an explicit thinking setting."""

    provider = "local"

    def __init__(self, client, enable_thinking: bool, reasoning_effort: str):
        self.client = client or OpenAI(base_url=ENDPOINT, api_key="none", max_retries=0)
        self.extra_body = {
            "chat_template_kwargs": {
                "enable_thinking": enable_thinking,
                "reasoning_effort": reasoning_effort,
            },
            **EXTRA_SAMPLING,
        }
        self.manifest = {
            "provider": self.provider,
            "endpoint": ENDPOINT,
            "model": MODEL,
            "params": {
                "max_tokens": MAX_TOKENS,
                "deadline_s": LOCAL_DEADLINE_S,
                **SAMPLING,
                **self.extra_body,
                "gap_s": GAP_S,
                "retries": 0,
            },
        }

    def call(self, prompt: str) -> Completion:
        return stream_completion(
            self.client,
            MODEL,
            prompt,
            MAX_TOKENS,
            LOCAL_DEADLINE_S,
            sampling=SAMPLING,
            extra_body=self.extra_body,
        )


def make_backend(condition: str, client=None):
    spec = CONDITIONS[condition]
    if spec["provider"] == "local":
        return EverydayLocal(client, spec["enable_thinking"], spec["reasoning_effort"])
    return ClaudeCli(spec["model"], spec["effort"], CLAUDE_DEADLINE_S, system_prompt=SYSTEM_PROMPT)


def build_manifest(run_id, suite, condition, samples, task_ids, backend_manifest) -> dict:
    m = {
        "run_id": run_id,
        "benchmark": BENCHMARK,
        "condition": condition,
        "git_sha": git_sha(),
        "dataset": f"everyday-fixtures@{digest()}",
        "suite": suite,
        "samples": samples,
        "task_ids": task_ids,
        **backend_manifest,
        "prompt_template": f"{PROMPT_VERSION}/{scoring.SCORING_VERSION}",
        "created_utc": _now(),
    }
    m["fingerprint"] = fingerprint(m)
    return m


def _now() -> str:
    return f"{datetime.now(UTC):%Y-%m-%dT%H:%M:%SZ}"


def run_everyday(
    suite: str,
    condition: str,
    samples: int = 1,
    run_id: str | None = None,
    backend=None,
    sleep=time.sleep,
    artifacts: Path = ARTIFACTS,
) -> Path:
    fixtures = load_fixtures()
    task_ids = select(fixtures, suite)
    run_id = run_id or f"{datetime.now(UTC):%Y%m%dT%H%M%SZ}-everyday-{condition}-{suite}"
    run_dir = artifacts / run_id
    backend = backend or make_backend(condition)
    manifest = open_run(
        run_dir, build_manifest(run_id, suite, condition, samples, task_ids, backend.manifest)
    )
    first = [True]  # no gap before the first request of this invocation
    for trial, trial_dir in enumerate(trial_dirs(run_dir, manifest), start=1):
        trial_dir.mkdir(parents=True, exist_ok=True)
        _run_trial(trial_dir, run_id, trial, task_ids, fixtures, backend, sleep, first)
    return run_dir


def _run_trial(trial_dir, run_id, trial, task_ids, fixtures, backend, sleep, first) -> None:
    path = trial_dir / "attempts.jsonl"
    done = {a["task_id"] for a in read_jsonl(path) if a["status"] != "error"}
    for task_id in task_ids:
        if task_id in done:
            continue
        if not first[0]:
            sleep(GAP_S)
        first[0] = False
        prompt = build_prompt(fixtures[task_id])
        started = _now()
        try:
            c = backend.call(prompt)
        except Exception as exc:
            row = _attempt_row(run_id, task_id, prompt, started, trial=trial, status="error")
            append_jsonl(path, row | {"error": repr(exc)})
            raise SystemExit(f"transport failure on {task_id}: {exc!r}; run aborted") from exc
        fields = _attempt_fields(c, backend.provider)
        fields["timings"]["answer_ttft_ms"] = c.answer_ttft_ms
        append_jsonl(path, _attempt_row(run_id, task_id, prompt, started, trial=trial, **fields))
        print(f"trial {trial} {task_id}: {c.latency_s:.1f}s", flush=True)


def final_attempts(trial_dir: Path) -> dict[str, dict]:
    """task_id -> last attempt (an error row only if nothing better exists)."""
    out: dict[str, dict] = {}
    for a in read_jsonl(trial_dir / "attempts.jsonl"):
        if a["status"] != "error" or a["task_id"] not in out:
            out[a["task_id"]] = a
    return out


def latest_verdicts(trial_dir: Path) -> dict[str, dict]:
    return {v["task_id"]: v for v in read_jsonl(trial_dir / "verdicts.jsonl")}


def grade_run(run_dir: Path, grader=None) -> int:
    """Grade every answered attempt without a current verdict; returns rubric-grader calls made."""
    manifest = read_manifest(run_dir)
    if manifest.get("benchmark") != BENCHMARK:
        raise SystemExit(f"{run_dir} is not an everyday run")
    fixtures = load_fixtures()
    if manifest["dataset"] != f"everyday-fixtures@{digest()}":
        raise SystemExit("fixture file changed since this run; grade it at its git_sha")
    pending = []
    for trial, trial_dir in enumerate(trial_dirs(run_dir, manifest), start=1):
        done = latest_verdicts(trial_dir)
        for task_id, a in final_attempts(trial_dir).items():
            v = done.get(task_id)
            fresh = (
                v and v["prompt_hash"] == a["prompt_hash"] and v["started_utc"] == a["started_utc"]
            )
            if a["status"] != "error" and not (fresh and v["pass"] is not None):
                pending.append((trial, trial_dir, a))
    needs_rubric = any(fixtures[a["task_id"]]["family"] == "summary" for _, _, a in pending)
    if needs_rubric:
        grader = grader or SummaryGrader()
        _stamp_grader(run_dir, manifest, grader.identity())
    calls = 0
    for trial, trial_dir, a in pending:
        fixture = fixtures[a["task_id"]]
        verdict = scoring.grade(fixture, a["raw_response"], a["status"])
        if fixture["family"] == "summary" and verdict["pass"] is None:
            calls += 1
            try:
                judged = grader.judge(fixture, scoring.visible(a["raw_response"]))
            except scoring.FormatError as exc:
                verdict["reason"] = f"grader reply malformed: {exc}"
            else:
                verdict = scoring.combine_summary(verdict, judged) | {"grader": judged}
        row = {
            "task_id": a["task_id"],
            "trial": trial,
            "prompt_hash": a["prompt_hash"],
            "started_utc": a["started_utc"],
            **verdict,
        }
        append_jsonl(trial_dir / "verdicts.jsonl", row)
    print(f"graded {len(pending)} responses ({calls} rubric-grader calls)", flush=True)
    return calls


def _stamp_grader(run_dir: Path, manifest: dict, identity: dict) -> None:
    old = manifest.get("grader")
    if old and old["grader_sha256"] != identity["grader_sha256"]:
        raise SystemExit("this run was graded with a different rubric or grader prompt")
    if not old:
        manifest["grader"] = identity
        write_json_atomic(run_dir / "manifest.json", manifest)


class _ReferenceBackend:
    """Dry-run stand-in: answers each prompt with its fixture's reference, instantly."""

    def __init__(self, condition: str, fixtures: dict[str, dict]):
        self.provider = CONDITIONS[condition]["provider"]
        self.manifest = {"provider": self.provider, "model": "dry-run-fake", "params": {}}
        self.answers = {build_prompt(f): _reference_answer(f) for f in fixtures.values()}

    def call(self, prompt: str) -> Completion:
        text = self.answers[prompt]
        return Completion(
            text,
            "stop",
            len(prompt) // 4,
            len(text) // 4,
            5.0,
            None,
            0.1,
            400.0,
            None,
            answer_ttft_ms=5.0,
        )


def _reference_answer(f: dict) -> str:
    ref = f["reference"]
    return {
        "triage": lambda: json.dumps({"folder": ref["folder"], "priority": ref["priority"]}),
        "summary": lambda: ref["reference_summary"],
        "tagging": lambda: json.dumps({"tags": ref["tags"]}),
        "extraction": lambda: json.dumps(ref["values"]),
        "qa": lambda: ref["accepted"][0] if ref["answerable"] else "NOT IN DOCUMENT",
    }[f["family"]]()


class _AgreeingGrader:
    """Dry-run rubric grader: every fact present, nothing invented."""

    def identity(self) -> dict:
        return {"model": "dry-run-fake", "grader_sha256": "dry-run"}

    def judge(self, fixture: dict, candidate: str) -> dict:
        facts = fixture["reference"]["facts"]
        return {
            "facts": [True] * len(facts),
            "action_ok": True,
            "deadline_ok": True,
            "invented": [],
            "reason": "dry run",
            "facts_expected": facts,
            "served_model": None,
        }


def dry_run(suite: str, condition: str, samples: int) -> str:
    """Show the plan, then run generate -> grade -> report with fakes in a temp dir."""
    from llm_codebench.everyday.report import build_everyday_report

    fixtures = load_fixtures()
    task_ids = select(fixtures, suite)
    real = make_backend(condition) if CONDITIONS[condition]["provider"] == "local" else None
    settings = real.manifest["params"] if real else CONDITIONS[condition]
    for t in task_ids:
        print(f"{t}: prompt {len(build_prompt(fixtures[t]))} chars")
    print(f"condition {condition}: {settings}")
    print(
        f"dry run: {len(task_ids)} fixtures x {samples} trials = {len(task_ids) * samples} "
        "requests would be sent; none sent. Wiring check with fake clients:"
    )
    with tempfile.TemporaryDirectory(prefix="everyday-dry-") as tmp:
        run_dir = run_everyday(
            suite,
            condition,
            samples,
            "dry-run",
            _ReferenceBackend(condition, fixtures),
            lambda s: None,
            Path(tmp),
        )
        grade_run(run_dir, _AgreeingGrader())
        text = build_everyday_report([run_dir])
    print(text)
    return text
