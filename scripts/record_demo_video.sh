#!/usr/bin/env bash
set -euo pipefail

BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$BASE_DIR"

python3 server.py >/tmp/signaldesk_demo_video_server.log 2>&1 &
PID=$!
trap 'kill $PID >/dev/null 2>&1 || true' EXIT
sleep 1

node scripts/record_demo_video.mjs

echo "Recorded demo video to docs/videos/signaldesk_demo.webm"
