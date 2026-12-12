#!/bin/bash
# Runs inside the codebench distro under cb-session. Proves the sandbox acceptance:
#   1. isolation: no network, non-root, read-only root fs
#   2. unchanged EvalPlus scores canonical solutions HumanEval/0..9 as 10/10 base+plus
#   3. a deliberately wrong sample fails
#   4. (arg "full") all 164 canonical solutions through the full-dataset path (163 pass, see quirk below)
set -u
IMAGE=codebench-evalplus:1
BIN=/mnt/g/llm-codebench-ci/bin
RUNS=/mnt/g/llm-codebench-ci/runs
FAILED=0
fail() { echo "SELFTEST FAIL: $*" >&2; FAILED=1; }

echo "== isolation =="
PROBE=$(docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges \
  --user 10001:10001 --pids-limit 128 --memory 4g --cpus 2 --tmpfs /tmp:rw,nosuid,size=512m "$IMAGE" \
  sh -c 'echo uid=$(id -u); touch /probe 2>/dev/null && echo rootfs=writable || echo rootfs=readonly;
         touch /tmp/probe && echo tmp=writable;
         python -c "
import socket
try:
    socket.create_connection((\"1.1.1.1\", 53), timeout=3); print(\"network=reachable\")
except OSError as e:
    print(\"network=blocked (%s)\" % e)"')
echo "$PROBE"
echo "$PROBE" | grep -q '^uid=10001$' || fail "not running as non-root"
echo "$PROBE" | grep -q '^rootfs=readonly$' || fail "root fs is writable"
echo "$PROBE" | grep -q '^tmp=writable$' || fail "/tmp tmpfs not writable"
echo "$PROBE" | grep -q '^network=blocked' || fail "network reachable"

gen() { # gen <run-id> <mode>
  local dir=/var/lib/codebench/gen/$1
  rm -rf "$dir"; mkdir -p "$dir"; chown 10001:10001 "$dir"
  docker run --rm -i --network none --read-only --cap-drop ALL --security-opt no-new-privileges \
    --user 10001:10001 --tmpfs /tmp:rw,nosuid,size=512m -v "$dir:/gen:rw" "$IMAGE" \
    python - /gen "$2" < "$BIN/cb-selftest-gen.py" || { fail "generating $1"; return 1; }
  rm -rf "$RUNS/$1"; mkdir -p "$RUNS/$1/in"
  cp -a "$dir/." "$RUNS/$1/in/"; rm -rf "$dir"
}

# check <run-id> <expected-base-passes> <expected-plus-passes> <expected-total>
check() {
  python3 - "$RUNS/$1/eval/eval_results.json" "$2" "$3" "$4" <<'PY' || return 1
import json, sys
path, eb, ep, et = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
ev = json.load(open(path))["eval"]
b = sum(r[0]["base_status"] == "pass" for r in ev.values())
p = sum(r[0]["plus_status"] == "pass" for r in ev.values())
print(f"scored {len(ev)} tasks: base pass {b}, plus pass {p}")
sys.exit(0 if (len(ev), b, p) == (et, eb, ep) else 1)
PY
}

run_case() { # run_case <id> <mode> <base> <plus> <total>
  echo "== $1 =="
  gen "$1" "$2" || return
  bash "$BIN/cb-score.sh" "$1" 1800 || { fail "$1: scorer exit $?"; return; }
  check "$1" "$3" "$4" "$5" || fail "$1: unexpected scores"
}

run_case selftest-ok  ok  10 10 10
run_case selftest-bad bad 9  9  10
# Upstream quirk: the unchanged evaluator fails the canonical solution of HumanEval/32 (find_zero), even
# unrestricted as root with network (reproduced 2026-12-11), so a perfect model scores 163/164 here.
[ "${1:-}" = full ] && run_case selftest-full full 163 163 164

if [ "$FAILED" = 0 ]; then echo "SELFTEST PASS"; else echo "SELFTEST FAILED"; fi
exit "$FAILED"
