"""Claude Code (`claude -p`) backend on the subscription: no API key, cost recorded not capped."""

import json
import os
import shutil
import subprocess
import tempfile
import time

from llm_codebench.stream import Completion

SYSTEM_PROMPT = "You are a helpful programming assistant. Answer exactly as the user asks."
NOTE = "Claude Code harness on subscription (claude -p); not directly comparable to a raw API call"
EFFORTS = ("low", "medium", "high", "xhigh", "max")
# Removed from the child environment so `claude -p` can only authenticate with the subscription
# login; any of these would route requests to paid API billing or another provider.
PAID_ENV = (
    "ANTHROPIC_API_KEY",
    "ANTHROPIC_AUTH_TOKEN",
    "ANTHROPIC_BASE_URL",
    "CLAUDE_CODE_USE_BEDROCK",
    "CLAUDE_CODE_USE_VERTEX",
    "CLAUDE_CODE_USE_FOUNDRY",
)


# Inherited from the launching Claude Code / Command Deck session; they route or hook the child.
SESSION_ENV_PREFIXES = ("CLAUDE_CODE_", "CLAUDE_AGENT", "COMMAND_DECK_", "CLAUDECODE")
KEEP_ENV = ("CLAUDE_CODE_OAUTH_TOKEN",)  # subscription login, if that is how auth is supplied


def build_command(model: str, effort: str, system_prompt: str = SYSTEM_PROMPT) -> list[str]:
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
        system_prompt,
        "--no-session-persistence",
        "--strict-mcp-config",
        "--disable-slash-commands",
        "--setting-sources",
        "",
        "--effort",
        effort,
    ]


def subscription_env() -> dict[str, str]:
    return {
        k: v
        for k, v in os.environ.items()
        if k not in PAID_ENV and (k in KEEP_ENV or not k.upper().startswith(SESSION_ENV_PREFIXES))
    }


def kill_tree(proc: subprocess.Popen) -> None:
    """Kill the child and descendants (claude.CMD grandchild would hold the pipes)."""
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, check=False
        )
    proc.kill()


def run_tree(cmd: list[str], prompt: str, cwd: str, timeout: float, env: dict[str, str]):
    """subprocess.run semantics (raises TimeoutExpired), but the whole tree dies on timeout."""
    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        cwd=cwd,
        env=env,
    )
    try:
        out, err = proc.communicate(prompt, timeout=timeout)
    except subprocess.TimeoutExpired:
        kill_tree(proc)
        proc.communicate()
        raise
    return subprocess.CompletedProcess(cmd, proc.returncode, out, err)


def default_runner(cmd: list[str], prompt: str, cwd: str, timeout: float):
    return run_tree(cmd, prompt, cwd, timeout, subscription_env())


def cli_version() -> str | None:
    try:
        out = default_runner([shutil.which("claude") or "claude", "--version"], "", ".", 60)
        return out.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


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
        served_model=",".join(sorted(data.get("modelUsage") or {})) or None,
    )


class ClaudeCli:
    provider = "claude-cli"

    def __init__(
        self,
        model: str,
        effort: str,
        deadline_s: float,
        runner=default_runner,
        clock=time.perf_counter,
        version=cli_version,
        system_prompt: str = SYSTEM_PROMPT,
    ):
        if effort not in EFFORTS:
            raise SystemExit(f"--effort must be one of {', '.join(EFFORTS)} for claude-cli")
        self.model, self.effort, self.deadline_s = model, effort, deadline_s
        self.runner, self.clock = runner, clock
        self.command = build_command(model, effort, system_prompt)
        self.manifest = {
            "provider": self.provider,
            "model": model,
            "note": NOTE,
            "cli_version": version(),
            "params": {
                "command": self.command[1:],
                "effort": effort,
                "deadline_s": deadline_s,
                "retries": 0,
                "billing": "subscription only; paid-API variables removed: " + ", ".join(PAID_ENV),
                "cost_cap": "none (subscription; cost_usd is the CLI's notional figure)",
            },
        }

    def before(self, prompt: str) -> None:
        pass

    def call(self, prompt: str) -> Completion:
        t0 = self.clock()
        with tempfile.TemporaryDirectory(
            prefix="codebench-cli-", ignore_cleanup_errors=True
        ) as cwd:
            proc = self.runner(self.command, prompt, cwd, self.deadline_s)
        if proc.returncode != 0:
            raise RuntimeError(f"claude -p exit {proc.returncode}: {proc.stderr[-300:]!r}")
        return parse_result(proc.stdout, self.clock() - t0)
