import json
from types import SimpleNamespace as NS

import pytest

from llm_codebench import report as coding_report
from llm_codebench import score as coding_score
from llm_codebench.claude_cli import SYSTEM_PROMPT, build_command
from llm_codebench.everyday import grader as gr
from llm_codebench.everyday import report as rep
from llm_codebench.everyday import run as ev
from llm_codebench.everyday import scoring as sc
from llm_codebench.everyday.tasks import FAMILIES, build_prompt, load_fixtures, select
from llm_codebench.runs import read_jsonl, read_manifest
from llm_codebench.stream import Completion, consume_stream

FIX = load_fixtures()


def chunk(content=None, reasoning=None, finish=None, usage=None):
    delta = NS(content=content, reasoning_content=reasoning)
    choices = [NS(delta=delta, finish_reason=finish)] if (content or reasoning or finish) else []
    return NS(choices=choices, usage=usage, timings=None)


def completion(text, latency=1.0, ttft=200.0, finish="stop"):
    return Completion(
        text, finish, 100, 20, ttft, None, latency, 20 / latency, None, None, None, ttft
    )


# --- fixtures and prompts ---------------------------------------------------------------------


def test_fixture_counts_ids_and_smoke():
    assert len(FIX) == 50
    for fam in FAMILIES:
        assert sum(f["family"] == fam for f in FIX.values()) == 10
    assert select(FIX, "smoke") == ["triage-01", "summary-01", "tagging-01", "extract-01", "qa-01"]
    assert select(FIX, "full") == list(FIX)


def test_prompt_excludes_reference_answers():
    for f in FIX.values():
        prompt = build_prompt(f)
        assert f["input"] in prompt
        if f["family"] == "summary":
            assert f["reference"]["reference_summary"] not in prompt


def test_every_reference_passes_its_own_grader():
    for f in FIX.values():
        text = ev._reference_answer(f)
        v = sc.grade(f, text, "ok")
        assert v["pass"] is not False and not v["critical"], (f["id"], v)


# --- deterministic scoring --------------------------------------------------------------------


def fx(family, **ref):
    return next(f for f in FIX.values() if f["family"] == family) | ref


def test_triage_exact_labels_and_missed_urgent_is_critical():
    f = fx("triage", reference={"folder": "action", "priority": "urgent"})
    assert sc.grade(f, '{"folder": "Action", "priority": "urgent"}', "ok")["pass"] is True
    v = sc.grade(f, '```json\n{"folder": "action", "priority": "normal"}\n```', "ok")
    assert v["pass"] is False and v["critical"] is True
    assert sc.grade(f, "<think>hm</think>" + '{"folder":"action","priority":"urgent"}', "ok")[
        "pass"
    ]


@pytest.mark.parametrize(
    "text",
    [
        '{"folder": "fyi", "folder": "fyi", "priority": "low"}',  # duplicate key
        '{"folder": "fyi", "priority": "low", "why": "x"}',  # unexpected key
        "Folder: fyi, priority low",  # prose
        "[]",
    ],
)
def test_triage_malformed_output_fails(text):
    f = fx("triage", reference={"folder": "fyi", "priority": "low"})
    v = sc.grade(f, text, "ok")
    assert v["pass"] is False and v["reason"].startswith("format") and not v["critical"]


def test_truncated_and_empty_answers_fail():
    f = fx("triage", reference={"folder": "fyi", "priority": "urgent"})
    assert sc.grade(f, '{"folder": "fyi", "priority": "urgent"}', "truncated")["pass"] is False
    v = sc.grade(f, "  ", "ok")
    assert v["pass"] is False and v["critical"]  # an unanswered urgent mail is a miss


def test_tagging_exact_set_and_counts():
    f = fx("tagging", reference={"tags": ["billing", "vendor"]})
    assert sc.grade(f, '{"tags": ["Vendor", "billing"]}', "ok")["pass"] is True
    v = sc.grade(f, '{"tags": ["billing", "legal"]}', "ok")
    assert v["pass"] is False and v["metrics"] == {"tp": 1, "fp": 1, "fn": 1}
    assert rep._f1([v]) == pytest.approx(0.5)


def extraction(values, fields=None):
    fields = fields or {"total": "amount", "due": "date", "start": "datetime", "cur": "currency"}
    return {
        "id": "x",
        "family": "extraction",
        "input": "i",
        "fields": fields,
        "reference": {"values": values},
    }


def test_extraction_normalizes_harmless_formatting():
    f = extraction(
        {"total": "4312.50", "due": "2026-03-20", "start": "2026-03-12T14:30", "cur": "USD"}
    )
    text = '{"total": "$4,312.5", "due": "2026-03-20", "start": "2026-03-12 14:30", "cur": "usd"}'
    assert sc.grade(f, text, "ok")["pass"] is True


