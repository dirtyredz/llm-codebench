"""Score a HumanEval+ run in the buildhost sandbox, one EvalPlus run per trial. Generated code never runs
on this machine."""

import subprocess
from pathlib import Path

from llm_codebench.runs import read_manifest, trial_dirs

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "buildhost" / "score-remote.ps1"


def score_remote(run_dir: Path, dataset: str, script: Path = SCRIPT, *extra: str) -> int:
    cmd = [
        "powershell",
        "-NoProfile",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(script),
        "-RunDir",
        str(run_dir),
        "-Dataset",
        dataset,
        *extra,
    ]
    return subprocess.run(cmd, check=False).returncode


def score(run_dir: Path, script: Path = SCRIPT) -> int:
    manifest = read_manifest(run_dir)
    if manifest.get("benchmark") == "polyglot":
        raise SystemExit("polyglot runs are scored by `codebench polyglot` as they run")
    if manifest.get("benchmark") == "everyday":
        raise SystemExit("everyday runs are graded by `codebench everyday-grade`, not on buildhost")
    for trial_dir in trial_dirs(run_dir, manifest):
        code = score_remote(trial_dir, "humaneval", script)
        if code != 0:
            return code
    return 0
