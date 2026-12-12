#!/bin/bash
# Runs inside the codebench distro under cb-session. Builds the scoring image if it is missing.
set -eu
IMAGE=codebench-evalplus:1
if docker image inspect "$IMAGE" >/dev/null 2>&1; then
  echo "image present: $IMAGE"
else
  echo "building $IMAGE (pulls the digest-pinned base image)"
  docker build -q -t "$IMAGE" - < /mnt/g/llm-codebench-ci/bin/Dockerfile
fi
docker image inspect "$IMAGE" --format 'IMAGE_ID={{.Id}} SIZE_BYTES={{.Size}}'
grep -m1 '^FROM' /mnt/g/llm-codebench-ci/bin/Dockerfile | sed 's/^FROM /BASE_IMAGE=/'
