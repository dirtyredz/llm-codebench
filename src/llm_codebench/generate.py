"""Generate HumanEval+ completions from the local endpoint and write run artifacts."""

import hashlib
import json
import subprocess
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
ARTIFACTS = Path(__file__).resolve().parents[2] / "artifacts"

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


def _git_sha() -> str | None:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=Path(__file__).parent,
            capture_output=True,
            text=True,
            check=True,
        )
        return out.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def read_attempts(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def _append(path: Path, row: dict) -> None:
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row) + "\n")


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


def _make_backend(
    provider: str,
    model: str | None,
    client,
    budget_usd: float,
    prior: float,
    thinking: bool = False,
):
    if provider == "local":
        return LocalBackend(client, thinking)
    if not model:
        raise SystemExit(f"--model is required for provider {provider}")
    if provider == "claude-cli":
        return ClaudeCli(model, DEADLINE_S)
    if client is None:
        from anthropic import Anthropic

        client = Anthropic(max_retries=0)
    return ClaudeApi(model, client, budget_usd, prior, DEADLINE_S)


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
) -> Path | None:
    if thinking and provider != "local":
        raise SystemExit(f"--thinking only applies to provider local, not {provider}")
    problems = problems if problems is not None else get_human_eval_plus()
    task_ids = select_tasks(problems, suite, limit)
    if dry_run:
        for t in task_ids:
            print(t, hashlib.sha256(build_prompt(problems[t]["prompt"]).encode()).hexdigest()[:12])
        print(f"dry run: {len(task_ids)} tasks, no requests sent")
        return None

    run_id = run_id or f"{datetime.now(UTC):%Y%m%dT%H%M%SZ}-{suite}"
    run_dir = ARTIFACTS / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    attempts_path = run_dir / "attempts.jsonl"
    done = {a["task_id"] for a in read_attempts(attempts_path) if a["status"] != "error"}

    prior = sum(a.get("cost_usd") or 0.0 for a in read_attempts(attempts_path))
    backend = _make_backend(provider, model, client, budget_usd, prior, thinking)

    manifest_path = run_dir / "manifest.json"
    if manifest_path.exists():
        old = json.loads(manifest_path.read_text(encoding="utf-8"))
        have = (
            old.get("provider", "local"),
            old.get("model"),
            bool(old.get("params", {}).get("thinking", False)),
        )
        want = (
            backend.manifest["provider"],
            backend.manifest["model"],
            bool(backend.manifest["params"].get("thinking", False)),
        )
        if have != want:
            raise SystemExit(
                f"run {run_id} was started with provider/model/thinking {have}, not {want}; "
                "use a new --run-id"
            )
    else:
        manifest_path.write_text(
            json.dumps(_manifest(run_id, suite, task_ids, backend.manifest), indent=2),
            encoding="utf-8",
        )
    if suite == "smoke":
        write_jsonl(str(run_dir / "dataset-override.jsonl"), [problems[t] for t in task_ids])

    first = True
    try:
        for task_id in task_ids:
            if task_id in done:
                continue
            if not first:
                sleep(GAP_S)
            first = False
            prompt = build_prompt(problems[task_id]["prompt"])
            started = f"{datetime.now(UTC):%Y-%m-%dT%H:%M:%SZ}"
            backend.before(prompt)
            try:
                c = backend.call(prompt)
            except Exception as exc:
                _append(
                    attempts_path,
                    _attempt_row(run_id, task_id, prompt, started, status="error", error=repr(exc)),
                )
                raise SystemExit(f"transport failure on {task_id}: {exc!r}; run aborted") from exc
            _append(
                attempts_path,
                _attempt_row(
                    run_id,
                    task_id,
                    prompt,
                    started,
                    status="truncated" if c.finish_reason == "length" else "ok",
                    **({"cost_usd": c.cost_usd} if provider != "local" else {}),
                    finish_reason=c.finish_reason,
                    raw_response=c.text,
                    solution=sanitize(c.text, problems[task_id]["entry_point"]),
                    usage={
                        "prompt_tokens": c.prompt_tokens,
                        "completion_tokens": c.completion_tokens,
                    },
                    timings={
                        "ttft_ms": c.ttft_ms,
                        "reasoning_ttft_ms": c.reasoning_ttft_ms,
                        "latency_s": c.latency_s,
                        "output_tok_per_s": c.output_tok_per_s,
                        "server_decode_tok_s": c.server_decode_tok_s,
                    },
                ),
            )
            print(f"{task_id}: done in {c.latency_s:.1f}s", flush=True)
    finally:
        _write_samples(run_dir, read_attempts(attempts_path))
    return run_dir


def _manifest(run_id: str, suite: str, task_ids: list[str], backend: dict) -> dict:
    return {
        "run_id": run_id,
        "git_sha": _git_sha(),
        "evalplus_version": version("evalplus"),
        "dataset_hash": get_human_eval_plus_hash(),
        "suite": suite,
        "task_ids": task_ids,
        **backend,
        "prompt_template": PROMPT_TEMPLATE_VERSION,
        "created_utc": f"{datetime.now(UTC):%Y-%m-%dT%H:%M:%SZ}",
    }