def test_extraction_wrong_amount_or_invented_date_is_critical_missing_is_not():
    f = extraction({"total": "10.00", "due": None, "start": None, "cur": "EUR"})
    v = sc.grade(f, '{"total": "10.00", "due": "2026-03-20", "start": null, "cur": "EUR"}', "ok")
    assert v["pass"] is False and v["critical"] and v["metrics"]["fp"] == 1
    v = sc.grade(f, '{"total": null, "due": null, "start": null, "cur": "EUR"}', "ok")
    assert v["pass"] is False and not v["critical"] and v["metrics"]["fn"] == 1
    v = sc.grade(f, '{"total": "10.00", "due": "20/03/2026", "start": null, "cur": "EUR"}', "ok")
    assert v["pass"] is False and v["critical"]  # a non-ISO date is a wrong date


def test_qa_answer_abstention_and_unsupported_answer():
    ok = fx("qa", reference={"answerable": True, "accepted": ["18 hours", "18"]})
    assert sc.grade(ok, "About 18 hours.", "ok")["pass"] is True
    assert sc.grade(ok, "180 hours", "ok")["pass"] is False  # word boundary, not substring
    assert sc.grade(ok, "NOT IN DOCUMENT", "ok")["pass"] is False
    no = fx("qa", reference={"answerable": False, "accepted": []})
    assert sc.grade(no, "Not in document.", "ok")["pass"] is True
    v = sc.grade(no, "Two years", "ok")
    assert v["pass"] is False and v["critical"]


def test_summary_length_then_rubric_merge():
    f = fx("summary")
    assert sc.grade(f, "word " * 61, "ok")["pass"] is False
    v = sc.grade(f, "short summary", "ok")
    assert v["pass"] is None
    facts = f["reference"]["facts"]
    judged = {
        "facts": [True] * len(facts),
        "facts_expected": facts,
        "action_ok": True,
        "deadline_ok": True,
        "invented": [],
    }
    assert sc.combine_summary(v, judged)["pass"] is True
    bad = sc.combine_summary(
        v, judged | {"invented": ["a $9 fee"], "facts": [False] + [True] * (len(facts) - 1)}
    )
    assert (
        bad["pass"] is False
        and bad["critical"]
        and bad["metrics"]["facts_covered"] == len(facts) - 1
    )


# --- rubric grader ----------------------------------------------------------------------------


class FakeGraderBackend:
    def __init__(self, reply):
        self.reply, self.prompts = reply, []

    def call(self, prompt):
        self.prompts.append(prompt)
        return completion(self.reply)


def test_grader_prompt_is_blind_and_hashed():
    f = fx("summary")
    n = len(f["reference"]["facts"])
    reply = json.dumps(
        {
            "facts": [True] * n,
            "action_ok": True,
            "deadline_ok": True,
            "invented": [],
            "reason": "ok",
        }
    )
    backend = FakeGraderBackend(reply)
    g = gr.SummaryGrader(backend)
    out = g.judge(f, "candidate text")
    prompt = backend.prompts[0]
    assert "candidate text" in prompt and f["reference"]["facts"][0] in prompt
    assert f["input"] in prompt
    for name in ("qwen", "haiku", "claude"):
        assert name not in prompt.lower()
    assert out["facts"] == [True] * n
    ident = g.identity()
    assert ident["model"] == "claude-sonnet-5-5" and ident["effort"] == "low"
    g.rubric += "x"
    assert g.identity()["grader_sha256"] != ident["grader_sha256"]


def test_grader_rejects_wrong_shape():
    with pytest.raises(sc.FormatError):
        gr.parse_judgement(
            '{"facts": [true], "action_ok": true, "deadline_ok": true, "invented": []}', 2
        )
    with pytest.raises(sc.FormatError):
        gr.parse_judgement(
            '{"facts": ["yes"], "action_ok": true, "deadline_ok": true, "invented": []}', 1
        )


def test_default_grader_uses_subscription_cli_pinned(monkeypatch):
    seen = {}

    class FakeCli:
        def __init__(self, model, effort, deadline_s, system_prompt):
            seen.update(model=model, effort=effort, system_prompt=system_prompt)

    monkeypatch.setattr(gr, "ClaudeCli", FakeCli)
    gr.SummaryGrader()
    assert seen["model"] == "claude-sonnet-5-5" and seen["effort"] == "low"


# --- runner: request controls, resume, fingerprint --------------------------------------------


