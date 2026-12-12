"""`codebench debug-claude`: one trivial HumanEval/0 request through claude -p, with diagnostics."""

import os
import subprocess
import tempfile
import time

from evalplus.data import get_human_eval_plus

from llm_codebench.claude_cli import build_command, kill_tree, subscription_env
from llm_codebench.generate import build_prompt


def debug_claude(model: str, effort: str, timeout: float, low: bool = False) -> int:
    prompt = build_prompt(get_human_eval_plus()["HumanEval/0"]["prompt"])
    cmd = build_command(model, effort)
    env = subscription_env()
    print(f"argv: {cmd}")
    print(f"child env keys ({len(env)}): {sorted(env)}")
    print(f"parent-only keys dropped: {sorted(set(os.environ) - set(env))}")
    print(f"load: {_load()}")
    flags = subprocess.BELOW_NORMAL_PRIORITY_CLASS if low and os.name == "nt" else 0
    t0 = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="codebench-dbg-", ignore_cleanup_errors=True) as cwd:
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            cwd=cwd,
            env=env,
            creationflags=flags,
        )
        try:
            out, err = proc.communicate(prompt, timeout=timeout)
            status = f"exit {proc.returncode}"
        except subprocess.TimeoutExpired:
            kill_tree(proc)
            out, err = proc.communicate()
            status = f"TIMEOUT after {timeout:g}s"
    prio = "below" if low else "normal"
    print(f"{status}; elapsed {time.perf_counter() - t0:.1f}s; priority={prio}")
    print(f"stderr tail: {err[-500:]!r}")
    print(f"stdout tail: {(out or '')[-500:]!r}")
    return 0 if status == "exit 0" else 1


def _load() -> str:
    try:
        import psutil

        return f"cpu {psutil.cpu_percent(interval=1):.0f}%"
    except ImportError:
        try:
            r = subprocess.run(
                [
                    "powershell",
                    "-NoProfile",
                    "-Command",
                    "(Get-CimInstance Win32_Processor | Measure LoadPercentage -Average).Average",
                ],
                capture_output=True,
                text=True,
                timeout=20,
            )
            return f"cpu {r.stdout.strip()}%"
        except (OSError, subprocess.SubprocessError):
            return "unknown"
