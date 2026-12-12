"""Builds EvalPlus input files from the canonical solutions, using the unchanged evalplus data API.

Runs inside the scoring image: python cb-selftest-gen.py <outdir> <ok|bad|full>
  ok   HumanEval/0..9 canonical solutions + dataset-override.jsonl (10-task subset)
  bad  same, but HumanEval/0 replaced by a deliberately wrong solution
  full all 164 canonical solutions, no override
"""
import json
import os
import sys

from evalplus.data import get_human_eval_plus

out, mode = sys.argv[1], sys.argv[2]
problems = get_human_eval_plus()
ids = list(problems) if mode == "full" else [f"HumanEval/{i}" for i in range(10)]

samples = []
for task_id in ids:
    task = problems[task_id]
    solution = task["prompt"] + task["canonical_solution"]
    if mode == "bad" and task_id == "HumanEval/0":
        solution = task["prompt"] + "    return False\n"
    samples.append({"task_id": task_id, "solution": solution})

with open(os.path.join(out, "samples.jsonl"), "w") as f:
    for s in samples:
        f.write(json.dumps(s) + "\n")

if mode != "full":
    with open(os.path.join(out, "dataset-override.jsonl"), "w") as f:
        for task_id in ids:
            f.write(json.dumps(problems[task_id]) + "\n")