class FakeClient:
    def __init__(self, fail_after=None):
        self.calls, self.fail_after = [], fail_after
        self.chat = NS(completions=NS(create=self.create))

    def create(self, **kw):
        if self.fail_after is not None and len(self.calls) >= self.fail_after:
            raise ConnectionError("down")
        self.calls.append(kw)
        usage = NS(prompt_tokens=50, completion_tokens=10)
        return iter(
            [
                chunk(reasoning="think"),
                chunk(content="\n"),
                chunk(content='{"folder": "action", "priority": "normal"}', finish="stop"),
                chunk(usage=usage),
            ]
        )


def local(condition, client):
    spec = ev.CONDITIONS[condition]
    return ev.EverydayLocal(client, spec["enable_thinking"], spec["reasoning_effort"])


def test_local_request_controls_and_answer_ttft(tmp_path):
    client = FakeClient()
    run = ev.run_everyday(
        "smoke", "qwen-low", 1, "r", local("qwen-low", client), lambda s: None, tmp_path
    )
    kw = client.calls[0]
    assert kw["max_tokens"] == 2048 and kw["timeout"] == 60.0 and kw["temperature"] == 0.7
    assert kw["top_p"] == 0.8 and kw["extra_body"]["top_k"] == 20
    assert kw["extra_body"]["chat_template_kwargs"] == {
        "enable_thinking": True,
        "reasoning_effort": "low",
    }
    rows = read_jsonl(run / "attempts.jsonl")
    assert len(rows) == 5 and rows[0]["timings"]["answer_ttft_ms"] is not None
    assert rows[0]["timings"]["answer_ttft_ms"] >= rows[0]["timings"]["ttft_ms"]
    assert local("qwen-off", client).extra_body["chat_template_kwargs"] == {
        "enable_thinking": False,
        "reasoning_effort": "off",
    }


def test_resume_partial_then_idempotent(tmp_path):
    with pytest.raises(SystemExit):
        ev.run_everyday(
            "smoke",
            "qwen-off",
            2,
            "r",
            local("qwen-off", FakeClient(fail_after=3)),
            lambda s: None,
            tmp_path,
        )
    first = read_jsonl(tmp_path / "r" / "trial-1" / "attempts.jsonl")
    assert [a["status"] for a in first] == ["ok", "ok", "ok", "error"]
    client = FakeClient()
    ev.run_everyday(
        "smoke", "qwen-off", 2, "r", local("qwen-off", client), lambda s: None, tmp_path
    )
    assert len(client.calls) == 2 + 5  # rest of trial 1, all of trial 2
    again = FakeClient()
    ev.run_everyday("smoke", "qwen-off", 2, "r", local("qwen-off", again), lambda s: None, tmp_path)
    assert again.calls == []


def test_changed_condition_refuses_resume_before_any_request(tmp_path):
    ev.run_everyday(
        "smoke", "qwen-off", 1, "r", local("qwen-off", FakeClient()), lambda s: None, tmp_path
    )
    before = (tmp_path / "r" / "attempts.jsonl").read_text()
    client = FakeClient()
    with pytest.raises(SystemExit, match="different configuration"):
        ev.run_everyday(
            "smoke", "qwen-low", 1, "r", local("qwen-low", client), lambda s: None, tmp_path
        )
    assert client.calls == [] and (tmp_path / "r" / "attempts.jsonl").read_text() == before


def test_haiku_condition_uses_neutral_system_prompt(monkeypatch):
    seen = {}

    class FakeCli:
        def __init__(self, model, effort, deadline_s, system_prompt):
            seen.update(model=model, effort=effort, system_prompt=system_prompt)

    monkeypatch.setattr(ev, "ClaudeCli", FakeCli)
    ev.make_backend("haiku")
    assert seen == {"model": "claude-haiku-5-5", "effort": "low", "system_prompt": ev.SYSTEM_PROMPT}
    cmd = build_command("m", "low", ev.SYSTEM_PROMPT)
    assert cmd[cmd.index("--system-prompt") + 1] == ev.SYSTEM_PROMPT
    default = build_command("m", "low")
    assert default[default.index("--system-prompt") + 1] == SYSTEM_PROMPT


# --- grading pass and report ------------------------------------------------------------------


class ReferenceBackend(ev._ReferenceBackend):
    def __init__(self, condition, text_for=None):
        super().__init__(condition, FIX)
        self.text_for = text_for or {}

    def call(self, prompt):
        c = super().call(prompt)
        for fid, text in self.text_for.items():
            if build_prompt(FIX[fid]) == prompt:
                c.text = text
        return c


class CountingGrader(ev._AgreeingGrader):
    def __init__(self, reply=None):
        self.calls, self.reply = 0, reply

    def judge(self, fixture, candidate):
        self.calls += 1
        if self.reply is not None:
            return gr.parse_judgement(self.reply, len(fixture["reference"]["facts"]))
        return super().judge(fixture, candidate)


