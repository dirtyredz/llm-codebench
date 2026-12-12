#!/bin/bash
# Runs inside the codebench distro under cb-session.
# Usage: cb-polyglot-score.sh <run-id> [candidate-timeout-seconds] [parallel]
# Reads  G:\llm-codebench-ci\runs\<run-id>\in\batch.tar  (index.tsv: key<TAB>language<TAB>exercise,
#        cands/<key>/<editable files>)
# Writes G:\llm-codebench-ci\runs\<run-id>\eval\  results/<key>.json (one per candidate, written as each
#        finishes, so an interrupted batch keeps its finished verdicts), logs/<key>.log (bounded test
#        output), image-id
# Each candidate runs in a fresh container: no network, uid 10001, all caps dropped, no-new-privileges,
# 512 pids, 4 GiB, 2 CPUs, candidate files mounted read-only. Statuses: pass | fail | timeout (scored
# outcomes); infra (grader or container failure, outer timeout): the candidate stays unscored.
# Exit: 0 every candidate has a scored outcome; 65 some are infra; 66 bad input.
set -u
ID=${1:?run id}
CAND_TIMEOUT=${2:-180}
PARALLEL=${3:-3}
case "$CAND_TIMEOUT$PARALLEL" in (*[!0-9]*|"") echo "bad numeric argument" >&2; exit 64;; esac
IMAGE=codebench-polyglot:1
SRC=/mnt/g/llm-codebench-ci/runs/$ID
WORK=/var/lib/codebench/runs/$ID
[ -f "$SRC/in/batch.tar" ] || { echo "missing $SRC/in/batch.tar" >&2; exit 66; }

rm -rf "$WORK" && mkdir -p "$WORK/in"
tar -xf "$SRC/in/batch.tar" -C "$WORK/in" --no-same-owner --no-same-permissions || exit 66
[ -f "$WORK/in/index.tsv" ] || { echo "batch has no index.tsv" >&2; exit 66; }
chmod -R a+rX,go-w "$WORK/in"
rm -rf "$SRC/eval" && mkdir -p "$SRC/eval/logs" "$SRC/eval/results"
docker image inspect "$IMAGE" --format '{{.Id}}' > "$SRC/eval/image-id" || { echo "image $IMAGE missing" >&2; exit 69; }

grade_one() {
  local key=$1 lang=$2 ex=$3 t0 rc status secs
  t0=$(date +%s)
  timeout --kill-after=10 $((CAND_TIMEOUT + 120)) docker run --rm --name "cbpg-$ID-$key" \
    --network none --cap-drop ALL --security-opt no-new-privileges --user 10001:10001 \
    --pids-limit 512 --memory 4g --cpus 2 \
    -v "$WORK/in/cands/$key:/cand:ro" "$IMAGE" bash /opt/grade.sh "$lang" "$ex" "$CAND_TIMEOUT" \
    > "$SRC/eval/logs/$key.log" 2>&1
  rc=$?
  case "$rc" in
    0) status=pass ;; 10) status=fail ;; 11) status=timeout ;;
    *) status=infra; docker kill "cbpg-$ID-$key" >/dev/null 2>&1 ;;
  esac
  secs=$(( $(date +%s) - t0 ))
  printf '{"key":"%s","language":"%s","exercise":"%s","status":"%s","exit_code":%d,"seconds":%d}\n' \
    "$key" "$lang" "$ex" "$status" "$rc" "$secs" > "$SRC/eval/results/$key.json"
  echo "$key $status ($rc) ${secs}s"
}
export -f grade_one
export ID CAND_TIMEOUT IMAGE SRC WORK

# Keys, languages and exercises are restricted to a safe charset before anything uses them.
grep -E $'^[A-Za-z0-9_.-]+\t[a-z]+\t[a-z0-9-]+$' "$WORK/in/index.tsv" | tr '\t' ' ' \
  | xargs -P "$PARALLEL" -L 1 bash -c 'grade_one "$@"' _
total=$(wc -l < "$WORK/in/index.tsv")
graded=$(cat "$SRC"/eval/results/*.json 2>/dev/null | grep -c -v '"status":"infra"')
rm -rf "$WORK"
echo "graded $graded of $total candidates"
[ "$graded" = "$total" ] || exit 65
exit 0
