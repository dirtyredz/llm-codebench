import json
from contextlib import contextmanager
from types import SimpleNamespace as NS

import pytest
from test_unit import chunk, problems

from llm_codebench import generate as gen
from llm_codebench.claude import cost_usd, stream_claude, worst_case_usd
from llm_codebench.claude_cli import ClaudeCli, build_command, parse_result
from llm_codebench.report import build_report
from llm_codebench.runs import read_jsonl


def fake_api(texts=("def f0(): pass",), stop="end_turn", in_tok=100, out_tok=50, calls=None):
    def stream(**kw):
        if calls is not None:
            calls.append(kw)

        @contextmanager
        def cm():
            yield NS(
                text_stream=iter(texts),
                get_final_message=lambda: NS(
                    stop_reason=stop, usage=NS(input_tokens=in_tok, output_tokens=out_tok)
                ),
            )

        return cm()

    return NS(messages=NS(stream=stream))


def test_cost_math():
    assert cost_usd("claude-sonnet-5-5", 1_000_000, 1_000_000) == 12.0
    assert cost_usd("claude-opus-5-5", 1000, 500) == pytest.approx(0.014)
    assert worst_case_usd("claude-sonnet-5-5", "x" * 300) == cost_usd(
        "claude-sonnet-5-5", 100, 2048
    )


def test_stream_folds_to_completion_and_maps_max_tokens():
    c = stream_claude(fake_api(("a", "b"), stop="max_tokens"), "claude-sonnet-5-5", "p", 180.0)
    assert c.text == "ab" and c.finish_reason == "length"
    assert (c.prompt_tokens, c.completion_tokens) == (100, 50)
    assert c.ttft_ms is not None and c.cost_usd == cost_usd("claude-sonnet-5-5", 100, 50)
    assert stream_claude(fake_api(), "claude-sonnet-5-5", "p", 1.0).finish_reason == "stop"


def test_per_model_kwargs():
    calls: list = []
    stream_claude(fake_api(calls=calls), "claude-sonnet-5-5", "p", 180.0)
    stream_claude(fake_api(calls=calls), "claude-opus-5-5", "p", 180.0)
    s, o = calls
    assert s["thinking"] == {"type": "between_tools"} and s["max_tokens"] == 2048
    assert "output_config" not in s
    assert o["output_config"] == {"effort": "low"} and o["max_tokens"] == 8192
    assert "thinking" not in o
    for k in (s, o):
        assert "temperature" not in k and "top_p" not in k


def run(tmp_path, monkeypatch, **kw):
    monkeypatch.setattr(gen, "ARTIFACTS", tmp_path)
    monkeypatch.setattr(gen, "get_human_eval_plus_hash", lambda: "h")
    return gen.generate("smoke", run_id="t", problems=problems(), sleep=lambda s: None, **kw)


def test_claude_run_records_cost_manifest_and_report(tmp_path, monkeypatch):
    run(
        tmp_path,
        monkeypatch,
        limit=2,
        provider="claude",
        model="claude-opus-5-5",
        client=fake_api(),
    )
    rows = read_jsonl(tmp_path / "t" / "attempts.jsonl")
    assert [r["cost_usd"] for r in rows] == [cost_usd("claude-opus-5-5", 100, 50)] * 2
    m = json.loads((tmp_path / "t" / "manifest.json").read_text())
    assert m["provider"] == "claude" and m["model"] == "claude-opus-5-5"
    p = m["params"]
    assert p["effort"] == "low" and p["max_tokens"] == 8192 and p["budget_usd"] == 15.0
    assert p["temperature"] == "omitted (API removed it)"
    assert p["prices_usd_per_mtok"] == {"in": 4.0, "out": 20.0}
    text = build_report(tmp_path / "t")
    assert "Claude (baseline)" not in text and "Total cost: $0.0028" in text


def test_budget_guard_stops_before_request_and_counts_prior_spend(tmp_path, monkeypatch):
    calls: list = []
    worst = worst_case_usd(
        "claude-sonnet-5-5", gen.build_prompt(problems()["HumanEval/0"]["prompt"])
    )
    # cap fits two requests (actual ~0.01 each) but not a third worst case
    with pytest.raises(SystemExit, match="budget guard"):
        run(
            tmp_path,
            monkeypatch,
            limit=3,
            provider="claude",
            model="claude-sonnet-5-5",
            budget_usd=worst * 1.5,
            client=fake_api(calls=calls, out_tok=1000),
        )
    assert len(calls) == 2
    rows = read_jsonl(tmp_path / "t" / "attempts.jsonl")
    assert len(rows) == 2
    assert (tmp_path / "t" / "samples.jsonl").exists()
    # resume: prior spend from attempts.jsonl counts against the new invocation's cap
    calls.clear()
    spent = sum(r["cost_usd"] for r in rows)
    with pytest.raises(SystemExit, match="budget guard"):
        run(
            tmp_path,
            monkeypatch,
            limit=3,
            provider="claude",
            model="claude-sonnet-5-5",
            budget_usd=spent + worst * 0.9,
            client=fake_api(calls=calls, out_tok=1000),
        )
    assert calls == []


