#!/usr/bin/env bash
# Run the Claude subscription baseline (claude -p) sequentially: sonnet then opus; generate, score, report.
set -u
cd "$(dirname "$0")/.."
for m in sonnet opus; do
  id="claude-cli-$m-full-1"
  uv run codebench generate --suite full --provider claude-cli --model "claude-$m-5-5" --run-id "$id" || { echo "FAILED generate $m"; exit 1; }
  uv run codebench score "artifacts/$id" || { echo "FAILED score $m"; exit 1; }
  uv run codebench report "artifacts/$id"
done
echo "OK"
