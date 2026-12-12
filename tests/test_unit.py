import json
from types import SimpleNamespace as NS

import pytest

from llm_codebench import generate as gen
from llm_codebench.report import build_report
from llm_codebench.stream import consume_stream


def chunk(content=None, reasoning=None, finish=None, usage=None, timings=None):
    delta = NS(content=content, reasoning_content=reasoning)
    choices = [NS(delta=delta, finish_reason=finish)] if (content or reasoning or finish) else []
    return NS(choices=choices, usage=usage, timings=timings)


def fake_clock(times):
    it = iter(times)
    return lambda: next(it)


def problems(n=12):
    return {
        f"HumanEval/{i}": {
            "task_id": f"HumanEval/{i}",
            "prompt": f"def f{i}():\n    pass\n",
            "entry_point": f"f{i}",
            "canonical_solution": "SECRET_SOLUTION",
            "test": "SECRET_TEST",
            "base_input": [[1]],
            "plus_input": [[2]],
        }
        for i in range(n)
    }


def test_smoke_subset_membership():
    ids = gen.select_tasks(problems(164), "smoke")
    assert ids == [f"HumanEval/{i}" for i in range(10)]
    assert len(gen.select_tasks(problems(164), "full")) == 164
    assert gen.select_tasks(problems(164), "smoke", limit=2) == ["HumanEval/0", "HumanEval/1"]


def test_prompt_excludes_solution_and_tests():
    p = problems()["HumanEval/0"]
    prompt = gen.build_prompt(p["prompt"])
    assert "def f0()" in prompt
    assert "SECRET_SOLUTION" not in prompt and "SECRET_TEST" not in prompt


def test_streaming_ttft_on_split_chunks():
    usage = NS(prompt_tokens=50, completion_tokens=20)
    stream = [
        chunk(reasoning="hm"),
        chunk(content=""),  # empty delta must not count as first token
        chunk(content="de"),
        chunk(content="f f(): pass", finish="stop"),
        chunk(usage=usage, timings={"predicted_per_second": 42.5}),
    ]
    # t0=0; one clock read per chunk, then one for latency
    clock = fake_clock([0.1, 0.2, 0.5, 0.9, 1.0, 2.0])
    c = consume_stream(stream, 0.0, 180, clock)
    assert c.text == "def f(): pass"
    assert c.reasoning_ttft_ms == pytest.approx(100)
    assert c.ttft_ms == pytest.approx(500)
    assert c.latency_s == 2.0
    assert c.completion_tokens == 20
    assert c.output_tok_per_s == pytest.approx(10)
    assert c.server_decode_tok_s == 42.5
    assert c.finish_reason == "stop"


def test_missing_usage_and_timings_are_null_not_zero():
    clock = fake_clock([0.1, 0.2, 1.0])
    c = consume_stream([chunk(content="x"), chunk(finish="stop")], 0.0, 180, clock)
    assert c.prompt_tokens is None and c.completion_tokens is None
    assert c.output_tok_per_s is None and c.server_decode_tok_s is None
    assert c.reasoning_ttft_ms is None


def test_truncation_flag_in_attempt(tmp_path, monkeypatch):
    monkeypatch.setattr(gen, "ARTIFACTS", tmp_path)
    monkeypatch.setattr(gen, "_manifest", lambda *a: {"task_ids": [], "model": gen.MODEL})
    client = fake_client([[chunk(content="def f0(): pass", finish="length")]])
    run = gen.generate("smoke", limit=1, run_id="t", problems=problems(), client=client)
    row = gen.read_attempts(run / "attempts.jsonl")[0]
    assert row["status"] == "truncated"
    assert row["usage"] == {"prompt_tokens": None, "completion_tokens": None}
    assert (
        json.loads((run / "samples.jsonl").read_text().splitlines()[0])["task_id"] == "HumanEval/0"
    )
    assert (run / "dataset-override.jsonl").exists()


def fake_client(streams):
    it = iter(streams)

    def create(**kw):
        assert kw["temperature"] == 0 and kw["max_tokens"] == 2048 and kw["stream"]
        assert kw["extra_body"] == {"chat_template_kwargs": {"enable_thinking": False}}
        return iter(next(it))

    return NS(chat=NS(completions=NS(create=create)))


def test_dry_run_makes_no_network_call(capsys):
    def boom(*a, **k):
        raise AssertionError("network used")

    client = NS(chat=NS(completions=NS(create=boom)))
    assert gen.generate("smoke", dry_run=True, problems=problems(), client=client) is None
    assert "no requests sent" in capsys.readouterr().out


