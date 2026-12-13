import json
from types import SimpleNamespace as NS

import pytest
from test_unit import chunk

from llm_codebench import polyglot as pg
from llm_codebench import runs
from llm_codebench.report import build_report, compare


def make_exercise(root, lang, name, solution, test, example):
    d = root / lang / "exercises" / "practice" / name
    (d / ".meta").mkdir(parents=True)
    (d / ".docs").mkdir()
    (d / ".docs" / "instructions.md").write_text(f"Solve {name}.\n")
    files = {"solution": solution, "test": test, "example": example}
    (d / ".meta" / "config.json").write_text(json.dumps({"files": files}))
    for p in solution + test + example:
        (d / p).parent.mkdir(parents=True, exist_ok=True)
        (d / p).write_text("SECRET" if p in test + example else f"// starter {p}\n")


@pytest.fixture
def tree(tmp_path):
    root = tmp_path / "pb"
    make_exercise(root, "python", "bowling", ["bowling.py"], ["bowling_test.py"], [".meta/ex.py"])
    make_exercise(
        root, "cpp", "clock", ["clock.cpp", "clock.h", "CMakeLists.txt"], ["clock_test.cpp"], []
    )
    make_exercise(
        root, "rust", "acronym", ["src/lib.rs", "Cargo.toml"], ["tests/acronym.rs"], [".meta/e.rs"]
    )
    for lang in pg.LANGUAGES:
        (root / lang / "exercises" / "practice").mkdir(parents=True, exist_ok=True)
    return root


def test_inventory_allowlist_follows_upstream_ignore_rules(tree):
    ex = pg.inventory(tree)
    assert sorted(ex) == ["cpp/clock", "python/bowling", "rust/acronym"]
    assert ex["cpp/clock"].editable == ("clock.cpp", "clock.h")
    assert ex["rust/acronym"].editable == ("src/lib.rs",)


def test_prompt_excludes_tests_and_examples(tree):
    ex = pg.inventory(tree)["cpp/clock"]
    prompt = pg.build_prompt(ex, pg.starters(ex))
    assert "Solve clock." in prompt and "// starter clock.h" in prompt
    assert "SECRET" not in prompt and '["clock.cpp", "clock.h"]' in prompt


@pytest.mark.parametrize(
    "reply,error",
    [
        ("no json here", "no JSON object"),
        ('{"a.py": "x", "a.py": "y"}', "duplicate"),
        ('{"a.py": "x", "../evil": "y"}', "not allowed"),
        ('{"b.py": "y"}', "not allowed"),
        ("{}", "missing"),
        ('{"a.py": 3}', "strings"),
    ],
)
def test_parse_reply_format_failures(reply, error):
    with pytest.raises(pg.FormatError, match=error):
        pg.parse_reply(reply, ("a.py",))


def test_parse_reply_accepts_fenced_multi_file_json():
    text = '```json\n{"x.h": "h", "x.cpp": "c"}\n```'
    assert pg.parse_reply(text, ("x.cpp", "x.h")) == {"x.cpp": "c", "x.h": "h"}


def test_feedback_is_bounded():
    out = "H" * 5000 + "T" * 20000
    fb = pg.bounded_feedback(out)
    assert len(fb) < 9000 and fb.startswith("H" * 2000) and fb.endswith("T" * 6000)


def reply_for(prompt):
    """Fake model: answers the clock with bad JSON, everything else with valid files."""
    if "Solve clock." in prompt:
        return "sorry" if "previous reply could not be used" not in prompt else _files(prompt)
    return _files(prompt)


def _files(prompt):
    paths = json.loads(prompt.rsplit("these file paths: ", 1)[1].split("].", 1)[0] + "]")
    return json.dumps({p: "fixed" if "testing errors" in prompt else "v1" for p in paths})


def local_client(calls):
    def create(**kw):
        prompt = kw["messages"][0]["content"]
        calls.append(prompt)
        return iter([chunk(content=reply_for(prompt), finish="stop")])

    return NS(chat=NS(completions=NS(create=create)))


