#!/bin/bash
# Runs inside the codebench distro under cb-session.
# Usage: cb-score.sh <run-id> [timeout-seconds] [parallel]
# Reads  G:\llm-codebench-ci\runs\<run-id>\in\{samples.jsonl[,dataset-override.jsonl]}
# Writes G:\llm-codebench-ci\runs\<run-id>\eval\  (evaluator output untouched, plus evaluator.log, exit-code)
# Exit: 0 evaluator ran; 124 outer timeout; anything else is an infrastructure failure.
set -u
ID=${1:?run id}
TIMEOUT=${2:-1800}
PARALLEL=${3:-1}
case "$PARALLEL" in (*[!0-9]*|"") echo "bad parallel: $PARALLEL" >&2; exit 64;; esac
IMAGE=codebench-evalplus:1
SRC=/mnt/g/llm-codebench-ci/runs/$ID
WORK=/var/lib/codebench/runs/$ID
NAME=cb-score-$ID

[ -f "$SRC/in/samples.jsonl" ] || { echo "missing $SRC/in/samples.jsonl" >&2; exit 66; }

rm -rf "$WORK"
mkdir -p "$WORK/in" "$WORK/out"
cp -a "$SRC/in/." "$WORK/in/"
chown -R 0:0 "$WORK/in"; chmod -R a+rX,go-w "$WORK/in"
chown 10001:10001 "$WORK/out"; chmod 700 "$WORK/out"

ENV_ARGS=(-e XDG_CACHE_HOME=/opt/cache)
if [ -f "$WORK/in/dataset-override.jsonl" ]; then
  # Subset runs compute ground truth for the new dataset hash, so the cache must be writable (tmpfs).
  ENV_ARGS=(-e XDG_CACHE_HOME=/tmp/cache -e HUMANEVAL_OVERRIDE_PATH=/in/dataset-override.jsonl)
  echo "dataset override in use: dataset-override.jsonl"
fi

docker rm -f "$NAME" >/dev/null 2>&1 || true
timeout --kill-after=10 "$TIMEOUT" docker run --rm --name "$NAME" \
  --network none --read-only --cap-drop ALL --security-opt no-new-privileges \
  --user 10001:10001 --pids-limit 128 --memory 4g --cpus 2 \
  --tmpfs /tmp:rw,nosuid,size=512m \
  "${ENV_ARGS[@]}" \
  -v "$WORK/in:/in:ro" -v "$WORK/out:/out:rw" -w /out \
  "$IMAGE" \
  sh -c 'mkdir -p /tmp/cache && cp /in/samples.jsonl /out/samples.jsonl && exec evalplus.evaluate --dataset humaneval --samples /out/samples.jsonl --parallel '"$PARALLEL"'' \
  > "$WORK/evaluator.log" 2>&1
RC=$?
if [ "$RC" = 124 ] || [ "$RC" = 137 ]; then
  docker kill "$NAME" >/dev/null 2>&1 || true
  RC=124
fi

rm -rf "$SRC/eval"; mkdir -p "$SRC/eval"
cp -a "$WORK/out/." "$SRC/eval/"
cp "$WORK/evaluator.log" "$SRC/eval/evaluator.log"
[ -f "$SRC/eval/samples_eval_results.json" ] && cp "$SRC/eval/samples_eval_results.json" "$SRC/eval/eval_results.json"
echo "$RC" > "$SRC/eval/exit-code"
rm -rf "$WORK"
tail -n 12 "$SRC/eval/evaluator.log"
if [ "$RC" = 0 ] && [ ! -f "$SRC/eval/eval_results.json" ]; then
  echo "evaluator exited 0 but wrote no results file" >&2
  RC=65
fi
exit "$RC"
