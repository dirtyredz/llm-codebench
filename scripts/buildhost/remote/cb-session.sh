#!/bin/bash
# Runs "$@" with a Docker daemon available; starts dockerd if needed and stops it afterwards.
# Installed in the codebench distro as /usr/local/bin/cb-session. The distro has systemd disabled:
# dockerd lives only as long as the wsl.exe call that runs this wrapper.
started=0
if ! docker info >/dev/null 2>&1; then
  nohup dockerd >/var/log/dockerd.log 2>&1 &
  dpid=$!
  started=1
  for _ in $(seq 1 60); do
    docker info >/dev/null 2>&1 && break
    sleep 1
  done
  if ! docker info >/dev/null 2>&1; then
    echo "cb-session: dockerd did not come up; tail of /var/log/dockerd.log:" >&2
    tail -n 20 /var/log/dockerd.log >&2
    kill "$dpid" 2>/dev/null
    exit 70
  fi
fi
"$@"
rc=$?
if [ "$started" = 1 ]; then
  kill "$dpid" 2>/dev/null
  wait "$dpid" 2>/dev/null
fi
exit "$rc"