def fake_scorer(log, fail_first=("python/bowling",), drop=()):
    """Writes eval/ like cb-polyglot-score.sh; v1 of `fail_first` fails, `drop` keys are infra."""

    def scorer(batch):
        import tarfile

        with tarfile.open(batch / "batch.tar") as tar:
            index = tar.extractfile("index.tsv").read().decode().splitlines()
            names = tar.getnames()
        (batch / "eval" / "results").mkdir(parents=True)
        (batch / "eval" / "logs").mkdir()
        (batch / "eval" / "image-id").write_text("sha256:img")
        for line in index:
            key, lang, ex = line.split("\t")
            log.append(key)
            if key in drop:
                continue
            content = tar_text(batch, key, names)
            status = "fail" if f"{lang}/{ex}" in fail_first and "v1" in content else "pass"
            r = {"key": key, "status": status, "exit_code": 0 if status == "pass" else 10}
            (batch / "eval" / "results" / f"{key}.json").write_text(json.dumps(r))
            (batch / "eval" / "logs" / f"{key}.log").write_text("E  assert 1 == 2\n" * 3)
        return 0 if not drop else 65

    return scorer


def tar_text(batch, key, names):
    import tarfile

    with tarfile.open(batch / "batch.tar") as tar:
        return "".join(
            tar.extractfile(n).read().decode() for n in names if n.startswith(f"cands/{key}/")
        )


def run(tmp_path, monkeypatch, tree, scorer, calls, **kw):
    monkeypatch.setattr(pg, "ARTIFACTS", tmp_path / "artifacts")
    monkeypatch.setattr(pg, "select_ids", lambda ex, suite, limit: sorted(ex))
    return pg.run_polyglot(
        "full",
        run_id="p",
        client=local_client(calls),
        sleep=lambda s: None,
        scorer=scorer,
        root=tree,
        thinking=True,
        **kw,
    )


def test_two_try_protocol_end_to_end(tmp_path, monkeypatch, tree):
    calls, scored = [], []
    run_dir = run(tmp_path, monkeypatch, tree, fake_scorer(scored), calls, samples=2)
    # per trial: 3 first-turn calls, repairs for bowling (test failure) and clock (format failure)
    assert len(calls) == 10
    repair = [c for c in calls if "testing errors" in c and "Solve bowling." in c]
    assert len(repair) == 2 and "assert 1 == 2" in repair[0] and "v1" in repair[0]
    fmt = [c for c in calls if "previous reply could not be used" in c]
    assert len(fmt) == 2 and "// starter clock.cpp" in fmt[0]
    # acronym passed first turn: scored once per trial, never repaired
    assert sum("acronym" in k for k in scored) == 2
    t1 = run_dir / "trial-1"
    assert pg.trial_outcomes(t1, "first") == {
        "python/bowling": False,
        "rust/acronym": True,
        "cpp/clock": False,
    }
    assert pg.trial_outcomes(t1, "final") == {
        "python/bowling": True,
        "rust/acronym": True,
        "cpp/clock": True,
    }
    text = build_report(run_dir)
    assert "| 1 | 1/3 | 3/3 | 1 | 0 |" in text and "final pass rate: 100.0%" in text
    # finished run: re-running makes no model call and scores nothing
    run(tmp_path, monkeypatch, tree, fake_scorer(scored), calls, samples=2)
    assert len(calls) == 10 and len(scored) == 8


def test_polyglot_refuses_to_claim_a_legacy_humaneval_run_id(tmp_path, monkeypatch, tree):
    calls, scored = [], []
    run(tmp_path, monkeypatch, tree, fake_scorer(scored), calls)
    run_dir = tmp_path / "artifacts" / "p"
    mp = run_dir / "manifest.json"
    legacy = json.loads(mp.read_text())
    for k in ("fingerprint", "benchmark", "label"):
        legacy.pop(k)
    mp.write_text(json.dumps(legacy))
    n_calls = len(calls)
    before = {f: f.read_bytes() for f in run_dir.rglob("*") if f.is_file()}
    with pytest.raises(SystemExit, match="belongs to benchmark humaneval"):
        run(tmp_path, monkeypatch, tree, fake_scorer(scored), calls)
    assert {f: f.read_bytes() for f in run_dir.rglob("*") if f.is_file()} == before
    assert len(calls) == n_calls


