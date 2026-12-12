#!/bin/bash
# Trusted grader baked into the polyglot image (/opt/grade.sh). Runs as uid 10001, no network.
# Usage: grade.sh <language> <exercise> [test-timeout-seconds]
#   Candidate files are mounted read-only at /cand (relative paths as in the exercise). Only the
#   exercise's editable files are taken from /cand; tests and build files come from the pinned image.
# Test activation and commands follow upstream aider benchmark.py run_unit_tests (aider 5dc9490):
#   python  pytest
#   rust    cargo test -- --include-ignored
#   go      go test ./...
#   javascript  npm-test.sh: link /npm-install modules, xtest( -> test(, npm run test
#   cpp     cpp-test.sh: cmake -DEXERCISM_RUN_ALL_TESTS=1, make (the build runs the tests)
#   java    remove @Disabled(...) lines from the test files, ./gradlew test
# Exit: 0 tests passed; 10 tests failed (compile errors included); 11 test command timed out;
#       anything else is an infrastructure failure (never a model outcome).
set -u
LANGUAGE=${1:?language}
EXERCISE=${2:?exercise}
TEST_TIMEOUT=${3:-180}
SRC=/opt/polyglot/$LANGUAGE/exercises/practice/$EXERCISE
[ -f "$SRC/.meta/config.json" ] || { echo "grade: no such exercise $LANGUAGE/$EXERCISE"; exit 3; }

WORK=$HOME/work/$EXERCISE
rm -rf "$WORK" && mkdir -p "$HOME/work" && cp -a "$SRC" "$WORK" || { echo "grade: cannot stage exercise"; exit 4; }
cd "$WORK" || exit 4

# Editable files = solution files minus upstream's ignore set (same rule as polyglot.py on devpc).
python3 - "$WORK" <<'EOF' > "$HOME/allowed.txt" || { echo "grade: bad exercise config"; exit 5; }
import json, sys
from pathlib import Path
root = Path(sys.argv[1])
files = json.loads((root / ".meta/config.json").read_text())["files"]
ignore = {"CMakeLists.txt", "Cargo.toml", *files.get("test", []), *files.get("example", [])}
for p in files.get("solution", []):
    if p not in ignore and not p.startswith((".meta/", ".docs/")):
        print(p)
EOF
while IFS= read -r rel; do
  [ -f "/cand/$rel" ] && { mkdir -p "$(dirname "$rel")"; cp "/cand/$rel" "$rel"; }
done < "$HOME/allowed.txt"

case "$LANGUAGE" in
  python) CMD='pytest' ;;
  rust) CMD='cargo test -- --include-ignored' ;;
  go) CMD='go test ./...' ;;
  javascript)
    [ -e node_modules ] || ln -s /npm-install/node_modules .
    [ -e package-lock.json ] || ln -s /npm-install/package-lock.json .
    sed -i 's/\bxtest(/test(/g' *.spec.js
    CMD='npm run test' ;;
  cpp) CMD='mkdir -p build && cd build && cmake -DEXERCISM_RUN_ALL_TESTS=1 -G "Unix Makefiles" .. && make' ;;
  java)
    python3 - <<'EOF' || { echo "grade: cannot activate java tests"; exit 6; }
import json, re
from pathlib import Path
for p in json.loads(Path(".meta/config.json").read_text())["files"]["test"]:
    f = Path(p)
    if p.endswith(".java") and f.exists():
        f.write_text(re.sub(r"@Disabled\([^)]*\)\s*\n", "", f.read_text()))
EOF
    CMD='./gradlew test' ;;
  *) echo "grade: unknown language $LANGUAGE"; exit 3 ;;
esac

timeout --kill-after=5 "$TEST_TIMEOUT" bash -c "$CMD" > "$HOME/test.log" 2>&1
RC=$?

# Bounded, cleaned output (upstream cleanup_test_output: drop timings, hide the scratch path).
python3 - "$HOME/test.log" "$WORK" "$EXERCISE" <<'EOF'
import re, sys
text = open(sys.argv[1], encoding="utf-8", errors="replace").read()
text = re.sub(r"\bin \d+\.\d+s\b", "", text).replace(sys.argv[2], sys.argv[3])
if len(text) > 64000:
    text = text[:16000] + "\n...[output truncated]...\n" + text[-48000:]
sys.stdout.write(text)
EOF
case "$RC" in
  0) exit 0 ;;
  124|137) echo "grade: test command timed out after ${TEST_TIMEOUT}s"; exit 11 ;;
  *) exit 10 ;;
esac
