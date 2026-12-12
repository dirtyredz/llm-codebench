#!/bin/bash
# Runs inside the codebench distro under cb-session. Builds the polyglot scoring image if it is missing
# (network needed once, at build time only). Build context: G:\llm-codebench-ci\bin\polyglot.
set -eu
IMAGE=codebench-polyglot:1
CTX=/mnt/g/llm-codebench-ci/bin/polyglot
if docker image inspect "$IMAGE" >/dev/null 2>&1; then
  echo "image present: $IMAGE"
else
  echo "building $IMAGE (exercises, six toolchains, dependency caches)"
  rm -rf /var/lib/codebench/polyglot-ctx && mkdir -p /var/lib/codebench/polyglot-ctx
  cp "$CTX/Dockerfile" "$CTX/grade.sh" /var/lib/codebench/polyglot-ctx/
  sed -i 's/\r$//' /var/lib/codebench/polyglot-ctx/grade.sh
  docker build -q -t "$IMAGE" /var/lib/codebench/polyglot-ctx
fi
docker image inspect "$IMAGE" --format 'IMAGE_ID={{.Id}} SIZE_BYTES={{.Size}}'
docker run --rm --network none --user 10001:10001 "$IMAGE" cat /home/scorer/versions.txt
