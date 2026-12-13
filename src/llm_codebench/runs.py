"""Run directory layout shared by both benchmarks: manifest, resume guard, trial dirs, JSONL files.

A run is `artifacts/<run-id>/manifest.json` plus one directory per trial. With one sample (and every
run made before samples existed) the trial directory is the run directory itself; with n > 1 it is
`trial-1/` .. `trial-n/`, each a complete single-sample run (HumanEval+: an EvalPlus run).
"""

import hashlib
import json
import os
import subprocess
from pathlib import Path

ARTIFACTS = Path(__file__).resolve().parents[2] / "artifacts"

# Manifest fields that define the experiment. Two runs with equal fingerprints asked the same
# question; a resume with a different fingerprint is refused before any request or file change.
FINGERPRINT_FIELDS = (
    "benchmark",
    "dataset",
    "suite",
    "samples",
    "prompt_template",
    "provider",
    "model",
    "params",
)


# Spending limits change between invocations without changing the question asked.
NOT_FINGERPRINTED_PARAMS = ("budget_usd",)


def fingerprint(manifest: dict) -> str:
    core = {k: manifest.get(k) for k in FINGERPRINT_FIELDS}
    params = core.get("params") or {}
    core["params"] = {k: v for k, v in params.items() if k not in NOT_FINGERPRINTED_PARAMS}
    return hashlib.sha256(json.dumps(core, sort_keys=True).encode()).hexdigest()


def git_sha() -> str | None:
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


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def append_jsonl(path: Path, row: dict) -> None:
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row) + "\n")


def write_json_atomic(path: Path, data: dict) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def read_manifest(run_dir: Path) -> dict:
    return json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))


def trial_dirs(run_dir: Path, manifest: dict) -> list[Path]:
    n = manifest.get("samples", 1)
    return [run_dir] if n == 1 else [run_dir / f"trial-{k}" for k in range(1, n + 1)]


def _legacy_key(m: dict) -> tuple:
    thinking = bool(m.get("params", {}).get("thinking"))
    return (m.get("provider", "local"), m.get("model"), thinking, m.get("samples", 1))


def open_run(run_dir: Path, manifest: dict) -> dict:
    """Create the run, or resume it if its manifest asks the same question; refuse otherwise.

    A matching resume with a different task list (a `--limit` change) rewrites only `task_ids`, so
    coverage is always judged against the selection of the latest invocation. Manifests written
    before fingerprints existed are matched on provider, model and thinking mode, as they were then.
    """
    run_id = manifest["run_id"]
    path = run_dir / "manifest.json"
    if not path.exists():
        run_dir.mkdir(parents=True, exist_ok=True)
        write_json_atomic(path, manifest)
        return manifest
    old = json.loads(path.read_text(encoding="utf-8"))
    old_bench = old.get("benchmark", "humaneval+")
    if old_bench != manifest.get("benchmark"):
        raise SystemExit(
            f"run {run_id} belongs to benchmark {old_bench}, not {manifest.get('benchmark')}; "
            "use a new --run-id"
        )
    if "fingerprint" in old:
        if old["fingerprint"] != manifest["fingerprint"]:
            changed = [k for k in FINGERPRINT_FIELDS if old.get(k) != manifest.get(k)]
            raise SystemExit(
                f"run {run_id} was started with a different configuration ({', '.join(changed)}); "
                "use a new --run-id"
            )
    elif _legacy_key(old) != _legacy_key(manifest):
        raise SystemExit(
            f"run {run_id} was started with provider/model/thinking/samples {_legacy_key(old)}, "
            f"not {_legacy_key(manifest)}; use a new --run-id"
        )
    if old.get("task_ids") != manifest["task_ids"]:
        old["task_ids"] = manifest["task_ids"]
        write_json_atomic(path, old)
    return old
