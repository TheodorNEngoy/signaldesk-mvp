#!/usr/bin/env bash
set -euo pipefail

BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$BASE_DIR"

python3 server.py >/tmp/signaldesk_demo_server.log 2>&1 &
PID=$!
trap 'kill $PID >/dev/null 2>&1 || true' EXIT
sleep 1

python3 simulate_incident.py > "$BASE_DIR/docs/sample_incident_output.json"

echo "Wrote docs/sample_incident_output.json"
