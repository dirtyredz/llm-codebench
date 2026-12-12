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
    write_jsonl(str(tmp_path / "dataset-override.jsonl.gz"), [problems[good], problems[bad]])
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
