#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
bash infra/refresh-atlas.sh "$@"
docker compose -p faresight-agency --profile agency exec -T agency nice -n 15 python -u evidence.py
