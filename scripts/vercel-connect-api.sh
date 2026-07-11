#!/usr/bin/env bash
# Expose local API via Cloudflare tunnel and update Vercel API_URL
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if ! curl -sf http://localhost:8000/health >/dev/null 2>&1; then
  echo "API not running on :8000. Run: make up"
  exit 1
fi

pkill -f "cloudflared tunnel --url http://localhost:8000" 2>/dev/null || true
nohup cloudflared tunnel --url http://localhost:8000 > /tmp/cloudflared-quantos.log 2>&1 &

echo "Waiting for tunnel URL..."
TUNNEL_URL=""
for i in $(seq 1 20); do
  TUNNEL_URL=$(grep -oE 'https://[a-zA-Z0-9-]+\.trycloudflare\.com' /tmp/cloudflared-quantos.log | head -1 || true)
  if [[ -n "$TUNNEL_URL" ]]; then break; fi
  sleep 1
done

if [[ -z "$TUNNEL_URL" ]]; then
  echo "Failed to get tunnel URL. See /tmp/cloudflared-quantos.log"
  exit 1
fi

echo "Tunnel: $TUNNEL_URL"
curl -sf "$TUNNEL_URL/health" >/dev/null && echo "Tunnel health: OK"

cd web
vercel env rm API_URL production -y 2>/dev/null || true
printf '%s' "$TUNNEL_URL" | vercel env add API_URL production
vercel env rm API_URL preview -y 2>/dev/null || true
printf '%s' "$TUNNEL_URL" | vercel env add API_URL preview

echo "Redeploying Vercel..."
vercel --prod --yes

echo ""
echo "Done. Open https://quantos-one.vercel.app"
echo "Keep this terminal/Mac running — tunnel dies when cloudflared stops."