def test_claude_requires_model(tmp_path, monkeypatch):
    with pytest.raises(SystemExit, match="--model"):
        run(tmp_path, monkeypatch, limit=1, provider="claude", client=fake_api())


def test_local_default_unchanged(tmp_path, monkeypatch):
    client = NS(chat=NS(completions=NS(create=lambda **kw: iter([]))))
    run(tmp_path, monkeypatch, limit=1, client=client)
    m = json.loads((tmp_path / "t" / "manifest.json").read_text())
    assert m["provider"] == "local" and m["model"] == "qwen4-35b-a3b"
    assert m["params"]["temperature"] == 0 and m["params"]["max_tokens"] == 2048
    assert "cost_usd" not in read_jsonl(tmp_path / "t" / "attempts.jsonl")[0]
    assert "Claude (baseline)" in build_report(tmp_path / "t")


CLI_JSON = json.dumps(
    {
        "type": "result",
        "is_error": False,
        "result": "```python\ndef f0(): pass\n```",
        "total_cost_usd": 0.0123,
        "duration_ms": 900,
        "usage": {"input_tokens": 10, "cache_read_input_tokens": 5, "output_tokens": 7},
    }
)


def test_cli_command_and_parse():
    cmd = build_command("claude-opus-5-5", "medium")
    assert cmd[1:8] == [
        "-p",
        "--model",
        "claude-opus-5-5",
        "--output-format",
        "json",
        "--tools",
        "",
    ]
    assert "--no-session-persistence" in cmd and "--strict-mcp-config" in cmd
    assert cmd[-2:] == ["--effort", "medium"]
    c = parse_result(CLI_JSON, 2.0)
    assert c.text.startswith("```python") and c.cost_usd == 0.0123
    assert (c.prompt_tokens, c.completion_tokens, c.finish_reason) == (15, 7, "stop")
    with pytest.raises(RuntimeError):
        parse_result(json.dumps({"is_error": True, "result": "boom"}), 1.0)


def test_cli_backend_run_with_fake_runner(tmp_path, monkeypatch):
    seen: list = []

    def runner(cmd, prompt, cwd, timeout):
        seen.append((cmd, prompt, cwd, timeout))
        return NS(returncode=0, stdout=CLI_JSON, stderr="")

    monkeypatch.setattr(
        gen, "ClaudeCli", lambda m, e, d: ClaudeCli(m, e, d, runner=runner, version=lambda: "t")
    )
    run(
        tmp_path,
        monkeypatch,
        limit=1,
        provider="claude-cli",
        model="claude-sonnet-5-5",
        effort="medium",
    )
    assert seen[0][1].startswith(gen.INSTRUCTION_PREFIX) and seen[0][3] == 180.0
    row = read_jsonl(tmp_path / "t" / "attempts.jsonl")[0]
    assert row["cost_usd"] == 0.0123 and row["status"] == "ok"
    m = json.loads((tmp_path / "t" / "manifest.json").read_text())
    assert m["provider"] == "claude-cli" and "subscription" in m["note"]


def _cli_runner(seen):
    def runner(cmd, prompt, cwd, timeout):
        seen.append(prompt)
        return NS(returncode=0, stdout=CLI_JSON, stderr="")

    return runner


def test_resume_with_different_provider_is_refused_untouched(tmp_path, monkeypatch):
    seen: list = []
    monkeypatch.setattr(
        gen,
        "ClaudeCli",
        lambda m, e, d: ClaudeCli(m, e, d, runner=_cli_runner(seen), version=lambda: "t"),
    )
    run(
        tmp_path,
        monkeypatch,
        limit=1,
        provider="claude-cli",
        model="claude-sonnet-5-5",
        effort="medium",
    )
    d = tmp_path / "t"
    before = {f.name: f.read_bytes() for f in d.iterdir()}
    calls: list = []
    local = NS(chat=NS(completions=NS(create=lambda **kw: calls.append(kw))))
    with pytest.raises(SystemExit, match="new --run-id"):
        run(tmp_path, monkeypatch, limit=3, client=local)
    with pytest.raises(SystemExit, match="new --run-id"):
        run(
            tmp_path,
            monkeypatch,
            limit=3,
            provider="claude-cli",
            model="claude-opus-5-5",
            effort="medium",
        )
    assert calls == [] and len(seen) == 1
    assert {f.name: f.read_bytes() for f in d.iterdir()} == before


