#!/usr/bin/env bash
# QuantOS — start full stack (Ollama + Docker services)
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
LOG="/tmp/quantos-up.log"

log() { echo "[$(date '+%H:%M:%S')] $*" | tee -a "$LOG"; }

log "=== QuantOS startup ==="

# 1. Docker must be running
if ! docker info >/dev/null 2>&1; then
  log "ERROR: Docker is not running. Start Docker Desktop and retry."
  exit 1
fi

# 2. Ollama (LLM) — start if not reachable
if ! curl -sf http://localhost:11434/api/tags >/dev/null 2>&1; then
  log "Starting Ollama..."
  if command -v brew >/dev/null 2>&1 && brew services list 2>/dev/null | grep -q ollama; then
    brew services start ollama 2>/dev/null || true
  fi
  if ! curl -sf http://localhost:11434/api/tags >/dev/null 2>&1; then
    nohup ollama serve >>/tmp/ollama.log 2>&1 &
    sleep 3
  fi
fi

if curl -sf http://localhost:11434/api/tags >/dev/null 2>&1; then
  log "Ollama: OK"
  if ! curl -sf http://localhost:11434/api/tags | grep -q "qwen2.5"; then
    log "Pulling qwen2.5 model..."
    ollama pull qwen2.5 2>&1 | tee -a "$LOG" || true
  fi
else
  log "WARN: Ollama not reachable — LLM will be unavailable"
fi

# Stop anything holding ports 8000/3000 so Docker can bind
for port in 8000 3000; do
  pids=$(lsof -ti :"$port" 2>/dev/null || true)
  for pid in $pids; do
    log "Freeing port $port (pid $pid)"
    kill "$pid" 2>/dev/null || true
  done
done
sleep 2

# 4. Build and start Docker stack
log "Starting Docker stack..."
docker compose up -d --build 2>&1 | tee -a "$LOG"

# 5. Wait for health
log "Waiting for services..."
for i in $(seq 1 60); do
  api_ok=false
  web_ok=false
  curl -sf http://localhost:8000/health >/dev/null 2>&1 && api_ok=true
  curl -sf http://localhost:3000/ >/dev/null 2>&1 && web_ok=true
  if $api_ok && $web_ok; then
    log "All services healthy"
    break
  fi
  sleep 2
done

# 6. Status report
log ""
log "QuantOS is live:"
log "  Web:  http://localhost:3000"
log "  API:  http://localhost:8000"
log "  Docs: http://localhost:8000/docs"
log ""

curl -sf http://localhost:8000/system/status 2>/dev/null | python3 -c "
import sys, json
try:
    d = json.load(sys.stdin)
    llm = d['components'].get('llm', {})
    print(f\"  LLM:  {llm.get('status')} — {llm.get('message', '')}\")
except Exception:
    pass
" 2>/dev/null | tee -a "$LOG"

docker compose ps 2>&1 | tee -a "$LOG"