def test_grade_run_one_call_per_summary_and_resumes(tmp_path):
    run = ev.run_everyday(
        "full", "qwen-off", 2, "r", ReferenceBackend("qwen-off"), lambda s: None, tmp_path
    )
    g = CountingGrader()
    assert ev.grade_run(run, g) == 20 and g.calls == 20
    assert ev.grade_run(run, g) == 0
    assert read_manifest(run)["grader"]["grader_sha256"] == "dry-run"
    text = rep.build_everyday_report([run])
    assert "| triage | qwen-off [r] | 20/20 |" in text and "INSUFFICIENT" not in text


def test_grader_identity_change_refused(tmp_path):
    run = ev.run_everyday(
        "smoke", "qwen-off", 1, "r", ReferenceBackend("qwen-off"), lambda s: None, tmp_path
    )
    ev.grade_run(run, CountingGrader())
    (run / "verdicts.jsonl").unlink()

    class Other(CountingGrader):
        def identity(self):
            return {"model": "x", "grader_sha256": "other"}

    with pytest.raises(SystemExit, match="different rubric"):
        ev.grade_run(run, Other())


def test_malformed_grader_reply_leaves_run_incomplete(tmp_path):
    run = ev.run_everyday(
        "smoke", "qwen-off", 1, "r", ReferenceBackend("qwen-off"), lambda s: None, tmp_path
    )
    ev.grade_run(run, CountingGrader(reply="not json"))
    text = rep.build_everyday_report([run])
    assert "| summary | qwen-off [r] | 0/1 |" in text and "INSUFFICIENT EVIDENCE" in text
    assert ev.grade_run(run, CountingGrader()) == 1  # retried next pass


def test_critical_error_reported(tmp_path):
    wrong = {"triage-01": '{"folder": "fyi", "priority": "urgent"}'}
    run = ev.run_everyday(
        "smoke", "haiku", 1, "r", ReferenceBackend("haiku", wrong), lambda s: None, tmp_path
    )
    ev.grade_run(run, CountingGrader())
    text = rep.build_everyday_report([run])
    assert "Failed items in triage / haiku [r]: triage-01" in text and "answer TTFT n/a" in text
    assert "| triage | haiku [r] | 0/1 |" in text


def test_p95_nearest_rank():
    assert rep.p95(list(range(1, 21))) == 19
    assert rep.p95([5.0]) == 5.0 and rep.p95([]) is None


def result(**kw):
    base = {
        "expected": 20,
        "passed": 20,
        "graded": 20,
        "errors": 0,
        "critical": [],
        "stable": 10,
        "items": 10,
        "f1": 1.0,
        "p95_total": 2.0,
        "p95_ttft": 900.0,
    }
    return base | kw


def test_verdict_tiers():
    assert rep.verdict("triage", result(), True) == "USE"
    assert rep.verdict("triage", result(passed=18, stable=8), True) == "USE WITH REVIEW"
    assert rep.verdict("triage", result(passed=15), True) == "AVOID"
    assert rep.verdict("triage", result(critical=["triage-02 (trial 1)"]), True) == "AVOID"
    assert rep.verdict("triage", result(graded=19), True) == "INSUFFICIENT EVIDENCE"
    assert rep.verdict("triage", result(p95_total=6.0), True) == "USE (slow: background only)"
    assert rep.verdict("tagging", result(f1=0.9), True) == "USE WITH REVIEW"
    assert rep.verdict("qa", result(p95_ttft=3500.0), True).endswith("background only)")
    assert rep.verdict("qa", result(p95_ttft=None), False) == "USE"  # claude: total only
    one_trial = result(expected=10, passed=9, graded=10, stable=9)
    assert rep.verdict("summary", one_trial, False) == "USE"


# --- coding paths refuse everyday runs; streaming TTFT ---------------------------------------


def test_coding_commands_refuse_everyday_runs(tmp_path):
    run = ev.run_everyday(
        "smoke", "qwen-off", 1, "r", ReferenceBackend("qwen-off"), lambda s: None, tmp_path
    )
    with pytest.raises(SystemExit, match="everyday-grade"):
        coding_score.score(run)
    with pytest.raises(SystemExit, match="everyday-report"):
        coding_report.load_outcomes(run)


def test_answer_ttft_skips_reasoning_and_whitespace():
    it = iter([0.1, 0.2, 0.3, 0.4, 0.5])
    c = consume_stream(
        [chunk(reasoning="r"), chunk(content="\n\n"), chunk(content="Hi"), chunk(finish="stop")],
        0.0,
        60,
        lambda: next(it),
    )
    assert c.reasoning_ttft_ms == pytest.approx(100)
    assert c.ttft_ms == pytest.approx(200)  # legacy: first content, whitespace included
    assert c.answer_ttft_ms == pytest.approx(300)
