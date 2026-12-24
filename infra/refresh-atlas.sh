#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
exec 9> /tmp/faresight-atlas.lock
flock -n 9 || { echo 'An import is already running'; exit 1; }
docker compose -p faresight-agency --profile agency exec -T agency nice -n 15 python -u atlas.py "$@"
