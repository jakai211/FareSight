#!/usr/bin/env bash
# Run from a checked-out FareSight revision. No changes to the host proxy.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
for tool in docker curl python3; do command -v "$tool" >/dev/null || { echo "$tool is missing"; exit 1; }; done
docker info >/dev/null
docker compose version
python3 - <<'PY'
import socket
with socket.socket() as s:
    s.bind(('127.0.0.1',8111))
PY
if [[ -n $(docker ps -aq --filter label=com.docker.compose.project=faresight-sandbox) ]]; then
  echo 'Existing FareSight sandbox found. Left unchanged.'
  exit 1
fi
run_demo() { docker compose -p faresight-sandbox --profile demo "$@"; }
run_demo config --quiet
run_demo build demo
if ! run_demo up -d --no-build --wait --wait-timeout 120 demo || ! curl -fsS http://127.0.0.1:8111/healthz; then
  run_demo down
  exit 1
fi
echo
echo 'Private demo ready on 127.0.0.1:8111. Use an SSH tunnel. Only fictional information.'
echo "To stop, run cd $PWD && docker compose -p faresight-sandbox --profile demo down"
