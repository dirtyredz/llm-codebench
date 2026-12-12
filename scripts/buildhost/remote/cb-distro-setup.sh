#!/bin/bash
# Runs inside the codebench distro as root (no dockerd needed). Idempotent.
# Installs Docker Engine, disables systemd, installs the cb-session wrapper.
set -eu
BIN=/mnt/g/llm-codebench-ci/bin

printf '[boot]\nsystemd=false\n' > /etc/wsl.conf

if ! command -v dockerd >/dev/null 2>&1; then
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -qq
  apt-get install -y -qq docker.io ca-certificates >/dev/null
  echo "installed: $(docker --version)"
else
  echo "docker already installed: $(docker --version)"
fi

install -m 755 "$BIN/cb-session.sh" /usr/local/bin/cb-session
mkdir -p /var/lib/codebench/runs
echo "distro setup done"