def test_infra_failure_is_never_a_model_failure_and_resumes(tmp_path, monkeypatch, tree):
    calls, scored = [], []
    drop = {"t1-s1-rust-acronym"}
    with pytest.raises(SystemExit, match="scoring incomplete: 1/2"):
        run(tmp_path, monkeypatch, tree, fake_scorer(scored, drop=drop), calls)
    run_dir = tmp_path / "artifacts" / "p"
    assert "rust/acronym" not in pg.trial_outcomes(run_dir, "first")
    assert len(calls) == 3
    run(tmp_path, monkeypatch, tree, fake_scorer(scored), calls)
    # resume: no first-turn call repeated; only the dropped candidate rescored at stage 1
    assert len(calls) == 5
    assert [k for k in scored if k.startswith("t1-s1")].count("t1-s1-rust-acronym") == 2
    assert pg.trial_outcomes(run_dir, "final")["rust/acronym"] is True


def test_transport_error_mid_repair_keeps_first_turn_and_resumes(tmp_path, monkeypatch, tree):
    calls, scored = [], []
    client = local_client(calls)
    real = client.chat.completions.create

    def flaky(**kw):
        if "testing errors" in kw["messages"][0]["content"] and not flaky.failed:
            flaky.failed = True
            raise ConnectionError("down")
        return real(**kw)

    flaky.failed = False
    client.chat.completions.create = flaky
    monkeypatch.setattr(pg, "ARTIFACTS", tmp_path / "artifacts")
    monkeypatch.setattr(pg, "select_ids", lambda ex, suite, limit: sorted(ex))
    kw = dict(run_id="p", sleep=lambda s: None, scorer=fake_scorer(scored), root=tree)
    with pytest.raises(SystemExit, match="transport failure"):
        pg.run_polyglot("full", client=client, thinking=True, **kw)
    pg.run_polyglot("full", client=client, thinking=True, **kw)
    first_turn = [c for c in calls if "Current files" in c and "testing errors" not in c]
    assert len([c for c in first_turn if "previous reply" not in c]) == 3
    assert pg.trial_outcomes(tmp_path / "artifacts" / "p", "final")["python/bowling"] is True


def test_compare_blocks_mismatched_polyglot_runs(tmp_path, monkeypatch, tree):
    calls, scored = [], []
    a = run(tmp_path, monkeypatch, tree, fake_scorer(scored), calls)
    m = runs.read_manifest(a)
    b = tmp_path / "artifacts" / "q"
    b.mkdir()
    (b / "manifest.json").write_text(json.dumps(m | {"run_id": "q", "task_ids": m["task_ids"][:2]}))
    (b / "verdicts.jsonl").write_text((a / "verdicts.jsonl").read_text())
    with pytest.raises(SystemExit, match="task ids differ"):
        compare([a, b])
    (b / "manifest.json").write_text(json.dumps(m | {"run_id": "q"}))
    assert "+0.0 pp" in compare([a, b])


def test_paid_api_provider_refused_for_polyglot(tree):
    with pytest.raises(SystemExit, match="paid API"):
        pg.run_polyglot("full", provider="claude", model="m", root=tree)


def test_subset75_is_75_unique_stratified_ids():
    ids = pg.subset75_ids()
    assert len(ids) == len(set(ids)) == 75
    counts = {lang: sum(i.startswith(lang + "/") for i in ids) for lang in pg.LANGUAGES}
    assert counts == {"cpp": 9, "go": 13, "java": 16, "javascript": 16, "python": 11, "rust": 10}
    assert json.loads(pg.SUBSET75_FILE.read_text())["dataset_sha"] == pg.POLYGLOT_SHA


def test_subset75_ids_exist_in_the_pinned_inventory():
    root = pg.CHECKOUT
    if not (root / ".git").exists():
        pytest.skip("pinned exercise checkout not cloned on this machine")
    assert not set(pg.subset75_ids()) - set(pg.inventory(root))
