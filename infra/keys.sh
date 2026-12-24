#!/usr/bin/env bash
# Configure only the isolated demo. Docker administrators can inspect container environment variables.
set -euo pipefail
set +x
umask 077
cd "$(dirname "$0")/.."
run_demo() { docker compose -p faresight-sandbox --profile demo "$@"; }
test -n "$(run_demo ps -q demo)" || { echo 'Start the sandbox first.'; exit 1; }
# Preserve the active search configuration during an AI-only update.
current_demo=$(run_demo ps -q demo)
for pair in DEMO_SERPAPI_KEY:SERPAPI_KEY DEMO_FLIGHT_CALLS:FLIGHT_MONTHLY_CALLS DEMO_RESEARCH_CONTACT:RESEARCH_CONTACT; do
  value=$(docker inspect "$current_demo" | python3 -c 'import json,sys; print(dict(s.split("=",1) for s in json.load(sys.stdin)[0]["Config"]["Env"]).get(sys.argv[1],""))' "${pair#*:}")
  export "${pair%:*}=$value"
done
echo 'Use only free accounts with billing disabled. Leave both blank to disable AI.'
read -rs -p 'Groq key (hidden): ' DEMO_GROQ_API_KEY
echo
read -rs -p 'Gemini key (hidden): ' DEMO_GEMINI_API_KEY
echo
for key in "$DEMO_GROQ_API_KEY" "$DEMO_GEMINI_API_KEY"; do
  [[ -z $key || $key =~ ^[a-zA-Z0-9_.-]{15,400}$ ]] || { echo 'Invalid key format'; exit 1; }
done
export DEMO_GROQ_API_KEY DEMO_GEMINI_API_KEY
export FARESIGHT_DEMO_LIMIT=90
run_demo up -d --no-build --wait --wait-timeout 120 demo
echo 'Demo configuration updated. Re-run this script after recreating the container.'