def test_transport_failure_aborts_but_keeps_completed(tmp_path, monkeypatch):
    monkeypatch.setattr(gen, "ARTIFACTS", tmp_path)
    monkeypatch.setattr(gen, "_manifest", lambda *a: {"task_ids": [], "model": gen.MODEL})
    ok = [chunk(content="def f0(): pass", finish="stop")]

    def create(**kw):
        if calls:
            raise ConnectionError("down")
        calls.append(1)
        return iter(ok)

    calls: list = []
    client = NS(chat=NS(completions=NS(create=create)))
    with pytest.raises(SystemExit):
        gen.generate(
            "smoke", limit=3, run_id="t", problems=problems(), client=client, sleep=lambda s: None
        )
    rows = gen.read_attempts(tmp_path / "t" / "attempts.jsonl")
    assert [r["status"] for r in rows] == ["ok", "error"]


def make_run(tmp_path, task_ids, attempts, eval_results=None):
    (tmp_path / "manifest.json").write_text(
        json.dumps({"run_id": "r", "suite": "smoke", "model": "m", "task_ids": task_ids})
    )
    (tmp_path / "attempts.jsonl").write_text("\n".join(json.dumps(a) for a in attempts))
    if eval_results is not None:
        (tmp_path / "eval").mkdir()
        (tmp_path / "eval" / "eval_results.json").write_text(json.dumps({"eval": eval_results}))
    return tmp_path


def att(t, status="ok", ttft=100.0):
    return {"task_id": t, "status": status, "timings": {"ttft_ms": ttft, "latency_s": 2.0}}


def res(base, plus):
    return [{"base_status": base, "plus_status": plus}]


def test_report_complete(tmp_path):
    ids = ["HumanEval/0", "HumanEval/1"]
    run = make_run(
        tmp_path,
        ids,
        [att(ids[0]), att(ids[1])],
        {ids[0]: res("pass", "pass"), ids[1]: res("pass", "fail")},
    )
    text = build_report(run)
    assert "INCOMPLETE" not in text
    assert "SUBSET" in text and "2/2" in text and "1/2" in text
    assert "pending owner approval" in text
    assert "| n/a |" in text  # server decode tok/s never measured


def test_report_missing_and_duplicate_tasks_are_incomplete(tmp_path):
    ids = ["HumanEval/0", "HumanEval/1", "HumanEval/2"]
    run = make_run(
        tmp_path,
        ids,
        [att(ids[0], "error"), att(ids[0]), att(ids[1], "error")],
        {ids[0]: res("pass", "pass")},
    )
    text = build_report(run)
    assert "**INCOMPLETE**" in text
    assert "1/3" in text  # coverage and passed both count against the full denominator
    assert "HumanEval/1, HumanEval/2" in text
    assert "Tasks never attempted: HumanEval/2" in text
    assert "multiple attempts" in text and "HumanEval/0" in text
    assert "transport error: HumanEval/1" in text


def test_report_without_eval_is_incomplete(tmp_path):
    run = make_run(tmp_path, ["HumanEval/0"], [att("HumanEval/0")])
    text = build_report(run)
    assert "**INCOMPLETE**" in text and "0/1" in text


def test_rerun_of_finished_run_makes_no_requests_and_rewrites_override(tmp_path, monkeypatch):
    monkeypatch.setattr(gen, "ARTIFACTS", tmp_path)
    monkeypatch.setattr(gen, "_manifest", lambda *a: {"task_ids": [], "model": gen.MODEL})
    client = fake_client([[chunk(content="def f0(): pass", finish="stop")]])
    run = gen.generate("smoke", limit=1, run_id="t", problems=problems(), client=client)
    (run / "dataset-override.jsonl").unlink()

    def boom(**kw):
        raise AssertionError("model request on a finished run")

    client = NS(chat=NS(completions=NS(create=boom)))
    gen.generate("smoke", limit=1, run_id="t", problems=problems(), client=client)
    assert (run / "dataset-override.jsonl").exists()
    assert len(gen.read_attempts(run / "attempts.jsonl")) == 1


def test_thinking_request_uses_card_sampling_and_16k_cap():
    seen = {}

    def create(**kw):
        seen.update(kw)
        return iter([])

    client = NS(chat=NS(completions=NS(create=create)))
    backend = gen.LocalBackend(client, thinking=True)
    backend.call("p")
    assert seen["max_tokens"] == 16384 and seen["timeout"] == 900.0
    assert (seen["temperature"], seen["top_p"], seen["presence_penalty"]) == (1.0, 0.95, 0.0)
    assert seen["extra_body"] == {"chat_template_kwargs": {"enable_thinking": True}, "top_k": 20}
    assert backend.manifest["params"]["thinking"] is True
    assert backend.manifest["params"]["top_k"] == 20
