"""codebench command line: generate, score, report."""

import argparse
import sys
from pathlib import Path

from llm_codebench.claude import DEFAULT_BUDGET_USD
from llm_codebench.generate import generate
from llm_codebench.report import report
from llm_codebench.score import score


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="codebench")
    sub = parser.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate", help="request completions from the local endpoint")
    g.add_argument("--suite", choices=["smoke", "full"], required=True)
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
    g.add_argument(
        "--budget-usd",
        type=float,
        default=DEFAULT_BUDGET_USD,
        help="claude API spend cap per invocation, prior run spend included",
    )
    s = sub.add_parser("score", help="score a run dir in the buildhost sandbox")
    s.add_argument("run_dir", type=Path)
    r = sub.add_parser("report", help="write report.md for a run dir")
    r.add_argument("run_dir", type=Path)
    args = parser.parse_args(argv)

    if args.cmd == "generate":
        run_dir = generate(
            args.suite,
            args.limit,
            args.run_id,
            args.dry_run,
            provider=args.provider,
            model=args.model,
            budget_usd=args.budget_usd,
            thinking=args.thinking,
        )
        if run_dir:
            print(f"run dir: {run_dir}")
        return 0
    if args.cmd == "score":
        return score(args.run_dir)
    print(f"wrote {report(args.run_dir)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
