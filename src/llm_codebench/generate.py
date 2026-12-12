"""Generate HumanEval+ completions (one or more trials per task) and write run artifacts."""

import hashlib
import time
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

from evalplus.data import get_human_eval_plus, get_human_eval_plus_hash
from evalplus.data.utils import write_jsonl
from evalplus.sanitize import sanitize
from openai import OpenAI

from llm_codebench.claude import DEFAULT_BUDGET_USD, ClaudeApi
from llm_codebench.claude_cli import ClaudeCli
from llm_codebench.runs import (
    ARTIFACTS,
    append_jsonl,
    fingerprint,
    git_sha,
    open_run,
    read_jsonl,
    trial_dirs,
)
from llm_codebench.stream import stream_completion

SCHEMA_VERSION = 1
ENDPOINT = "http://192.0.2.10:8080/v1"
MODEL = "qwen4-35b-a3b"
MAX_TOKENS = 2048
DEADLINE_S = 180.0
GAP_S = 2.0
# Thinking profile: Qwen card thinking-mode sampling (local-llm README), room for the reasoning.
THINKING_MAX_TOKENS = 16384
THINKING_DEADLINE_S = 900.0
THINKING_SAMPLING = {"temperature": 1.0, "top_p": 0.95, "presence_penalty": 0.0}
THINKING_EXTRA_BODY = {"chat_template_kwargs": {"enable_thinking": True}, "top_k": 20}

# prompt-v1. Copied from upstream evalplus 0.3.1: instruction_prefix in evalplus/codegen.py and the
# message layout in evalplus/provider/openai.py (OpenAIChatDecoder.codegen).
PROMPT_TEMPLATE_VERSION = "prompt-v1"
INSTRUCTION_PREFIX = (
    "Please provide a self-contained Python script that solves the following problem "
    "in a markdown code block:"
)


def build_prompt(task_prompt: str) -> str:
    return INSTRUCTION_PREFIX + f"\n```python\n{task_prompt.strip()}\n```"


def select_tasks(problems: dict, suite: str, limit: int | None = None) -> list[str]:
    ids = [f"HumanEval/{i}" for i in range(10)] if suite == "smoke" else list(problems)
    ids = [t for t in ids if t in problems]
    return ids[:limit] if limit else ids


read_attempts = read_jsonl


def _write_samples(run_dir: Path, attempts: list[dict]) -> None:
    last = {a["task_id"]: a for a in attempts}
    rows = [
        {"task_id": t, "solution": a["solution"]}
        for t, a in last.items()
        if a["status"] in ("ok", "truncated")
    ]
    write_jsonl(str(run_dir / "samples.jsonl"), rows)


def _attempt_row(run_id: str, task_id: str, prompt: str, started: str, **fields) -> dict:
    return {
        "schema_version": SCHEMA_VERSION,
        "run_id": run_id,
        "task_id": task_id,
        "prompt_hash": hashlib.sha256(prompt.encode()).hexdigest(),
        "started_utc": started,
        **fields,
    }


def _attempt_fields(c, provider: str) -> dict:
    """Fields every backend's completion contributes to an attempt row (both benchmarks)."""
    return {
        "status": "truncated" if c.finish_reason == "length" else "ok",
        **({"cost_usd": c.cost_usd} if provider != "local" else {}),
        **({"served_model": c.served_model} if c.served_model else {}),
        "finish_reason": c.finish_reason,
        "raw_response": c.text,
        "usage": {"prompt_tokens": c.prompt_tokens, "completion_tokens": c.completion_tokens},
        "timings": {
            "ttft_ms": c.ttft_ms,
            "reasoning_ttft_ms": c.reasoning_ttft_ms,
            "latency_s": c.latency_s,
            "output_tok_per_s": c.output_tok_per_s,
            "server_decode_tok_s": c.server_decode_tok_s,
        },
    }


class LocalBackend:
    """Default backend: the local llama-server endpoint (OpenAI-compatible)."""

    provider = "local"

    def __init__(self, client, thinking: bool = False):
        self.client = client or OpenAI(base_url=ENDPOINT, api_key="none", max_retries=0)
        self.thinking = thinking
        self.max_tokens = THINKING_MAX_TOKENS if thinking else MAX_TOKENS
        self.deadline_s = THINKING_DEADLINE_S if thinking else DEADLINE_S
        params = {
            "max_tokens": self.max_tokens,
            "temperature": 1.0 if thinking else 0,
            "thinking": thinking,
            "deadline_s": self.deadline_s,
            "gap_s": GAP_S,
            "retries": 0,
        }
        if thinking:
            params |= {"top_p": 0.95, "top_k": 20, "presence_penalty": 0.0}
        self.manifest = {
            "provider": self.provider,
            "endpoint": ENDPOINT,
            "model": MODEL,
            "params": params,
        }

    def before(self, prompt: str) -> None:
        pass

    def call(self, prompt: str):
        if not self.thinking:
            return stream_completion(self.client, MODEL, prompt, self.max_tokens, self.deadline_s)
        return stream_completion(
            self.client,
            MODEL,
            prompt,
            self.max_tokens,
            self.deadline_s,
            sampling=THINKING_SAMPLING,
            extra_body=THINKING_EXTRA_BODY,
        )