def test_matching_resume_and_legacy_manifest_resume(tmp_path, monkeypatch):
    seen: list = []
    monkeypatch.setattr(
        gen,
        "ClaudeCli",
        lambda m, e, d: ClaudeCli(m, e, d, runner=_cli_runner(seen), version=lambda: "t"),
    )
    run(
        tmp_path,
        monkeypatch,
        limit=1,
        provider="claude-cli",
        model="claude-sonnet-5-5",
        effort="medium",
    )
    run(
        tmp_path,
        monkeypatch,
        limit=2,
        provider="claude-cli",
        model="claude-sonnet-5-5",
        effort="medium",
    )
    assert len(seen) == 2

    mp = tmp_path / "t" / "manifest.json"
    legacy = json.loads(mp.read_text())
    legacy.pop("provider")
    legacy.pop("fingerprint")
    legacy["model"] = "qwen4-35b-a3b"
    mp.write_text(json.dumps(legacy))
    ok = NS(
        choices=[
            NS(delta=NS(content="def f2(): pass", reasoning_content=None), finish_reason="stop")
        ],
        usage=None,
        timings=None,
    )
    client = NS(chat=NS(completions=NS(create=lambda **kw: iter([ok]))))
    run(tmp_path, monkeypatch, limit=3, client=client)
    assert len(read_jsonl(tmp_path / "t" / "attempts.jsonl")) == 3


def test_tempdir_cleanup_error_still_returns_completion(monkeypatch):
    import shutil

    def locked(path, *a, onexc=None, **k):
        onexc(shutil.os.unlink, path, PermissionError("locked"))

    monkeypatch.setattr(shutil, "rmtree", locked)
    seen: list = []
    c = ClaudeCli(
        "claude-sonnet-5-5", "medium", 180.0, runner=_cli_runner(seen), version=lambda: "t"
    ).call("p")
    assert c.text.startswith("```python")


def _local_client(calls):
    def create(**kw):
        calls.append(kw)
        return iter([chunk(content="def f0(): pass", finish="stop")])

    return NS(chat=NS(completions=NS(create=create)))


@pytest.mark.parametrize("first,second", [(False, True), (True, False)])
def test_resume_with_flipped_thinking_is_refused_untouched(tmp_path, monkeypatch, first, second):
    calls: list = []
    client = _local_client(calls)
    run(tmp_path, monkeypatch, limit=1, client=client, thinking=first)
    d = tmp_path / "t"
    before = {f.name: f.read_bytes() for f in d.iterdir()}
    with pytest.raises(SystemExit, match="new --run-id"):
        run(tmp_path, monkeypatch, limit=3, client=client, thinking=second)
    assert len(calls) == 1
    assert {f.name: f.read_bytes() for f in d.iterdir()} == before
    run(tmp_path, monkeypatch, limit=2, client=client, thinking=first)
    assert len(calls) == 2


def test_legacy_manifest_without_thinking_resumes_as_off(tmp_path, monkeypatch):
    calls: list = []
    client = _local_client(calls)
    run(tmp_path, monkeypatch, limit=1, client=client)
    mp = tmp_path / "t" / "manifest.json"
    m = json.loads(mp.read_text())
    del m["params"]["thinking"]
    mp.write_text(json.dumps(m))
    run(tmp_path, monkeypatch, limit=2, client=client)
    assert len(calls) == 2
    with pytest.raises(SystemExit, match="new --run-id"):
        run(tmp_path, monkeypatch, limit=3, client=client, thinking=True)


def test_thinking_with_non_local_provider_is_refused(tmp_path, monkeypatch):
    with pytest.raises(SystemExit, match="--thinking"):
        run(tmp_path, monkeypatch, limit=1, provider="claude-cli", model="m", thinking=True)
    assert not (tmp_path / "t").exists()


