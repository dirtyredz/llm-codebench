"""Score a run directory in the buildhost sandbox. Generated code never runs on this machine."""

import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "buildhost" / "score-remote.ps1"


def score(run_dir: Path, script: Path = SCRIPT) -> int:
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
        "humaneval",
    ]
    return subprocess.run(cmd, check=False).returncode