def check_provider_flags(provider: str, thinking: bool, effort: str | None) -> None:
    if thinking and provider != "local":
        raise SystemExit(f"--thinking only applies to provider local, not {provider}")
    if provider == "claude-cli" and not effort:
        raise SystemExit("--effort is required for provider claude-cli (pin it; e.g. medium)")
    if effort and provider != "claude-cli":
        raise SystemExit(f"--effort only applies to provider claude-cli, not {provider}")


def make_backend(
    provider: str,
    model: str | None,
    client,
    budget_usd: float,
    prior: float,
    thinking: bool = False,
    effort: str | None = None,
    deadline_s: float = DEADLINE_S,
):
    if provider == "local":
        return LocalBackend(client, thinking)
    if not model:
        raise SystemExit(f"--model is required for provider {provider}")
    if provider == "claude-cli":
        return ClaudeCli(model, effort, deadline_s)
    if client is None:
        from anthropic import Anthropic

        client = Anthropic(max_retries=0)
    return ClaudeApi(model, client, budget_usd, prior, deadline_s)


def prior_cost(run_dir: Path) -> float:
    return sum(
        a.get("cost_usd") or 0.0 for f in run_dir.glob("**/attempts.jsonl") for a in read_jsonl(f)
    )


def generate(
    suite: str,
    limit: int | None = None,
    run_id: str | None = None,
    dry_run: bool = False,
    problems: dict | None = None,
    client=None,
    sleep=time.sleep,
    provider: str = "local",
    model: str | None = None,
    budget_usd: float = DEFAULT_BUDGET_USD,
    thinking: bool = False,
    effort: str | None = None,
    samples: int = 1,
) -> Path | None:
    check_provider_flags(provider, thinking, effort)
    problems = problems if problems is not None else get_human_eval_plus()
    task_ids = select_tasks(problems, suite, limit)
    if dry_run:
        for t in task_ids:
            print(t, hashlib.sha256(build_prompt(problems[t]["prompt"]).encode()).hexdigest()[:12])
        print(f"dry run: {len(task_ids)} tasks x {samples} samples, no requests sent")
        return None

    run_id = run_id or f"{datetime.now(UTC):%Y%m%dT%H%M%SZ}-{suite}"
    run_dir = ARTIFACTS / run_id
    backend = make_backend(
        provider, model, client, budget_usd, prior_cost(run_dir), thinking, effort
    )
    manifest = open_run(run_dir, _manifest(run_id, suite, task_ids, samples, backend.manifest))
    trials = trial_dirs(run_dir, manifest)

    pending = [True]  # no gap before the first request of this invocation
    for trial, trial_dir in enumerate(trials, start=1):
        trial_dir.mkdir(parents=True, exist_ok=True)
        if suite == "smoke":
            write_jsonl(str(trial_dir / "dataset-override.jsonl"), [problems[t] for t in task_ids])
        try:
            _run_trial(
                trial_dir, run_id, trial, task_ids, problems, backend, provider, sleep, pending
            )
        finally:
            _write_samples(trial_dir, read_jsonl(trial_dir / "attempts.jsonl"))
    return run_dir


def _run_trial(trial_dir, run_id, trial, task_ids, problems, backend, provider, sleep, pending):
    """One fresh request per task not yet answered in this trial; transport errors abort."""
    attempts_path = trial_dir / "attempts.jsonl"
    done = {a["task_id"] for a in read_jsonl(attempts_path) if a["status"] != "error"}
    for task_id in task_ids:
        if task_id in done:
            continue
        if not pending[0]:
            sleep(GAP_S)
        pending[0] = False
        prompt = build_prompt(problems[task_id]["prompt"])
        started = f"{datetime.now(UTC):%Y-%m-%dT%H:%M:%SZ}"
        backend.before(prompt)
        try:
            c = backend.call(prompt)
        except Exception as exc:
            append_jsonl(
                attempts_path,
                _attempt_row(
                    run_id, task_id, prompt, started, trial=trial, status="error", error=repr(exc)
                ),
            )
            raise SystemExit(f"transport failure on {task_id}: {exc!r}; run aborted") from exc
        fields = _attempt_fields(c, provider)
        fields["solution"] = sanitize(c.text, problems[task_id]["entry_point"])
        append_jsonl(
            attempts_path, _attempt_row(run_id, task_id, prompt, started, trial=trial, **fields)
        )
        print(f"trial {trial} {task_id}: done in {c.latency_s:.1f}s", flush=True)


def _manifest(run_id: str, suite: str, task_ids: list[str], samples: int, backend: dict) -> dict:
    dataset_hash = get_human_eval_plus_hash()
    m = {
        "run_id": run_id,
        "benchmark": "humaneval+",
        "git_sha": git_sha(),
        "evalplus_version": version("evalplus"),
        "dataset_hash": dataset_hash,
        "dataset": f"humaneval+@{dataset_hash}/evalplus-{version('evalplus')}",
        "suite": suite,
        "samples": samples,
        "task_ids": task_ids,
        **backend,
        "prompt_template": PROMPT_TEMPLATE_VERSION,
        "created_utc": f"{datetime.now(UTC):%Y-%m-%dT%H:%M:%SZ}",
    }
    m["fingerprint"] = fingerprint(m)
    return m
