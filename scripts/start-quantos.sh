#!/usr/bin/env bash
# Start QuantOS API + Web (production build)
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ -f .venv/bin/activate ]]; then
  source .venv/bin/activate
fi

echo "→ Building web..."
cd web
npm run build
cd "$ROOT"

echo "→ Starting API on :8000..."
uvicorn quantos.main:app --host 0.0.0.0 --port 8000 &
API_PID=$!

cleanup() {
  echo "Shutting down..."
  kill $API_PID 2>/dev/null || true
  kill $WEB_PID 2>/dev/null || true
}
trap cleanup EXIT INT TERM

sleep 2
echo "→ Starting web on :3000..."
cd web
nohup node .next/standalone/server.js > /tmp/quantos-web.log 2>&1 &
WEB_PID=$!

echo ""
echo "QuantOS is live:"
echo "  Web:  http://localhost:3000"
echo "  API:  http://localhost:8000"
echo "  Docs: http://localhost:8000/docs"
echo ""
wait