def test_effort_reaches_the_subprocess_and_is_required(tmp_path, monkeypatch):
    seen: list = []

    def runner(cmd, prompt, cwd, timeout):
        seen.append(cmd)
        return NS(returncode=0, stdout=CLI_JSON, stderr="")

    monkeypatch.setattr(
        gen, "ClaudeCli", lambda m, e, d: ClaudeCli(m, e, d, runner=runner, version=lambda: "9.9")
    )
    monkeypatch.setattr(gen, "ARTIFACTS", tmp_path)
    monkeypatch.setattr(gen, "get_human_eval_plus_hash", lambda: "h")
    for model in ("claude-sonnet-5-5", "claude-opus-5-5"):
        seen.clear()
        gen.generate(
            "smoke",
            limit=1,
            run_id=model,
            problems=problems(),
            provider="claude-cli",
            model=model,
            effort="medium",
        )
        assert seen[0][seen[0].index("--effort") + 1] == "medium"
        m = json.loads((tmp_path / model / "manifest.json").read_text())
        assert m["params"]["effort"] == "medium" and m["cli_version"] == "9.9"
    with pytest.raises(SystemExit, match="--effort is required"):
        run(tmp_path, monkeypatch, limit=1, provider="claude-cli", model="claude-opus-5-5")
    with pytest.raises(SystemExit, match="only applies to provider claude-cli"):
        run(tmp_path, monkeypatch, limit=1, effort="high")


def test_changed_effort_refuses_resume_before_any_request(tmp_path, monkeypatch):
    seen: list = []
    monkeypatch.setattr(
        gen,
        "ClaudeCli",
        lambda m, e, d: ClaudeCli(m, e, d, runner=_cli_runner(seen), version=lambda: "t"),
    )
    run(
        tmp_path, monkeypatch, limit=1, provider="claude-cli", model="claude-opus-5-5", effort="low"
    )
    d = tmp_path / "t"
    before = {f.name: f.read_bytes() for f in d.iterdir()}
    with pytest.raises(SystemExit, match="params"):
        run(
            tmp_path,
            monkeypatch,
            limit=2,
            provider="claude-cli",
            model="claude-opus-5-5",
            effort="medium",
        )
    assert len(seen) == 1 and {f.name: f.read_bytes() for f in d.iterdir()} == before


def test_cli_child_env_has_no_paid_api_credentials(monkeypatch):
    from llm_codebench import claude_cli

    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-paid")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://example.invalid")
    captured = {}

    def fake_run(cmd, prompt, cwd, timeout, env):
        captured["env"] = env
        return NS(returncode=0, stdout=CLI_JSON, stderr="")

    monkeypatch.setattr(claude_cli, "run_tree", fake_run)
    ClaudeCli("claude-opus-5-5", "medium", 180.0, version=lambda: "t").call("p")
    assert "ANTHROPIC_API_KEY" not in captured["env"]
    assert "ANTHROPIC_BASE_URL" not in captured["env"] and "PATH" in captured["env"]


def test_legacy_claude_run_reports_unknown_effort(tmp_path):
    (tmp_path / "manifest.json").write_text(
        json.dumps(
            {
                "run_id": "r",
                "suite": "full",
                "model": "m",
                "provider": "claude-cli",
                "task_ids": ["HumanEval/0"],
                "params": {},
            }
        )
    )
    (tmp_path / "attempts.jsonl").write_text("")
    assert "Effort: unknown (not recorded)" in build_report(tmp_path)


def test_subscription_env_strips_session_and_paid_vars(monkeypatch):
    from llm_codebench.claude_cli import subscription_env

    for k in ("CLAUDE_CODE_ENTRYPOINT", "COMMAND_DECK_PORT", "CLAUDECODE", "ANTHROPIC_API_KEY"):
        monkeypatch.setenv(k, "x")
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "tok")
    monkeypatch.setenv("PATH", "p")
    env = subscription_env()
    assert not {
        "CLAUDE_CODE_ENTRYPOINT",
        "COMMAND_DECK_PORT",
        "CLAUDECODE",
        "ANTHROPIC_API_KEY",
    } & set(env)
    assert env["CLAUDE_CODE_OAUTH_TOKEN"] == "tok" and env["PATH"] == "p"


def test_run_tree_timeout_kills_grandchild_holding_pipes():
    import subprocess
    import sys
    import time

    import pytest

    from llm_codebench.claude_cli import run_tree

    sleeper = "import time; time.sleep(60)"
    grandchild = (
        f"import subprocess,sys,time; subprocess.Popen([sys.executable,'-c','{sleeper}']); "
        "time.sleep(60)"
    )
    t0 = time.perf_counter()
    with pytest.raises(subprocess.TimeoutExpired):
        run_tree([sys.executable, "-c", grandchild], "", ".", 2, dict(__import__("os").environ))
    assert time.perf_counter() - t0 < 20
