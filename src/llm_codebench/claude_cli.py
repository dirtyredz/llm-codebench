"""Claude Code (`claude -p`) backend on the subscription: no API key, cost recorded not capped."""

import json
import shutil
import subprocess
import tempfile
import time

from llm_codebench.stream import Completion

SYSTEM_PROMPT = "You are a helpful programming assistant. Answer exactly as the user asks."
NOTE = "Claude Code harness on subscription (claude -p); not directly comparable to a raw API call"


def build_command(model: str) -> list[str]:
    return [
        shutil.which("claude") or "claude",
        "-p",
        "--model",
        model,
        "--output-format",
        "json",
        "--tools",
        "",
        "--system-prompt",
        SYSTEM_PROMPT,
        "--no-session-persistence",
        "--strict-mcp-config",
        "--disable-slash-commands",
        "--setting-sources",
        "",
    ]


def default_runner(cmd: list[str], prompt: str, cwd: str, timeout: float):
    return subprocess.run(
        cmd,
        input=prompt,
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=timeout,
    )


def parse_result(stdout: str, latency_s: float) -> Completion:
    data = json.loads(stdout)
    if data.get("is_error"):
        raise RuntimeError(f"claude -p reported an error: {data.get('result')!r}")
    u = data.get("usage") or {}
    in_tok = sum(u.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens"))
    in_tok += u.get("cache_read_input_tokens") or 0
    out_tok = u.get("output_tokens")
    return Completion(
        text=data["result"],
        finish_reason="length" if data.get("stop_reason") == "max_tokens" else "stop",
        prompt_tokens=in_tok if u else None,
        completion_tokens=out_tok,
        ttft_ms=None,
        reasoning_ttft_ms=None,
        latency_s=latency_s,
        output_tok_per_s=(out_tok / latency_s if out_tok and latency_s else None),
        server_decode_tok_s=None,
        cost_usd=data.get("total_cost_usd"),
    )


class ClaudeCli:
    provider = "claude-cli"

    def __init__(
        self, model: str, deadline_s: float, runner=default_runner, clock=time.perf_counter
    ):
        self.model, self.deadline_s, self.runner, self.clock = model, deadline_s, runner, clock
        self.manifest = {
            "provider": self.provider,
            "model": model,
            "note": NOTE,
            "params": {
                "command": build_command(model)[1:],
                "deadline_s": deadline_s,
                "retries": 0,
                "cost_cap": "none (subscription; cost_usd recorded only)",
            },
        }

    def before(self, prompt: str) -> None:
        pass

    def call(self, prompt: str) -> Completion:
        t0 = self.clock()
        with tempfile.TemporaryDirectory(
            prefix="codebench-cli-", ignore_cleanup_errors=True
        ) as cwd:
            proc = self.runner(build_command(self.model), prompt, cwd, self.deadline_s)
        if proc.returncode != 0:
            raise RuntimeError(f"claude -p exit {proc.returncode}: {proc.stderr[-300:]!r}")
        return parse_result(proc.stdout, self.clock() - t0)
