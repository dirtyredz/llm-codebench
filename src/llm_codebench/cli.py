"""codebench command line: generate, polyglot, everyday, score, report, compare."""

import argparse
import sys
from pathlib import Path

from llm_codebench.claude import DEFAULT_BUDGET_USD
from llm_codebench.claude_cli import EFFORTS
from llm_codebench.generate import generate
from llm_codebench.report import compare, report
from llm_codebench.score import score


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="codebench")
    sub = parser.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate", help="HumanEval+: request completions")
    pg = sub.add_parser("polyglot", help="Aider Polyglot: generate, score on buildhost, repair once")
    _common(g, ["smoke", "full"])
    _common(pg, ["smoke", "subset75", "full"])
    g.add_argument(
        "--budget-usd",
        type=float,
        default=DEFAULT_BUDGET_USD,
        help="claude API spend cap per invocation, prior run spend included",
    )
    s = sub.add_parser("score", help="score a HumanEval+ run dir in the buildhost sandbox")
    s.add_argument("run_dir", type=Path)
    r = sub.add_parser("report", help="write report.md for a run dir")
    r.add_argument("run_dir", type=Path)
    c = sub.add_parser("compare", help="paired comparison of runs; the first pair is primary")
    c.add_argument("run_dirs", type=Path, nargs="+")
    c.add_argument("--stage", choices=["final", "first"], default="final", help="polyglot only")
    c.add_argument("--out", type=Path, help="also write the markdown here")
    _everyday_parsers(sub)
    d = sub.add_parser("debug-claude", help="one HumanEval/0 claude -p call with diagnostics")
    d.add_argument("--model", required=True)
    d.add_argument("--effort", choices=EFFORTS, required=True)
    d.add_argument("--timeout", type=float, default=120)
    d.add_argument("--low", action="store_true", help="run the child at BelowNormal priority")
    args = parser.parse_args(argv)

    if args.cmd == "debug-claude":
        from llm_codebench.claude_debug import debug_claude

        return debug_claude(args.model, args.effort, args.timeout, args.low)

    if args.cmd.startswith("everyday"):
        return _everyday(args)

    if args.cmd in ("generate", "polyglot"):
        kw = dict(
            provider=args.provider,
            model=args.model,
            thinking=args.thinking,
            effort=args.effort,
            samples=args.samples,
        )
        if args.cmd == "generate":
            run_dir = generate(
                args.suite, args.limit, args.run_id, args.dry_run, budget_usd=args.budget_usd, **kw
            )
        else:
            from llm_codebench.polyglot import run_polyglot

            run_dir = run_polyglot(args.suite, args.limit, args.run_id, args.dry_run, **kw)
        if run_dir:
            print(f"run dir: {run_dir}")
        return 0
    if args.cmd == "score":
        return score(args.run_dir)
    if args.cmd == "compare":
        text = compare(args.run_dirs, args.stage)
        print(text)
        if args.out:
            args.out.write_text(text, encoding="utf-8")
        return 0
    print(f"wrote {report(args.run_dir)}")
    return 0


def _common(g: argparse.ArgumentParser, suites: list[str]) -> None:
    g.add_argument("--suite", choices=suites, required=True)
    g.add_argument("--limit", type=int, help="only the first N tasks of the suite")
    g.add_argument("--run-id", help="reuse a run id to resume it")
    g.add_argument("--dry-run", action="store_true", help="list tasks, send no requests")
    g.add_argument("--provider", choices=["local", "claude", "claude-cli"], default="local")
    g.add_argument("--model", help="claude model id (claude-sonnet-5-5 | claude-opus-5-5)")
    g.add_argument(
        "--thinking",
        action="store_true",
        help="local provider only: thinking on, Qwen thinking sampling, 16384 max tokens",
    )
    g.add_argument("--effort", choices=EFFORTS, help="claude-cli only (required there)")
    g.add_argument("--samples", type=int, default=1, help="independent trials per task")


def _everyday_parsers(sub) -> None:
    from llm_codebench.everyday.run import CONDITIONS

    e = sub.add_parser("everyday", help="everyday office tasks: answer the frozen fixtures")
    e.add_argument("--suite", choices=["smoke", "full"], required=True)
    e.add_argument("--condition", choices=list(CONDITIONS), required=True)
    e.add_argument("--samples", type=int, default=1, help="independent trials per fixture")
    e.add_argument("--run-id", help="reuse a run id to resume it")
    e.add_argument("--dry-run", action="store_true", help="fake clients end to end, no requests")
    eg = sub.add_parser("everyday-grade", help="grade an everyday run (Sonnet rubric: summaries)")
    eg.add_argument("run_dir", type=Path)
    er = sub.add_parser("everyday-report", help="per-family quality, speed and verdict tiers")
    er.add_argument("run_dirs", type=Path, nargs="+")
    er.add_argument("--out", type=Path, help="also write the markdown here")


def _everyday(args) -> int:
    from llm_codebench.everyday import run

    if args.cmd == "everyday":
        if args.dry_run:
            run.dry_run(args.suite, args.condition, args.samples)
        else:
            run_dir = run.run_everyday(args.suite, args.condition, args.samples, args.run_id)
            print(f"run dir: {run_dir}")
        return 0
    if args.cmd == "everyday-grade":
        run.grade_run(args.run_dir)
        return 0
    from llm_codebench.everyday.report import build_everyday_report

    text = build_everyday_report(args.run_dirs)
    print(text)
    if args.out:
        args.out.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
