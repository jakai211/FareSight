#!/usr/bin/env bash
# Install separately as a forced command on a dedicated, rootless Docker account.
set -euo pipefail
umask 077
[[ ${SSH_ORIGINAL_COMMAND:-} =~ ^release\ ([0-9a-f]{40})$ ]] || exit 1
sha=${BASH_REMATCH[1]}
root="$HOME/faresight"
test -f "$root/.env"
mkdir -p "$root/releases"
exec 9>"$root/release.lock"
flock -n 9
release=$(mktemp -d "$root/releases/$sha.XXXX")
tar -xf - --no-same-owner --no-same-permissions -C "$release"
ln -s "$root/.env" "$release/.env"
cd "$release"
run() { docker compose -p faresight --profile agency "$@"; }
run config --quiet
run build agency
run run --no-deps --rm -T agency python check_release.py
if run up --no-build -d --wait --wait-timeout 120 agency && curl -fsS http://127.0.0.1:8112/healthz; then
  ln -sfn "$release" "$root/current"
else
  if [[ -d "$root/current" ]]; then
    cd "$root/current"
    run up -d --build --wait agency
    curl -fsS http://127.0.0.1:8112/healthz
  fi
  exit 1
fi
