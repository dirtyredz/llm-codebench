"""Integration: needs buildhost and scripts/buildhost/score-remote.ps1. Run with CODEBENCH_SANDBOX=1."""

import json
import os

import pytest
from evalplus.data import get_human_eval_plus
from evalplus.data.utils import write_jsonl

from llm_codebench.report import load_verdicts
from llm_codebench.score import score

pytestmark = [
    pytest.mark.sandbox,
    pytest.mark.skipif(
        os.environ.get("CODEBENCH_SANDBOX") != "1", reason="set CODEBENCH_SANDBOX=1"
    ),
]


def test_known_good_and_bad_sample(tmp_path):
    problems = get_human_eval_plus()
    good, bad = "HumanEval/0", "HumanEval/1"
    (tmp_path / "manifest.json").write_text(json.dumps({"task_ids": [good, bad]}))
    write_jsonl(str(tmp_path / "dataset-override.jsonl"), [problems[good], problems[bad]])
    write_jsonl(
        str(tmp_path / "samples.jsonl"),
        [
            {
                "task_id": good,
                "solution": problems[good]["prompt"] + problems[good]["canonical_solution"],
            },
            {"task_id": bad, "solution": problems[bad]["prompt"] + "    return []\n"},
        ],
    )
    assert score(tmp_path) == 0
    verdicts = load_verdicts(tmp_path / "eval" / "eval_results.json")
    assert verdicts[good]["plus"] is True
    assert verdicts[bad]["base"] is False


# One exercise per language whose reference solution maps cleanly onto its editable files.
POLYGLOT_CHECKS = {
    "cpp/bank-account": (
        r"TEST_CASE\(",
        r"All tests passed \(\d+ assertions? in (\d+) test cases?\)",
    ),
    "go/bowling": (None, None),
    "java/transpose": (r"@Test", None),
    "javascript/bowling": (r"\bx?test\(", r"Tests:\s+(\d+) passed, \d+ total"),
    "python/bowling": (r"def test_", r"(\d+) passed"),
    "rust/bowling": (r"#\[test\]", r"test result: ok\. (\d+) passed; 0 failed; 0 ignored"),
}


def _reference(ex):
    """Editable path -> reference solution text (same basename, else same suffix)."""
    import pathlib

    cfg = json.loads((ex.root / ".meta" / "config.json").read_text(encoding="utf-8"))
    examples = [pathlib.PurePosixPath(p) for p in cfg["files"]["example"]]
    out = {}
    for rel in ex.editable:
        r = pathlib.PurePosixPath(rel)
        match = [e for e in examples if e.name == r.name] or [
            e for e in examples if e.suffix == r.suffix
        ]
        out[rel] = (ex.root / str(match[0])).read_text(encoding="utf-8")
    return out


def test_polyglot_known_pass_and_fail_per_language(tmp_path, monkeypatch):
    """Reference solutions pass with every test active (no skipped/ignored tests); starters fail."""
    import re

    from llm_codebench import polyglot as pg

    exercises = pg.inventory(pg.ensure_checkout())
    assert len(exercises) == pg.EXPECTED_EXERCISES
    trials = [tmp_path / "trial-1", tmp_path / "trial-2"]
    for d in trials:
        d.mkdir()
    candidates = {}
    for tid in POLYGLOT_CHECKS:
        ex = exercises[tid]
        candidates[(1, tid)] = _reference(ex)
        candidates[(2, tid)] = pg.starters(ex)
    pg._score(tmp_path, trials, exercises, 1, candidates, pg.remote_scorer)
    passed = {v["task_id"]: v for v in pg.read_jsonl(trials[0] / "verdicts.jsonl")}
    failed = {v["task_id"]: v for v in pg.read_jsonl(trials[1] / "verdicts.jsonl")}
    for tid, (test_re, count_re) in POLYGLOT_CHECKS.items():
        assert passed[tid]["status"] == "pass", (tid, passed[tid]["output"][-2000:])
        assert failed[tid]["status"] == "fail", (tid, failed[tid]["output"][-2000:])
        out = passed[tid]["output"]
        if test_re:
            ex = exercises[tid]
            cfg = json.loads((ex.root / ".meta" / "config.json").read_text(encoding="utf-8"))
            tests = "".join((ex.root / p).read_text(encoding="utf-8") for p in cfg["files"]["test"])
            n_tests = len(re.findall(test_re, tests))
            if count_re:
                ran = sum(int(x) for x in re.findall(count_re, out))
            else:  # java: gradle testLogging prints one PASSED line per test
                ran = len(re.findall(r" PASSED\b", out))
                assert " SKIPPED" not in out
            assert ran == n_tests, (tid, ran, n_tests, out[-1500:])
